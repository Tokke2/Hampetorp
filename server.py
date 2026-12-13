#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hampetorp-servern: sajten + allt bakom adminpanelen.0 kr, endast standardbibliotek.

  python3 server.py              # kör på port 8000 (PORT=... för annan)

  Publika (ingen kod):
    POST /api/antal              – {antal, endpoint} till uppropsräknaren
    POST /api/underskrift        – {namn, epost, ort} → global räknare
    POST /api/krav               – {namn, till:ks|kf} → kravbrevet till KS+KF+ledamöterna (Bcc)

  Admin (lokal drift kräver en hemlig HAMPETORP_ADMIN_TOKEN-miljövariabel och
  {"token":"...", ...}; oskyddad standardtoken finns inte):
    POST /api/hamta              – SMTP-inställningar (lösenordet skickas ej)
    POST /api/installningar      – spara SMTP + underskrifts-URL
    POST /api/testmail           – testmail till {till} med sajtens layout
    POST /api/social-status      – vilka kanaler som är kopplade
    POST /api/social-koppla      – {kanal, uppgifter} spara/ta bort
    POST /api/social-testa       – testa alla kopplade anslutningar
    POST /api/social-publicera   – {text, bild?} publicera till alla kopplade

  Data: smtp.json (gitignore: SMTP + sociala konton), underskrifter.json (gitignore).
"""
import json
import os
import time
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import logg
import mejl

BASE = Path(__file__).resolve().parent
ADMIN_TOKEN = os.environ.get("HAMPETORP_ADMIN_TOKEN", "")
UNDS_FILE = BASE / "underskrifter.json"
POLITIKER = BASE / "politiker.json"
KS_MEJL = "kommunstyrelsen@orebro.se"
KF_MEJL = "kommun@orebro.se"
NA_MEJL = "nyhet@na.se"
NA_START = 1000
NA_STEP = 500
UNDERSKRIFT_LOCK = threading.Lock()

# Enkelt skydd mot spam: nyckel -> lista med tidsstämplar
RATE: dict = {}

KANALER = {
    "bluesky": {"namn": "Bluesky",
                "falt": [("anvandare", "Användare (t.ex. ditt.bsky.social)"),
                         ("losen", "App-lösenord (Settings → App passwords)")]},
    "mastodon": {"namn": "Mastodon",
                 "falt": [("instance", "Instans (https://mastodon.social)"),
                          ("token", "Access-token (Development → New application)")]},
    "facebook": {"namn": "Facebook",
                 "falt": [("sid_id", "Sida-ID"),
                          ("token", "Sidans access-token (developers.facebook.com)")]},
    "instagram": {"namn": "Instagram",
                  "falt": [("konto_id", "Instagram-konto-ID"),
                           ("token", "Facebook-token (Meta Graph API)")]},
    "x": {"namn": "X (Twitter)",
          "falt": [("bearer", "Bearer-token (X API – kräver betalt plan)")]},
}


# --------------------------------------------------------------- hjälpare
def _rate_ok(key: str, maxn: int, per: float) -> bool:
    now = time.time()
    lst = [t for t in RATE.get(key, []) if now - t < per]
    if len(lst) >= maxn:
        RATE[key] = lst
        return False
    lst.append(now)
    RATE[key] = lst
    return True


def _las_underskrifter() -> dict:
    if UNDS_FILE.exists():
        try:
            return json.loads(UNDS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"signaturer": []}


def _spara_underskrifter(d: dict) -> None:
    UNDS_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                         encoding="utf-8")


def _social() -> dict:
    cfg = mejl.las_installningar() or {}
    return cfg.get("social") or {}


def _spara_social(soc: dict) -> None:
    cfg = mejl.las_installningar() or {}
    cfg["social"] = soc
    mejl.spara_installningar(cfg)


def http_json(url: str, payload=None, headers=None, form=False, method=None):
    """Anrop mot externa API:n (stdlibs urllib). Returnerar parsad JSON."""
    hdrs = {"User-Agent": "Hampetorp/1.0", **(headers or {})}
    data = None
    if payload is not None:
        if form:
            data = urllib.parse.urlencode(payload).encode()
            hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            data = json.dumps(payload).encode()
            hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        detalj = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code}: {detalj}") from None
    try:
        return json.loads(body) if body else {}
    except Exception:
        return {"raw": body[:300]}


def _ledamoter() -> list:
    if POLITIKER.exists():
        try:
            led = json.loads(POLITIKER.read_text(encoding="utf-8")).get("ledamoter", [])
            return [p["epost"] for p in led if p.get("epost")]
        except Exception:
            return []
    return []


# --------------------------------------------------------------- sociala medier
def _bluesky_session(upg: dict) -> dict:
    d = http_json("https://bsky.social/xrpc/com.atproto.server.createSession",
                  {"identifier": upg["anvandare"], "password": upg["losen"]})
    if not d.get("accessJwt"):
        raise RuntimeError(str(d)[:200])
    return d


def testa_kanal(kanal: str, upg: dict) -> str:
    """Returnerar kort statusrad vid lyckat test, annars kastas RuntimeError."""
    if kanal == "bluesky":
        d = _bluesky_session(upg)
        return f"inkopplad som {d.get('handle', '?')}"
    if kanal == "mastodon":
        inst = str(upg["instance"]).rstrip("/")
        if not inst.startswith("http"):
            inst = "https://" + inst
        d = http_json(inst + "/api/v1/accounts/verify_credentials",
                      headers={"Authorization": "Bearer " + upg["token"]})
        return "inkopplad som @" + str(d.get("username", "?"))
    if kanal == "facebook":
        d = http_json("https://graph.facebook.com/v19.0/" + upg["sid_id"]
                      + "?fields=name&access_token=" + urllib.parse.quote(upg["token"]))
        return "sidan " + str(d.get("name", "?"))
    if kanal == "instagram":
        d = http_json("https://graph.facebook.com/v19.0/" + upg["konto_id"]
                      + "?fields=username&access_token=" + urllib.parse.quote(upg["token"]))
        return "konto @" + str(d.get("username", "?"))
    if kanal == "x":
        d = http_json("https://api.twitter.com/2/users/me",
                      headers={"Authorization": "Bearer " + upg["bearer"]})
        return "konto @" + str((d.get("data") or {}).get("username", "?"))
    raise RuntimeError("okänd kanal")


def publicera_i(kanal: str, upg: dict, text: str, bild: str = "") -> str:
    """Publicerar inlägget. Returnerar bekräftelse, annars kastas RuntimeError."""
    if kanal == "bluesky":
        if len(text) > 300:
            raise RuntimeError("för långt – max300 tecken på Bluesky")
        sess = _bluesky_session(upg)
        d = http_json("https://bsky.social/xrpc/com.atproto.repo.createRecord",
                      {"repo": upg["anvandare"],
                       "collection": "app.bsky.feed.post",
                       "record": {"$type": "app.bsky.feed.post", "text": text,
                                  "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                  "langs": ["sv"]}},
                      headers={"Authorization": "Bearer " + sess["accessJwt"]})
        if not d.get("uri"):
            raise RuntimeError(str(d)[:200])
        return "publicerat"
    if kanal == "mastodon":
        if len(text) > 500:
            raise RuntimeError("för långt – max500 tecken på Mastodon")
        inst = str(upg["instance"]).rstrip("/")
        if not inst.startswith("http"):
            inst = "https://" + inst
        d = http_json(inst + "/api/v1/statuses", {"status": text, "visibility": "public"},
                      headers={"Authorization": "Bearer " + upg["token"]})
        if not d.get("id"):
            raise RuntimeError(str(d)[:200])
        return "publicerat"
    if kanal == "facebook":
        d = http_json("https://graph.facebook.com/v19.0/" + upg["sid_id"] + "/feed",
                      {"message": text, "access_token": upg["token"]}, form=True)
        if not d.get("id"):
            raise RuntimeError(str(d)[:200])
        return "publicerat"
    if kanal == "instagram":
        if not bild:
            raise RuntimeError("Instagram kräver en bild-URL i inlägget")
        d = http_json("https://graph.facebook.com/v19.0/" + upg["konto_id"] + "/media",
                      {"image_url": bild, "caption": text, "access_token": upg["token"]},
                      form=True)
        if not d.get("id"):
            raise RuntimeError(str(d)[:200])
        d2 = http_json("https://graph.facebook.com/v19.0/" + upg["konto_id"] + "/media_publish",
                       {"creation_id": d["id"], "access_token": upg["token"]}, form=True)
        if not d2.get("id"):
            raise RuntimeError(str(d2)[:200])
        return "publicerat"
    if kanal == "x":
        if len(text) > 280:
            raise RuntimeError("för långt – max280 tecken på X")
        d = http_json("https://api.twitter.com/2/tweets", {"text": text},
                      headers={"Authorization": "Bearer " + upg["bearer"]})
        if not (d.get("data") or {}).get("id"):
            raise RuntimeError(str(d)[:200])
        return "publicerat"
    raise RuntimeError("okänd kanal")


# --------------------------------------------------------------- servern
class Handlare(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(BASE), **kw)

    def _json(self, obj, status=200):
        kropp = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(kropp)))
        self.end_headers()
        self.wfile.write(kropp)

    def _kropp(self):
        langd = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(langd) if langd else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _godkand(self, data):
        return bool(ADMIN_TOKEN) and isinstance(data, dict) and data.get("token") == ADMIN_TOKEN

    def _ip(self):
        return self.client_address[0]

    def do_POST(self):
        try:
            data = self._kropp()
        except Exception:
            return self._json({"ok": False, "fel": "ogiltig JSON"}, 400)
        if not isinstance(data, dict):
            return self._json({"ok": False, "fel": "ogiltig data"}, 400)

        publik = self.path in ("/api/antal", "/api/underskrift", "/api/krav")
        if not publik and not self._godkand(data):
            return self._json({"ok": False, "fel": "fel kod"}, 403)

        # ---------------- publika: uppropet ----------------
        if self.path == "/api/antal":
            cfg = mejl.las_installningar() or {}
            return self._json({"ok": True,
                               "antal": len(_las_underskrifter().get("signaturer", [])),
                               "endpoint": str(cfg.get("underskrifts_url") or "")})

        if self.path == "/api/underskrift":
            if not _rate_ok("und:" + self._ip(), 5, 60):
                return self._json({"ok": False, "fel": "för många försök – vänta en stund"})
            namn = str(data.get("namn") or "").strip()
            epost = str(data.get("epost") or "").strip().lower()
            ort = str(data.get("ort") or "").strip()
            if not namn or "@" not in epost or "." not in epost.split("@")[-1]:
                return self._json({"ok": False, "fel": "namn och giltig e-post krävs"})
            with UNDERSKRIFT_LOCK:
                d = _las_underskrifter()
                sign = d.get("signaturer", [])
                if any(s.get("epost") == epost for s in sign):
                    return self._json({"ok": True, "finns": True, "antal": len(sign)})
                sign.append({"namn": namn, "epost": epost, "ort": ort,
                             "datum": time.strftime("%Y-%m-%d")})
                d["signaturer"] = sign
                _spara_underskrifter(d)
                na_niva = 0
                if len(sign) >= NA_START:
                    niva = NA_START + ((len(sign) - NA_START) // NA_STEP) * NA_STEP
                    senast_niva = int(d.get("na_senast_niva") or (NA_START if d.get("na_skickat") else 0))
                    if niva > senast_niva:
                        try:
                            amne, text, mall = mejl.na_mall(niva, len(sign))
                            mejl.skicka([NA_MEJL], amne, mall)
                            d["na_senast_niva"] = niva
                            na_niva = niva
                            _spara_underskrifter(d)
                            logg.logga("info", f"Uppropstips skickat till NA vid {niva} underskrifter",
                                       nyckel=f"na-{niva}")
                        except Exception as exc:
                            logg.logga("fel", f"NA-utskick vid {niva} misslyckades: {exc}",
                                       nyckel=f"na-{niva}")
                return self._json({"ok": True, "antal": len(sign), "na_niva": na_niva})

        if self.path == "/api/krav":
            if not _rate_ok("krav:" + self._ip(), 1, 3600):
                return self._json({"ok": False, "fel": "redan skickat den här timmen"})
            namn = str(data.get("namn") or "").strip()
            till = "ks" if str(data.get("till") or "ks") == "ks" else "kf"
            primar = KS_MEJL if till == "ks" else KF_MEJL
            andra = KF_MEJL if till == "ks" else KS_MEJL
            mottagare = [primar, andra] + [m for m in _ledamoter() if m != andra]
            amne, text, mall = mejl.krav_mall(namn)
            try:
                mejl.skicka(mottagare, amne, mall)
            except Exception as exc:
                return self._json({"ok": False, "fel": str(exc)})
            logg.logga("info", f"krav skickat via uppropet ({till}) – "
                               f"{len(mottagare)} mottagare", nyckel="krav-upprop")
            return self._json({"ok": True, "antal_mottagare": len(mottagare)})

        # ---------------- admin: SMTP ----------------
        if self.path == "/api/hamta":
            cfg = mejl.las_installningar() or {}
            return self._json({
                "ok": True, "finns": bool(cfg),
                "varad": cfg.get("varad", ""), "port": cfg.get("port", ""),
                "anvandare": cfg.get("anvandare", ""), "fran": cfg.get("fran", ""),
                "frannamn": cfg.get("frannamn", ""),
                "losenord": bool(cfg.get("losen")),
                "underskrifts_url": cfg.get("underskrifts_url", ""),
            })

        if self.path == "/api/installningar":
            if not str(data.get("varad") or "").strip():
                return self._json({"ok": False, "fel": "SMTP-värd krävs"})
            gamla = mejl.las_installningar() or {}
            cfg = dict(gamla)
            cfg.update({
                "varad": str(data["varad"]).strip(),
                "port": int(data.get("port") or 587),
                "anvandare": str(data.get("anvandare") or "").strip(),
                "losen": str(data.get("losen") or "") or str(gamla.get("losen") or ""),
                "fran": (str(data.get("fran") or "").strip()
                         or str(data.get("anvandare") or "").strip()),
                "frannamn": str(data.get("frannamn") or "Hampetorp").strip(),
                "underskrifts_url": str(data.get("underskrifts_url") or "").strip(),
            })
            mejl.spara_installningar(cfg)
            return self._json({"ok": True})

        if self.path == "/api/testmail":
            till = str(data.get("till") or "").strip()
            if "@" not in till:
                return self._json({"ok": False, "fel": "mottagare krävs (din e-post)"})
            mall = mejl.bygg_mall(
                "Testmeddelande – så här ser det ut",
                "Detta är ett testmail från Hampetorp-administratörn.\n\n"
                "Här ser du exakt hur layouten blir innan du skickar skarpt. "
                "Justera inställningarna och skicka ett nytt tills allt ser rätt ut.")
            try:
                mejl.skicka(till, "TEST – så ser meddelandet ut | Hampetorp", mall)
            except Exception as exc:
                return self._json({"ok": False, "fel": str(exc)})
            return self._json({"ok": True})

        # ---------------- admin: sociala medier ----------------
        if self.path == "/api/social-status":
            soc = _social()
            status = {}
            for k, meta in KANALER.items():
                upg = soc.get(k) or {}
                status[k] = {"namn": meta["namn"],
                             "kopplad": bool(upg),
                             "falt": [{"id": f[0], "etikett": f[1],
                                      "varde": upg.get(f[0], "") if upg else ""}
                                     for f in meta["falt"]]}
            return self._json({"ok": True, "kanaler": status})

        if self.path == "/api/social-koppla":
            kanal = str(data.get("kanal") or "")
            if kanal not in KANALER:
                return self._json({"ok": False, "fel": "okänd kanal"})
            uppgifter = data.get("uppgifter") or {}
            soc = _social()
            rensat = {k: str(v).strip() for k, v in uppgifter.items()
                      if str(v or "").strip()}
            if rensat:
                kravs = [f[0] for f in KANALER[kanal]["falt"]]
                if any(k not in rensat for k in kravs):
                    return self._json({"ok": False, "fel": "fyll i alla fälten"})
                soc[kanal] = rensat
            else:
                soc.pop(kanal, None)
            _spara_social(soc)
            return self._json({"ok": True, "kopplad": bool(rensat)})

        if self.path == "/api/social-testa":
            soc = _social()
            resultat = []
            for k, upg in soc.items():
                if k not in KANALER:
                    continue
                try:
                    statusrad = testa_kanal(k, upg)
                    resultat.append({"kanal": k, "namn": KANALER[k]["namn"],
                                     "ok": True, "fel": statusrad})
                except Exception as exc:
                    resultat.append({"kanal": k, "namn": KANALER[k]["namn"],
                                     "ok": False, "fel": str(exc)})
            if not resultat:
                return self._json({"ok": False, "fel": "inga kanaler kopplade ännu"})
            return self._json({"ok": True, "resultat": resultat})

        if self.path == "/api/social-publicera":
            text = str(data.get("text") or "").strip()
            bild = str(data.get("bild") or "").strip()
            if not text:
                return self._json({"ok": False, "fel": "inlägget är tomt"})
            if len(text) > 5000:
                return self._json({"ok": False, "fel": "för långt (max5000 tecken)"})
            soc = _social()
            if not soc:
                return self._json({"ok": False, "fel": "inga kanaler kopplade ännu"})
            resultat = []
            lyckade = []
            for k, upg in soc.items():
                if k not in KANALER:
                    continue
                try:
                    bekr = publicera_i(k, upg, text, bild)
                    resultat.append({"kanal": k, "namn": KANALER[k]["namn"],
                                     "ok": True, "fel": bekr})
                    lyckade.append(KANALER[k]["namn"])
                except Exception as exc:
                    resultat.append({"kanal": k, "namn": KANALER[k]["namn"],
                                     "ok": False, "fel": str(exc)})
                    logg.logga("fel", f"publicering {k} misslyckades: {exc}",
                               nyckel="social-" + k)
            if lyckade:
                logg.logga("info", "publicerat inlägg till " + ", ".join(lyckade),
                           nyckel="social-publicera")
            return self._json({"ok": True, "resultat": resultat})

        return self._json({"ok": False, "fel": "okänd väg"}, 404)

    def log_message(self, fmt, *args):
        print("[server]", fmt % args, flush=True)


def main():
    port = int(os.environ.get("PORT", "8000"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handlare)
    print(f"Hampetorp-servern kör på port {port} – sajt + admin-API", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
