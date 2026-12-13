#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dagligt loggsystem för Hampetorp-sidan.

Struktur (enligt krav):
  log/                      – dagens loggfiler LIGGER DIREKT HÄR (ej undermapp)
      info-ÅÅÅÅ-MM-DD.log      (daglig info – en av totalt 3 filer per dag)
      varning-ÅÅÅÅ-MM-DD.log   (daglig varningar)
      fel-ÅÅÅÅ-MM-DD.log       (daglig fel)
      fel-samlad.log           (samlad fel-logg med alla EJ åtgärdade fel)
      arkiv/                   – ALLT arkiverat ligger i denna undermapp
  Arkivering: gårdagens (och äldre) dagliga filer flyttas till arkiv/ vid
  varje rotasjon och raderas efter 7 dagar.
  Åtgärdade fel: när samma nyckel loggas som INFO (åtgärdad) tas raden
  automatiskt bort ur fel-samlad.log.
"""
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
LOGG = BASE / "log"
ARKIV = LOGG / "arkiv"
FEL_SAMLAD = LOGG / "fel-samlad.log"
NIVOR = ("info", "varning", "fel")
ARKIV_DAGAR = 7


def _dagens_filer():
    """Se till att dagens EXAKT 3 loggfiler finns direkt i log/."""
    LOGG.mkdir(exist_ok=True)
    ARKIV.mkdir(exist_ok=True)
    for niva in NIVOR:
        p = LOGG / f"{niva}-{date.today().isoformat()}.log"
        if not p.exists():
            p.write_text("", encoding="utf-8")
    if not FEL_SAMLAD.exists():
        FEL_SAMLAD.write_text("", encoding="utf-8")


def _datum_i_filnamn(namn: str):
    try:
        delnamn = namn.rsplit(".", 1)[0]          # info-2026-12-12
        return date.fromisoformat(delnamn.split("-", 1)[1])
    except Exception:
        return None


def logga(niva: str, meddelande: str, nyckel: str = None) -> None:
    """Skriver en rad till dagens fil på rätt nivå."""
    if niva not in NIVOR:
        raise ValueError(f"okänd nivå: {niva}")
    _dagens_filer()
    ts = datetime.now().isoformat(timespec="seconds")
    rad = f"[{ts}] [{niva.upper()}] {meddelande}" + (f" (nyckel:{nyckel})" if nyckel else "")

    with open(LOGG / f"{niva}-{date.today().isoformat()}.log", "a", encoding="utf-8") as f:
        f.write(rad + "\n")

    # FEL -> lägg till i den samlade fel-loggen (unikt per nyckel)
    if niva == "fel" and nyckel:
        befintliga = FEL_SAMLAD.read_text(encoding="utf-8") if FEL_SAMLAD.exists() else ""
        if f"(nyckel:{nyckel})" not in befintliga:
            with open(FEL_SAMLAD, "a", encoding="utf-8") as f:
                f.write(rad + "\n")

    # INFO med samma nyckel = felet är åtgärdat -> rensa bort det automatiskt
    if niva == "info" and nyckel and FEL_SAMLAD.exists():
        rader = FEL_SAMLAD.read_text(encoding="utf-8").splitlines()
        kvar = [r for r in rader if f"(nyckel:{nyckel})" not in r]
        if len(kvar) != len(rader):
            FEL_SAMLAD.write_text("\n".join(kvar) + ("\n" if kvar else ""), encoding="utf-8")
            # logga rensningen UTAN nyckel (undvik rekursion)
            ts2 = datetime.now().isoformat(timespec="seconds")
            with open(LOGG / f"info-{date.today().isoformat()}.log", "a", encoding="utf-8") as f:
                f.write(f"[{ts2}] [INFO] Åtgärdat fel rensat ur fel-samlad.log: {nyckel}\n")


def rotera() -> dict:
    """Arkivera gårdagens dagliga filer till arkiv/ och radera efter 7 dagar."""
    _dagens_filer()
    idag = date.today()
    flyttade = 0

    # 1) Arkivera allt som inte är dagens (direkt i log/ -> arkiv/)
    for niva in NIVOR:
        for p in sorted(LOGG.glob(f"{niva}-*.log")):
            d = _datum_i_filnamn(p.name)
            if d is None or d >= idag:
                continue
            mal = ARKIV / p.name
            if mal.exists():
                p.unlink()
            else:
                p.rename(mal)
                flyttade += 1

    # 2) Radera arkiv äldre än 7 dagar
    grens = idag - timedelta(days=ARKIV_DAGAR)
    raderade = 0
    for p in ARKIV.glob("*.log"):
        d = _datum_i_filnamn(p.name)
        if d is not None and d < grens:
            p.unlink()
            raderade += 1

    return {"flyttade": flyttade, "raderade": raderade}


def status() -> dict:
    """Översikt till admin-sidan."""
    _dagens_filer()
    idag = date.today().isoformat()
    dagens = {}
    for niva in NIVOR:
        p = LOGG / f"{niva}-{idag}.log"
        rader = [r for r in p.read_text(encoding="utf-8").splitlines() if r.strip()] if p.exists() else []
        dagens[niva] = len(rader)
    fel_rader = [r for r in FEL_SAMLAD.read_text(encoding="utf-8").splitlines() if r.strip()] if FEL_SAMLAD.exists() else []
    arkiv = sorted(ARKIV.glob("*.log"))
    senaste_info = "–"
    info = LOGG / f"info-{idag}.log"
    if info.exists():
        rader = [r for r in info.read_text(encoding="utf-8").splitlines() if r.strip()]
        if rader:
            senaste_info = rader[-1]
    return {
        "dagens_rader": dagens,
        "fel": fel_rader,
        "arkiv_antal": len(arkiv),
        "senaste_info": senaste_info,
    }


if __name__ == "__main__":
    rotera()
    logga("info", "loggsystem startat manuellt")
    s = status()
    print(f"dagens rader: {s['dagens_rader']}")
    print(f"ej åtgärdade fel: {len(s['fel'])}")
    print(f"arkiverade loggar: {s['arkiv_antal']}")
