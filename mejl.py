#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E-post via SMTP för Hampetorp-sidan.

Inställningarna sparas i smtp.json (ej i git – se .gitignore) och fylls i via
adminpanelen (bw-admin.html → SMTP & testmail). Allt körs lokalt och kostar 0 kr.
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
    """Bygger ett HTML-mejl med sajtens layout (ren, tabellbaserad, inline styles)."""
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
    """Skickar ett HTML-mejl via den sparade SMTP-konfigurationen.
    mottagare: str eller lista – första blir To, övriga Bcc."""
    cfg = las_installningar()
    if not cfg or not cfg.get("varad"):
        raise RuntimeError("SMTP är inte inställt – fyll i fälten i adminpanelen och spara.")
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


# ============================================================ Krav & NA (återanvänds av server och robot)
def krav_amne() -> str:
    return "Krav på svar – uppropet: Satsa på landsorten"


def krav_text(namn: str = "") -> str:
    return (
        "Till kommunstyrelsen och kommunfullmäktige i Örebro kommun,\n\n"
        "Härmed kräver vi som underskrivare av uppropet från Hampetorp ett skriftligt "
        "svar, senast 30 dagar, på:\n\n"
        "1. Vad kommunen avser att satsa på i Hampetorp och övriga landsort de kommande "
        "åren – stränder, stigar, tillgänglighet, belysning, buss, vägar, service och "
        "föreningsliv.\n"
        "2. Hur invånarna tillfrågas innan skattemedel läggs på projekt som ingen i byn "
        "har bett om.\n"
        "3. Vem som svarar när beslut fattas som drabbar landsorten, och hur svaret "
        "kommer.\n\n"
        "Läs uppropet: https://hampetorp.example/upprop.html\n\n"
        f"Namn: {namn or '(ej angivet)'}\n")


def krav_mall(namn: str = ""):
    text = krav_text(namn)
    return krav_amne(), text, bygg_mall(
        krav_amne(), text,
        knapp_url="https://hampetorp.example/upprop.html",
        knapp_text="Läs uppropet")


def na_amne() -> str:
    return "Upprop:1000 underskrifter – satsa på landsorten (Hampetorp)"


def na_text() -> str:
    return (
        "Nerikes Allehanda,\n\n"
        "Härmed ett tips:1000 underskrifter har samlats in till uppropet "
        "\"Satsa på landsorten – inte på konst ingen frågar efter\" från Hampetorp "
        "i Örebro kommun.\n\n"
        "Invånarna kräver att kommunen satsar på stränder, stigar, tillgänglighet, "
        "service och föreningsliv – och att invånarna tillfrågas innan skattemedel "
        "läggs på projekt ingen bett om.\n\n"
        "Läs uppropet och skriv på: https://hampetorp.example/upprop.html\n\n"
        "Kontakt via sajten (kontakt.html).\n\nMed vänlig hälsning,\n"
        "Underskrivarna i Hampetorp")


def na_mall():
    text = na_text()
    return na_amne(), text, bygg_mall(
        "1000 underskrifter nådda", text,
        knapp_url="https://hampetorp.example/upprop.html",
        knapp_text="Läs uppropet")
