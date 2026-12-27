#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Roboten för Hampetorp-sidan: evenemang + köp & sälj + loggning.

Håller sidorna uppdaterade:
  * evenemang.html – sorterar kommande, tar bort passerade (3 dagars grace)
  * kopsalj.html   – livscykel för köp & sälj:
        - osåld annons: påminnelse till ägarens e-post efter 7 dagar,
                        borttagning efter 14 dagar
        - såld annons (markerad av skaparen): borttagning 3 dagar efter markeringen
  * loggning via logg.py: dagens 3 loggfiler direkt i log/, arkiv/ (7 dagar),
    samlad fel-logg med automatisk rensning av åtgärdade fel

Användning:
  python3 robot.py                     # en körning
  python3 robot.py --loop              # kontinuerlig körning
  python3 robot.py --interval 1800     # sekunder mellan körningar

  python3 robot.py --add --datum 2026-12-24 --titel "Julmarknad" ...
  python3 robot.py --add-ad --titel "Säljer roddbåt" --pris "2 500 kr" \
      --epost "agare@example.se" --agare "Anna Andersson" ...
  python3 robot.py --mark-sold --titel "Säljer roddbåt"   # endast skaparen
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import logg
import mejl
import content_refresh

BASE = Path(__file__).resolve().parent
EVENTS = BASE / "evenemang.json"
ADS = BASE / "kopsalj.json"
NYTT = BASE / "nytt.json"
KALLOR = BASE / "import-kallor.json"
POLITIKER = BASE / "politiker.json"
UPPROP_GS = BASE / "upprop-backend" / "UPPROP.gs"
# Officiellt register över ledamöter i Örebro kommuns kommunfullmäktige
# (länkat från orebro.se – kommunfullmäktige – Ledamöter)
REG_URL = ("https://orebro.tromanpublik.se/organisation/"
           "59a7d59a-4f7b-4bde-997f-9f0d45255b44")
EVENT_GRACE_DAYS = 3    # evenemang tas bort när de är mer än 3 dagar passerade
REMINDER_DAYS = 7       # påminnelse på e-post efter 7 dagar (osåld)
UNSOLD_DAYS = 14        # osåld annons tas bort efter 14 dagar
SOLD_DAYS = 3           # såld annons tas bort 3 dagar efter markeringen
NYHETER_UTESLUTNA = ("askersund",)  # utanför det bevakade lokala området


def load(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"senast_uppdaterad": "", "evenemang": [], "annonser": [], "arkiv": []}


def save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def stamp(data: dict) -> None:
    data["senast_uppdaterad"] = datetime.now().isoformat(timespec="minutes")


def prune_events(data: dict) -> int:
    cut = date.today() - timedelta(days=EVENT_GRACE_DAYS)
    keep, gone = [], []
    for ev in data.get("evenemang", []):
        try:
            d = date.fromisoformat(ev.get("datum", ""))
        except ValueError:
            keep.append(ev)
            continue
        (gone if d < cut else keep).append(ev)
    keep.sort(key=lambda e: e.get("datum", ""))
    data["evenemang"] = keep
    data.setdefault("arkiv", []).extend(gone)
    return len(gone)


def prune_ads(data: dict) -> int:
    """Livscykel för köp & sälj: 7-dagars påminnelse, 14 dagar osåld, 3 dagar såld."""
    today = date.today()
    keep, gone = [], []
    for ad in data.get("annonser", []):
        sald = ad.get("markerad_sald") or ""
        if sald:
            try:
                sd = date.fromisoformat(sald)
            except ValueError:
                keep.append(ad)
                continue
            if (today - sd).days >= SOLD_DAYS:
                gone.append(ad)          # 3 dagar efter markerat såld -> bort
            else:
                keep.append(ad)
            continue
        try:
            u = date.fromisoformat(ad.get("uppsatt", ""))
        except ValueError:
            keep.append(ad)
            continue
        age = (today - u).days
        if age >= UNSOLD_DAYS:
            gone.append(ad)              # 14 dagar osåld -> bort
            continue
        if age >= REMINDER_DAYS and not ad.get("paminnelse_skickad"):
            ad["paminnelse_skickad"] = True
            logg.logga(
                "varning",
                f"PÅMINNELSE till {ad.get('epost', '?')}: har du sålt "
                f"'{ad.get('rubrik', '')}'? Osåld annons tas bort efter {UNSOLD_DAYS} dagar.",
            )
            # I skarp drift: skicka e-post till ad['epost'] här.
        keep.append(ad)
    keep.sort(key=lambda a: a.get("uppsatt", ""), reverse=True)
    data["annonser"] = keep
    data.setdefault("arkiv", []).extend(gone)
    return len(gone)


def _hamta(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Hampetorp-Robot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as svar:
        return svar.read()


def _datum_rss(text: str) -> str:
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except Exception:
        return date.today().isoformat()


def _nyhet_utesluten(item: dict) -> bool:
    """Uteslut artiklar om platser utanför det valda bevakningsområdet."""
    text = " ".join(str(item.get(field, "") or "") for field in
                    ("titel", "lank", "beskrivning", "kalla")).casefold()
    return any(ort in text for ort in NYHETER_UTESLUTNA)


def importera_rss(nytt_data: dict, kalla: dict) -> int:
    """Hämta RSS-items som matchar nyckelord -> nytt.json (info om området)."""
    root = ET.fromstring(_hamta(kalla["url"]))
    items = root.findall(".//item")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    if not items:
        items = root.findall(".//a:entry", ns)
    nyckelord = [n.lower() for n in kalla.get("nyckelord", [])]
    nytt_data.setdefault("nytt", [])
    # Rensa även gamla träffar från uteslutna orter, så de inte ligger kvar i flödet.
    nytt_data["nytt"] = [n for n in nytt_data["nytt"] if not _nyhet_utesluten(n)]
    kanda = {n.get("lank") for n in nytt_data["nytt"]}
    nya = 0
    for it in items[:40]:
        if it.tag.endswith("entry"):
            titel = (it.findtext("a:title", "", ns) or "").strip()
            beskr = (it.findtext("a:summary", "", ns) or it.findtext("a:content", "", ns) or "").strip()
            lank_el = it.find("a:link", ns)
            lank = lank_el.get("href", "") if lank_el is not None else ""
            datum_raw = (it.findtext("a:updated", "", ns) or it.findtext("a:published", "", ns) or "")[:10]
        else:
            titel = (it.findtext("title") or "").strip()
            beskr = (it.findtext("description") or "").strip()
            lank = (it.findtext("link") or "").strip()
            datum_raw = (it.findtext("pubDate") or "").strip()
        if not titel or not lank or lank in kanda:
            continue
        if _nyhet_utesluten({"titel": titel, "lank": lank, "beskrivning": beskr,
                            "kalla": kalla.get("namn", kalla["url"])}):
            continue
        text = re.sub(r"<[^>]+>", " ", titel + " " + beskr).lower()
        if nyckelord and not any(nk in text for nk in nyckelord):
            continue
        datum = _datum_rss(datum_raw) if len(datum_raw) > 10 else (datum_raw or date.today().isoformat())
        nytt_data.setdefault("nytt", []).insert(0, {
            "titel": titel,
            "lank": lank,
            "datum": datum,
            "kalla": kalla.get("namn", kalla["url"]),
            "beskrivning": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", beskr)).strip()[:240],
        })
        kanda.add(lank)
        nya += 1
    nytt_data["nytt"] = nytt_data["nytt"][:40]
    return nya


def importera_ics(ev_data: dict, kalla: dict) -> int:
    """Hämta VEVENT från en ICS-kalender -> evenemang.json (dedupe datum+titel)."""
    blob = _hamta(kalla["url"]).decode("utf-8", "replace")
    blob = re.sub(r"\r?\n[ \t]", "", blob)
    kanda = {(e.get("datum"), e.get("titel")) for e in ev_data.get("evenemang", [])}
    nya = 0
    for block in blob.split("BEGIN:VEVENT")[1:]:
        block = block.split("END:VEVENT")[0]

        def f(namn: str) -> str:
            m = re.search(r"^" + namn + r"[^:]*:(.*)$", block, re.M)
            return (m.group(1) if m else "").strip()

        titel = f("SUMMARY").replace("\\,", ",").replace("\\;", ";").strip('"')
        raa = f("DTSTART")
        m = re.match(r"(\d{4})(\d{2})(\d{2})", raa)
        if not titel or not m:
            continue
        datum = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        if (datum, titel) in kanda:
            continue
        plats = f("LOCATION").replace("\\,", ",").strip('"')
        beskr = re.sub(r"\s+", " ", f("DESCRIPTION").replace("\\n", " ")).strip()
        ev_data.setdefault("evenemang", []).append({
            "datum": datum, "tid": "", "titel": titel, "plats": plats,
            "arrangor": kalla.get("namn", ""), "beskrivning": beskr[:300],
        })
        kanda.add((datum, titel))
        nya += 1
    ev_data["evenemang"].sort(key=lambda e: e.get("datum", ""))
    return nya


def importera():
    """Hämta nya nyheter (RSS) och evenemang (ICS) enligt import-kallor.json."""
    if not KALLOR.exists():
        return 0, 0
    try:
        k = json.loads(KALLOR.read_text(encoding="utf-8"))
    except Exception as exc:
        logg.logga("fel", f"import-kallor.json kunde inte läsas: {exc}", nyckel="import:cfg")
        return 0, 0
    nya_nytt = 0
    if k.get("rss"):
        nytt_data = load(NYTT)
        rss_fel = 0
        for src in k["rss"]:
            try:
                nya_nytt += importera_rss(nytt_data, src)
            except Exception as exc:
                rss_fel += 1
                logg.logga("fel", f"RSS {src.get('namn', '?')} misslyckades: {exc}", nyckel="import:rss")
        if nya_nytt:
            nytt_data["senast_uppdaterad"] = datetime.now().astimezone().isoformat(timespec="minutes")
        nytt_data["senast_kontrollerad"] = datetime.now().astimezone().isoformat(timespec="minutes")
        nytt_data["kontroll_fel"] = rss_fel
        # Save even when there are no new stories, so the visible check time stays truthful.
        save(NYTT, nytt_data)
    nya_ev = 0
    if k.get("ics"):
        ev = load(EVENTS)
        for src in k["ics"]:
            try:
                nya_ev += importera_ics(ev, src)
            except Exception as exc:
                logg.logga("fel", f"ICS {src.get('namn', '?')} misslyckades: {exc}", nyckel="import:ics")
        if nya_ev:
            stamp(ev)
            save(EVENTS, ev)
    if nya_nytt or nya_ev:
        logg.logga("info", f"import klart: {nya_nytt} ny nyhet, {nya_ev} nytt evenemang")
    return nya_nytt, nya_ev


def refresha_politiker() -> int:
    """Skannar det officiella politikerregistret (en gång om dagen) efter
    ledamöternas e-postadresser och uppdaterar politiker.json + LEDAMOTER
    i upprop-backend/UPPROP.gs (listan i det automatiska kravet)."""
    idag_str = date.today().isoformat()
    if POLITIKER.exists():
        try:
            if json.loads(POLITIKER.read_text(encoding="utf-8")).get("uppdaterad") == idag_str:
                return 0  # redan skannad idag
        except Exception:
            pass
    kallsida = _hamta(REG_URL).decode("utf-8", "replace")
    rader = re.findall(
        r'<tr>\s*<td>\s*<a href="/person/([0-9a-f-]{36})">([^<]+)</a>\s*</td>\s*'
        r'<td>\s*<a href="/person/[0-9a-f-]{36}">([^<]+)</a>\s*</td>\s*'
        r'<td>(.*?)</td>\s*<td>(.*?)</td>', kallsida, re.S)
    personer = {}
    for pid, efter, forn, _parti, uppdrag in rader:
        roll = html.unescape(re.sub(r"<[^>]+>", "", uppdrag)).strip()
        if "Ersättare" in roll:
            continue  # bara ordinarie ledamöter
        namn = (html.unescape(re.sub(r"<[^>]+>", "", forn)).strip() + " " +
                html.unescape(re.sub(r"<[^>]+>", "", efter)).strip())
        personer.setdefault(pid, {"namn": namn, "roll": roll})
    ledamoter = []
    for pid, p in personer.items():
        try:
            sida = _hamta("https://orebro.tromanpublik.se/person/" + pid).decode("utf-8", "replace")
        except Exception:
            continue
        m = re.search(r"[\w.+-]+@orebro\.se", sida)
        if m:
            p["epost"] = m.group(0).lower()
            ledamoter.append(p)
        time.sleep(0.1)
    ledamoter.sort(key=lambda x: x["namn"])
    gamla = set()
    if POLITIKER.exists():
        try:
            gamla = {(x.get("namn"), x.get("epost")) for x in
                     json.loads(POLITIKER.read_text(encoding="utf-8")).get("ledamoter", [])}
        except Exception:
            pass
    nya = {(x.get("namn"), x.get("epost")) for x in ledamoter}
    POLITIKER.write_text(
        json.dumps({"kalla": "orebro.tromanpublik.se – officiellt register, Örebro kommun",
                    "uppdaterad": idag_str, "ledamoter": ledamoter},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if UPPROP_GS.exists():
        gs = UPPROP_GS.read_text(encoding="utf-8")
        lista_js = ",\n".join("  '%s'" % x["epost"] for x in ledamoter)
        gs2 = re.sub(r"(var LEDAMOTER = \[).*?(\];)",
                     lambda mm: mm.group(1) + "\n" + lista_js + "\n" + mm.group(2),
                     gs, count=1, flags=re.S)
        if gs2 != gs:
            UPPROP_GS.write_text(gs2, encoding="utf-8")
    if nya != gamla:
        logg.logga("info", f"politikerlistan skannad: {len(ledamoter)} ledamöter med e-post "
                           f"({len(nya - gamla)} nya, {len(gamla - nya)} borta)")
    return len(ledamoter)


def rebuild() -> None:
    subprocess.run(
        [sys.executable, str(BASE / "build_site.py")],
        check=True, cwd=BASE, capture_output=True, text=True,
    )


def _scrub_log_message(line: str) -> str:
    line = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[e-post dold]", line)
    line = re.sub(r"(?i)(bearer\s+)\S+", r"\1[dolt]", line)
    return re.sub(r"(?i)((?:token|password|losen|secret|key)[=:]\s*)[^\s&]+", r"\1[dolt]", line)


def _loggar_for_synk() -> list:
    """Return a small, scrubbed batch of recent log lines for the protected admin API."""
    idag = date.today().isoformat()
    entries = []
    for level in ("info", "varning", "fel"):
        path = BASE / "log" / f"{level}-{idag}.log"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]:
            if not line.strip():
                continue
            timestamp = line[1:20] if line.startswith("[") and len(line) > 20 else ""
            entries.append({"timestamp": timestamp, "level": level,
                            "text": _scrub_log_message(line)[:240]})
    path = BASE / "log" / "fel-samlad.log"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]:
            if not line.strip():
                continue
            timestamp = line[1:20] if line.startswith("[") and len(line) > 20 else ""
            entries.append({"timestamp": timestamp, "level": "fel-samlad",
                            "text": _scrub_log_message(line)[:240]})
    return sorted(entries, key=lambda item: item["timestamp"])[-25:]


def synka_loggar_med_admin() -> bool:
    """Push recent scrubbed log entries to Apps Script when the optional secrets exist."""
    url = os.environ.get("UPPROP_BACKEND_URL", "").strip()
    key = os.environ.get("ROBOT_LOG_KEY", "")
    if not url or not key:
        return False
    if not (url.startswith("https://script.google.com/macros/s/") and url.endswith("/exec")):
        print("[robot-log] Loggsynk hoppades över: ogiltig Apps Script-URL.", file=sys.stderr)
        return False
    payload = json.dumps({"action": "robot-logs-ingest", "robotKey": key,
                          "entries": _loggar_for_synk()}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "text/plain;charset=utf-8"},
                                     method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8", "replace"))
        if not result.get("ok"):
            print("[robot-log] Backend avvisade loggsynken. Kontrollera nyckel och GAS-version.", file=sys.stderr)
            return False
        print(f"[robot-log] Synkade {result.get('count', 0)} loggrader till admin.", flush=True)
        return True
    except Exception:
        # Do not print exception details: request/response diagnostics can contain sensitive data.
        print("[robot-log] Loggsynken misslyckades; webbplatskörningen fortsätter.", file=sys.stderr)
        return False


def cycle() -> None:
    logg.rotera()
    try:
        result = content_refresh.refresh()
        if result["changes"]:
            logg.logga("info", "källverifierat sidinnehåll uppdaterades: " +
                       ", ".join(result["changes"]), nyckel="innehall:kallor")
        if result["error"]:
            logg.logga("varning", result["error"], nyckel="innehall:kallor")
        else:
            unavailable = [name for name, entry in json.loads(
                (BASE / "site-content.json").read_text(encoding="utf-8")
            )["fields"].items() if entry.get("status") == "source_unavailable"]
            if unavailable:
                logg.logga("varning", "källan saknade entydiga värden; befintliga uppgifter behålls: " +
                           ", ".join(unavailable), nyckel="innehall:kallor")
    except Exception as exc:
        # A source-check fault must never block event/ad maintenance or the build.
        logg.logga("fel", f"kontroll av statiskt innehåll misslyckades ({type(exc).__name__}); värden behålls",
                   nyckel="innehall:kallor")
    try:
        importera()
    except Exception as exc:
        logg.logga("fel", f"import misslyckades: {exc}", nyckel="import")
    try:
        refresha_politiker()
    except Exception as exc:
        logg.logga("fel", f"skanning av politikerlistan misslyckades: {exc}", nyckel="politiker")

    ev = load(EVENTS)
    ev_removed = prune_events(ev)
    stamp(ev)
    save(EVENTS, ev)

    ads = load(ADS)
    ad_removed = prune_ads(ads)
    stamp(ads)
    save(ADS, ads)

    rebuild()
    msg = (
        f"sidan uppdaterad – {len(ev['evenemang'])} kommande evenemang "
        f"({ev_removed} arkiverade), {len(ads['annonser'])} annonser ({ad_removed} utgångna)"
    )
    logg.logga("info", msg, nyckel="robot:cykel")
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)
    synka_loggar_med_admin()


def add_event(args) -> None:
    data = load(EVENTS)
    data.setdefault("evenemang", []).append(
        {
            "datum": args.datum,
            "tid": args.tid or "",
            "titel": args.titel,
            "plats": args.plats or "",
            "arrangor": args.arrangor or "",
            "beskrivning": args.beskrivning or "",
        }
    )
    data["evenemang"].sort(key=lambda e: e.get("datum", ""))
    stamp(data)
    save(EVENTS, data)
    rebuild()
    logg.logga("info", f"evenemang tillagt: {args.datum} {args.titel}")
    print(f"evenemang tillagt: {args.datum} {args.titel}")


def add_ad(args) -> None:
    data = load(ADS)
    data.setdefault("annonser", []).append(
        {
            "uppsatt": date.today().isoformat(),
            "rubrik": args.titel,
            "pris": args.pris or "",
            "kategori": args.kategori or "",
            "inriktning": args.inriktning or "säljer",
            "ort": args.plats or "",
            "agare": args.agare or "",
            "epost": args.epost or "",
            "beskrivning": args.beskrivning or "",
            "status": "aktiv",
            "markerad_sald": "",
            "paminnelse_skickad": False,
        }
    )
    data["annonser"].sort(key=lambda a: a.get("uppsatt", ""), reverse=True)
    stamp(data)
    save(ADS, data)
    rebuild()
    logg.logga("info", f"köp & sälj-annons tillagd: {args.titel} (ägare {args.agare or '-'})")
    print(f"annons tillagd: {args.titel}")


def mark_sold(args) -> None:
    """Markerar en annons som såld – endast skaparen av annonsen gör detta."""
    if not args.titel:
        sys.exit("--mark-sold kräver --titel")
    data = load(ADS)
    for ad in data.get("annonser", []):
        if ad.get("rubrik") == args.titel and not ad.get("markerad_sald"):
            ad["markerad_sald"] = date.today().isoformat()
            ad["status"] = "sald"
            stamp(data)
            save(ADS, data)
            rebuild()
            logg.logga(
                "info",
                f"annons markerad som såld av skaparen: {args.titel} "
                f"– tas bort om {SOLD_DAYS} dagar",
            )
            print(f"markerad som såld: {args.titel} (bort om {SOLD_DAYS} dagar)")
            return
    sys.exit("hittade ingen osåld annons med den rubriken")


def main() -> None:
    ap = argparse.ArgumentParser(description="Robot för Hampetorp-sidan")
    ap.add_argument("--loop", action="store_true", help="kör kontinuerligt")
    ap.add_argument("--interval", type=int, default=1800, help="sekunder mellan körningar")
    ap.add_argument("--add", action="store_true", help="lägg till ett evenemang")
    ap.add_argument("--add-ad", action="store_true", help="lägg till en köp & sälj-annons")
    ap.add_argument("--add-beslut", action="store_true",
                    help="lägg till ett politiskt beslut på uppropssidan")
    ap.add_argument("--kalla", help="källa/URL (beslut)")
    ap.add_argument("--vad-sagdes", dest="vad_sagdes", help="vad politikerna sa (beslut)")
    ap.add_argument("--kommentar", help="kommentar till beslutet")
    ap.add_argument("--mark-sold", action="store_true", help="markera annons som såld (endast skaparen)")
    ap.add_argument("--datum", help="ÅÅÅÅ-MM-DD (evenemang)")
    ap.add_argument("--tid", help="HH:MM")
    ap.add_argument("--titel", help="titel/rubrik")
    ap.add_argument("--plats", help="plats/ort")
    ap.add_argument("--arrangor", help="arrangör")
    ap.add_argument("--beskrivning", help="kort beskrivning")
    ap.add_argument("--pris", help="pris (köp & sälj)")
    ap.add_argument("--kategori", help="kategori (köp & sälj)")
    ap.add_argument("--inriktning", help="säljer eller söker (köp & sälj)")
    ap.add_argument("--epost", help="ägarens e-post (köp & sälj) – får alla meddelanden")
    ap.add_argument("--agare", help="annonsägarens namn (köp & sälj)")
    args = ap.parse_args()

    if args.add:
        if not (args.datum and args.titel):
            sys.exit("--add kräver minst --datum och --titel")
        try:
            date.fromisoformat(args.datum)
        except ValueError:
            sys.exit("--datum måste ha formatet ÅÅÅÅ-MM-DD")
        add_event(args)
    elif args.add_ad:
        if not args.titel:
            sys.exit("--add-ad kräver --titel")
        if not args.epost:
            sys.exit("--add-ad kräver --epost (ägarens e-post får alla meddelanden)")
        add_ad(args)
    elif args.add_beslut:
        if not args.titel:
            sys.exit("--add-beslut kräver --titel")
        p = BASE / "beslut.json"
        data = (json.loads(p.read_text(encoding="utf-8")) if p.exists()
                else {"beslut": []})
        data.setdefault("beslut", []).insert(0, {
            "datum": args.datum or date.today().isoformat(),
            "rubrik": args.titel,
            "vad_sagdes": args.vad_sagdes or "",
            "vad_handde": args.beskrivning or "",
            "kommentar": args.kommentar or "",
            "kallor": [args.kalla] if args.kalla else [],
        })
        data["senast_uppdaterad"] = datetime.now().isoformat(timespec="minutes")
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8")
        rebuild()
        logg.logga("info", f"beslut tillagt på uppropet: {args.titel}")
        print(f"beslut tillagt: {args.titel}")
    elif args.mark_sold:
        mark_sold(args)
    elif args.loop:
        logg.logga("info", "roboten startade i loop-läge", nyckel="robot:loop")
        print("Roboten startar (avbryt med Ctrl+C)...", flush=True)
        while True:
            try:
                cycle()
            except Exception as exc:
                logg.logga("fel", f"cykel misslyckades: {exc}", nyckel="robot:cykel")
                print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] fel: {exc}", flush=True)
            time.sleep(args.interval)
    else:
        cycle()


if __name__ == "__main__":
    main()
