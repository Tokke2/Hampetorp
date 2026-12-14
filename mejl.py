#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Valfri SMTP-modul för lokala robotutskick.

Inställningarna sparas i smtp.json (ej i git – se .gitignore). Den publicerade
adminpanelen använder Google Apps Script, inte den här SMTP-modulen.
"""
import html
import json
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

BASE = Path(__file__).resolve().parent
SMTP_FILE = BASE / "smtp.json"
SITE_URL = "https://tokke2.github.io/Hampetorp/upprop.html"


def las_installningar():
    if not SMTP_FILE.exists():
        return None
    try:
        return json.loads(SMTP_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def spara_installningar(cfg: dict) -> None:
    SMTP_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")


def bygg_mall(rubrik: str, text: str, knapp_url: str = "", knapp_text: str = "") -> str:
    """Bygger ett HTML-mejl med sajtens layout (tabellbaserad och responsiv)."""
    rubrik_h = html.escape(rubrik)
    text_h = html.escape(text).replace("\n", "<br>")
    knapp = ""
    if knapp_url and knapp_text:
        knapp = (f'<p style="text-align:center;margin:24px 0">'
                 f'<a href="{html.escape(knapp_url, quote=True)}" '
                 'style="background:#e29a2d;color:#063046;padding:12px 24px;border-radius:99px;'
                 'text-decoration:none;font-weight:700;font-size:15px">'
                 f'{html.escape(knapp_text)}</a></p>')
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f6efe2;font-family:Arial,Helvetica,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6efe2;padding:24px 0">
<tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#ffffff;border-radius:12px;border:1px solid #e3ded2">
<tr><td style="background:#0b4f6c;padding:20px 28px">
<span style="color:#ffffff;font-size:20px;font-weight:bold">HAMPETORP</span>
<span style="color:#9fd0e8;font-size:13px">&nbsp;vid Hjälmen</span>
</td></tr>
<tr><td style="padding:26px 28px">
<h1 style="margin:0 0 14px;font-size:22px;color:#063046">{rubrik_h}</h1>
<div style="font-size:15px;line-height:1.65;color:#2c3e50">{text_h}</div>
{knapp}
</td></tr>
<tr><td style="background:#f6efe2;padding:16px 28px;font-size:12px;color:#5b7180">
Hampetorp – översiktssida · Detta meddelande skickades av administratören.
Svara på mejlet för att kontakta avsändaren.
</td></tr>
</table>
</td></tr>
</table>
</body></html>"""


def skicka(mottagare, amne: str, html_text: str, svar: str = "") -> bool:
    """Skickar ett HTML-mejl via SMTP-inställningarna i smtp.json."""
    cfg = las_installningar()
    if not cfg or not cfg.get("varad"):
        raise RuntimeError("SMTP är inte inställt – fyll i smtp.json först.")
    if isinstance(mottagare, str):
        mottagare = [mottagare]
    mottagare = [m.strip() for m in mottagare if m and "@" in m]
    if not mottagare:
        raise RuntimeError("Ingen giltig mottagare.")
    port = int(cfg.get("port") or 587)
    anv = cfg.get("anvandare") or cfg.get("fran") or ""
    losen = cfg.get("losen") or ""
    fran = cfg.get("fran") or anv
    fran_namn = cfg.get("frannamn") or "Hampetorp"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = amne
    msg["From"] = f"{fran_namn} <{fran}>"
    msg["To"] = mottagare[0]
    if len(mottagare) > 1:
        msg["Bcc"] = ", ".join(mottagare[1:])
    if svar:
        msg["Reply-To"] = svar
    msg.attach(MIMEText("Detta meddelande innehåller HTML. Öppna det i en webbläsare.",
                        "plain", "utf-8"))
    msg.attach(MIMEText(html_text, "html", "utf-8"))

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(cfg["varad"], port, timeout=25, context=context) as s:
            if anv:
                s.login(anv, losen)
            s.sendmail(fran, mottagare, msg.as_string())
    else:
        with smtplib.SMTP(cfg["varad"], port, timeout=25) as s:
            s.ehlo()
            try:
                s.starttls(context=context)
                s.ehlo()
            except smtplib.SMTPNotSupportedError:
                pass
            if anv:
                s.login(anv, losen)
            s.sendmail(fran, mottagare, msg.as_string())
    return True


def na_mall(niva: int, antal: int):
    amne = (f"Uppropet når {niva} underskrifter – "
            "boende vill se satsningar i Hampetorp")
    text = (
        "Hej Nerikes Allehanda,\n\n"
        'Det öppna uppropet "Satsa på landsorten – inte på konst ingen frågar efter" '
        f"från Hampetorp vid Hjälmaren har nått {niva} underskrifter "
        f"(aktuellt antal: {antal}). Uppropet riktar sig till Örebro kommun.\n\n"
        "Det här är inte bara en fråga för Hampetorp. Vi menar att behov av fungerande service, "
        "vägar och kollektivtrafik, tillgänglighet, löpande skötsel och inflytande inför investeringar "
        "delas av de flesta landsbygdsorter.\n\n"
        "Det här vill de undertecknande se:\n"
        "• En öppen plan för landsbygden med konkreta åtgärder, ansvariga, tidsplan och kostnader.\n"
        "• Prioritet för sådant som används i vardagen: badplatser, stigar, tillgänglighet, "
        "belysning, vägar, kollektivtrafik, service och föreningsliv.\n"
        "• Att boende och föreningar tillfrågas innan större satsningar beslutas, och att kommunen "
        "redovisar nyttan och följer upp resultaten.\n\n"
        "Vi är inte emot konst eller kultur. Vi efterfrågar en rimlig balans och att skattemedel "
        "prioriteras efter behov, nytta och invånarnas synpunkter.\n\n"
        "Vi hoppas att NA vill uppmärksamma uppropet och fråga kommunen hur den tänker möta dessa önskemål.\n\n"
        f"Läs uppropet och se den aktuella räknaren: {SITE_URL}\n\n"
        "Hampetorpsuppropet")
    return amne, text, bygg_mall(amne, text, knapp_url=SITE_URL, knapp_text="Läs uppropet")

# ============================================================ Krav (återanvänds av server och robot)
def krav_amne() -> str:
    return "Krav på skriftligt svar inom 30 dagar – Hampetorps upprop"


def krav_text(namn: str = "") -> str:
    return (
        "Till kommunstyrelsen och kommunfullmäktige i Örebro kommun,\n\n"
        "Jag har skrivit under uppropet \"Satsa på landsorten – inte på konst ingen frågar efter\". "
        "Jag kräver härmed ett skriftligt och samlat svar från Örebro kommun inom 30 dagar "
        "från mottagandet av detta mejl. Svaret ska besvara varje fråga nedan separat:\n\n"
        "1. Vilka konkreta satsningar planerar kommunen i Hampetorp och övriga landsbygden? "
        "Ange ansvarig nämnd, tidsplan och hur satsningarna ska finansieras, exempelvis för stränder, "
        "stigar, tillgänglighet, belysning, busstrafik, vägar, service och föreningsliv.\n"
        "2. Hur och när ska invånarna få information och möjlighet att påverka innan kommunala "
        "skattemedel används till projekt som de inte har efterfrågat?\n"
        "3. Vilken nämnd eller politisk företrädare ansvarar för besluten som berör landsbygden, "
        "och när och hur kommer kommunens skriftliga svar att lämnas?\n\n"
        "Vänligen bekräfta att ni har tagit emot detta krav. Jag begär ett konkret skriftligt svar "
        "inom 30 dagar från mottagandet, med ett tydligt svar på var och en av punkterna 1–3.\n\n"
        f"Läs uppropet: {SITE_URL}\n\n"
        f"Namn: {namn or '(ej angivet)'}\n")


def krav_mall(namn: str = ""):
    text = krav_text(namn)
    return krav_amne(), text, bygg_mall(
        krav_amne(), text, knapp_url=SITE_URL, knapp_text="Läs uppropet")
