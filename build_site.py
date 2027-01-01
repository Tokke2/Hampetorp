#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bygger en statisk webbplats för Hampetorp (sju sidor, svensk)."""
from pathlib import Path
import os
import base64
import html
import re
import json
import zlib
from datetime import date, datetime

BASE = Path(__file__).resolve().parent
SITE_CONTENT = BASE / "site-content.json"


def apply_verified_site_content(body: str) -> str:
    """Substitute only explicit fields maintained by content_refresh.py."""
    try:
        fields = json.loads(SITE_CONTENT.read_text(encoding="utf-8"))["fields"]
        coord = fields["coordinates"]["value"].split(",")
        lat, lon = (part.strip() for part in coord)
        phone = fields["service_phone"]["value"]
        email = fields["service_email"]["value"]
        def value(name, default=""):
            return str(fields.get(name, {}).get("value", default))
        def checked(name):
            return html.escape(str(fields.get(name, {}).get("checked_at", ""))[:10] or "datum saknas")
        lat_text = html.escape(lat)
        lon_text = html.escape(lon)
    except (OSError, ValueError, KeyError, TypeError):
        return body
    # The municipality labels this GPS coordinate for Hampetorp. Keep all map
    # markers in the templates synchronized with that source field.
    body = body.replace("59.1449", lat).replace("15.6641", lon)
    body = body.replace("019-21 100 00", html.escape(phone))
    phone_digits = re.sub(r"\D", "", phone)
    phone_e164 = "+46" + phone_digits[1:] if phone_digits.startswith("0") else "+" + phone_digits
    body = body.replace("+46192110000", phone_e164)
    body = body.replace("211000@orebro.se", html.escape(email))
    replacements = {
        "{{COORD_VALUE}}": f"{lat_text}° N · {lon_text}° E",
        "{{COORD_CHECKED}}": checked("coordinates"),
        "{{AREA_VALUE}}": html.escape(value("hjalmaren_mean_area", "464 km²")),
        "{{AREA_CHECKED}}": checked("hjalmaren_mean_area"),
        "{{FERRY_LENGTH}}": html.escape(value("vinoleden_length", "5 km")),
        "{{FERRY_DURATION}}": html.escape(value("vinoleden_duration", "cirka 30 minuter")),
        "{{FERRY_CHECKED}}": checked("vinoleden_length"),
        "{{ACCESSIBILITY_CHECKED}}": checked("badplats_accessibility"),
        "{{ACCESSIBILITY_SUMMARY}}": html.escape(value("badplats_accessibility")),
        "{{BATH_WATER_CHECKED}}": checked("badvatten"),
        "{{BATH_WATER_SUMMARY}}": html.escape(value("badvatten")),
    }
    for token, replacement in replacements.items():
        body = body.replace(token, replacement)
    return body


# ---------------------------------------------------------------- helpers
def img_uri(rel: str) -> str:
    p = BASE / rel
    if p.exists():
        return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()
    return ""

HERO       = img_uri("images/hero.jpg")
DISCGOLF   = img_uri("images/discgolf.jpg")
HAMN       = img_uri("images/hamn.jpg")
UTESERVER  = img_uri("images/uteservering.jpg")


def ad_slug(ad: dict) -> str:
    """Egen sidadress för en annons: annons-<rubrik>-<id>."""
    ident = re.sub(r"[^a-z0-9]+", "-", (ad.get("id", "") or "").lower()).strip("-")
    if not ident:
        nyckel = (ad.get("rubrik", "") or "") + "|" + (ad.get("uppsatt", "") or "")
        ident = format(zlib.crc32(nyckel.encode("utf-8")), "x")
    base = re.sub(r"[^a-z0-9]+", "-", (ad.get("rubrik", "") or "").lower()).strip("-")[:36] or "annons"
    return f"annons-{base}-{ident}"


def ad_epost_mask(epost: str) -> str:
    if "@" not in epost:
        return ""
    local, dom = epost.split("@", 1)
    return (local[:1] + "***@" + dom) if local else "***@" + dom

NAV = [
    ("index.html", "Hem"),
    ("aktiviteter.html", "Aktiviteter"),
    ("evenemang.html", "Evenemang"),
    ("foretag.html", "Affär & bolag"),
    ("forfragan.html", "Förfrågningar"),
    ("kopsalj.html", "Köp & sälj"),
    ("annonser.html", "Annonstavla"),
    ("tjanster.html", "Tjänster & tips"),
    ("faq.html", "FAQ"),
    ("upprop.html", "Upprop"),
    ("kontakt.html", "Hitta hit"),
]

# ---------------------------------------------------------------- css
BASE_CSS = """
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:var(--sticky-header-offset,100px)}
[id]{scroll-margin-top:var(--sticky-header-offset,100px)}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;color:#20303a;background:#fbfaf7;line-height:1.65}
img{max-width:100%;display:block}
a{color:#0b4f6c}
.wrap{width:calc(100% - 48px);max-width:1760px;margin:0 auto;padding:0}
:root{--lake:#0b4f6c;--deep:#063046;--sky:#e8f2f7;--sand:#f6efe2;--sun:#e29a2d;--muted:#5b7180;--line:#dde7ec}
.site-header{position:sticky;top:0;z-index:50;background:#fff;border-bottom:1px solid var(--line);transition:box-shadow .16s}
.site-header.is-compact{box-shadow:0 3px 12px rgba(6,48,70,.1)}
.maintenance-overlay{position:fixed;inset:0;z-index:10000;display:grid;place-items:center;padding:24px;background:rgba(251,250,247,.99);color:var(--deep);text-align:center}
.maintenance-card{width:min(100%,520px);padding:32px 26px;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:0 18px 54px rgba(6,48,70,.14)}
.maintenance-card h1{margin:0 0 12px;color:var(--deep);font-size:clamp(1.6rem,5vw,2.1rem)}
.maintenance-card p{margin:0;color:var(--muted);font-size:1.05rem}
.maintenance-spinner{width:32px;height:32px;margin:0 auto 18px;border:4px solid #dce8ed;border-top-color:var(--lake);border-radius:50%;animation:maintenance-spin .8s linear infinite}
@keyframes maintenance-spin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.maintenance-spinner{animation:none;border-top-color:var(--lake)}}
.header-inner{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:64px;position:relative}
.brand{display:block;flex:0 1 auto;text-decoration:none;color:var(--deep)}
.brand img{display:block;width:clamp(180px,17vw,236px);max-width:52vw;height:auto}
.main-nav ul{display:flex;gap:5px;list-style:none;margin:0;padding:0;flex-wrap:wrap}
.main-nav a{display:block;padding:10px 13px;border:1px solid transparent;border-radius:12px;text-decoration:none;color:#20303a;font-size:.92rem;font-weight:700;white-space:nowrap;transition:background .18s,border-color .18s,color .18s}
.main-nav a:hover{background:var(--sky);border-color:#c8dce6;color:var(--lake)}
.main-nav a.active{background:var(--lake);border-color:var(--deep);color:#fff;box-shadow:0 3px 10px rgba(6,48,70,.15)}
.burger{display:none;background:#fff;border:1px solid var(--line);border-radius:10px;padding:8px 11px;cursor:pointer;font-size:1.1rem}
.hero{position:relative;color:#fff;background-size:cover;background-position:center;background-repeat:no-repeat}
.hero .wrap{padding-top:74px;padding-bottom:74px}
.hero h1{font-size:clamp(2rem,5vw,3.3rem);line-height:1.08;margin:.25em 0 .35em}
.hero p.lead{font-size:1.1rem;max-width:58ch;color:#e7f1f6;margin:0 0 6px}
.hero.sub .wrap{padding-top:52px;padding-bottom:52px}
.hero.sub h1{font-size:clamp(1.8rem,4vw,2.7rem)}
.holiday-greeting[hidden]{display:none!important}
.holiday-greeting{padding:20px 0 0}
.holiday-card{min-height:240px;display:flex;align-items:center;overflow:hidden;border-radius:22px;color:#fff;background-image:linear-gradient(90deg,rgba(6,48,70,.86),rgba(6,48,70,.24)),url("images/storhelg-hampetorp.jpg");background-size:cover;background-position:center 56%;box-shadow:0 12px 30px rgba(6,48,70,.12)}
.holiday-copy{padding:clamp(24px,5vw,48px);max-width:64ch}
.holiday-copy .kicker{color:#ffe0a6}
.holiday-copy h2{color:#fff;margin:.35em 0 .25em;font-size:clamp(1.8rem,4vw,2.7rem)}
.holiday-copy p{color:#f2f7fa;font-size:1.04rem;margin:0;max-width:48ch}
.kicker{display:inline-block;text-transform:uppercase;letter-spacing:.15em;font-size:.75rem;font-weight:700;color:var(--sun)}
.btn{display:inline-block;background:var(--sun);color:#2c1c04;padding:13px 24px;border-radius:999px;text-decoration:none;font-weight:700;margin:14px 8px 0 0}
.btn:hover{filter:brightness(1.06)}
.btn.ghost{background:transparent;color:#fff;border:2px solid rgba(255,255,255,.75)}
.btn.dark{background:var(--lake);color:#fff}
section{padding:clamp(44px,5vw,76px) 0}
section.tint{background:#f2f7fa}
section.sand{background:var(--sand)}
h2{font-size:clamp(1.5rem,3vw,2.1rem);color:var(--deep);margin:.2em 0 .5em;line-height:1.2}
h3{color:var(--deep)}
.sec-head{max-width:70ch}
p{margin:.55em 0}
.lead2{font-size:1.05rem;color:#3d5260}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:24px;margin-top:32px}
.card{background:#fff;border:1px solid var(--line);border-radius:18px;padding:26px;display:flex;flex-direction:column}
.card .ico{font-size:1.6rem}
.card h3{margin:.45em 0 .3em;font-size:1.07rem}
.card p{color:var(--muted);font-size:.94rem;margin:0}
.card a.more{display:inline-block;margin-top:12px;font-weight:700;font-size:.9rem;text-decoration:none}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:14px;margin-top:24px}
.fact{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.fact b{display:block;font-size:1.32rem;color:var(--lake);line-height:1.25}
.fact span{display:block;margin-top:5px;font-size:.78rem;color:var(--muted);text-transform:uppercase;letter-spacing:.07em;font-weight:700}
.fact-source{display:block;margin-top:9px;padding-top:8px;border-top:1px solid var(--line);font-size:.73rem;line-height:1.4;color:var(--muted);text-transform:none;letter-spacing:0;font-weight:500}
.fact-sources{font-size:.82rem;color:var(--muted);margin-top:14px}
.fact-sources a{font-weight:700}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:18px;margin-top:24px}
.gallery figure{height:100%}
.gallery img{width:100%;height:230px;object-fit:cover}
.event-filters{display:grid;grid-template-columns:minmax(220px,2fr) minmax(180px,1fr) minmax(180px,1fr) auto;gap:12px;align-items:end;background:#f7fafb;border:1px solid var(--line);padding:16px;border-radius:14px;margin:18px 0}
.event-filter-status{min-height:1.5em;color:var(--muted);font-size:.9rem}
@media(max-width:760px){.event-filters{grid-template-columns:1fr 1fr}.event-filters .filter-search{grid-column:1/-1}}
.map iframe{display:block;width:100%;height:360px;border:0;border-radius:10px;background:#e8f2f7}
.map-links{display:flex;gap:10px 18px;flex-wrap:wrap;margin:12px 0 0;padding-left:20px}
.map-links a{font-weight:700}
.admin-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0 26px;padding-bottom:12px;border-bottom:1px solid var(--line)}
.admin-tab{appearance:none;border:1px solid var(--line);background:#fff;color:var(--deep);border-radius:10px;padding:10px 18px;font:inherit;font-weight:700;cursor:pointer}
.admin-tab:hover{background:var(--sky)}
.admin-tab[aria-selected="true"]{background:var(--lake);border-color:var(--deep);color:#fff}
.admin-tab:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
.admin-tab-panel[hidden]{display:none!important}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:30px;align-items:start}
.grid2.wide-left{grid-template-columns:1.25fr 1fr}
.list{padding-left:0;list-style:none;margin:14px 0}
.list li{position:relative;padding-left:26px;margin:9px 0}
.list li::before{content:"";position:absolute;left:0;top:.58em;width:10px;height:10px;border-radius:50%;background:var(--sun)}
.list.tight li{margin:6px 0;font-size:.96rem}
.chip{display:inline-block;font-size:.7rem;font-weight:800;letter-spacing:.07em;text-transform:uppercase;padding:4px 11px;border-radius:999px;background:var(--sky);color:var(--lake)}
.chip.ex{background:#fdeecf;color:#9a5b00}
.chip.erb{background:#e2f3ea;color:#1f6b4a}
.chip.eft{background:#e3eefb;color:#1a5c99}
.notice{background:var(--sand);border-left:4px solid var(--sun);border-radius:0 12px 12px 0;padding:16px 20px;margin:24px 0;font-size:.97rem}
.notice.blue{background:#e8f2f7;border-left-color:var(--lake)}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:14px;overflow:hidden;border:1px solid var(--line);margin-top:22px}
th{background:var(--lake);color:#fff;text-align:left;padding:12px 14px;font-size:.82rem;text-transform:uppercase;letter-spacing:.06em}
td{padding:12px 14px;border-top:1px solid var(--line);font-size:.95rem;vertical-align:top}
tr:nth-child(even) td{background:#f7fafb}
tr.tom-rad td{padding:36px 24px;text-align:center;color:var(--muted);font-size:1.02rem}
.posts{display:grid;grid-template-columns:1fr 1fr;gap:30px;align-items:start;margin-top:30px}
.post{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin-bottom:14px}
.post h4{margin:.55em 0 .3em;color:var(--deep);font-size:1.02rem}
.post p{margin:.2em 0;font-size:.94rem;color:var(--muted)}
.post .meta{font-size:.79rem;color:#8aa0ad;margin-top:9px}
.col-title{display:flex;align-items:center;gap:10px;margin:0 0 6px}
.col-title h3{margin:0;font-size:1.15rem}
.form-card{background:#fff;border:1px solid var(--line);border-radius:20px;padding:clamp(22px,3vw,34px);box-shadow:0 12px 34px rgba(6,48,70,.075)}
.field{margin-bottom:14px}
label{display:block;font-weight:600;font-size:.9rem;margin-bottom:5px}
input,select,textarea{width:100%;padding:11px 13px;border:1px solid #cfdde4;border-radius:10px;font:inherit;background:#fff;color:inherit}
input:focus,select:focus,textarea:focus{outline:2px solid var(--lake);outline-offset:1px;border-color:var(--lake)}
:focus-visible{outline:3px solid #b45f00;outline-offset:3px}
a:focus-visible,button:focus-visible,summary:focus-visible{border-radius:4px}
.skip-link{position:fixed;top:8px;left:8px;z-index:1000;transform:translateY(-160%);background:#fff;color:var(--deep);border:2px solid var(--lake);border-radius:8px;padding:10px 14px;font-weight:800}
.skip-link:focus{transform:translateY(0)}
.visually-hidden{position:absolute!important;width:1px!important;height:1px!important;padding:0!important;margin:-1px!important;overflow:hidden!important;clip:rect(0,0,0,0)!important;white-space:nowrap!important;border:0!important}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.check{display:flex;gap:10px;align-items:flex-start;font-size:.87rem;color:var(--muted)}
.check input{width:auto;margin-top:4px}
.btn-sub{background:var(--lake);color:#fff;border:0;cursor:pointer;font:inherit;font-weight:700;padding:13px 28px;border-radius:999px;margin-top:6px}
.btn-sub:hover{background:var(--deep)}
.ok{display:none;background:#e2f3ea;border:1px solid #bfe3d1;color:#1f5c41;padding:14px 16px;border-radius:12px;margin-top:14px;font-size:.95rem}
.steps{counter-reset:s;display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:22px;margin-top:30px}
.step{background:#fff;border:1px solid var(--line);border-radius:14px;padding:22px 20px 20px;position:relative}
.step::before{counter-increment:s;content:counter(s);position:absolute;top:-15px;left:18px;background:var(--sun);color:#2c1c04;font-weight:800;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-size:.95rem}
.step h4{margin:6px 0 6px;color:var(--deep);font-size:1rem}
.step p{margin:0;font-size:.92rem;color:var(--muted)}
figure{margin:0;background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden}
figure img{width:100%;height:auto}
figcaption{font-size:.8rem;color:var(--muted);padding:9px 14px}
.map{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px}
.map svg{width:100%;height:auto;display:block;border-radius:10px}
.dl{display:grid;grid-template-columns:auto 1fr;gap:8px 18px;margin:10px 0 0}
.dl dt{font-weight:700;color:var(--deep);font-size:.93rem}
.dl dd{margin:0;color:var(--muted);font-size:.95rem}
.ext{list-style:none;padding:0;margin:14px 0 0}
.ext li{margin:0 0 4px}
.ext a{display:block;background:#fff;border:1px solid var(--line);border-radius:12px;padding:13px 16px;text-decoration:none;font-weight:600;font-size:.95rem}
.ext a span{display:block;font-weight:400;font-size:.83rem;color:var(--muted);margin-top:2px}
.ext a:hover{border-color:var(--lake)}
.actors{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:18px;margin-top:26px}
.actor{background:#fff;border:1px solid var(--line);border-radius:16px;padding:22px}
.actor h3{margin:.3em 0 .35em;font-size:1.05rem}
.actor p{margin:.25em 0;font-size:.93rem;color:var(--muted)}
.actor .who{font-size:.85rem;color:var(--lake);font-weight:700}
.band{display:flex;gap:16px;align-items:center;flex-wrap:wrap;background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin-top:24px}
.band p{margin:0;flex:1;min-width:240px}
.thumbs{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.thumb{position:relative;width:64px;height:64px}
.thumb img{width:100%;height:100%;object-fit:cover;border-radius:8px;border:1px solid var(--line)}
.thumb button{position:absolute;top:-7px;right:-7px;width:20px;height:20px;border-radius:50%;border:0;background:#c0392b;color:#fff;font-size:.72rem;cursor:pointer;line-height:1;padding:0}
.mini-bilder{display:inline-flex;gap:4px;flex-wrap:wrap;margin-top:6px}
.mini-bilder img{width:44px;height:44px;object-fit:cover;border-radius:6px;border:1px solid var(--line)}
.badge-sald{color:#2e7d5b;font-weight:800;font-size:.8rem}
.badge-osald{color:#5b7180;font-size:.8rem}
.badge-pam{color:#c07a10;font-weight:700;font-size:.8rem}
.btn-sald{background:#2e7d5b;color:#fff;border:0;border-radius:999px;padding:7px 14px;font:inherit;font-size:.82rem;font-weight:700;cursor:pointer;margin-top:8px}
.btn-sald:hover{filter:brightness(1.08)}
input[type=file]{width:100%;padding:9px 11px;border:1px dashed #cfdde4;border-radius:10px;background:#fff;font-size:.9rem}
.kontakt{background:#f7fafb;border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-top:10px}
.kontakt summary{font-size:.85rem;color:var(--lake);font-weight:700;cursor:pointer}
.kontakt form{display:grid;gap:8px;margin-top:8px}
.kontakt input,.kontakt textarea{width:100%;padding:9px 11px;border:1px solid #cfdde4;border-radius:8px;font:inherit;font-size:.9rem}
.kontakt .ok{margin-top:0}
details{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin-bottom:10px}
summary{cursor:pointer;font-weight:700;color:var(--deep);font-size:1rem;list-style:none;display:flex;justify-content:space-between;gap:12px;align-items:center}
summary::-webkit-details-marker{display:none}
summary::after{content:"+";font-size:1.3rem;color:var(--sun);font-weight:800;line-height:1}
details[open] summary::after{content:"\\2013"}
details p{margin:10px 0 4px;font-size:.95rem;color:var(--muted)}
footer.site-footer{background:var(--deep);color:#c9dbe6;margin-top:60px;padding:44px 0 26px}
.foot-grid{display:grid;grid-template-columns:1.6fr 1fr 1fr 1fr;gap:28px}
footer h4{display:flex;align-items:center;gap:10px;color:#fff;font-size:.82rem;text-transform:uppercase;letter-spacing:.11em;margin:0 0 12px}
.foot-mark{width:34px;height:34px;display:block;flex:0 0 auto}
footer ul{list-style:none;margin:0;padding:0}
footer li{margin:7px 0}
footer a{color:#c9dbe6;text-decoration:none;font-size:.93rem}
footer a:hover{color:#fff;text-decoration:underline}
.foot-blurb{font-size:.9rem;color:#9fc0d2;max-width:34ch}
.foot-bottom{border-top:1px solid rgba(255,255,255,.15);margin-top:30px;padding-top:18px;font-size:.8rem;color:#8fb0c2;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
@media (max-width:1500px){
  .main-nav{display:none;position:absolute;left:0;right:0;top:64px;background:#fff;border-bottom:1px solid var(--line);padding:10px 16px 16px;box-shadow:0 14px 26px rgba(0,0,0,.1)}
  .main-nav.open{display:block}
  .main-nav ul{flex-direction:column;gap:2px}
  .main-nav a{padding:12px 14px;font-size:1rem}
  .burger{display:block}
}
@media (max-width:960px){
  .grid2,.grid2.wide-left,.posts,.form-row{grid-template-columns:1fr}
  .foot-grid{grid-template-columns:1fr 1fr}
  .hero .wrap{padding-top:52px;padding-bottom:52px}
}
@media (max-width:560px){
  .wrap{width:calc(100% - 32px);padding-left:0;padding-right:0}
  .foot-grid{grid-template-columns:1fr}
}
.nytt-lista{list-style:none;padding:0;margin:14px 0 0}
.nytt-lista li{border-left:3px solid var(--sun,#e29a2d);padding-left:12px}
.nytt-lista a{color:var(--lake,#0b4f6c);font-weight:600}
/* ---- lightbox: klicka på en bild för större vy ---- */
.lb-overlay{position:fixed;inset:0;background:rgba(3,20,30,.94);display:none;align-items:center;justify-content:center;z-index:300;cursor:zoom-out}
.lb-overlay.on{display:flex}
.lb-overlay .lb-img{max-width:92vw;max-height:80vh;border-radius:10px;box-shadow:0 24px 70px rgba(0,0,0,.55);cursor:default;background:#08222e}
.lb-cap{position:absolute;bottom:16px;left:0;right:0;text-align:center;color:#eaf4f9;font-size:.9rem;padding:0 72px}
.lb-x,.lb-p,.lb-n{position:absolute;background:rgba(255,255,255,.14);border:0;color:#fff;cursor:pointer;border-radius:10px}
.lb-x{top:14px;right:18px;width:42px;height:42px;font-size:1.5rem;line-height:1}
.lb-p{left:14px;top:50%;transform:translateY(-50%);width:46px;height:64px;font-size:1.7rem;line-height:1}
.lb-n{right:14px;top:50%;transform:translateY(-50%);width:46px;height:64px;font-size:1.7rem;line-height:1}
.lb-x:hover,.lb-p:hover,.lb-n:hover{background:rgba(255,255,255,.32)}
"""

JS = """
document.addEventListener('DOMContentLoaded',function(){
  var REQUEST_API_ENDPOINT={{UPPROP_ENDPOINT}};
  var stickyHeader=document.querySelector('.site-header');
  function updateStickyOffset(){
    if(!stickyHeader)return;
    var height=Math.ceil(stickyHeader.getBoundingClientRect().height+12);
    document.documentElement.style.setProperty('--sticky-header-offset',height+'px');
  }
  function applyCompactHeader(){
    if(!stickyHeader)return;
    var alreadyCompact=stickyHeader.classList.contains('is-compact');
    var y=window.scrollY;
    var shouldCompact=alreadyCompact?y>32:y>48;
    if(shouldCompact!==alreadyCompact)stickyHeader.classList.toggle('is-compact',shouldCompact);
  }
  if(stickyHeader)stickyHeader.classList.toggle('is-compact',window.scrollY>48);
  updateStickyOffset();
  window.addEventListener('resize',updateStickyOffset,{passive:true});
  var headerScrollPending=false;
  window.addEventListener('scroll',function(){
    if(!stickyHeader||headerScrollPending)return;
    headerScrollPending=true;
    window.requestAnimationFrame(function(){
      headerScrollPending=false;
      applyCompactHeader();
    });
  },{passive:true});

  var maintenanceLocked=false,maintenanceChecking=false;
  function showMaintenance(state){
    var overlay=document.createElement('div');
    overlay.className='maintenance-overlay';
    overlay.setAttribute('role','alertdialog');
    overlay.setAttribute('aria-modal','true');
    overlay.setAttribute('aria-labelledby','maintenance-title');
    overlay.setAttribute('aria-describedby','maintenance-message');
    overlay.tabIndex=-1;
    var card=document.createElement('div');card.className='maintenance-card';
    var spinner=document.createElement('div');spinner.className='maintenance-spinner';
    spinner.setAttribute('aria-hidden','true');
    var title=document.createElement('h1');title.id='maintenance-title';
    title.textContent='Sidan uppdateras';
    var message=document.createElement('p');message.id='maintenance-message';
    message.textContent=typeof state.message==='string'&&state.message.trim()?state.message:'Försök igen om en liten stund.';
    card.appendChild(spinner);card.appendChild(title);card.appendChild(message);overlay.appendChild(card);
    Array.prototype.forEach.call(document.body.children,function(node){
      if(node!==overlay){node.setAttribute('aria-hidden','true');node.inert=true;}
    });
    document.body.setAttribute('aria-busy','true');
    document.body.appendChild(overlay);overlay.focus();
  }
  function updateMaintenance(){
    if(maintenanceChecking)return;
    maintenanceChecking=true;
    var maintenanceUrl=new URL('maintenance.json',document.baseURI);
    maintenanceUrl.searchParams.set('check',Date.now().toString());
    fetch(maintenanceUrl.href,{cache:'no-store'}).then(function(response){
      if(!response.ok)throw new Error('maintenance status unavailable');
      return response.json();
    }).then(function(state){
      if(state&&state.enabled===true){
        if(!maintenanceLocked){maintenanceLocked=true;showMaintenance(state);}
      }else if(maintenanceLocked){window.location.reload();}
    }).catch(function(){}).then(function(){maintenanceChecking=false;});
  }
  updateMaintenance();
  window.setInterval(updateMaintenance,12000);

  var b=document.querySelector('.burger'),n=document.querySelector('.main-nav');
  if(b&&n){b.addEventListener('click',function(){var open=n.classList.toggle('open');b.setAttribute('aria-expanded',open?'true':'false');b.setAttribute('aria-label',open?'Stäng menyn':'Öppna menyn');});document.addEventListener('keydown',function(e){if(e.key==='Escape'&&n.classList.contains('open')){n.classList.remove('open');b.setAttribute('aria-expanded','false');b.setAttribute('aria-label','Öppna menyn');b.focus();}});}
  var f=document.getElementById('skicka-form');
  if(f){
    var dateField=document.getElementById('ev-datum');
    if(dateField)dateField.min=new Date().toISOString().slice(0,10);
    f.addEventListener('submit',function(e){
      e.preventDefault();
      if(!f.reportValidity())return;
      var get=function(id){var el=document.getElementById(id);return el?el.value.trim():'';};
      var lines=['EVENEMANGSFÖRSLAG',get('ev-titel'),'Datum: '+get('ev-datum')+(get('ev-tid')?' kl. '+get('ev-tid'):''),'Kategori: '+get('ev-kategori'),'Plats: '+(get('ev-plats')||'Ej angiven'),'Arrangör: '+(get('ev-arrangor')||'Ej angiven'),'Beskrivning: '+(get('ev-beskrivning')||'Ej angiven')];
      document.getElementById('ev-preview-text').textContent=lines.join('\\n');
      var preview=document.getElementById('ev-preview');preview.hidden=false;
      document.getElementById('ev-preview-status').textContent='Utkastet visas nedan. Det har inte skickats eller publicerats.';
      preview.scrollIntoView({behavior:'smooth',block:'center'});
    });
    var copy=document.getElementById('ev-copy');
    if(copy)copy.addEventListener('click',function(){
      var text=document.getElementById('ev-preview-text').textContent;
      function done(ok){document.getElementById('ev-preview-status').textContent=ok?'Utkast kopierat. Skicka det till arrangören via kontaktuppgifterna.':'Markera och kopiera utkastet manuellt.';}
      if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(text).then(function(){done(true);}).catch(function(){done(false);});
      else{var box=document.createElement('textarea');box.value=text;box.style.position='fixed';box.style.opacity='0';document.body.appendChild(box);box.select();var ok=false;try{ok=document.execCommand('copy');}catch(err){}document.body.removeChild(box);done(ok);}
    });
  }
  var requestForm=document.getElementById('forfragan-form');
  if(requestForm){
    var requestType=document.getElementById('typ'),requestSource=document.getElementById('source-url');
    var requestHelp=document.getElementById('request-help'),requestTextLabel=document.getElementById('request-text-label');
    var requestName=document.getElementById('namn'),requestEmail=document.getElementById('epost');
    var requestEmailField=document.getElementById('request-email-field');
    var requestEmailPublic=document.getElementById('request-email-public'),requestEmailPublicField=document.getElementById('request-email-public-field');
    var requestPhone=document.getElementById('request-phone'),requestPhoneField=document.getElementById('request-phone-field');
    var requestSubmit=requestForm.querySelector('button[type="submit"]');
    var requestBackendWarning=document.getElementById('request-backend-warning');
    if(!REQUEST_API_ENDPOINT){requestBackendWarning.hidden=false;requestSubmit.disabled=true;}
    var personalRows=requestForm.querySelectorAll('.request-personal-row');
    var requestPreview=document.getElementById('request-preview'),requestPreviewText=document.getElementById('request-preview-text');
    var preset=new URLSearchParams(location.search).get('typ');
    if(preset==='faktarattelse')requestType.value='faktarattelse';
    function configureRequestType(){
      var correction=requestType.value==='faktarattelse';
      var rideShare=requestType.value==='samakning';
      requestName.required=false;requestEmail.required=!correction;requestPhone.required=!correction;requestSource.required=correction;
      personalRows.forEach(function(row){row.hidden=correction||rideShare;});
      requestEmailField.hidden=correction;requestEmailPublicField.hidden=correction;requestPhoneField.hidden=correction;
      requestSubmit.disabled=!correction&&!REQUEST_API_ENDPOINT;
      requestBackendWarning.hidden=correction||!!REQUEST_API_ENDPOINT;
      document.getElementById('godkann').required=!correction;
      document.getElementById('godkann').parentElement.hidden=correction;
      if(correction){requestName.value='';requestEmail.value='';requestEmailPublic.checked=false;requestPhone.value='';document.getElementById('ort').value='';}
      requestSubmit.textContent=correction?'Skapa kopierbart rättelseförslag':'Publicera förfrågan';
      requestTextLabel.textContent=correction?'Uppgift på sidan och föreslagen rättelse':rideShare?'Resa och samåkningsönskemål':'Beskrivning';
      document.getElementById('text').placeholder=correction?'Ange sidans uppgift, vad som bör ändras och varför.':rideShare?'Skriv om du erbjuder eller söker skjuts, start- och målort, datum/tid, antal platser och en offentlig mötespunkt.':'Vad gäller förfrågan och vad vill du att mottagaren ska veta?';
      requestSource.placeholder=correction?'Länk till officiell eller annan tillförlitlig källa':'https://…';
      requestHelp.textContent=correction?
        'Rättelseförslag granskas manuellt och publiceras inte via detta formulär.':rideShare?
        'Förfråganstexten och telefonnumret publiceras öppet i sju dagar. E-post är privat som standard och visas bara om du väljer det. Ange inte hemadress eller andra privata uppgifter i texten.':
        'Förfråganstexten och telefonnumret publiceras öppet i sju dagar. E-post är privat som standard och visas bara om du väljer det.';
    }
    requestType.addEventListener('change',configureRequestType);
    configureRequestType();
    var requestId=new URLSearchParams(location.search).get('id');
    var publicView=document.getElementById('request-public-view');
    var inquirySection=document.getElementById('formular');
    function showPublicRequest(){
      if(!requestId)return;
      inquirySection.hidden=true;publicView.hidden=false;
      var robots=document.querySelector('meta[name="robots"]');if(robots)robots.content='noindex, nofollow';
      if(!REQUEST_API_ENDPOINT){document.getElementById('public-request-title').textContent='Länken kan inte visas eftersom publiceringstjänsten inte är ansluten.';return;}
      fetch(REQUEST_API_ENDPOINT+'?action=public-request&id='+encodeURIComponent(requestId),{cache:'no-store'})
        .then(function(r){return r.json();}).then(function(d){
          if(!d.ok){document.getElementById('public-request-title').textContent=d.expired?'Den här förfrågan har löpt ut och tagits bort.':'Förfrågan hittades inte.';return;}
          document.getElementById('public-request-title').textContent=d.request.typeLabel;
          document.getElementById('public-request-meta').textContent=[d.request.name,d.request.place,d.request.createdAt?'Publicerad '+new Date(d.request.createdAt).toLocaleDateString('sv-SE'):''].filter(Boolean).join(' · ');
          document.getElementById('public-request-text').textContent=d.request.text;
          var mail=document.getElementById('public-request-email');mail.textContent='';if(d.request.email){var mailLink=document.createElement('a');mailLink.href='mailto:'+d.request.email;mailLink.textContent=d.request.email;mail.textContent='E-post: ';mail.appendChild(mailLink);}
          var phone=document.getElementById('public-request-phone');phone.textContent='';if(d.request.phone){phone.textContent='Telefon: ';var phoneLink=document.createElement('a');phoneLink.href='tel:'+d.request.phone.replace(/[^+0-9]/g,'');phoneLink.textContent=d.request.phone;phone.appendChild(phoneLink);}
          document.getElementById('public-request-expiry').textContent='Tas bort efter '+new Date(d.request.expiresAt).toLocaleString('sv-SE')+'.';
          document.title=d.request.typeLabel+' – Förfrågan i Hampetorp';
        }).catch(function(){document.getElementById('public-request-title').textContent='Förfrågan kunde inte hämtas just nu. Försök igen senare.';});
    }
    if(requestId){showPublicRequest();return;}
    requestForm.addEventListener('submit',function(e){
      e.preventDefault();
      if(!requestForm.reportValidity())return;
      var get=function(id){var el=document.getElementById(id);return el?el.value.trim():'';};
      var correction=requestType.value==='faktarattelse';
      if(correction){
        var draft='HAMPETORP – RÄTTELSEFÖRSLAG\\nUppgift: '+get('text')+'\\nKälla: '+get('source-url');
        requestPreview.hidden=false;requestPreviewText.hidden=false;requestPreviewText.textContent=draft;
        document.getElementById('request-status').textContent='Rättelseförslaget är bara ett lokalt utkast. Granskas manuellt; inget har publicerats.';
        document.getElementById('request-share').hidden=true;document.getElementById('request-expiry').textContent='';
        requestPreview.scrollIntoView({behavior:'smooth',block:'center'});return;
      }
      if(!REQUEST_API_ENDPOINT){
        requestPreview.hidden=false;document.getElementById('request-status').textContent='Publicering är inte ansluten ännu. Försök igen senare; inget har skickats.';return;
      }
      var submitData={action:'public-request',type:requestType.value,name:get('namn'),place:get('ort'),email:get('epost'),emailPublic:requestEmailPublic.checked,phone:get('request-phone'),text:get('text'),consent:document.getElementById('godkann').checked,website:get('website')};
      requestSubmit.disabled=true;document.getElementById('request-status').textContent='Publicerar förfrågan…';requestPreview.hidden=false;
      fetch(REQUEST_API_ENDPOINT,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},body:JSON.stringify(submitData)})
        .then(function(r){return r.json();}).then(function(d){
          if(!d.ok)throw new Error(d.fel||'Publiceringen misslyckades.');
          var shareUrl=new URL('forfragan.html?id='+encodeURIComponent(d.id),location.href).href;
          document.getElementById('request-status').textContent='Förfrågan publicerad. Ditt telefonnummer visas offentligt; din e-postadress '+(requestEmailPublic.checked?'visas också offentligt.':'hålls privat.');
          var share=document.getElementById('request-share'),link=document.getElementById('request-share-link');link.href=shareUrl;link.textContent=shareUrl;share.hidden=false;
          document.getElementById('request-expiry').textContent='Tas bort efter sju dagar. Ett meddelande skickas till '+get('epost')+' när den löpt ut; därefter kan du publicera på nytt.';
          requestForm.reset();configureRequestType();requestPreview.scrollIntoView({behavior:'smooth',block:'center'});
        }).catch(function(err){document.getElementById('request-status').textContent=err.message||'Kunde inte publicera. Kontrollera anslutningen och försök igen.';})
        .then(function(){requestSubmit.disabled=false;});
    });
  }
  var eventTable=document.getElementById('evenemang-tabell');
  if(eventTable){
    var search=document.getElementById('event-search'),category=document.getElementById('event-category'),period=document.getElementById('event-period'),status=document.getElementById('event-filter-status');
    function applyEventFilters(){
      var q=(search.value||'').toLocaleLowerCase('sv-SE').trim(),cat=category.value,days=parseInt(period.value,10),today=new Date();today.setHours(0,0,0,0);
      var end=Number.isFinite(days)?new Date(today.getTime()+days*86400000):null,shown=0,total=0;
      eventTable.querySelectorAll('tr[data-datum]').forEach(function(row){
        total++;var d=new Date(row.getAttribute('data-datum')+'T00:00:00'),matchesDate=d>=today&&(!end||d<=end),matchesCat=cat==='alla'||row.getAttribute('data-kategori')===cat,matchesText=!q||row.textContent.toLocaleLowerCase('sv-SE').indexOf(q)>=0,show=matchesDate&&matchesCat&&matchesText;
        row.hidden=!show;if(show)shown++;
      });
      status.textContent=shown+' av '+total+' kommande evenemang visas.'+(shown===0?' Prova att ändra filtren eller titta senare.':'');
    }
    [search,category,period].forEach(function(el){el.addEventListener(el===search?'input':'change',applyEventFilters);});
    var reset=document.getElementById('event-reset');
    if(reset)reset.addEventListener('click',function(){search.value='';category.value='alla';period.value='alla';applyEventFilters();search.focus();});
    applyEventFilters();
  }
  var rows=document.querySelectorAll('tr[data-datum]');
  rows.forEach(function(r){
    var d=new Date(r.getAttribute('data-datum')+'T00:00:00');
    var t=new Date();t.setHours(0,0,0,0);
    var diff=Math.round((d-t)/86400000);
    var s=r.querySelector('.ev-countdown');
    if(!s)return;
    if(diff<0){s.textContent='Har passerat';}
    else if(diff===0){s.textContent='● Idag';}
    else if(diff===1){s.textContent='● Imorgon';}
    else{s.textContent='● Om '+diff+' dagar';}
  });
  try{
    var KEY='hampetorp_besok';
    var s=JSON.parse(localStorage.getItem(KEY)||'{"totalt":0,"sidor":{},"dagar":[]}');
    var sidan=(location.pathname.split('/').pop()||'index.html');
    s.totalt=(s.totalt||0)+1;
    s.sidor=s.sidor||{};s.sidor[sidan]=(s.sidor[sidan]||0)+1;
    var idag=new Date().toISOString().slice(0,10);
    s.dagar=s.dagar||[];if(s.dagar.indexOf(idag)<0)s.dagar.push(idag);
    if(!s.forsta)s.forsta=new Date().toISOString();
    s.senaste=new Date().toISOString();
    localStorage.setItem(KEY,JSON.stringify(s));
  }catch(e){}
});
/* ---- lightbox: alla bilder visas i större vy (pil/tangent/Esc) ---- */
(function(){
  if(!document.querySelector('main'))return;
  var lb=document.createElement('div'); lb.className='lb-overlay';
  lb.innerHTML='<button class="lb-x" aria-label="Stäng">×</button><button class="lb-p" aria-label="Föregående">‹</button><img class="lb-img" alt=""><button class="lb-n" aria-label="Nästa">›</button><div class="lb-cap"></div>';
  document.body.appendChild(lb);
  var lista=[], i=0;
  function visa(){ var im=lista[i]; if(!im)return; lb.querySelector('.lb-img').src=im.src; lb.querySelector('.lb-cap').textContent=im.alt||''; }
  function oppna(arr,n){ lista=arr; i=n; visa(); lb.classList.add('on'); document.body.style.overflow='hidden'; }
  function stang(){ lb.classList.remove('on'); document.body.style.overflow=''; }
  function steg(d){ if(!lista.length)return; i=(i+d+lista.length)%lista.length; visa(); }
  document.addEventListener('click',function(e){
    var t=e.target;
    if(t===lb||t.classList&&t.classList.contains('lb-x')){ stang(); return; }
    if(t.classList&&t.classList.contains('lb-p')){ steg(-1); return; }
    if(t.classList&&t.classList.contains('lb-n')){ steg(1); return; }
    if(t.tagName==='IMG'&&!t.classList.contains('lb-img')){
      var main=t.closest('main'); if(!main)return;
      var bilder=Array.prototype.filter.call(main.querySelectorAll('img'),function(x){return x.offsetParent!==null&&!x.classList.contains('lb-img');});
      var n=bilder.indexOf(t);
      if(n>=0){ e.preventDefault(); oppna(bilder,n); }
    }
  });
  document.addEventListener('keydown',function(e){
    if(!lb.classList.contains('on'))return;
    if(e.key==='Escape')stang(); else if(e.key==='ArrowLeft')steg(-1); else if(e.key==='ArrowRight')steg(1);
  });
})();
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<meta name="description" content="{{DESC}}">
<meta name="robots" content="{{ROBOTS}}">
<meta name="keywords" content="Hampetorp, Hjälmen, badplats, Örebro kommun, fritidsby, camping, gästhamn, Vinön, discgolf, evenemang, tjänster, förfrågningar, Närke">
<meta name="theme-color" content="#0b4f6c">
<meta property="og:type" content="website">
<meta property="og:title" content="{{TITLE}}">
<meta property="og:description" content="{{DESC}}">
<meta property="og:locale" content="sv_SE">
<meta property="og:site_name" content="Hampetorp – översiktssida">
<meta property="og:url" content="{{CANONICAL}}">
<meta property="og:image" content="https://tokke2.github.io/Hampetorp/images/hero.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{{CANONICAL}}">
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"WebSite","name":"Hampetorp – översiktssida","url":"https://tokke2.github.io/Hampetorp/","inLanguage":"sv","description":"Bad, natur och fritid vid Hjälmen i Örebro kommun – evenemang, affär & bolag, köp & sälj och tjänstetips."}
</script>
{{EXTRA_LD}}
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"TouristAttraction","name":"Hampetorp","description":"Tätort vid Hjälmarens södra strand i Örebro kommun med badplats, fritidsby, gästhamn, camping och avgiftsfri färja till Vinön.","address":{"@type":"PostalAddress","addressLocality":"Hampetorp","postalCode":"71593","addressRegion":"Örebro län","addressCountry":"SE"},"geo":{"@type":"GeoCoordinates","latitude":59.1449,"longitude":15.6641},"publicAccess":true,"isAccessibleForFree":true,"keywords":"Hampetorp, Hjälmen, badplats, fritidsby, camping, gästhamn, Vinön, Örebro, Närke"}
</script>
<link rel="icon" type="image/svg+xml" href="brand/hampetorp-icon.svg">
<style>{{CSS}}</style>
</head>
<body>
<a class="skip-link" href="#main-content">Hoppa till huvudinnehåll</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="index.html">
      <img src="brand/hampetorp-logo.svg" alt="Hampetorp – vid Hjälmaren" width="480" height="108">
    </a>
    <button class="burger" type="button" aria-label="Öppna menyn" aria-controls="primary-navigation" aria-expanded="false">☰</button>
    <nav class="main-nav" id="primary-navigation"><ul>{{NAV}}</ul></nav>
  </div>
</header>
<main id="main-content" tabindex="-1">
{{BODY}}
</main>
<footer class="site-footer">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <h4><img class="foot-mark" src="brand/hampetorp-icon.svg" alt="">Hampetorp</h4>
        <p class="foot-blurb">Tätort vid Hjälmarens södra strand i Örebro kommun – bad, fritidsby, båthamn, färja till Vinön och ett aktivt föreningsliv.</p>
      </div>
      <div>
        <h4>Utforska</h4>
        <ul>
          <li><a href="index.html">Hem</a></li>
          <li><a href="aktiviteter.html">Aktiviteter</a></li>
          <li><a href="evenemang.html">Evenemang</a></li>
        </ul>
      </div>
      <div>
        <h4>Affär &amp; förfrågningar</h4>
        <ul>
          <li><a href="foretag.html">Affär &amp; bolag</a></li>
          <li><a href="forfragan.html">Förfrågningar</a></li>
          <li><a href="kopsalj.html">Köp &amp; sälj</a></li>
          <li><a href="annonser.html">Annonstavla</a></li>
          <li><a href="tjanster.html">Tjänster &amp; tips</a></li>
        </ul>
      </div>
      <div>
        <h4>Praktiskt</h4>
        <ul>
          <li><a href="faq.html">FAQ</a></li>
          <li><a href="kontakt.html">Hitta hit &amp; kontakt</a></li>
          <li><a href="kontakt.html#lankar">Länkar</a></li>
          <li><a href="forfragan.html#formular">Skicka förfrågan</a></li>
        </ul>
      </div>
    </div>
    <div class="foot-bottom">
      <span>© 2026 Hampetorp – översiktssida · Uppdaterad december 2026</span>
      <span>Uppgifter kan ha ändrats – verifiera hos källan (se Länkar).</span>
    </div>
  </div>
</footer>
<script>{{JS}}</script>
</body>
</html>
"""


FAQ = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Vanliga frågor</span>
    <h1>FAQ</h1>
    <p class="lead">Svar på de vanligaste frågorna om bad, transport, färja, boende och sidan – samlade på ett ställe.</p>
    <a class="btn" href="forfragan.html#formular">Ställ en egen fråga</a>
  </div>
</header>

<section>
  <div class="wrap grid2">
    <div>
      <span class="kicker">Bad &amp; natur</span>
      <h2>Badplats &amp; vatten</h2>
      <details><summary>Kan man bada i Hampetorp?</summary><p>Ja. Badplatsen ligger vid Hjälmarens södra strand. Hampetorp är ett EU-bad; provsvar och klassificering kan ändras mellan säsonger. Kontrollera aktuella resultat hos <a href="https://www.havochvatten.se/badplatser-och-badvatten/kommuner/badplatser-i-orebro-kommun/hampetorp-hjalmaren.html" target="_blank" rel="noopener">Havs- och vattenmyndigheten</a>. Örebro kommun uppger att badplatsen har badramp; se <a href="aktiviteter.html#tillganglighet">tillgänglighetsinformationen</a>.</p></details>
      <details><summary>När är badsäsongen?</summary><p>Cirka 21 juni – 15 augusti. Vattenprov tas under säsongen; aktuella svar får du hos Havs- och vattenmyndigheten och Örebro kommun – se <a href="kontakt.html#lankar">länkarna</a>.</p></details>
      <details><summary>Finns andra badställen i närheten?</summary><p>Ja – bland annat badvikar vid Fåran och sandstränderna på Vinön, nådda med den avgiftsfria färjan.</p></details>
    </div>
    <div>
      <span class="kicker">Transport</span>
      <h2>Hitta hit &amp; färja</h2>
      <details><summary>Går det buss till Hampetorp?</summary><p>Nej – bussen går inte längre ända till Hampetorp utan slutar i Odensbacken, ca 1 mil västerut. Difrån ordnar du transport vidare; se <a href="tjanster.html">Tjänster &amp; tips</a> för körtjänser som privatpersoner erbjuder.</p></details>
      <details><summary>Hur tar jag mig till Vinön?</summary><p>Med den avgiftsfria vägfärjan Vinöleden från färjeläget i Hampetorp. Färjeleden är 5 km och överfarten tar cirka 30 minuter. Du kan ta med bilen eller resa till fots och med cykel. <a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Se tidtabell och reseinformation hos Trafikverket</a>.</p></details>
      <details><summary>Var ser jag färjans aktuella avgångar och störningar?</summary><p>Tidtabellen kan ändras vid väder, vattenstånd eller annan trafik. Kontrollera <a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Vinöledens sida hos Trafikverket</a> eller <a href="https://www.trafikverket.se/trafikinformation/vag/?map_x=539467.02&amp;map_y=6558453.88&amp;map_z=8&amp;map_l=100001000000000" target="_blank" rel="noopener">trafikinformationskartan</a> före avresa.</p></details>
      <details><summary>Var kan jag parkera?</summary><p>Parkering finns vid fritidsbyn och badplatsen samt vid kajen till färjan.</p></details>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap grid2">
    <div>
      <span class="kicker">Båt &amp; boende</span>
      <h2>Hamn, fiske &amp; bo</h2>
      <details><summary>Finns gästplats i hamnen?</summary><p>Ja – Maringuiden listar fem gästplatser vid brygga plus boj, med cirka 1,8 m djup, ungefär 500 m väster om färjeläget. Maringuiden uppger 35 kr/dygn, tre avgiftsfria dygn per säsong samt extra avgifter för el, tvätt och dusch, men dessa katalogpriser har inte kunnat bekräftas som aktuella av hamnägaren. Kontrollera aktuella villkor med <a href="https://www.shb-klubb.com/kontakt/" target="_blank" rel="noopener">Södra Hjälmarens Båtklubb och hamnchefen</a>. <a href="https://www.maringuiden.se/gasthamnar/;hamn=175" target="_blank" rel="noopener">Se Maringuidens hamnuppgift</a>.</p></details>
      <details><summary>Kan man fiska och paddla?</summary><p>Ja – Hjälmen är känd för gott om fisk, och längs stranden finns fina paddlingsturer. Angöring längs stranden öster om badbryggan.</p></details>
      <details><summary>Finns camping och stugor?</summary><p>Ja – Hampetorps restaurang &amp; camping har stugby, campingplatser, restaurang med fullständiga rättigheter och minilivs. Tel 019-453 015.</p></details>
      <details><summary>Vad finns att göra för barn?</summary><p>Lekpark, hoppborg, minigolf, beachvolleyboll, fotbollsplan, roddbåt och naturligtvis stranden. Discgolfbanan med 9 hål är också populär.</p></details>
    </div>
    <div>
      <span class="kicker">Sidan</span>
      <h2>Annonser &amp; förfrågningar</h2>
      <details><summary>Vilka evenemang täcks av kalendern?</summary><p>Kalendern täcker <strong>hela Hampetorp med omnejd</strong> – inte bara campingen. Det gäller fritidsbyn, hamnen, föreningarna, föreningsgården och grannbygderna. Alla får bidra med evenemangsförslag: boende, föreningar och besökare.</p></details>
      <details><summary>Köper och säljer jag varor här?</summary><p>På fliken <a href="kopsalj.html">Köp &amp; sälj</a> köps och säljs varor mellan privatpersoner i Hampetorp med omnejd – bostäder, fordon, båtar, möbler och prylar. Företagsannonser hör hemma i Affär &amp; bolag eller Annonstavlan.</p></details>
      <details><summary>Hur lämnar jag ett evenemangsförslag?</summary><p>Kalenderns formulär hjälper dig att skapa och kopiera ett utkast; det skickas inte automatiskt. Kontakta arrangören via <a href="kontakt.html">kontaktuppgifterna</a> för att bekräfta datum och publicering.</p></details>
      <details><summary>Hur filtrerar jag evenemangskalendern?</summary><p>Sök på evenemangsnamn, plats eller arrangör, välj en kategori och begränsa perioden till kommande sju eller trettio dagar. Välj ”Alla kommande” för hela kalendern.</p></details>
      <details><summary>Varifrån kommer faktauppgifterna?</summary><p>Faktarutorna visar bara uppgifter med en tydligt angiven källa. Sjöuppgifter länkas till SMHI och färjeuppgifter till Trafikverket; kartpunkten hämtas från Örebro kommuns sida om badplatsen.</p></details>
      <details><summary>Varför kan en annons tas bort?</summary><p>Annonser som bryter mot reglerna tas bort – t.ex. olämpligt, sexuellt, hotfullt eller missledande innehåll, svindel, olagliga tjänster samt spam och dubbletter. Orsaken till borttagningen anges alltid tydligt.</p></details>
      <details><summary>Vad menas med förmedling mellan privatpersoner?</summary><p>Att vi förmedlar kontakter mellan privatpersoner vid köp, försäljning eller byte – t.ex. bostad, fordon, båt, möbler eller tjänster. Gör en <a href="forfragan.html">förfrågan</a> så vidarebefordras den till rätt part.</p></details>
      <details><summary>Kostar det något att använda sidan?</summary><p>Nej – att lägga in annons, tips och evenemang är gratis för privatpersoner och ideella föreningar. Sidan är en lokal översikt över Hampetorp.</p></details>
    </div>
  </div>
</section>

<script type="application/ld+json">
{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
{"@type":"Question","name":"Kan man bada i Hampetorp?","acceptedAnswer":{"@type":"Answer","text":"Ja. Badplatsen ligger vid Hjälmarens södra strand. Hampetorp är ett EU-bad; provsvar och klassificering kan ändras mellan säsonger. Kontrollera aktuella resultat hos Havs- och vattenmyndigheten. Örebro kommun uppger att badplatsen har badramp."}},
{"@type":"Question","name":"När är badsäsongen?","acceptedAnswer":{"@type":"Answer","text":"Cirka 21 juni – 15 augusti. Vattenprov tas under säsongen; aktuella svar får du hos Havs- och vattenmyndigheten och Örebro kommun."}},
{"@type":"Question","name":"Går det buss till Hampetorp?","acceptedAnswer":{"@type":"Answer","text":"Nej – bussen går inte längre ända till Hampetorp utan slutar i Odensbacken, ca 1 mil västerut. Difrån ordnar du transport vidare; se Tjänster & tips för körtjänser som privatpersoner erbjuder."}},
{"@type":"Question","name":"Hur tar jag mig till Vinön?","acceptedAnswer":{"@type":"Answer","text":"Med den avgiftsfria vägfärjan Vinöleden från färjeläget i Hampetorp. Färjeleden är 5 km och överfarten tar cirka 30 minuter."}},
{"@type":"Question","name":"Var ser jag färjans aktuella avgångar och störningar?","acceptedAnswer":{"@type":"Answer","text":"Kontrollera Vinöledens sida hos Trafikverket eller trafikinformationskartan före avresa."}},
{"@type":"Question","name":"Finns gästplats i hamnen?","acceptedAnswer":{"@type":"Answer","text":"Ja – småbåtshamnen har 5 platser vid gästbrygga plus boj, djup ca 1,8 m, cirka 500 m väster om färjeläget."}},
{"@type":"Question","name":"Finns camping och stugor?","acceptedAnswer":{"@type":"Answer","text":"Ja – Hampetorps restaurang & camping har stugby, campingplatser, restaurang med fullständiga rättigheter och minilivs."}},
{"@type":"Question","name":"Vilka evenemang täcks av kalendern?","acceptedAnswer":{"@type":"Answer","text":"Kalendern täcker hela Hampetorp med omnejd – inte bara campingen. Det gäller fritidsbyn, hamnen, föreningarna, föreningsgården och grannbygderna. Alla får bidra med evenemangsförslag: boende, föreningar och besökare."}},
{"@type":"Question","name":"Köper och säljer jag varor här?","acceptedAnswer":{"@type":"Answer","text":"På fliken Köp & sälj köps och säljs varor mellan privatpersoner i Hampetorp med omnejd – bostäder, fordon, båtar, möbler och prylar. Företagsannonser hör hemma i Affär & bolag eller Annonstavlan."}},
{"@type":"Question","name":"Hur lämnar jag ett evenemangsförslag?","acceptedAnswer":{"@type":"Answer","text":"Kalenderns formulär hjälper dig att skapa och kopiera ett utkast; det skickas inte automatiskt. Kontakta arrangören via kontaktuppgifterna för att bekräfta datum och publicering."}},
{"@type":"Question","name":"Hur filtrerar jag evenemangskalendern?","acceptedAnswer":{"@type":"Answer","text":"Sök på evenemangsnamn, plats eller arrangör, välj en kategori och begränsa perioden till kommande sju eller trettio dagar. Välj Alla kommande för hela kalendern."}},
{"@type":"Question","name":"Varifrån kommer faktauppgifterna?","acceptedAnswer":{"@type":"Answer","text":"Faktarutorna visar bara uppgifter med en tydligt angiven källa. Sjöuppgifter länkas till SMHI och färjeuppgifter till Trafikverket; kartpunkten hämtas från Örebro kommuns sida om badplatsen."}},
{"@type":"Question","name":"Varför kan en annons tas bort?","acceptedAnswer":{"@type":"Answer","text":"Annonser som bryter mot reglerna tas bort – t.ex. olämpligt, sexuellt, hotfullt eller missledande innehåll, svindel, olagliga tjänster samt spam och dubbletter. Orsaken till borttagningen anges alltid tydligt."}},
{"@type":"Question","name":"Vad menas med förmedling mellan privatpersoner?","acceptedAnswer":{"@type":"Answer","text":"Att vi förmedlar kontakter mellan privatpersoner vid köp, försäljning eller byte – t.ex. bostad, fordon, båt, möbler eller tjänster."}},
{"@type":"Question","name":"Kostar det något att använda sidan?","acceptedAnswer":{"@type":"Answer","text":"Nej – att lägga in annons, tips och evenemang är gratis för privatpersoner och ideella föreningar."}}
]}
</script>
"""

KOPSALJ = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Marknadsplats</span>
    <h1>Köp &amp; sälj</h1>
    <p class="lead">Köp och sälj mellan <strong>privatpersoner</strong> i Hampetorp med omnejd – bostäder, fordon, båtar, möbler och prylar. En lokal marknadsplats utan företagsannonser.</p>
    <a class="btn" href="#lagg-in">Lägg in annons</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="notice">🛍️ Här köps och säljs mellan <strong>privatpersoner</strong> i Hampetorp med omnejd. Företagsannonser hör hemma i <a href="foretag.html">Affär &amp; bolag</a> och allmänna erbjudanden i <a href="annonser.html">Annonstavlan</a>. Sidan innehåller inga exempelannonser – allt publiceras från skickade inlägg. <strong>Privatpersoner publicerar själva</strong> – varje annons får en egen länk, upp till fem optimerade bilder och ligger ute i sju dagar. E-post är privat som standard men kan väljas att visas; köparfrågor skickas via formuläret.</div>
    <div class="sec-head"><span class="kicker">Kategorier</span><h2>Vad som köps och säljs</h2></div>
    <div class="cards">
      <div class="card"><span class="ico">🏠</span><h3>Bostäder &amp; tomter</h3><p>Villor, lägenheter, fritidshus, tomter och båtplatser.</p></div>
      <div class="card"><span class="ico">🚗</span><h3>Fordon</h3><p>Bilar, mopedar, cyklar, släpar och traktorer.</p></div>
      <div class="card"><span class="ico">⛵</span><h3>Båtar &amp; marin</h3><p>Segelbåtar, motorbåtar, roddbåtar, motorer och utrustning.</p></div>
      <div class="card"><span class="ico">🪑</span><h3>Möbler &amp; inredning</h3><p>Soffor, bord, skåp, köksredskap och inredning.</p></div>
      <div class="card"><span class="ico">🔧</span><h3>Verktyg &amp; maskiner</h3><p>Verktyg, trädgårdsmaskiner, snöslungor och reservdelar.</p></div>
      <div class="card"><span class="ico">💻</span><h3>Elektronik</h3><p>Datorer, telefoner, tv-apparater och vitvaror.</p></div>
      <div class="card"><span class="ico">🧸</span><h3>Barn &amp; leksaker</h3><p>Barnvagnar, leksaker, barnkläder och utrustning.</p></div>
      <div class="card"><span class="ico">📦</span><h3>Annat</h3><p>Allt annat som en privatperson vill köpa eller sälja.</p></div>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head" style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
      <h2 style="margin-bottom:0">Aktuella annonser</h2>
      <span style="font-size:.85rem;color:#5b7180">Senast uppdaterad: {{ADS_STAMP}}</span>
    </div>
    <table id="ks-tabell">
      <tr><th>Annons</th><th>Pris</th><th>Typ</th><th>Ort</th></tr>
      {{ADS_RADER}}
    </table>
    <p style="font-size:.9rem;color:#5b7180;margin-top:10px"><strong>Livslängd:</strong> varje annons ligger ute i högst <strong>sju dagar</strong>. Då tas den bort och ett mejl skickas till annonsägaren; vill du fortsätta annonsera kan du lägga upp den igen.</p>
  </div>
</section>

<section class="sand" id="lagg-in">
  <div class="wrap grid2 wide-left">
    <div class="form-card">
      <h2 style="margin-top:0">Lägg in en annons</h2>
      <p style="margin-top:0;color:#5b7180;font-size:.95rem">Endast privatpersoner – gratis och öppet för boende och besökare.</p>
      <form id="ks-form" novalidate>
        <div class="field"><label for="ks-rubrik">Rubrik</label><input id="ks-rubrik" name="rubrik" type="text" required placeholder="T.ex. Säljer roddbåt"></div>
        <div class="form-row">
          <div class="field"><label for="ks-kategori">Kategori</label><select id="ks-kategori" name="kategori"><option>Bostäder &amp; tomter</option><option>Fordon</option><option>Båtar &amp; marin</option><option>Möbler &amp; inredning</option><option>Verktyg &amp; maskiner</option><option>Elektronik</option><option>Barn &amp; leksaker</option><option>Annat</option></select></div>
          <div class="field"><label for="ks-inriktning">Jag …</label><select id="ks-inriktning" name="inriktning"><option>Jag säljer</option><option>Jag söker</option></select></div>
        </div>
        <div class="form-row">
          <div class="field"><label for="ks-pris">Pris</label><input id="ks-pris" name="pris" type="text" placeholder="t.ex. 4 500 kr eller Pris efter överenskommelse"></div>
          <div class="field"><label for="ks-ort">Ort</label><input id="ks-ort" name="ort" type="text" placeholder="Hampetorp"></div>
        </div>
        <div class="form-row">
          <div class="field"><label for="ks-namn">Ditt namn (annonsägare)</label><input id="ks-namn" name="namn" type="text" required></div>
          <div class="field"><label for="ks-epost">E-postadress (privat som standard)</label><input id="ks-epost" name="epost" type="email" required></div>
        </div>
        <div class="check"><input id="ks-epost-offentlig" type="checkbox"><label for="ks-epost-offentlig" style="font-weight:400">Jag vill också visa min e-postadress offentligt på annonsen.</label></div>
        <div class="field"><label for="ks-telefon">Telefonnummer (visas offentligt)</label><input id="ks-telefon" name="telefon" type="tel" required maxlength="24" autocomplete="tel" inputmode="tel" pattern="[+0-9() .-]{7,24}" title="Ange 7–15 siffror, med valfritt +, mellanslag, parentes eller bindestreck" placeholder="t.ex. 070-123 45 67"></div>
        <div class="field"><label for="ks-beskrivning">Beskrivning</label><textarea id="ks-beskrivning" name="beskrivning" rows="4" placeholder="Skick, mättal, anledning till försäljning..."></textarea></div>
        <div class="field">
          <label for="ks-bilder">Bilder – max 5 st (optimeras automatiskt)</label>
          <input id="ks-bilder" type="file" accept="image/*" multiple>
          <div id="ks-thumbs" class="thumbs"></div>
          <p style="font-size:.82rem;color:#5b7180;margin:6px 0 0">Bilderna skalas ned till max 1200 px och komprimeras i din webbläsare innan de sparas.</p>
        </div>
        <div class="notice" id="ks-backend-warning" hidden role="status">Självpubliceringstjänsten är inte ansluten ännu. Inga uppgifter skickas från formuläret.</div>
        <div style="display:none" aria-hidden="true"><label for="ks-website">Lämna tomt</label><input id="ks-website" type="text" tabindex="-1" autocomplete="off"></div>
        <div class="check"><input id="ks-godkann" name="godkann" type="checkbox" required><label for="ks-godkann" style="font-weight:400">Jag är privatperson och godkänner att annonsens rubrik, visningsnamn, ort, beskrivning, bilder och telefonnummer publiceras öppet i sju dagar. E-postadressen är privat om jag inte väljer separat att visa den; den används för frågor och utgångsmejl.</label></div>
        <p style="font-size:.85rem;color:#5b7180;margin:8px 0 0">📌 Telefonnummer visas öppet som direkt kontaktväg. E-post är privat som standard; markera rutan ovan om du vill visa den. Köparfrågor kan alltid skickas via formuläret. Skriv inte in hemadress eller känsliga personuppgifter i annonsen.</p>
        <button class="btn-sub" type="submit">Publicera annonsen</button>
        <div class="ok" id="ok" role="status" aria-live="polite"></div>
      </form>
    </div>
    <div>
      <span class="kicker">Så funkar det</span>
      <h2>Tre steg till köp &amp; sälj</h2>
      <div class="steps">
        <div class="step"><h4>Du publicerar själv</h4><p>Ange annonsuppgifter, kontaktmejl och upp till fem optimerade bilder.</p></div>
        <div class="step"><h4>Egen annonslänk</h4><p>Annonsen visas direkt och får en unik sida. Telefonnummer visas öppet; e-post visas bara om du väljer det.</p></div>
        <div class="step"><h4>Sju dagar</h4><p>Efter sju dagar döljs annonsen, tas bort och ett utgångsmejl skickas. Du kan publicera den igen.</p></div>
      </div>
      <div class="notice blue"><strong>Tryggt köp &amp; sälj:</strong> möt en offentlig plats, betala inte i förväg utan att ha sett varan, kontrollera föremålet och skriv gärna en enkel kvitto. Vid tvivel – avstå.</div>
      <div class="notice">🤝 Behöver du hjälp med handeln? Gör en <a href="forfragan.html">förfrågan</a> och välj <strong>Förmedling (privatpersoner emellan)</strong> – vi förmedlar kontakten.</div>
    </div>
  </div>
</section>

<script>
(function(){
  var ENDPOINT={{UPPROP_ENDPOINT}},MAXBILDER=5,MAX_BYTES=250000;
  var bilder=[],form=document.getElementById('ks-form'),table=document.getElementById('ks-tabell');
  if(!table)return;
  var fileInput=document.getElementById('ks-bilder'),thumbs=document.getElementById('ks-thumbs');
  var submit=form.querySelector('button[type="submit"]'),warning=document.getElementById('ks-backend-warning');
  var status=document.getElementById('ok');
  function text(el,value){el.textContent=value||'';}
  function dateText(value){var d=new Date(value);return isNaN(d.getTime())?'':d.toLocaleDateString('sv-SE');}
  function setStatus(value,error){status.style.display='block';status.textContent=value;status.style.background=error?'#fde8e8':'';status.style.color=error?'#8a1f1f':'';}
  if(!ENDPOINT){warning.hidden=false;submit.disabled=true;}
  function drawThumbs(){
    thumbs.innerHTML='';
    bilder.forEach(function(src,index){
      var box=document.createElement('div');box.className='thumb';
      var image=document.createElement('img');image.src=src;image.alt='Bild '+(index+1);
      var remove=document.createElement('button');remove.type='button';remove.textContent='×';remove.setAttribute('aria-label','Ta bort bild '+(index+1));
      remove.onclick=function(){bilder.splice(index,1);drawThumbs();};
      box.appendChild(image);box.appendChild(remove);thumbs.appendChild(box);
    });
  }
  function optimize(file,done){
    var image=new Image(),url=URL.createObjectURL(file);
    image.onload=function(){URL.revokeObjectURL(url);var max=1200,w=image.width,h=image.height;
      if(w>max||h>max){if(w>=h){h=Math.round(h*max/w);w=max;}else{w=Math.round(w*max/h);h=max;}}
      var canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;canvas.getContext('2d').drawImage(image,0,0,w,h);
      try{done(canvas.toDataURL('image/jpeg',0.72));}catch(e){done('');}};
    image.onerror=function(){URL.revokeObjectURL(url);done('');};image.src=url;
  }
  if(fileInput)fileInput.addEventListener('change',function(){
    var files=Array.prototype.slice.call(fileInput.files||[]);
    if(bilder.length+files.length>MAXBILDER){alert('Max fem bilder per annons.');fileInput.value='';return;}
    var left=files.length;
    if(!left)return;
    files.forEach(function(file){
      if(file.type.indexOf('image/')!==0){if(!--left){fileInput.value='';drawThumbs();}return;}
      optimize(file,function(data){
        if(data&&data.length<=MAX_BYTES)bilder.push(data);
        else alert('En bild blev för stor efter optimering. Välj en mindre bild.');
        if(!--left){fileInput.value='';drawThumbs();}
      });
    });
  });
  function renderAds(ads){
    Array.prototype.forEach.call(table.querySelectorAll('tr.public-ad'),function(row){row.remove();});
    var empty=table.querySelector('tr.tom-rad');
    if(empty)empty.hidden=ads.length>0;
    ads.forEach(function(ad){
      var row=document.createElement('tr');row.className='public-ad';
      var titleCell=document.createElement('td'),heading=document.createElement('strong');heading.textContent=ad.title;titleCell.appendChild(heading);
      var meta=document.createElement('small');meta.textContent='\\n'+ad.category+(ad.name?' · '+ad.name:'');meta.style.display='block';titleCell.appendChild(meta);
      if(ad.phone){var phoneLink=document.createElement('a');phoneLink.href='tel:'+ad.phone.replace(/[^+0-9]/g,'');phoneLink.textContent='☎ '+ad.phone;phoneLink.style.display='block';titleCell.appendChild(phoneLink);}
      if(ad.description){var desc=document.createElement('small');desc.textContent=ad.description;desc.style.display='block';titleCell.appendChild(desc);}
      (ad.images||[]).slice(0,5).forEach(function(src){
        if(typeof src!=='string'||src.indexOf('https://drive.google.com/uc?export=view&id=')!==0)return;
        var img=document.createElement('img');img.src=src;img.alt='';img.loading='lazy';img.style.cssText='width:54px;height:42px;object-fit:cover;border-radius:6px;margin:6px 4px 0 0';titleCell.appendChild(img);
      });
      var open=document.createElement('a');open.className='more';open.href='annons.html?id='+encodeURIComponent(ad.id);open.textContent='Visa annonsen →';open.style.display='block';titleCell.appendChild(open);
      var price=document.createElement('td');price.textContent=ad.price||'Enligt överenskommelse';
      var intent=document.createElement('td');intent.textContent=ad.intent||'Säljer';
      var place=document.createElement('td');place.textContent=(ad.place||'Hampetorp')+' · utgår '+dateText(ad.expiresAt);
      row.appendChild(titleCell);row.appendChild(price);row.appendChild(intent);row.appendChild(place);table.appendChild(row);
    });
  }
  function loadAds(){
    if(!ENDPOINT)return;
    fetch(ENDPOINT+'?action=public-ads',{cache:'no-store'}).then(function(r){return r.json();})
      .then(function(data){if(data&&data.ok)renderAds(data.ads||[]);})
      .catch(function(){setStatus('Annonser kunde inte hämtas just nu. Försök igen senare.',true);});
  }
  form.addEventListener('submit',function(event){
    event.preventDefault();if(!form.reportValidity())return;
    if(!ENDPOINT){setStatus('Självpubliceringstjänsten är inte ansluten ännu.',true);return;}
    if(bilder.some(function(image){return image.length>MAX_BYTES;})){setStatus('En eller flera bilder är för stora.',true);return;}
    var payload={action:'public-ad',title:form.querySelector('#ks-rubrik').value.trim(),
      category:form.querySelector('#ks-kategori').value,
      intent:form.querySelector('#ks-inriktning').value==='Jag söker'?'Söker':'Säljer',
      price:form.querySelector('#ks-pris').value.trim(),place:form.querySelector('#ks-ort').value.trim(),
      name:form.querySelector('#ks-namn').value.trim(),email:form.querySelector('#ks-epost').value.trim(),
      emailPublic:form.querySelector('#ks-epost-offentlig').checked,phone:form.querySelector('#ks-telefon').value.trim(),description:form.querySelector('#ks-beskrivning').value.trim(),images:bilder,
      consent:form.querySelector('#ks-godkann').checked,website:form.querySelector('#ks-website').value};
    submit.disabled=true;setStatus('Publicerar annonsen…',false);
    fetch(ENDPOINT,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},body:JSON.stringify(payload)})
      .then(function(r){return r.json();}).then(function(data){
        if(!data.ok)throw new Error(data.fel||'Annonsen kunde inte publiceras.');
        var share=new URL('annons.html?id='+encodeURIComponent(data.id),location.href).href;
        setStatus('Annonsen är publicerad och får en egen länk. Telefonnummer visas offentligt; e-postadressen '+(payload.emailPublic?'visas också offentligt.':'hålls privat.')+' Länk: '+share,false);
        form.reset();bilder=[];drawThumbs();loadAds();
      }).catch(function(error){setStatus(error.message||'Kunde inte publicera annonsen. Kontrollera anslutningen och försök igen.',true);})
      .then(function(){submit.disabled=false;});
  });
  loadAds();
})();
</script>
"""

MAN = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
VECKO = ["mån", "tis", "ons", "tor", "fre", "lör", "sön"]


def load_events():
    """Läser evenemang.json och bygger tabellrader + uppdateringsstämpel."""
    empty = '<tr><td colspan="4">💡 <strong>Inga evenemang publicerade ännu.</strong> När något händer i byn visas det här.</td></tr>'
    p = BASE / "evenemang.json"
    if not p.exists():
        return empty, "–"
    data = json.loads(p.read_text(encoding="utf-8"))
    rows = []
    for ev in data.get("evenemang", []):
        try:
            d = date.fromisoformat(ev.get("datum", ""))
        except ValueError:
            continue
        datum = f"{VECKO[d.weekday()]} {d.day} {MAN[d.month - 1]} {d.year}"
        tid = html.escape(ev.get("tid", ""))
        titel = html.escape(ev.get("titel", ""))
        plats = html.escape(ev.get("plats", ""))
        arrangor = html.escape(ev.get("arrangor", ""))
        beskr = html.escape(ev.get("beskrivning", ""))
        kategori_raw = (ev.get("kategori", "Övrigt") or "Övrigt").strip()
        kategori = html.escape(kategori_raw)
        kategori_attr = html.escape(kategori_raw, quote=True)
        cell_tid = f"<br><small>{tid}</small>" if tid else ""
        cell_beskr = f'<br><small style="color:#5b7180">{beskr}</small>' if beskr else ""
        cell_kategori = f'<br><small class="ev-category">{kategori}</small>'
        rows.append(
            f'<tr data-datum="{d.isoformat()}" data-kategori="{kategori_attr}"><td><strong>{datum}</strong>{cell_tid}'
            f'<br><span class="ev-countdown" style="font-size:.8rem;color:#c07a10;font-weight:700"></span></td>'
            f"<td><strong>{titel}</strong>{cell_kategori}{cell_beskr}</td><td>{plats}</td><td>{arrangor}</td></tr>"
        )
    if not rows:
        rows = [empty]
    stamp = data.get("senast_uppdaterad", "")
    try:
        dt = datetime.fromisoformat(stamp)
        stamp_sv = f"{dt.day} {MAN[dt.month - 1]} {dt.year} kl {dt.hour:02d}:{dt.minute:02d}"
    except ValueError:
        stamp_sv = stamp or "–"
    return "\n      ".join(rows), stamp_sv


EVENTS_HTML, STAMP = load_events()


def load_ads():
    """Läser kopsalj.json och bygger tabellrader + uppdateringsstämpel."""
    empty = '<tr class="tom-rad"><td colspan="4">🛍️ <strong>Inga annonser publicerade ännu.</strong> När någon köper eller säljer i byn visas det här.</td></tr>'
    p = BASE / "kopsalj.json"
    if not p.exists():
        return empty, "–"
    data = json.loads(p.read_text(encoding="utf-8"))
    rows = []
    for ad in data.get("annonser", []):
        uppsatt = ad.get("uppsatt", "")
        try:
            d = date.fromisoformat(uppsatt)
            uppsatt_sv = f"{d.day} {MAN[d.month - 1]} {d.year}"
        except ValueError:
            uppsatt_sv = uppsatt
        rubrik = html.escape(ad.get("rubrik", ""))
        kategori = html.escape(ad.get("kategori", ""))
        pris = html.escape(ad.get("pris", ""))
        inriktning = html.escape(ad.get("inriktning", "Säljer"))
        ort = html.escape(ad.get("ort", ""))
        beskr = html.escape(ad.get("beskrivning", ""))
        agare = html.escape(ad.get("agare", ""))
        epost = ad.get("epost", "")
        cell_cat = f"<br><small>{kategori}</small>" if kategori else ""
        cell_beskr = f'<br><small style="color:#5b7180">{beskr}</small>' if beskr else ""
        cell_agare = f'<br><small style="color:#8aa0ad">Ägare: {agare}</small>' if agare else ""
        kontakt = ""
        if "@" in epost:
            local, dom = epost.split("@", 1)
            mask = (local[:1] + "***@" + dom) if local else "***@" + dom
            kontakt = (
                '<details class="kontakt"><summary>📩 Skicka meddelande</summary>'
                '<form class="kontakt-form" novalidate>'
                '<input type="text" placeholder="Ditt namn" required>'
                '<input type="email" placeholder="Din e-post" required>'
                '<textarea rows="3" placeholder="Din fråga om annonsen..."></textarea>'
                '<button class="btn-sub" type="submit">Skicka till annonsägaren</button>'
                f'<div class="ok">✅ Meddelandet går till annonsägarens e-post: <strong>{html.escape(mask)}</strong>. '
                '<strong>Demosida:</strong> i skarp drift skickas det automatiskt till den adressen.</div>'
                '</form></details>'
            )
        visa = (f'<br><a class="more" href="{ad_slug(ad)}.html" '
                f'style="font-weight:700">Visa annonsen →</a>')
        rows.append(
            f"<tr><td><strong>{rubrik}</strong>{cell_cat}{cell_beskr}{cell_agare}{visa}{kontakt}</td>"
            f"<td>{pris}</td><td>{inriktning}</td>"
            f'<td>{ort}<br><small style="color:#8aa0ad">Uppsatt {uppsatt_sv}</small></td></tr>'
        )
    if not rows:
        rows = [empty]
    stamp = data.get("senast_uppdaterad", "")
    try:
        dt = datetime.fromisoformat(stamp)
        stamp_sv = f"{dt.day} {MAN[dt.month - 1]} {dt.year} kl {dt.hour:02d}:{dt.minute:02d}"
    except ValueError:
        stamp_sv = stamp or "–"
    return "\n      ".join(rows), stamp_sv


ADS_HTML, ADS_STAMP = load_ads()


def load_nytt():
    """Läser nytt.json (importerat av roboten) – nyhetslista på startsidan."""
    empty = ('<p style="background:#f7fafb;border:1px solid var(--line);border-radius:10px;padding:12px 14px">'
             '<strong>Inga aktuella nyheter från det bevakade närområdet just nu.</strong> '
             'Nya relevanta träffar visas här när de publiceras.</p>')
    p = BASE / "nytt.json"
    if not p.exists():
        return empty, "inte kontrollerat ännu"
    data = json.loads(p.read_text(encoding="utf-8"))
    stamp = data.get("senast_kontrollerad") or "inte kontrollerat ännu"
    if data.get("kontroll_fel"):
        stamp += " · minst en källa kunde inte hämtas"
    rows = []
    # Defensiv visningsfiltrering: även äldre nytt.json-träffar från Askersund ska aldrig visas.
    news_items = [n for n in data.get("nytt", [])
                  if "askersund" not in " ".join(str(n.get(k, "") or "")
                      for k in ("titel", "lank", "beskrivning", "kalla")).casefold()]
    for n in news_items[:6]:
        titel = html.escape(n.get("titel", ""))
        lank = n.get("lank", "")
        kalla = html.escape(n.get("kalla", ""))
        datum = html.escape(n.get("datum", ""))
        beskr = html.escape((n.get("beskrivning", "") or "")[:240])
        if lank.startswith("http"):
            link = f'<a href="{html.escape(lank)}" rel="noopener" target="_blank"><strong>{titel}</strong></a>'
        else:
            link = f"<strong>{titel}</strong>"
        rows.append(
            f'<li style="margin-bottom:12px"><small style="color:#8aa0ad">{datum} · {kalla}</small><br>'
            f'{link}<br><small style="color:#5b7180">{beskr}</small></li>'
        )
    if not rows:
        return empty, stamp
    return ('<ul class="nytt-lista">' + "".join(rows) + "</ul>"), stamp


NYTT_HTML, NYTT_STAMP = load_nytt()


def nytt_items():
    p = BASE / "nytt.json"
    if not p.exists():
        return [], "–"
    data = json.loads(p.read_text(encoding="utf-8"))
    return data.get("nytt", []), data.get("senast_uppdaterad", "–")


def nytt_lista(items, tom_text):
    """HTML-lista över nyhetsitem (eller ärligt tomt läge)."""
    if not items:
        return ('<p style="background:#f7fafb;border:1px solid var(--line);border-radius:10px;'
                'padding:12px 14px">' + tom_text + "</p>")
    rader = []
    for n in items:
        titel = html.escape(n.get("titel", ""))
        lank = n.get("lank", "")
        kalla = html.escape(n.get("kalla", ""))
        datum = html.escape(n.get("datum", ""))
        beskr = html.escape((n.get("beskrivning", "") or "")[:240])
        if lank.startswith("http"):
            l = (f'<a href="{html.escape(lank)}" rel="noopener" target="_blank">'
                 f"<strong>{titel}</strong></a>")
        else:
            l = f"<strong>{titel}</strong>"
        rader.append(
            f'<li style="margin-bottom:12px"><small style="color:#8aa0ad">{datum} · {kalla}</small>'
            f'<br>{l}<br><small style="color:#5b7180">{beskr}</small></li>')
    return '<ul class="nytt-lista">' + "".join(rader) + "</ul>"


def filtrera_nytt(nyckelord, max_n=3):
    items, _ = nytt_items()
    ut = []
    for n in items:
        text = (n.get("titel", "") + " " + (n.get("beskrivning", "") or "")).lower()
        if any(k in text for k in nyckelord):
            ut.append(n)
        if len(ut) >= max_n:
            break
    return ut


def evenemang_mini():
    """Kommande evenemang (topp 3) – håller startsidan aktuell automatiskt."""
    tom = ('<p style="background:#f7fafb;border:1px solid var(--line);border-radius:10px;'
           'padding:12px 14px">💡 <strong>Inga kommande evenemang ännu.</strong> '
           '<a href="evenemang.html#lagg-in">Förbered ett förslag</a> och kontakta arrangören.</p>')
    p = BASE / "evenemang.json"
    if not p.exists():
        return tom
    data = json.loads(p.read_text(encoding="utf-8"))
    idag = date.today().isoformat()
    kommande = [e for e in data.get("evenemang", []) if e.get("datum", "") >= idag][:3]
    if not kommande:
        return tom
    rader = []
    for e in kommande:
        try:
            d = date.fromisoformat(e["datum"])
            datum = f"{VECKO[d.weekday()]} {d.day} {MAN[d.month - 1]}"
        except (ValueError, KeyError):
            datum = e.get("datum", "")
        rader.append(f'<li style="margin-bottom:8px"><strong>{datum}</strong> – '
                     f'{html.escape(e.get("titel", ""))}</li>')
    return ('<ul class="nytt-lista">' + "".join(rader) + "</ul>"
            '<p style="margin-top:8px"><a class="more" href="evenemang.html">Hela kalendern →</a></p>')


def load_beslut():
    """Beslutslistan på uppropssidan (beslut.json)."""
    tom = ('<p style="background:#f7fafb;border:1px solid var(--line);border-radius:10px;'
           'padding:12px 14px">🗳️ <strong>Inga nya beslut inlagda ännu.</strong> '
           "Nya beslut publiceras här löpande.</p>")
    p = BASE / "beslut.json"
    if not p.exists():
        return tom, "–"
    data = json.loads(p.read_text(encoding="utf-8"))
    rader = []
    for b in data.get("beslut", []):
        try:
            d = date.fromisoformat(b.get("datum", ""))
            datum = f"{d.day} {MAN[d.month - 1]} {d.year}"
        except ValueError:
            datum = html.escape(b.get("datum", ""))
        rubrik = html.escape(b.get("rubrik") or b.get("titel", ""))
        sagdes = html.escape(b.get("vad_sagdes", ""))
        handde = html.escape(b.get("vad_handde") or b.get("beskrivning", ""))
        kommentar = html.escape(b.get("kommentar", ""))
        kallor = []
        for k in b.get("kallor", []) or []:
            u = k if isinstance(k, str) else (k.get("url", "") if isinstance(k, dict) else "")
            if u.startswith("http"):
                kallor.append(u)
        kall_lankar = " · ".join(
            f'<a href="{html.escape(u)}" rel="noopener" target="_blank">källa {i + 1}</a>'
            for i, u in enumerate(kallor))
        rader.append(
            '<div class="notice" style="border-left:4px solid #c0392b;background:#fff;margin-top:12px">'
            f'<small style="color:#8aa0ad">{datum}</small>'
            f'<h4 style="margin:.3em 0">{rubrik}</h4>'
            + (f"<p><strong>Vad sades:</strong> {sagdes}</p>" if sagdes else "")
            + (f"<p><strong>Vad hände:</strong> {handde}</p>" if handde else "")
            + (f'<p style="color:#5b7180"><em>{kommentar}</em></p>' if kommentar else "")
            + (f'<p style="font-size:.85rem"><small>{kall_lankar}</small></p>' if kall_lankar else "")
            + "</div>")
    if not rader:
        return tom, data.get("senast_uppdaterad", "–")
    stamp = data.get("senast_uppdaterad")
    if not stamp:
        _t = date.today()
        stamp = f"{_t.day} {MAN[_t.month - 1]} {_t.year}"
    return "".join(rader), stamp


NYTT_AKTIV_HTML = nytt_lista(
    filtrera_nytt(["bad", "discgolf", "färja", "camping", "paddling", "fiske", "strand",
                   "friluft", "sommar", "vinter", "båt", "hjälmen"]),
    "🌊 <strong>Inget nytt just nu.</strong> När något händer vid vattnet och i naturen "
    "dyker det upp här.")

NYTT_FORETAG_HTML = nytt_lista(
    filtrera_nytt(["företag", "näringsliv", "butik", "etablering", "försäljning",
                   "ledig lokal", "näringsområde", "företagande", "handel"]),
    "🏢 <strong>Inget nytt i affär &amp; bolag ännu.</strong> Här publiceras aktuella "
    "nyheter om företagande i området.")

BESLUT_HTML, BESLUT_STAMP = load_beslut()
EVENEMANG_MINI_HTML = evenemang_mini()

_mån = date.today().month
if _mån in (12, 1, 2):
    SASON_TXT = "❄️ <strong>Säsong just nu: vinter</strong> – is och vintersport när förhållåndena tillåter."
elif _mån in (3, 4, 5):
    SASON_TXT = "🌱 <strong>Säsong just nu: vår</strong> – vandring, fiske och förberedelser inför säsongen."
elif _mån in (6, 7, 8):
    SASON_TXT = "☀️ <strong>Säsong just nu: sommar</strong> – badsäsong, paddling och discgolf."
else:
    SASON_TXT = "🍂 <strong>Säsong just nu: höst</strong> – vandring, fiske och lugn vid vattnet."


def admin_status():
    """Beräknar systemstatus till den hemliga admin-sidan."""
    def _json(name):
        p = BASE / name
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}

    ev = _json("evenemang.json")
    ads = _json("kopsalj.json")
    logg_dir = BASE / "log"
    arkiv_dir = logg_dir / "arkiv"

    fel_rader = []
    p = logg_dir / "fel-samlad.log"
    if p.exists():
        fel_rader = [r for r in p.read_text(encoding="utf-8").splitlines() if r.strip()]

    idag = date.today().isoformat()
    dagens = []
    for niva in ("info", "varning", "fel"):
        f = logg_dir / f"{niva}-{idag}.log"
        n = 0
        if f.exists():
            n = len([r for r in f.read_text(encoding="utf-8").splitlines() if r.strip()])
        dagens.append(f"{niva}-{idag}.log ({n} rader)")

    # Loggrader visas bara via Apps Scripts skyddade API; bädda inte in privata rader i HTML-källan.
    senaste = "Logga in och hämta live-loggen för detaljer."

    if not fel_rader:
        fel_html = "<p>✅ Inga ej åtgärdade fel registrerade vid senaste bygget.</p>"
    else:
        fel_html = (f"<p>⚠️ {len(fel_rader)} ej åtgärdade fel registrerade vid senaste bygget. "
                    "Hämta de skyddade detaljerna med knappen för live-logg.</p>")

    return {
        "evenemang": len(ev.get("evenemang", [])),
        "annonser": len(ads.get("annonser", [])),
        "ev_arkiv": len(ev.get("arkiv", [])),
        "ad_arkiv": len(ads.get("arkiv", [])),
        "fel": len(fel_rader),
        "fel_html": fel_html,
        "arkiv_loggar": len(list(arkiv_dir.glob("*.log"))) if arkiv_dir.exists() else 0,
        "dagens": ", ".join(dagens),
        "senaste": html.escape(senaste),
    }


ADMIN = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">🔐 Endast för administratör</span>
    <h1>Administration</h1>
    <p class="lead">Besöksstatistik, systemstatus och loggöversikt för Hampetorp-sidan.</p>
  </div>
</header>

<section>
  <div class="wrap" style="max-width:860px">
    <div class="form-card" id="larm">
      <h2 style="margin-top:0">🔐 Administratörsinloggning</h2>
      <p style="color:#5b7180;font-size:.95rem;margin-top:4px">Sidan är inte länkad från webbplatsen. Använd ett unikt lösenord på minst 16 tecken och spara det i Bitwarden.</p>
      <div class="field" id="admin-url-row"><label for="admin-url">Apps Script-webbappens URL</label><input id="admin-url" type="url" placeholder="https://script.google.com/macros/s/…/exec" autocomplete="url"></div>
      <button class="btn-sub" id="admin-url-change" type="button" style="display:none;background:#5b7180">Ändra Apps Script-URL</button>
      <p style="font-size:.85rem;color:#5b7180">Adressen sparas i den här webbläsaren. Nästa gång loggar du normalt in med bara lösenordet.</p>
      <details style="margin:12px 0 18px;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:#f7fafb">
        <summary style="cursor:pointer;font-weight:700;color:var(--deep)">Steg-för-steg: aktivera självpublicering och Apps Script</summary>
        <p style="display:flex;gap:10px;flex-wrap:wrap">
          <a class="btn dark" href="https://script.google.com/home" target="_blank" rel="noopener">Öppna Google Apps Script</a>
          <a class="btn dark" href="https://github.com/Tokke2/Hampetorp/actions/workflows/apps-script-sync.yml" target="_blank" rel="noopener">Apps Script-synk i GitHub</a>
          <a class="btn dark" href="https://github.com/Tokke2/Hampetorp/settings/variables/actions" target="_blank" rel="noopener">Ställ in publiceringsadress</a>
        </p>
        <ol style="padding-left:22px">
          <li>Öppna länken <a href="https://script.google.com/home" target="_blank" rel="noopener">Google Apps Script</a> och välj projektet <strong>Hampetorp</strong> som redan är kopplat till adminpanelen. Skapa inte ett nytt projekt.</li>
          <li><strong>På projektöversikten som i skärmbilden:</strong> klicka på <code>&lt;&gt;</code>-ikonen i vänstermenyn för att öppna kodredigeraren. I funktionslistan ovanför koden väljer du <code>authorizePublicRequestExpiry</code> och klickar <strong>Kör</strong>. Första gången väljer du ditt Google-konto och godkänner behörighet för mejl, Drive och tidsstyrda körningar. Vänta på statusen <strong>Körningen har slutförts</strong>. Kontrollera sedan klockikonen <strong>Utlösare</strong> i vänstermenyn; där ska <code>expirePublicRequests</code> finnas med timvis körning. Syns inte funktionen i listan, kör Apps Script-synken i steg 3 och uppdatera redigeraren.</li>
          <li>Kontrollera att senaste koden är driftsatt. Om GitHub-synken är ansluten, öppna <a href="https://github.com/Tokke2/Hampetorp/actions/workflows/apps-script-sync.yml" target="_blank" rel="noopener">Apps Script-synken</a> och kör <strong>Run workflow</strong> på <code>main</code>. Den ska slutföras utan fel och uppdatera den befintliga webbappen.</li>
          <li>Kopiera webbappens URL som slutar med <code>/exec</code>. Klistra in samma URL i fältet <strong>Apps Script-webbappens URL</strong> ovan. Öppna därefter <a href="https://github.com/Tokke2/Hampetorp/settings/variables/actions" target="_blank" rel="noopener">GitHub → Actions Variables</a> och skapa <code>UPPROP_ENDPOINT</code> med adressen. Den är en publik webbadress, inte ett lösenord.</li>
          <li>Kör <a href="https://github.com/Tokke2/Hampetorp/actions/workflows/daily-robot.yml" target="_blank" rel="noopener">Daily site robot</a> från <code>main</code>. Vänta tills körningen visar lyckad byggning och publicering; då byggs sajten med Apps Script-adressen.</li>
          <li><strong>Verifiera:</strong> öppna Förfrågningar och Köp &amp; sälj. Varningen om oansluten tjänst ska vara borta och knapparna aktiva. Testa med kontaktuppgifter du själv kontrollerar. Telefonnumret visas offentligt för båda inläggstyperna; e-post är privat som standard men kan väljas att visas. Köp &amp; sälj skickar köparfrågor via formuläret. Båda tas bort efter sju dagar och ägaren får utgångsmejl.</li>
        </ol>
        <p style="font-size:.9rem;color:#5b7180;margin-bottom:0">Första installationen av adminlösenord kräver en <code>ADMIN_SETUP_KEY</code> i Apps Script → Projektinställningar → Skriptegenskaper; välj sedan <strong>Första besöket</strong> och skapa ett eget lösenord. Utskick till andra mottagare är fortsatt avstängda som standard.</p>
      </details>
      <div class="field"><label for="larm-kod">Lösenord</label><input id="larm-kod" type="password" autocomplete="current-password"></div>
      <button class="btn-sub" id="larm-knapp" type="button">Logga in</button>
      <button class="btn-sub" id="setup-toggle" type="button" style="background:#5b7180">Första besöket – skapa adminlösenord</button>
      <button class="btn-sub" id="reset-toggle" type="button" style="background:#5b7180">Glömt lösenord?</button>
      <div id="setup-fields" class="notice" style="display:none;margin-top:16px">
        <p>Första installationen kräver engångsnyckeln som webbplatsens ägare lägger in i Apps Script → Projektinställningar → Script Properties (`ADMIN_SETUP_KEY`).</p>
        <div class="field"><label for="setup-key">Engångsnyckel</label><input id="setup-key" type="password" autocomplete="off"></div>
        <div class="field"><label for="setup-email">Återställnings- och aviseringse-post</label><input id="setup-email" type="email" autocomplete="email"></div>
        <div class="field"><label for="setup-password">Nytt lösenord (minst 16 tecken)</label><input id="setup-password" type="password" autocomplete="new-password"></div>
        <div class="field"><label for="setup-confirm">Bekräfta lösenordet</label><input id="setup-confirm" type="password" autocomplete="new-password"></div>
        <button class="btn-sub" id="setup-submit" type="button">Skapa lösenord</button>
      </div>
      <div id="reset-fields" class="notice" style="display:none;margin-top:16px">
        <p>En slumpmässig engångskod skickas till den redan registrerade adminadressen och gäller i 15 minuter. Återställningsmejlet fungerar även när övriga externa utskick är pausade; det aktiverar inte utskick till andra mottagare.</p>
        <button class="btn-sub" id="reset-request" type="button">Skicka återställningskod</button>
        <div class="field" style="margin-top:12px"><label for="reset-code">Återställningskod</label><input id="reset-code" autocomplete="one-time-code"></div>
        <div class="field"><label for="reset-password">Nytt lösenord (minst 16 tecken)</label><input id="reset-password" type="password" autocomplete="new-password"></div>
        <div class="field"><label for="reset-confirm">Bekräfta lösenordet</label><input id="reset-confirm" type="password" autocomplete="new-password"></div>
        <button class="btn-sub" id="reset-submit" type="button">Återställ lösenord</button>
      </div>
      <div id="rotate-fields" class="notice" style="display:none;margin-top:16px">
        <strong>Lösenordet måste bytas</strong>
        <p>Av säkerhetsskäl krävs lösenordsbyte var 60:e dag (ungefär varannan månad) innan du kan fortsätta.</p>
        <div class="field"><label for="current-password">Nuvarande lösenord</label><input id="current-password" type="password" autocomplete="current-password"></div>
        <div class="field"><label for="new-password">Nytt lösenord (minst 16 tecken)</label><input id="new-password" type="password" autocomplete="new-password"></div>
        <div class="field"><label for="new-confirm">Bekräfta lösenordet</label><input id="new-confirm" type="password" autocomplete="new-password"></div>
        <button class="btn-sub" id="rotate-submit" type="button">Byt lösenord</button>
      </div>
      <div class="ok" id="larm-fel" role="status" aria-live="polite" style="display:none"></div>
    </div>

    <div id="admin-innehall" style="display:none">
      <div id="apps-script-update-warning" class="notice" role="status" style="display:none;border-left:4px solid #c0392b;background:#fff4e5">
        <strong>Apps Script behöver uppdateras</strong>
        <p>Adminpanelen använder en äldre eller okänd backend-version. Kör först <a href="https://github.com/Tokke2/Hampetorp/actions/workflows/apps-script-sync.yml" target="_blank" rel="noopener">Apps Script-synken</a> på <code>main</code>. Om synken inte är konfigurerad kan du manuellt uppdatera den befintliga Apps Script-driftsättningen med koden via länken nedan.</p>
        <p><a href="https://github.com/Tokke2/Hampetorp/blob/main/upprop-backend/UPPROP.gs" target="_blank" rel="noopener">Öppna aktuell UPPROP.gs-kod på GitHub</a></p>
      </div>
      <p><button class="btn-sub" id="admin-logout" type="button" style="background:#5b7180">⎋ Logga ut från adminpanelen</button></p>
      <div class="admin-tabs" role="tablist" aria-label="Adminpanelens flikar">
        <button class="admin-tab" id="admin-tab-overview" type="button" role="tab" aria-selected="true" aria-controls="admin-overview-panel" tabindex="0" data-admin-tab="overview">Översikt</button>
        <button class="admin-tab" id="admin-tab-logs" type="button" role="tab" aria-selected="false" aria-controls="admin-logs-panel" tabindex="-1" data-admin-tab="logs">Logg</button>
      </div>
      <div class="admin-tab-panel" id="admin-overview-panel" role="tabpanel" aria-labelledby="admin-tab-overview" data-admin-tab-panel="overview">
      <div class="sec-head"><span class="kicker">Besöksstatistik</span><h2>Besök på sidan</h2></div>
      <div class="facts">
        <div class="fact"><b id="bs-totalt">–</b><span>Totala visningar</span></div>
        <div class="fact"><b id="bs-dagar">–</b><span>Aktiva dagar</span></div>
        <div class="fact"><b id="bs-forsta">–</b><span>Första besök</span></div>
        <div class="fact"><b id="bs-senaste">–</b><span>Senaste besök</span></div>
      </div>
      <div id="bs-sidor" style="margin-top:18px"></div>
      <div class="notice">Statistiken samlas i din webbläsare (localStorage) – varje sidvisning räknas och visas per sida. I skarp drift kopplas den till en server för att fånga alla besökare.</div>

      <div class="sec-head" style="margin-top:36px"><span class="kicker">Systemstatus</span><h2>Just nu</h2></div>
      <div class="facts">
        <div class="fact"><b>{{ANTAL_EVENEMANG}}</b><span>Kommande evenemang</span></div>
        <div class="fact"><b>{{ANTAL_ANNONSER}}</b><span>Aktuella annonser</span></div>
        <div class="fact"><b>{{ARKIV_EVENEMANG}}</b><span>Evenemang i arkiv</span></div>
        <div class="fact"><b>{{ARKIV_ANNONSER}}</b><span>Annonser i arkiv</span></div>
        <div class="fact"><b>{{FEL_ANTAL}}</b><span>Ej åtgärdade fel</span></div>
          <div class="fact"><b>{{ARKIV_LOGGAR}}</b><span>Arkiverade loggar (7 dagar)</span></div>
      </div>
      <div class="sec-head" style="margin-top:36px"><span class="kicker">Server</span><h2>Google Apps Script (JavaScript)</h2></div>
      <div class="notice" style="margin-bottom:14px">
        <strong>Mejlläget: <span id="mail-mode-status">hämtar status…</span></strong>
        <p style="margin:8px 0">I testläge går endast testmejl till din registrerade adminadress. Skarpt läge aktiverar automatiska politikeruppdateringar vid 500 underskrifter och därefter var 500:e, samt press-tips vid angivna milstolpar. Inga manuella mejl till politikerna kan skickas; manuellt mejl är endast test till din registrerade adminadress.</p>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn-sub" type="button" id="mail-mode-test" style="background:#5b7180">Pausa utskick (testläge)</button>
          <button class="btn-sub" type="button" id="mail-mode-live" style="background:#b34b2d">Aktivera skarpa mejl</button>
        </div>
        <div id="mail-mode-message" role="status" aria-live="polite" style="margin-top:8px"></div>
      </div>
      <div class="notice">Allt backend körs i JavaScript hos Google – <strong>ingen Python-server
      behövs</strong>. Klistra in webb-appens URL efter att du har delat <code>upprop-backend/UPPROP.gs</code>
      (steg-för-steg i <code>upprop-backend/LÄS-MIG.md</code>). <strong>Skicka sedan ett testmail
      till dig själv</strong> och granska layouten innan du skickar skarpt.</div>
      <form class="kontakt-form" novalidate>
        <div class="form-row">
          <div class="field" style="grid-column:1/-1"><label for="server-url">Server-URL (slutar med /exec)</label>
          <input id="server-url" placeholder="https://script.google.com/macros/s/…/exec" autocomplete="off"></div>
        </div>
        <div class="form-row">
          <div class="field"><label for="server-testmail-till">Testmail till (registrerad admin)</label>
          <input id="server-testmail-till" type="email" placeholder="Fylls i automatiskt från adminadressen" autocomplete="email"></div>
          <div class="field"><label for="server-testmail-typ">Förhandsvisa det här mejlet</label>
          <select id="server-testmail-typ"><option value="politiker">Politikeruppdatering vid 500</option>
          <option value="na">NA-tipset vid 1 000 underskrifter</option>
          <option value="aftonbladet">Aftonbladet-tipset vid 2 500</option>
          <option value="expressen">Expressen-tipset vid 3 500</option>
          <option value="radio">P4 Örebro-tipset vid 5 000</option>
          <option value="tv4">TV4-tipset vid 10 000</option>
          <option value="svt">SVT-tipset vid 10 000</option></select></div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn-sub" type="button" id="server-koppla">🔌 Anslut &amp; testa</button>
          <button class="btn-sub" type="button" id="server-koppa" style="background:#5b7180">Frånkoppla</button>
          <button class="btn-sub" type="button" id="server-testmail" style="background:#0b4f6c">📧 Skicka vald förhandsvisning till mig</button>
        </div>
        <div class="ok" id="server-status" style="display:none"></div>
      </form>
      <p style="font-size:.85rem;color:#5b7180">Testmejl skickas via Google-kontot som äger
      Apps Script-projektet och får bara gå till din registrerade administratörsadress. Övriga mejl,
      inklusive automatiska politikeruppdateringar, press-tips och adminaviseringar, är pausade som standard. Växla till skarpt
      läge här först när du är nöjd; knappen går också att använda för att pausa igen.</p>

      <div class="sec-head" style="margin-top:36px"><span class="kicker">Nå ut</span><h2>Sociala medier</h2></div>
      <div class="notice">Koppla dina konton en gång – sedan skriver du ett inlägg här och det
      publiceras till <strong>alla kopplade kanaler samtidigt</strong>. Uppgifterna sparas lokalt
      på servern och lämnar aldrig maskinen.</div>
      <div id="social-kopplor"></div>
      <div id="social-testresultat"></div>
      <div class="form-row" style="margin-top:14px">
        <div class="field" style="grid-column:1/-1">
          <label for="social-text">Nytt inlägg</label>
          <textarea id="social-text" rows="4" placeholder="Vad vill du säga till världen?"
            style="width:100%;padding:10px 12px;border:1px solid #d7e0e5;border-radius:8px;font:inherit"></textarea>
        </div>
      </div>
      <div class="form-row">
        <div class="field"><label for="social-bild">Bild-URL (krävs för Instagram)</label>
        <input id="social-bild" placeholder="https://…/bild.jpg" autocomplete="off"></div>
        <div class="field" style="display:flex;align-items:flex-end">
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn-sub" type="button" id="social-skicka">📣 Publicera till alla kopplade</button>
            <button class="btn-sub" type="button" id="social-testa" style="background:#0b4f6c">🔌 Testa anslutningar</button>
          </div>
        </div>
      </div>
      <div class="ok" id="social-status" style="display:none"></div>
      </div>
      <div class="admin-tab-panel" id="admin-logs-panel" role="tabpanel" aria-labelledby="admin-tab-logs" data-admin-tab-panel="logs" hidden>
        <div class="sec-head"><span class="kicker">Systemlogg</span><h2>Driftlogg</h2></div>
        <p class="lead2">Översikten nedan är en ögonblicksbild från senaste sidbygget. Hämta de senaste skyddade driftloggarna här när loggtjänsten och GitHub-kopplingen har konfigurerats.</p>
        <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:14px 0">
          <button class="btn-sub" id="admin-hamta-live-loggar" type="button">↻ Hämta senaste driftloggen</button>
          <span id="admin-live-loggar-status" role="status" aria-live="polite" style="font-size:.9rem;color:#5b7180"></span>
        </div>
        <div id="admin-live-loggar" class="notice" role="log" aria-live="polite" style="white-space:pre-wrap">Klicka på ”Hämta senaste driftloggen” för att läsa från loggtjänsten.</div>
        <div class="notice blue" id="admin-loggoversikt" style="margin-top:18px">
          <strong>Dagens loggfiler (3, direkt i log/):</strong> {{DAGENS_LOGGAR}}<br>
          <strong>Senaste loggrad:</strong> <code>{{SENASTE_INFO}}</code>
        </div>
        <div class="sec-head" style="margin-top:30px"><span class="kicker">Fellogg</span><h2>Ej åtgärdade fel</h2></div>
        <div class="notice" id="admin-logg-fel">{{FEL_RADER}}</div>
        <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:14px 0">
          <button class="btn-sub" id="admin-kopiera-loggar" type="button">⧉ Kopiera all loggtext</button>
          <span id="admin-kopiera-loggar-status" role="status" aria-live="polite" style="font-size:.9rem;color:#5b7180"></span>
        </div>
        <p style="font-size:.9rem;color:#5b7180">Knappen kopierar hela loggöversikten och felloggen som visas här. Felen ligger i <code>log/fel-samlad.log</code> och rensas automatiskt när samma nyckel åter loggas som åtgärdad. Dagliga loggar finns i <code>log/</code> (info, varning, fel); arkivet i <code>log/arkiv/</code> behålls i 7 dagar.</p>
      </div>
    </div>
  </div>
</section>

<script>
(function(){
  var REQUIRED_BACKEND_VERSION='admin-robot-log-v21-email-opt-in-public';
  var ADMIN_TOKEN=sessionStorage.getItem('htp_admin_token')||'';
  var wrap=document.getElementById('larm'), inl=document.getElementById('admin-innehall');
  var adminUrl=document.getElementById('admin-url');
  var adminUrlRow=document.getElementById('admin-url-row');
  var savedAdminUrl=localStorage.getItem('htp_server_url')||'';
  adminUrl.value=savedAdminUrl;
  var adminTabs=Array.prototype.slice.call(document.querySelectorAll('[data-admin-tab]'));
  var adminPanels=Array.prototype.slice.call(document.querySelectorAll('[data-admin-tab-panel]'));
  function activateAdminTab(name,focus){
    adminTabs.forEach(function(tab){
      var active=tab.getAttribute('data-admin-tab')===name;
      tab.setAttribute('aria-selected',active?'true':'false');tab.tabIndex=active?0:-1;
      if(active&&focus)tab.focus();
    });
    adminPanels.forEach(function(panel){panel.hidden=panel.getAttribute('data-admin-tab-panel')!==name;});
  }
  adminTabs.forEach(function(tab,index){
    tab.addEventListener('click',function(){activateAdminTab(tab.getAttribute('data-admin-tab'),false);});
    tab.addEventListener('keydown',function(e){
      if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
        e.preventDefault();var next=(index+(e.key==='ArrowRight'?1:adminTabs.length-1))%adminTabs.length;
        activateAdminTab(adminTabs[next].getAttribute('data-admin-tab'),true);
      }
    });
  });
  if(savedAdminUrl){adminUrlRow.style.display='none';document.getElementById('admin-url-change').style.display='inline-block';}
  document.getElementById('admin-url-change').onclick=function(){
    adminUrlRow.style.display='block';this.style.display='none';adminUrl.focus();
  };
  function message(text,error){
    var box=document.getElementById('larm-fel');box.style.display='block';box.textContent=text;
    box.style.background=error?'#fde8e8':'#e8f2f7';
    box.style.borderColor=error?'#f5c2c2':'#b8d9e8';
    box.style.color=error?'#8a1f1f':'#063046';
  }
  function endpoint(){
    var url=(adminUrl.value||localStorage.getItem('htp_server_url')||'').trim();
    while(url.slice(-1)==='/')url=url.slice(0,-1);
    if(url.indexOf('https://script.google.com/macros/s/')!==0||url.slice(-5)!=='/exec')
      throw new Error('Ange en giltig Apps Script-URL som slutar med /exec.');
    localStorage.setItem('htp_server_url',url);
    adminUrl.value=url;adminUrlRow.style.display='none';document.getElementById('admin-url-change').style.display='inline-block';
    var serverUrlField=document.getElementById('server-url');if(serverUrlField)serverUrlField.value=url;
    return url;
  }
  function publicCall(action,data){
    var payload=Object.assign({action:action},data||{});
    return fetch(endpoint(),{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
      body:JSON.stringify(payload)}).then(function(r){return r.json();});
  }
  function render(){
    var s={totalt:0,sidor:{},dagar:[]};
    try{var r=localStorage.getItem('hampetorp_besok');if(r)s=JSON.parse(r)||s;}catch(e){}
    document.getElementById('bs-totalt').textContent=s.totalt||0;
    document.getElementById('bs-dagar').textContent=(s.dagar||[]).length;
    document.getElementById('bs-forsta').textContent=s.forsta?new Date(s.forsta).toLocaleString('sv-SE'):'–';
    document.getElementById('bs-senaste').textContent=s.senaste?new Date(s.senaste).toLocaleString('sv-SE'):'–';
    var box=document.getElementById('bs-sidor');box.innerHTML='';
    var h=document.createElement('h3');h.textContent='Visningar per sida';box.appendChild(h);
    var entries=Object.keys(s.sidor||{}).map(function(k){return [k,s.sidor[k]];});
    entries.sort(function(a,b){return b[1]-a[1];});
    if(!entries.length){var p=document.createElement('p');p.style.color='#5b7180';p.textContent='Inga besök registrerade ännu.';box.appendChild(p);return;}
    var ul=document.createElement('ul');ul.className='list';
    entries.forEach(function(e){var li=document.createElement('li');li.textContent=e[0]+' – '+e[1]+' visningar';ul.appendChild(li);});
    box.appendChild(ul);
  }
  function showAdmin(adminEmail){
    adminEmail=adminEmail||sessionStorage.getItem('htp_admin_email')||'';
    if(adminEmail)document.getElementById('server-testmail-till').value=adminEmail;
    if(adminEmail)sessionStorage.setItem('htp_admin_email',adminEmail);
    wrap.style.display='none';inl.style.display='block';
    render();hamtaServer();hamtaSocial();
  }
  function clearSession(){
    ADMIN_TOKEN='';sessionStorage.removeItem('htp_admin_token');sessionStorage.removeItem('htp_admin_email');
    inl.style.display='none';wrap.style.display='block';
    document.getElementById('rotate-fields').style.display='none';
    document.getElementById('current-password').value='';document.getElementById('new-password').value='';
  }
  document.getElementById('setup-toggle').onclick=function(){
    document.getElementById('setup-fields').style.display='block';
    document.getElementById('reset-fields').style.display='none';
  };
  document.getElementById('reset-toggle').onclick=function(){
    document.getElementById('reset-fields').style.display='block';
    document.getElementById('setup-fields').style.display='none';
  };
  document.getElementById('larm-knapp').onclick=function(){
    var password=document.getElementById('larm-kod').value;
    try{publicCall('admin-login',{password:password}).then(function(d){
      if(!d.ok){message(d.fel||'Inloggningen misslyckades.',true);return;}
      ADMIN_TOKEN=d.token;sessionStorage.setItem('htp_admin_token',ADMIN_TOKEN);
      if(d.email){
        document.getElementById('server-testmail-till').value=d.email;
        sessionStorage.setItem('htp_admin_email',d.email);
      }
      document.getElementById('larm-kod').value='';
      if(d.rotationRequired){
        document.getElementById('rotate-fields').style.display='block';
        document.getElementById('setup-fields').style.display='none';
        document.getElementById('reset-fields').style.display='none';
        message('Lösenordet är 60 dagar gammalt – byt det för att fortsätta.',false);return;
      }
      showAdmin(d.email);
    }).catch(function(e){message(e.message||'Kunde inte nå Apps Script.',true);});}
    catch(e){message(e.message,true);}
  };
  document.getElementById('larm-kod').onkeydown=function(e){if(e.key==='Enter')document.getElementById('larm-knapp').click();};
  document.getElementById('setup-submit').onclick=function(){
    if(document.getElementById('setup-password').value!==document.getElementById('setup-confirm').value){message('Lösenorden matchar inte.',true);return;}
    var d={setupKey:document.getElementById('setup-key').value,
      email:document.getElementById('setup-email').value.trim(),
      password:document.getElementById('setup-password').value};
    try{publicCall('admin-setup',d).then(function(r){
      if(r.ok){document.getElementById('setup-key').value='';document.getElementById('setup-password').value='';
        document.getElementById('setup-fields').style.display='none';message(r.noticeSent?'Adminlösenord skapat. Spara det i Bitwarden och logga sedan in. Avisering skickades.':(r.mailPaused?'Adminlösenord skapat och sparat. Inga mejl skickades eftersom utskick är pausade.':'Adminlösenord skapat, men mejlaviseringen misslyckades. Kontrollera Apps Script-mejlbehörigheten.'),!r.noticeSent&&!r.mailPaused);}
      else message(r.fel||'Kunde inte skapa lösenord.',true);
    }).catch(function(e){message(e.message||'Kunde inte nå Apps Script.',true);});}
    catch(e){message(e.message,true);}
  };
  document.getElementById('reset-request').onclick=function(){
    try{publicCall('admin-reset-request',{}).then(function(r){
      if(r.sent)message('Återställningskod skickad till den registrerade adressen. Koden gäller i 15 minuter.',false);
      else message('Ingen kod skickades. Vänta tio minuter om du nyss begärt en kod, eller kontrollera att adminadressen och Apps Script-mejlbehörigheten är konfigurerade.',true);
    }).catch(function(e){message(e.message||'Kunde inte skicka återställningsmejl.',true);});}
    catch(e){message(e.message,true);}
  };
  document.getElementById('reset-submit').onclick=function(){
    if(document.getElementById('reset-password').value!==document.getElementById('reset-confirm').value){message('Lösenorden matchar inte.',true);return;}
    try{publicCall('admin-reset-confirm',{code:document.getElementById('reset-code').value.trim(),
      newPassword:document.getElementById('reset-password').value}).then(function(r){
      if(r.ok){document.getElementById('reset-code').value='';document.getElementById('reset-password').value='';
        message(r.noticeSent?'Lösenordet är återställt och säkerhetsavisering skickad till adminadressen. Logga in igen.':'Lösenordet är återställt, men säkerhetsaviseringen misslyckades. Kontrollera Apps Script-mejlbehörigheten.',!r.noticeSent);}
      else message(r.fel||'Återställningen misslyckades.',true);
    }).catch(function(e){message(e.message||'Kunde inte nå Apps Script.',true);});}
    catch(e){message(e.message,true);}
  };
  document.getElementById('rotate-submit').onclick=function(){
    if(document.getElementById('new-password').value!==document.getElementById('new-confirm').value){message('Lösenorden matchar inte.',true);return;}
    try{api('/api/admin-change-password',{currentPassword:document.getElementById('current-password').value,
      newPassword:document.getElementById('new-password').value}).then(function(r){
      if(r.ok){document.getElementById('current-password').value='';document.getElementById('new-password').value='';
        clearSession();message(r.noticeSent?'Lösenordet är bytt och mejlaviseringen skickades. Logga in igen.':(r.mailPaused?'Lösenordet är bytt. Inga mejl skickades eftersom utskick är pausade. Logga in igen.':'Lösenordet är bytt, men mejlaviseringen misslyckades. Kontrollera Apps Script-behörigheten.'),!r.noticeSent&&!r.mailPaused);}
      else message(r.fel||'Kunde inte byta lösenord.',true);
    }).catch(function(e){message(e.message||'Kunde inte nå Apps Script.',true);});}
    catch(e){message(e.message,true);}
  };
  document.getElementById('admin-logout').onclick=function(){
    try{api('/api/admin-logout',{}).catch(function(){});}catch(e){}
    clearSession();
  };
  function kopieraLoggtextFallback(text){
    var f=document.createElement('textarea');f.value=text;f.setAttribute('readonly','');
    f.style.position='fixed';f.style.left='-9999px';f.style.top='0';document.body.appendChild(f);
    f.focus();f.select();var ok=false;
    try{ok=document.execCommand('copy');}catch(e){}
    document.body.removeChild(f);return ok;
  }
  document.getElementById('admin-kopiera-loggar').onclick=function(){
    var status=document.getElementById('admin-kopiera-loggar-status');
    var overview=document.getElementById('admin-loggoversikt');
    var errors=document.getElementById('admin-logg-fel');
    var live=document.getElementById('admin-live-loggar');
    var text='HAMPETORP – LOGGÖVERSIKT\\n'+(overview?overview.innerText||overview.textContent:'')+
      '\\n\\nEJ ÅTGÄRDADE FEL\\n'+(errors?errors.innerText||errors.textContent:'')+
      '\\n\\nLIVE-LOGG\\n'+(live?live.innerText||live.textContent:'');
    function done(ok){status.textContent=ok?'Loggtext kopierad – klistra in den där du felsöker.':'Kunde inte kopiera automatiskt. Markera loggtexten och kopiera manuellt.';}
    if(navigator.clipboard&&window.isSecureContext){
      navigator.clipboard.writeText(text).then(function(){done(true);}).catch(function(){done(kopieraLoggtextFallback(text));});
    }else done(kopieraLoggtextFallback(text));
  };
  document.getElementById('admin-hamta-live-loggar').onclick=function(){
    var status=document.getElementById('admin-live-loggar-status');
    var output=document.getElementById('admin-live-loggar');
    status.textContent='Hämtar från Apps Script…';
    api('/api/admin-robot-logs',{}).then(function(d){
      if(!d.ok){status.textContent=d.fel||'Loggen kunde inte hämtas.';return;}
      var lines=['Senast mottagen: '+(d.updatedAt?new Date(d.updatedAt).toLocaleString('sv-SE'):'inte ännu'),''];
      (d.entries||[]).forEach(function(entry){
        lines.push('['+(entry.timestamp||'okänd tid')+'] ['+(entry.level||'info').toUpperCase()+'] '+(entry.text||''));
      });
      output.textContent=lines.join('\\n');
      status.textContent=(d.entries||[]).length?'Live-logg uppdaterad.':'Inga nya loggrader har kommit in ännu.';
    }).catch(function(){
      status.textContent='Kunde inte nå Apps Script. Kontrollera URL, nyckel och att loggtjänsten är driftsatt.';
    });
  };
  if(ADMIN_TOKEN){
    try{api('/api/hamta',{}).then(function(d){
      if(d.ok)showAdmin(d.email);else clearSession();
    }).catch(clearSession);}catch(e){clearSession();}
  }

  /* ---- Serveranslutning (Google Apps Script) & testmail ---- */
  function serverStatus(txt,fel){
    var d=document.getElementById('server-status');
    d.style.display='block'; d.textContent=txt;
    if(fel){d.style.background='#fde8e8';d.style.borderColor='#f5c2c2';d.style.color='#8a1f1f';}
    else{d.style.background='';d.style.borderColor='';d.style.color='';}
  }
  function api(vag,data){
    var payload=Object.assign({token:ADMIN_TOKEN},data||{});
    var url=localStorage.getItem('htp_server_url')||'';
    var req;
    if(url){
      payload.action=vag.replace('/api/','');
      req=fetch(url,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
        body:JSON.stringify(payload)}).then(function(r){return r.json();});
    }else{
      req=fetch(vag,{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload)}).then(function(r){
          if(!r.ok)throw new Error('ej tillgänglig');
          return r.json();
        });
    }
    return req.then(function(d){
      if(!d.ok&&d.fel==='fel kod'&&vag!='/api/admin-change-password'){
        clearSession();message('Sessionen har gått ut eller lösenordsbyte krävs. Logga in igen.',true);
      }
      return d;
    });
  }
  function mailModeMessage(txt,fel){
    var el=document.getElementById('mail-mode-message');el.textContent=txt;
    el.style.color=fel?'#8a1f1f':'#245b35';
  }
  function showMailMode(enabled){
    document.getElementById('mail-mode-status').textContent=enabled?'SKARPT – mejl till andra är aktiva':'TEST – endast testmejl till admin';
    document.getElementById('mail-mode-status').style.color=enabled?'#b34b2d':'#245b35';
  }
  function hamtaMailMode(){
    api('/api/admin-mail-mode',{}).then(function(d){
      if(!d.ok)throw new Error(d.fel||'kunde inte läsa mejlläget');
      showMailMode(!!d.externalEnabled);
    }).catch(function(){
      document.getElementById('mail-mode-status').textContent='okänt – uppdatera Apps Script-koden';
      mailModeMessage('Mejllägesknappen kräver den senaste UPPROP.gs-versionen och en ny driftsättning.',true);
    });
  }
  function checkBackendVersion(version){
    document.getElementById('apps-script-update-warning').style.display=
      version===REQUIRED_BACKEND_VERSION?'none':'block';
  }
  function hamtaServer(){
    var url=localStorage.getItem('htp_server_url')||'';
    if(!url){serverStatus('Ingen server ansluten – klistra in din Apps Script-URL och klicka Anslut.',true);return;}
    api('/api/hamta',{}).then(function(d){
      if(d.ok){
        if(d.email){document.getElementById('server-testmail-till').value=d.email;sessionStorage.setItem('htp_admin_email',d.email);}
        checkBackendVersion(d.version);serverStatus('✓ Ansluten till Google ('+(d.info||'')+') – testmail och sociala medier är aktiva.',false);hamtaMailMode();
      }
      else serverStatus('Fel: '+(d.fel||'okänt'),true);
    }).catch(function(){serverStatus('Kunde inte nå servern – kontrollera URL:en.',true);});
  }
  document.getElementById('server-koppla').addEventListener('click',function(){
    var url=document.getElementById('server-url').value.trim();
    while(url.slice(-1)==='/')url=url.slice(0,-1);
    if(url.indexOf('https://script.google.com/macros/s/')!==0||url.slice(-5)!=='/exec'){
      serverStatus('URL:en ska börja med https://script.google.com/macros/s/ … och sluta med /exec',true);return;
    }
    localStorage.setItem('htp_server_url',url);
    serverStatus('✓ Sparad. Ansluter…',false);
    hamtaServer();
  });
  document.getElementById('server-koppa').addEventListener('click',function(){
    localStorage.removeItem('htp_server_url');
    document.getElementById('server-url').value='';
    serverStatus('Frånkopplad – adminpanelen använder lokal server om den körs, annars inget.',false);
  });
  document.getElementById('server-testmail').addEventListener('click',function(){
    var till=document.getElementById('server-testmail-till').value.trim();
    var typ=document.getElementById('server-testmail-typ').value;
    if(!till||till.indexOf('@')<1){serverStatus('Ange din e-post först – testet går till din registrerade adminadress.',true);return;}
    serverStatus('Skickar förhandsvisning via Google…',false);
    api('/api/testmail',{till:till,typ:typ}).then(function(d){
      if(d.ok)serverStatus('✓ Förhandsvisningen skickad till '+till+' – samma mejlmall och innehåll som skarpt utskick (ämnet märks TEST).',false);
      else serverStatus('Fel: '+(d.fel||'okänt'),true);
    }).catch(function(){serverStatus('Kunde inte skicka – servern svarar inte.',true);});
  });
  document.getElementById('mail-mode-test').addEventListener('click',function(){
    api('/api/admin-set-mail-mode',{enabled:false}).then(function(d){
      if(!d.ok)throw new Error(d.fel||'kunde inte pausa');
      showMailMode(false);mailModeMessage('Testläge aktivt. Endast testmejl till din adminadress tillåts.',false);
    }).catch(function(e){mailModeMessage(e.message||'Kunde inte ändra mejlläget.',true);});
  });
  document.getElementById('mail-mode-live').addEventListener('click',function(){
    if(!confirm('Aktivera skarpa mejl? Då skickas politikeruppdateringar vid 500 underskrifter och därefter var 500:e, press-tips till NA, Aftonbladet, Expressen, P4 Örebro, TV4 och SVT vid respektive milstolpe, samt adminaviseringar.'))return;
    api('/api/admin-set-mail-mode',{enabled:true}).then(function(d){
      if(!d.ok)throw new Error(d.fel||'kunde inte aktivera');
      showMailMode(true);mailModeMessage('Skarpt läge aktiverat. Utskick kan nu gå till externa mottagare.',false);
    }).catch(function(e){mailModeMessage(e.message||'Kunde inte ändra mejlläget.',true);});
  });
  (function(){
    var u=localStorage.getItem('htp_server_url')||'';
    if(u){document.getElementById('server-url').value=u;hamtaServer();}
  })();

  /* ---- Sociala medier ---- */
  var KANALER={
    bluesky:{namn:'Bluesky',falt:[['anvandare','Användare (t.ex. ditt.bsky.social)'],['losen','App-lösenord']]},
    mastodon:{namn:'Mastodon',falt:[['instance','Instans (https://mastodon.social)'],['token','Access-token']]},
    facebook:{namn:'Facebook',falt:[['sid_id','Sida-ID'],['token','Sidans access-token']]},
    instagram:{namn:'Instagram',falt:[['konto_id','Instagram-konto-ID'],['token','Facebook-token']]},
    x:{namn:'X (Twitter)',falt:[['bearer','Bearer-token (kräver betalt X-API)']]}
  };
  function socialStatus(txt,fel){
    var d=document.getElementById('social-status');
    d.style.display='block'; d.textContent=txt;
    if(fel){d.style.background='#fde8e8';d.style.borderColor='#f5c2c2';d.style.color='#8a1f1f';}
    else{d.style.background='';d.style.borderColor='';d.style.color='';}
  }
  function hamtaSocial(){
    api('/api/social-status',{}).then(function(d){
      if(d.ok)renderSocial(d.kanaler);
    }).catch(function(){});
  }
  function renderSocial(kanaler){
    var ut=document.getElementById('social-kopplor');
    ut.innerHTML='';
    Object.keys(KANALER).forEach(function(k){
      var info=kanaler[k]||{kopplad:false,falt:[]};
      var div=document.createElement('div');
      div.className='notice';
      div.style.marginTop='12px';
      var faltHtml=(info.falt||[]).map(function(f){
        return '<div class="field"><label for="soc-'+k+'-'+f.id+'">'+f.etikett+'</label>'+
               '<input id="soc-'+k+'-'+f.id+'" data-kanal="'+k+'" data-falt="'+f.id+'" autocomplete="off" value="'+
               String(f.varde||'').replace(/"/g,'&quot;')+'"></div>';
      }).join('');
      div.innerHTML='<div style="display:flex;justify-content:space-between;align-items:center;gap:10px">'+
        '<strong>'+KANALER[k].namn+'</strong>'+
        '<span style="font-size:.8rem;font-weight:800;color:'+(info.kopplad?'#1e7d54':'#8aa0ad')+'">'+
        (info.kopplad?'● KOPLAD':'○ inte kopplad')+'</span></div>'+
        '<div class="form-row" style="margin-top:8px">'+faltHtml+'</div>'+
        '<div style="display:flex;gap:8px;margin-top:10px">'+
        '<button class="btn-sub" type="button" data-koppla="'+k+'">💾 Koppla</button>'+
        (info.kopplad?'<button class="btn-sub" type="button" data-koppa="'+k+'" style="background:#8a1f1f">Ta bort</button>':'')+
        '</div>';
      ut.appendChild(div);
    });
  }
  function visaSocialResultat(res){
    document.getElementById('social-testresultat').innerHTML=(res||[]).map(function(r){
      return '<div class="notice" style="margin-top:8px;border-left:4px solid '+(r.ok?'#1e7d54':'#c0392b')+'">'+
        '<strong>'+r.namn+'</strong> – '+(r.ok?'✓ ':'✗ ')+r.fel+'</div>';
    }).join('');
  }
  document.getElementById('social-kopplor').addEventListener('click',function(e){
    var b=e.target.closest('button'); if(!b)return;
    var k=b.getAttribute('data-koppla')||b.getAttribute('data-koppa'); if(!k)return;
    if(b.getAttribute('data-koppa')){
      api('/api/social-koppla',{kanal:k,uppgifter:{}}).then(function(){
        hamtaSocial();socialStatus('✓ '+KANALER[k].namn+' bortkopplad.',false);
      }).catch(function(){socialStatus('Servern svarar inte.',true);});
      return;
    }
    var upg={};
    document.querySelectorAll('#social-kopplor input[data-kanal="'+k+'"]').forEach(function(i){
      upg[i.getAttribute('data-falt')]=i.value;
    });
    api('/api/social-koppla',{kanal:k,uppgifter:upg}).then(function(d){
      if(d.ok){socialStatus('✓ '+KANALER[k].namn+' sparad.',false);hamtaSocial();}
      else socialStatus('Fel: '+(d.fel||'okänt'),true);
    }).catch(function(){socialStatus('Kunde inte spara – servern svarar inte.',true);});
  });
  document.getElementById('social-testa').addEventListener('click',function(){
    socialStatus('Testar anslutningar…',false);
    api('/api/social-testa',{}).then(function(d){
      if(!d.ok){socialStatus('Fel: '+(d.fel||'okänt'),true);return;}
      visaSocialResultat(d.resultat);
      socialStatus('Klar – resultaten syns ovanför.',false);
    }).catch(function(){socialStatus('Servern svarar inte.',true);});
  });
  document.getElementById('social-skicka').addEventListener('click',function(){
    var text=document.getElementById('social-text').value.trim();
    if(!text){socialStatus('Skriv ett inlägg först.',true);return;}
    socialStatus('Publicerar…',false);
    api('/api/social-publicera',{text:text,bild:document.getElementById('social-bild').value.trim()}).then(function(d){
      if(!d.ok){socialStatus('Fel: '+(d.fel||'okänt'),true);return;}
      visaSocialResultat(d.resultat);
      var okN=d.resultat.filter(function(r){return r.ok;}).length;
      socialStatus(okN?('✓ Publicerat till '+okN+' kanal(er).'):'Inget publicerat – se felen.',okN===0);
      if(okN)document.getElementById('social-text').value='';
    }).catch(function(){socialStatus('Servern svarar inte.',true);});
  });
})();
</script>
"""

DOMÄN = "https://tokke2.github.io/Hampetorp"
# Publik Apps Script-webbappens /exec-URL, injiceras som Actions-variabel.
UPPROP_ENDPOINT = os.environ.get("UPPROP_ENDPOINT", "").strip()
if UPPROP_ENDPOINT and not re.fullmatch(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", UPPROP_ENDPOINT):
    raise ValueError("UPPROP_ENDPOINT must be an Apps Script /exec URL")


def build(slug: str, title: str, desc: str, body: str, hero_uri: str,
          robots: str = "index, follow", extra_ld: str = "") -> None:
    nav_html = "".join(
        f'<li><a href="{s}"' + (' class="active"' if s == slug else "") + f">{label}</a></li>"
        for s, label in NAV
    )
    css = BASE_CSS + '\n.hero{background-image:linear-gradient(105deg,rgba(6,48,70,.86),rgba(6,48,70,.38)),url("' + hero_uri + '");}\n'
    html = (
        TEMPLATE.replace("{{TITLE}}", title)
        .replace("{{DESC}}", desc)
        .replace("{{CSS}}", css)
        .replace("{{NAV}}", nav_html)
        .replace("{{BODY}}", body)
        .replace("{{ROBOTS}}", robots)
        .replace("{{CANONICAL}}", f"{DOMÄN}/{slug}")
        .replace("{{EXTRA_LD}}", extra_ld)
        .replace("{{EVENEMANG_RADER}}", EVENTS_HTML)
        .replace("{{SENAST}}", STAMP)
        .replace("{{ADS_RADER}}", ADS_HTML)
        .replace("{{ADS_STAMP}}", ADS_STAMP)
        .replace("{{NYTT_RADER}}", NYTT_HTML)
        .replace("{{NYTT_STAMP}}", NYTT_STAMP)
        .replace("{{NYTT_AKTIV}}", NYTT_AKTIV_HTML)
        .replace("{{NYTT_FORETAG}}", NYTT_FORETAG_HTML)
        .replace("{{EVENEMANG_MINI}}", EVENEMANG_MINI_HTML)
        .replace("{{SASON}}", SASON_TXT)
        .replace("{{BESLUT_RADER}}", BESLUT_HTML)
        .replace("{{BESLUT_STAMP}}", BESLUT_STAMP)
        .replace("{{JS}}", JS.replace("{{UPPROP_ENDPOINT}}", json.dumps(UPPROP_ENDPOINT)))
    )
    if "/" in slug:
        # undersida (t.ex. 7bw-admin/bw-admin.html) – gör alla interna länkar relativa
        html = re.sub(r'href="(?!https?:|data:|#)([^"]+)"', r'href="../\1"', html)
    (BASE / slug).parent.mkdir(parents=True, exist_ok=True)
    (BASE / slug).write_text(html, encoding="utf-8")
    print(f"skrev {slug} ({len(html)//1024} kB)")


# ================================================================ SIDOR

INDEX = """
<header class="hero">
  <div class="wrap">
    <span class="kicker">Örebro kommun · Närke</span>
    <h1>Hampetorp vid Hjälmen</h1>
    <p class="lead">Bad, båtliv och fritidsby – en levande tätort vid Hjälmarens södra strand. Här hittar du vad du kan göra, vad som händer, var du kan handla och hur du tar kontakt med företag, föreningar och grannar.</p>
    <a class="btn" href="aktiviteter.html">Upptäck vad som finns att göra</a>
    <a class="btn ghost" href="annonser.html">Erbjudanden &amp; eftersökningar</a>
  </div>
</header>

<section class="holiday-greeting" id="holiday-greeting" hidden aria-live="polite">
  <div class="wrap">
    <div class="holiday-card">
      <div class="holiday-copy">
        <span class="kicker">En hälsning från Hampetorp</span>
        <h2 id="holiday-title">Glad storhelg!</h2>
        <p>Vi önskar alla boende, besökare och vänner en fin helg.</p>
      </div>
    </div>
  </div>
</section>
<script>
(function(){
  var now=new Date(), y=now.getFullYear(), m=now.getMonth(), d=now.getDate();
  function key(date){return date.getFullYear()*10000+(date.getMonth()+1)*100+date.getDate();}
  function todayKey(){return y*10000+(m+1)*100+d;}
  function inRange(start,end){return todayKey()>=key(start)&&todayKey()<=key(end);}
  function easterSunday(year){
    var a=year%19,b=Math.floor(year/100),c=year%100,dd=Math.floor(b/4),e=b%4;
    var f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),h=(19*a+b-dd-g+15)%30;
    var i=Math.floor(c/4),k=c%4,l=(32+2*e+2*i-h-k)%7,mm=Math.floor((a+11*h+22*l)/451);
    var month=Math.floor((h+l-7*mm+114)/31)-1,day=(h+l-7*mm+114)%31+1;
    return new Date(year,month,day);
  }
  function shift(date,days){return new Date(date.getFullYear(),date.getMonth(),date.getDate()+days);}
  var easter=easterSunday(y), greeting='';
  if(inRange(new Date(y,11,27),new Date(y+1,0,2))||(m===0&&d<=2)) greeting='Gott nytt år!';
  else if(inRange(new Date(y,11,13),new Date(y,11,26))) greeting='God jul!';
  else if(inRange(shift(easter,-7),shift(easter,1))) greeting='Glad påsk!';
  else {
    var midsummer=new Date(y,5,19);
    midsummer.setDate(midsummer.getDate()+(5-midsummer.getDay()+7)%7);
    if(inRange(shift(midsummer,-6),shift(midsummer,2))) greeting='Glad midsommar!';
  }
  if(greeting){
    document.getElementById('holiday-title').textContent=greeting;
    document.getElementById('holiday-greeting').hidden=false;
  }
})();
</script>

<section>
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Om platsen</span>
      <h2>Där Hjälmen möter Närke</h2>
      <p class="lead2">Hampetorp är en tätort i sydöstra Örebro kommun, vid riksväg 52 cirka en mil öster om Odensbacken. Här ligger badplats, fritidsby med camping, småbåtshamn och färja till Vinön – och ett aktivt föreningsliv i Hampetorps Föreningsgård.</p>
      <p>Här möts boende, företagare och besökare runt strand, hamn och fritidsby – allt inom promenadavstånd.</p>
    </div>
    <div class="facts">
      <div class="fact"><b>{{COORD_VALUE}}</b><span>Kartpunkt i Hampetorp</span><small class="fact-source"><a href="https://www.orebro.se/kultur--fritid/fritid--aktiviteter/badplatser/hampetorp.html" target="_blank" rel="noopener">Källa: Örebro kommun</a> · kontrollerad {{COORD_CHECKED}}</small></div>
      <div class="fact"><b>{{AREA_VALUE}}</b><span>Hjälmarens medelarea</span><small class="fact-source"><a href="https://www.smhi.se/kunskapsbanken/hydrologi/de-stora-sjoarna/fakta-om-hjalmaren" target="_blank" rel="noopener">Källa: SMHI</a> · kontrollerad {{AREA_CHECKED}}</small></div>
      <div class="fact"><b>{{FERRY_LENGTH}}</b><span>Vinöleden · {{FERRY_DURATION}}</span><small class="fact-source"><a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Källa: Trafikverket</a> · kontrollerad {{FERRY_CHECKED}}</small></div>
    </div>
    <p class="fact-sources">Folkmängds- och arealuppgifter för tätorten utelämnas tills Hampetorp-raden är verifierad. <a href="https://www.openstreetmap.org/?mlat=59.1449&amp;mlon=15.6641#map=16/59.1449/15.6641" target="_blank" rel="noopener">Visa kartpunkten i OpenStreetMap</a>. <a href="forfragan.html?typ=faktarattelse#formular">Föreslå rättelse av en uppgift</a>.</p>
    <div class="notice blue" style="margin-top:18px"><strong>Ska du resa med Vinöleden?</strong> Tidtabell och trafikläge kan ändras. Kontrollera <a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">aktuell tidtabell hos Trafikverket</a> och <a href="https://www.trafikverket.se/trafikinformation/vag/?map_x=539467.02&amp;map_y=6558453.88&amp;map_z=8&amp;map_l=100001000000000" target="_blank" rel="noopener">trafikläget före avresa</a>. Sidan visar inte liveavgångar.</div>
  </div>
</section>

<section>
  <div class="wrap">
    <div class="sec-head"><span class="kicker">Bilder från bygden</span><h2>Hampetorp vid Hjälmaren</h2><p class="lead2">Några glimtar från hamnen, banan och sommarens mötesplatser.</p></div>
    <div class="gallery">
      <figure><img src="images/hamn.jpg" alt="Småbåtshamnen i Hampetorp med båtar vid Hjälmarens strand" loading="lazy"><figcaption>Småbåtshamnen vid Hjälmaren.</figcaption></figure>
      <figure><img src="images/discgolf.jpg" alt="Discgolfkorg och bana bland träd i Hampetorp" loading="lazy"><figcaption>Discgolfbanan i grönskan.</figcaption></figure>
      <figure><img src="images/uteservering.jpg" alt="Uteservering i Hampetorp under sommarkvällen" loading="lazy"><figcaption>Sommarkväll vid serveringen.</figcaption></figure>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Här hittar du</span>
      <h2>Sidorna i översikten</h2>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🏖️</span><h3>Aktiviteter</h3><p>Badplats, discgolf, campingaktiviteter, paddling, fiske och natur – året runt.</p><a class="more" href="aktiviteter.html">Läs mer →</a></div>
      <div class="card"><span class="ico">🎉</span><h3>Evenemang</h3><p>Kalender för allt som händer i Hampetorp med omnejd – tillställningar, möten och höjdpunkter.</p><a class="more" href="evenemang.html">Se kalendern →</a></div>
      <div class="card"><span class="ico">🏢</span><h3>Affär &amp; bolag</h3><p>Företagskatalog, lediga lokaler, fastigheter och så etablerar du verksamhet här.</p><a class="more" href="foretag.html">Till katalogen →</a></div>
      <div class="card"><span class="ico">🤝</span><h3>Förfrågningar</h3><p>Samåkning, förmedling, affär, bolag och fastighet – skicka in en förfrågan.</p><a class="more" href="forfragan.html">Gör en förfrågan →</a></div>
      <div class="card"><span class="ico">🛍️</span><h3>Köp &amp; sälj</h3><p>Varor mellan privatpersoner – bostäder, fordon, båtar, möbler och prylar.</p><a class="more" href="kopsalj.html">Till marknadsplatsen →</a></div>
      <div class="card"><span class="ico">📋</span><h3>Annonstavla</h3><p>Erbjudanden och eftersökningar från boende, företag och föreningar.</p><a class="more" href="annonser.html">Se tavlan →</a></div>
      <div class="card"><span class="ico">🧰</span><h3>Tjänster &amp; tips</h3><p>Privattips om snickare, bygg, VVS, el och andra tjänster i byn.</p><a class="more" href="tjanster.html">Se tipsen →</a></div>
      <div class="card"><span class="ico">📍</span><h3>Hitta hit</h3><p>Vägbeskrivning, transport, färja, kontakter och länkar till aktuella uppgifter.</p><a class="more" href="kontakt.html">Hitta hit →</a></div>
      <div class="card"><span class="ico">📣</span><h3>Upprop till kommunen</h3><p>Satsa på landsorten – inte på konst ingen frågar efter. Läs och stöd uppropet till Örebro kommun.</p><a class="more" href="upprop.html">Läs uppropet →</a></div>
    </div>
  </div>
</section>

<section>
  <div class="wrap">
    <div class="sec-head">
      <h2>Nytt från Hampetorp &amp; omnejd</h2>
    </div>
    <p class="lead">Här samlas aktuella nyheter och händelser från källor i Örebroregionen – med de senaste träffarna om byn, Hjälmen och omnejden.</p>
    {{NYTT_RADER}}
    <p style="font-size:.85rem;color:#8aa0ad">Senast kontrollerat: {{NYTT_STAMP}} · Varje artikel länkar till sin källa (öppnas i ny flik).</p>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Kalender</span>
      <h2>Kommande evenemang</h2>
    </div>
    {{EVENEMANG_MINI}}
  </div>
</section>

<section class="sand">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Höjdpunkter</span>
      <h2>Tre skäl att besöka Hampetorp</h2>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🏖️</span><h3>Badplats vid Hjälmen</h3><p>Sandstrand med bryggor, grillplatser och beachvolleyboll vid Hjälmarens södra strand.</p><a class="more" href="aktiviteter.html">Mer om badplatsen →</a></div>
      <div class="card"><span class="ico">⚓</span><h3>Hamn &amp; färja</h3><p>Gästhamn med bojplats och färja till Vinön – bas för båtliv och utflykter på Sveriges fjärde största sjö.</p><a class="more" href="aktiviteter.html">Mer om vattnet →</a></div>
      <div class="card"><span class="ico">🥏</span><h3>Aktiviteter för alla</h3><p>Discgolf, minigolf, lekpark, camping och natur året runt i en levande fritidsby.</p><a class="more" href="aktiviteter.html">Se alla aktiviteter →</a></div>
    </div>
  </div>
</section>
"""

AKTIVITETER = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Upplevelser</span>
    <h1>Vad som finns att göra</h1>
    <p class="lead">Från sandstrand och discgolf till paddling, fiske och färjeliv – här är allt du kan göra i och runt Hampetorp.</p>
    <a class="btn" href="evenemang.html">Se kommande evenemang</a>
  </div>
</header>

<section>
  <div class="wrap grid2">
    <div>
      <span class="kicker">Badplatsen</span>
      <h2>Sandstrand vid Hjälmaren</h2>
      <p class="lead2">Badplatsen ligger vid södra Hjälmarstranden, nära fritidsbyn och båthamnen, med sandstrand och långgrunt vatten.</p>
      <ul class="list">
        <li>Sandstrand, bryggor och stora gräsytor</li>
        <li>Grillplatser och beachvolleybollplan</li>
        <li>Örebro kommun uppger att badplatsen är tillgänglighetsanpassad med badramp. Se tillgänglighetsavsnittet nedan för avgränsning och källa.</li>
        <li>Hampetorp är EU-bad; provsvar och klassificering kan variera mellan säsonger – kontrollera aktuella uppgifter hos Havs- och vattenmyndigheten.</li>
        <li>Badsäsong cirka 21 juni – 15 augusti med provtagning under säsongen</li>
      </ul>
      <a class="btn dark" href="https://www.naturkartan.se/sv/orebro-lan/hampetorp" target="_blank" rel="noopener">Se på Naturkartan</a>
    </div>
    <figure>
      <img src="__DISCGOLF__" alt="Discgolfkorg på gräs vid sjön i Hampetorp">
      <figcaption>Discgolfbanan med 9 hål ligger i fritidsbyns grönyta – gratis att spela.</figcaption>
    </figure>
  </div>
</section>

<section class="tint" id="tillganglighet">
  <div class="wrap grid2">
    <div>
      <span class="kicker">Planera besöket</span>
      <h2>Tillgänglighet vid badplatsen</h2>
      <p>{{ACCESSIBILITY_SUMMARY}}</p>
      <p>Uppgifterna beskriver vad kommunen listar; de innebär inte att varje gångväg, toalett eller serviceyta är tillgänglighetsanpassad. Kontakta kommunen inför besöket om du behöver särskilda mått eller aktuell status.</p>
      <p class="fact-source">Örebro kommuns sida om badplatsen, kontrollerad {{ACCESSIBILITY_CHECKED}}.</p>
      <a class="btn dark" href="https://www.orebro.se/kultur--fritid/fritid--aktiviteter/badplatser/hampetorp.html" target="_blank" rel="noopener">Tillgänglighet och badplats hos Örebro kommun</a>
    </div>
    <div class="notice blue">
      <h3>Badvatten och provsvar</h3>
      <p>{{BATH_WATER_SUMMARY}}. Resultat och klassificering kan ändras mellan säsonger; kontrollera källan före bad.</p>
      <p class="fact-source">Havs- och vattenmyndigheten, källa kontrollerad {{BATH_WATER_CHECKED}}.</p>
      <p><a href="https://www.havochvatten.se/badplatser-och-badvatten/kommuner/badplatser-i-orebro-kommun/hampetorp-hjalmaren.html" target="_blank" rel="noopener">Aktuella provresultat för Hampetorp–Hjälmaren →</a></p>
      <p><a href="forfragan.html?typ=faktarattelse#formular">Föreslå rättelse av en uppgift</a></p>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Fritidsby &amp; camping</span>
      <h2>Aktiviteter för hela familjen</h2>
      <p>Vid fritidsbyn och campingen finns en rad aktiviteter – många ingår i vistelsen eller hyrs på plats.</p>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🥏</span><h3>Discgolf, 9 hål</h3><p>Ny bana genom grönskan – ta med egna discar eller låna på plats.</p></div>
      <div class="card"><span class="ico">⛳</span><h3>Minigolf &amp; boule</h3><p>Klassikerna för både barn och vuxna, mitt i fritidsbyn.</p></div>
      <div class="card"><span class="ico">🏐</span><h3>Beachvolleyboll &amp; fotboll</h3><p>Plan vid stranden och fotbollsplan på campingen.</p></div>
      <div class="card"><span class="ico">🛝</span><h3>Lekpark &amp; hoppborg</h3><p>Lekplats för de yngsta – gratis hoppborg under säsongen.</p></div>
      <div class="card"><span class="ico">🎳</span><h3>Bangolf, krocket &amp; boccia</h3><p>Långsamma spel för lugna sommarkvällar.</p></div>
      <div class="card"><span class="ico">🚣</span><h3>Rodbåt &amp; rodd</h3><p>Rodbåt finns att hyra – perfekt för en tur på Hjälmen.</p></div>
      <div class="card"><span class="ico">🍽️</span><h3>Restaurang &amp; servering</h3><p>Restaurang med fullständiga rättigheter, uteservering och minilivs.</p></div>
      <div class="card"><span class="ico">🎵</span><h3>Trubadurkvällar</h3><p>Återkommande musikkvällar på uteserveringen under sommaren.</p></div>
    </div>
  </div>
</section>

<section>
  <div class="wrap grid2">
    <div>
      <span class="kicker">På vattnet</span>
      <h2>Båt, paddling och färja</h2>
      <ul class="list">
        <li><strong>Gästhamn:</strong> 5 platser vid gästbrygga plus boj, djup ca 1,8 m, cirka 500 m väster om färjeläget</li>
        <li><strong>Hamnavgift:</strong> Maringuiden listar 35 kr/dygn, tre avgiftsfria dygn per säsong och tillägg för el (20 kr), tvätt (50 kr) och dusch (5 kr). Uppgifterna är katalogpriser och har inte kunnat verifieras som aktuella av hamnägaren – <a href="https://www.shb-klubb.com/kontakt/" target="_blank" rel="noopener">kontrollera med Södra Hjälmarens Båtklubb</a>. <a href="https://www.maringuiden.se/gasthamnar/;hamn=175" target="_blank" rel="noopener">Källuppgift hos Maringuiden</a></li>
        <li><strong>Paddling &amp; fiske:</strong> Hjälmen bjuder på fina paddlingsturer och gott om fisk</li>
        <li><strong>Fåran:</strong> naturområde med badvikar och klippor längs stranden</li>
        <li><strong>Färja till Vinön:</strong> M/S Sedna trafikerar färjeläget – kontrollera tidtabell och avgift hos trafikanten</li>
      </ul>
      <a class="btn dark" href="kontakt.html">Kontakta hamnen</a>
    </div>
    <figure>
      <img src="__HAMN__" alt="Småbåtshamn med båtar och färja vid Hjälmen">
      <figcaption>Småbåtshamnen och färjeläget – basen för båtlivet i Hampetorp.</figcaption>
    </figure>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Närområdet</span>
      <h2>Utflykter runt omkring</h2>
      <p>Hampetorp är en bra bas för dagsturer – här är grannarna inom 1,5 mil och
      sevärdheterna en bit längre bort.</p>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🏝️</span><h3>Vinön</h3><p>Hjälmarens största ö – avgiftsfri färja (Vinöleden, 5 km, cirka 30 min) från färjeläget. Sandstränder, 4,5 km vandringsled, Vinöns Värdshus och sommarkonserter.</p></div>
      <div class="card"><span class="ico">🏘️</span><h3>Odensbacken</h3><p>Ca en mil västerut: matbutik, konditori, restauranger, bensin, vårdcentral, apotek och skola – närmaste centrum.</p></div>
      <div class="card"><span class="ico">🏛️</span><h3>Lännäs</h3><p>Socknen Hampetorp hör till: Lännäs kyrka från 1100-talet och Lännäs Forngård med historiska samlingar, öppen sommartid.</p></div>
      <div class="card"><span class="ico">🏰</span><h3>Segersjö herrgård</h3><p>Herrgård med anor från 1200-talet, vackert belägen vid Kvismarekanals utlopp i Hjälmen – ca 5 km nordost om Odensbacken.</p></div>
      <div class="card"><span class="ico">🐦</span><h3>Kvismaren</h3><p>En av landets förnämligaste fågellokaler – känt fågelskådedområde inte långt från byn.</p></div>
      <div class="card"><span class="ico">⛰️</span><h3>Brevens bruk</h3><p>Välbevarad bruksmiljö med herrgård, kyrka och bruksmuseum – en utflukt på ca en halvtimme söderut.</p></div>
      <div class="card"><span class="ico">🏙️</span><h3>Örebro, Kumla &amp; Katrineholm</h3><p>Stadsliv och shopping: Örebro ca 25–30 min med bil, Kumla ca 25 km, Katrineholm ca 50 km längs riksväg 52.</p></div>
      <div class="card"><span class="ico">🌲</span><h3>Kilsbergen &amp; Ånnaboda</h3><p>Höglandet norrut med skog, höjder och vandringsled – en populär dagsutflykt med bil.</p></div>
      <div class="card"><span class="ico">⛪</span><h3>Asker</h3><p>Ca 11 km: Askers kyrka från 1200-talet, Askers hembygdsgård och naturreservatet Kulanbeståndet med gammal grov skog.</p></div>
      <div class="card"><span class="ico">🌾</span><h3>Stora Mellösa</h3><p>Ca 12 km: hembygdsgård, Essön vid Hjälmen och Göksholm herrgård – grannsocknen med rika fornlämningar.</p></div>
      <div class="card"><span class="ico">🕊️</span><h3>Läppe</h3><p>Ca 8 km österut: Läppe kyrka och grannbygden mellan Hjälmen och Kvismaren – lugn landsbygd nära byn.</p></div>
      <div class="card"><span class="ico">🏡</span><h3>Kilsmo &amp; Dimbo</h3><p>Ca 8–11 km: Kilsmo kyrka och Dimbos gamla gårdar i grannbygderna runt omkring byn – båda väl inom 1,5 mil.</p></div>
      <div class="card"><span class="ico">⛲</span><h3>Katrinebrunn</h3><p>Ca 3 km: Lännäs gamla hälsobrunn – av anläggningen finns fortfarande taket över brunnkällan kvar.</p></div>
      <div class="card"><span class="ico">🪨</span><h3>Egbyåsens naturminne</h3><p>Haborsrösan – även kallad Hagbards grav – är ett natur- och fornlämningminne i Lännäs sockens grannskap.</p></div>
    </div>
  </div>
</section>

<section>
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Aktuellt just nu</span>
      <h2>Händer här &amp; nu</h2>
    </div>
    <p class="lead">{{SASON}}</p>
    {{NYTT_AKTIV}}
  </div>
</section>

<section class="sand">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Året runt</span>
      <h2>Säsong för säsong</h2>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">☀️</span><h3>Simmar &amp; sommar</h3><p>Badsäsong, beachvolley, discgolf, uteservering och trubadurkvällar.</p></div>
      <div class="card"><span class="ico">🍂</span><h3>Vår &amp; höst</h3><p>Vandring, fiske, paddling när vattenet tillåter och lugna naturupplevelser.</p></div>
      <div class="card"><span class="ico">❄️</span><h3>Vinter</h3><p>Is och vintersport när förhållåndena tillåter – och vinterpaviljong i plan vid volleybollplanen.</p></div>
      <div class="card"><span class="ico">📅</span><h3>Varje dag</h3><p>Strandpromenad, grillplatser, lekpark och utsikt över Sveriges fjärde största sjö.</p></div>
    </div>
    <div class="band">
      <p><strong>Planera besöket:</strong> hitta hit, transport, parkering och kontakter samlade på en sida.</p>
      <a class="btn dark" href="kontakt.html">Hitta hit</a>
    </div>
  </div>
</section>
"""

EVENEMANG = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Kalender</span>
    <h1>Evenemang &amp; tillställningar</h1>
    <p class="lead">Musikkvällar, marknader, möten och lokala träffar – här samlas allt som händer i <strong>Hampetorp med omnejd</strong>: fritidsbyn, campingen, hamnen, föreningarna och grannbygderna. Öppet för alla att bidra med evenemangsförslag.</p>
    <a class="btn" href="#lagg-in">Förbered ett evenemangsförslag</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="notice">📅 Kalendern uppdateras löpande: kommande evenemang sorteras efter datum och passerade evenemang tas bort. Datum för senaste uppdatering visas på sidan. Kalendern täcker <strong>hela Hampetorp med omnejd</strong> – inte bara campingen. Du kan också förbereda ett utkast nedan och skicka det till arrangören via kontaktuppgifterna.</div>
    <div class="sec-head" style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
      <h2 style="margin-bottom:0">Kommande evenemang</h2>
      <span style="font-size:.85rem;color:#5b7180">Senast uppdaterad: {{SENAST}}</span>
    </div>
    <p style="font-size:.92rem;color:#5b7180;margin:4px 0 0">Från fritidsbyn och hamnen till campingen, föreningsgården och grannbygderna.</p>
    <div class="event-filters" role="search" aria-label="Filtrera evenemang">
      <div class="field filter-search"><label for="event-search">Sök evenemang</label><input id="event-search" type="search" placeholder="Namn, plats eller arrangör"></div>
      <div class="field"><label for="event-category">Kategori</label><select id="event-category"><option value="alla">Alla kategorier</option><option>Barn &amp; familj</option><option>Musik &amp; kultur</option><option>Förening &amp; möte</option><option>Marknad</option><option>Idrott &amp; friluft</option><option>Övrigt</option></select></div>
      <div class="field"><label for="event-period">Tidsperiod</label><select id="event-period"><option value="alla">Alla kommande</option><option value="7">Nästa 7 dagar</option><option value="30">Nästa 30 dagar</option></select></div>
      <button class="btn-sub" id="event-reset" type="button">Rensa filter</button>
    </div>
    <p id="event-filter-status" class="event-filter-status" role="status" aria-live="polite"></p>
    <div style="overflow-x:auto">
      <table id="evenemang-tabell">
        <caption class="visually-hidden">Kommande evenemang i Hampetorp med datum, evenemang, plats och arrangör</caption>
        <thead><tr><th scope="col">Datum</th><th scope="col">Evenemang</th><th scope="col">Plats</th><th scope="col">Arrangör</th></tr></thead>
        <tbody>{{EVENEMANG_RADER}}</tbody>
      </table>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap grid2 wide-left">
    <div>
      <span class="kicker">Återkommande</span>
      <h2>Det här händer varje säsong</h2>
      <ul class="list">
        <li><strong>Badsäsongen</strong> – 21 juni till 15 augusti vid badplatsen</li>
        <li><strong>Fritidsby &amp; camping</strong> – trubadurkvällar, sommaröppning, minigolf och boule</li>
        <li><strong>Hamn &amp; färja</strong> – aktiviteter och tillställningar vid vattnet under säsongen</li>
        <li><strong>Föreningar &amp; föreningsgård</strong> – möten, aktiviteter och festlokal året runt</li>
        <li><strong>Grannbygderna</strong> – Vinöns sommarkonserter och Lännäs Forngårds öppna gårdagar sommartid</li>
      </ul>
      <p style="font-size:.92rem;color:#5b7180">Kontakta arrangörer för aktuella datum – se <a href="kontakt.html">kontaktuppgifterna</a>.</p>
    </div>
    <figure>
      <img src="__UTESERVER__" alt="Uteservering en sommarkväll i Hampetorp">
      <figcaption>Servering och uteservering i byn – en av platserna för sommarens tillställningar.</figcaption>
    </figure>
  </div>
</section>

<section class="sand" id="lagg-in">
  <div class="wrap grid2 wide-left">
    <div class="form-card">
      <h2 style="margin-top:0">Förbered ett evenemangsförslag</h2>
      <p style="margin-top:0;color:#5b7180;font-size:.95rem">Fyll i titel, datum, kategori, plats och arrangör. Beskriv målgrupp, kostnad och om föranmälan behövs. Funktionen skapar ett utkast lokalt – inget skickas eller publiceras från sidan.</p>
      <form id="skicka-form">
        <div class="field"><label for="ev-titel">Titel / namn på evenemanget</label><input id="ev-titel" name="titel" type="text" required maxlength="100" placeholder="T.ex. Loppis vid föreningsgården"></div>
        <div class="form-row">
          <div class="field"><label for="ev-datum">Datum</label><input id="ev-datum" name="datum" type="date" required></div>
          <div class="field"><label for="ev-tid">Starttid (valfritt)</label><input id="ev-tid" name="tid" type="time"></div>
        </div>
        <div class="form-row">
          <div class="field"><label for="ev-kategori">Kategori</label><select id="ev-kategori" name="kategori" required><option value="">Välj kategori</option><option>Barn &amp; familj</option><option>Musik &amp; kultur</option><option>Förening &amp; möte</option><option>Marknad</option><option>Idrott &amp; friluft</option><option>Övrigt</option></select></div>
          <div class="field"><label for="ev-plats">Plats</label><input id="ev-plats" name="plats" type="text" maxlength="100" placeholder="T.ex. Fritidsbyn, hamnen eller föreningsgården"></div>
        </div>
        <div class="field"><label for="ev-arrangor">Arrangör</label><input id="ev-arrangor" name="arrangor" type="text" maxlength="100" placeholder="Förening, företag eller privatperson"></div>
        <div class="field"><label for="ev-beskrivning">Beskrivning</label><textarea id="ev-beskrivning" name="beskrivning" rows="4" maxlength="600" placeholder="Vad händer? För vem? Kostnad, föranmälan och kontaktväg om det behövs."></textarea><small>Undvik att skriva privata telefonnummer eller e-postadresser i den publika beskrivningen.</small></div>
        <button class="btn-sub" type="submit">Skapa utkast</button>
      </form>
      <div class="notice blue" id="ev-preview" hidden><strong>Utkast</strong><pre id="ev-preview-text" style="white-space:pre-wrap;font:inherit"></pre><button class="btn-sub" id="ev-copy" type="button">Kopiera utkastet</button><p id="ev-preview-status" role="status" aria-live="polite"></p><p>Skicka det sedan till arrangören via <a href="kontakt.html">kontaktuppgifterna</a>. Utkastet finns kvar på sidan medan den är öppen; kopiera det om du vill spara det.</p></div>
    </div>
    <div>
      <span class="kicker">Så funkar det</span>
      <h2>Från inlämning till kalender</h2>
      <div class="steps">
        <div class="step"><h4>Du gör ett utkast</h4><p>Fyll i tydliga uppgifter, välj kategori och kopiera sedan utkastet.</p></div>
        <div class="step"><h4>Kontakta arrangören</h4><p>Utkastet skickas inte automatiskt. Skicka det till ansvarig via kontaktuppgifterna så kan de kontrollera datum och publicering.</p></div>
        <div class="step"><h4>Kostnadsfritt</h4><p>Publicering är gratis – särskilt för ideella föreningar, kommunen och lokala arrangörer.</p></div>
      </div>
      <div class="notice blue">Vill du samverka kring ett evenemang? Gör en <a href="forfragan.html">förfrågan</a> och välj den typ som passar bäst.</div>
    </div>
  </div>
</section>
"""

FORETAG = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Näringsliv</span>
    <h1>Affär, bolag &amp; lokaler</h1>
    <p class="lead">Företagskatalog, lediga lokaler och information för dig som vill bedriva eller utveckla affär i Hampetorp.</p>
    <a class="btn" href="forfragan.html">Gör en förfrågan</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Katalog</span>
      <h2>Aktörer i Hampetorp</h2>
      <p>Här är verksamheter och instanser som finns i byn. Kontakta oss för att lägga till eller uppdatera er post.</p>
    </div>
    <div class="actors">
      <div class="actor"><span class="chip">Restaurang</span><h3>Hampetorps restaurang &amp; camping</h3><p>Restaurang med fullständiga rättigheter, stugby, minilivs, uteservering samt aktiviteter som minigolf, boule, discgolf och uthyrning av roddbåt.</p><p class="who">Lännäs 163, 71593 Hampetorp · 019-453 015</p></div>
      <div class="actor"><span class="chip">Hamn &amp; fritid</span><h3>Gästhamnen &amp; fritidsbyn</h3><p>Småbåtshamn med gästbrygga, badplats, toaletter, duschar och service. Färjeläge till Vinön i anslutning.</p><p class="who">Hamnvärd: Torbjörn Axberg · 019-58 33 15 / 0705-58 33 15</p></div>
      <div class="actor"><span class="chip">Förening</span><h3>Hampetorps Föreningsgård</h3><p>Folkets hus med festlokal till hyrning, aktiviteter och medlemskap. Lokalen är billigare för medlemmar.</p><p class="who">hampetorpsforeningsgard.se</p></div>
      <div class="actor"><span class="chip">Trafik</span><h3>Vinöfärjan (M/S Sedna)</h3><p>Färjelinjen över Hjälmen till Vinön – viktig länk för boende, besökare och företag.</p><p class="who">Färjeläget i Hampetorp</p></div>
      <div class="actor"><span class="chip">Kommun</span><h3>Örebro kommun</h3><p>Ansvarar för badplatsens skötsel, vattenprov och service i området.</p><p class="who">Servicecenter · 019-21 100 00 · 211000@orebro.se</p></div>
      <div class="actor"><span class="chip">Transport</span><h3>Körtjänster &amp; transporter</h3><p>Bussen går inte längre till Hampetorp utan slutar i Odensbacken. Behöver du lift till Odensbacken, färjan eller affären? Privatpersoner kan erbjuda körtjänster här på sidan.</p><p class="who"><a href="tjanster.html">Erbjuda eller efterfråga transport →</a></p></div>
    </div>
    <div class="sec-head" style="margin-top:30px">
      <span class="kicker">Aktuellt</span>
      <h2>Nytt i affär &amp; bolag</h2>
    </div>
    {{NYTT_FORETAG}}
  </div>
</section>

<section class="tint">
  <div class="wrap grid2">
    <div>
      <span class="kicker">Lokaler &amp; fastigheter</span>
      <h2>Uthyrning och tomter</h2>
      <div class="notice">🏢 <strong>Inga lediga lokaler publicerade ännu.</strong> Här publiceras lediga lokaler, tomter och bostäder i Hampetorp – kontakta oss för att publicera er annons kostnadsfritt.</div>
    </div>
    <div>
      <span class="kicker">Etablering</span>
      <h2>Så startar du verksamhet här</h2>
      <div class="steps">
        <div class="step"><h4>Plan &amp; tillstånd</h4><p>Kontakta Örebro kommun om plan- och bygglov, näringsnära verksamhet och sjönära åtgärder (Länsstyrelsen).</p></div>
        <div class="step"><h4>Bolag &amp; skatt</h4><p>Välj bolagsform och registrera på Bolagsverket – skaffa F-skatt och moms på Skatteverket.</p></div>
        <div class="step"><h4>Marknad &amp; samverkan</h4><p>Nå boende och besökare via denna sida, och hitta partner genom förfrågningarna.</p></div>
      </div>
      <ul class="ext">
        <li><a href="https://www.orebro.se/" target="_blank" rel="noopener">Örebro kommun<span>Näringsliv, bygglov och service</span></a></li>
        <li><a href="https://www.bolagsverket.se/" target="_blank" rel="noopener">Bolagsverket<span>Registrera bolag och företagsform</span></a></li>
        <li><a href="https://www.skatteverket.se/" target="_blank" rel="noopener">Skatteverket<span>F-skatt, moms och deklaration</span></a></li>
        <li><a href="https://www.lansstyrelsen.se/orebro" target="_blank" rel="noopener">Länsstyrelsen i Örebro län<span>Tillstånd och miljö vid sjön</span></a></li>
      </ul>
    </div>
  </div>
</section>

<section class="sand">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Samverkan</span>
      <h2>Affärer börjar med en förfrågan</h2>
      <p class="lead2">Behöver du en partner, en lokal, en leverantör eller någon som hjälper till med en affär? Gör en förfrågan om förmedling mellan privatpersoner, affär, bolag eller fastighet – vi förmedlar kontakten vidare.</p>
    </div>
    <div class="band">
      <p>Förfrågningarna hanteras kostnadsfritt och utan förbindelse.</p>
      <a class="btn dark" href="forfragan.html">Till förfrågningsformuläret</a>
    </div>
  </div>
</section>
"""

FORFRAGAN = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Kontakt &amp; förmedling</span>
    <h1>Förfrågningar</h1>
    <p class="lead">Publicera en förfrågan om samåkning, förmedling, affär, bolag eller fastighet. Rättelseförslag skapas som lokala utkast.</p>
    <a class="btn" href="#formular">Gå till formuläret</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Vad du kan fråga om</span>
      <h2>Vad kan du fråga om?</h2>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🤝</span><h3>Förmedling – privatpersoner emellan</h3><p>Förmedling av kontakt mellan privatpersoner vid köp, försäljning, byte och tjänster – t.ex. bostad, fordon, båt, möbler eller hjälp att hitta rätt person.</p></div>
      <div class="card"><span class="ico">💰</span><h3>Affär &amp; uppdrag</h3><p>Köp, försäljning, inköp, mellanhand och uppdrag. Behöver du någon som köper, säljer eller förmedlar åt dig?</p></div>
      <div class="card"><span class="ico">🏢</span><h3>Bolag &amp; etablering</h3><p>Starta eller flytta verksamhet, hitta lokalpartner, investeringar och gemensamma bolagsprojekt.</p></div>
      <div class="card"><span class="ico">🏡</span><h3>Fastighet &amp; mäkleri</h3><p>Köp, försäljning, uthyrning och värdering av bostäder, tomt, fritidshus och lokaler i Hampetorp.</p></div>
      <div class="card"><span class="ico">🚗</span><h3>Samåkning</h3><p>Erbjud eller efterfråga skjuts. Ange resmål, datum och tid, antal platser och en offentlig mötesplats – inte hemadress eller privata kontaktuppgifter.</p></div>
    </div>
    <div class="steps">
      <div class="step"><h4>Publiceras direkt</h4><p>Kontrollera texten före inskick – varje förfrågan får en egen delbar sida utan förhandsgranskning.</p></div>
      <div class="step"><h4>Synlig kontakt</h4><p>Telefonnumret visas offentligt. E-post är privat som standard; du kan välja att visa den. E-posten används för utgångsmejl efter sju dagar.</p></div>
      <div class="step"><h4>Automatisk utgång</h4><p>Efter sju dagar tas förfrågan bort; därefter kan den läggas upp på nytt.</p></div>
    </div>
      <div class="notice blue">Förfrågningar publiceras omedelbart utan förhandsgranskning. Kontrollera därför texten noga före publicering. Samåkning: ange allmän start- och målort samt offentlig mötesplats, aldrig hemadress eller privata kontaktuppgifter. Rättelseförslag skickas inte publikt via detta formulär; de granskas manuellt via <a href="https://github.com/Tokke2/Hampetorp/issues/new" target="_blank" rel="noopener">ärendehanteraren</a>.</div>
  </div>
</section>

<section class="tint" id="formular">
  <div class="wrap grid2 wide-left">
    <div class="form-card">
      <h2 style="margin-top:0">Skicka en förfrågan</h2>
      <form id="forfragan-form" novalidate>
        <div class="form-row request-personal-row">
          <div class="field"><label for="namn">Namn (valfritt)</label><input id="namn" name="namn" type="text" placeholder="Visningsnamn"></div>
          <div class="field"><label for="ort">Ort (valfritt)</label><input id="ort" name="ort" type="text" placeholder="T.ex. Hampetorp"></div>
        </div>
        <div class="field" id="request-email-field"><label for="epost">E-postadress (privat som standard; för utgångsmejl)</label><input id="epost" name="epost" type="email" required autocomplete="email" placeholder="namn@example.se"></div>
        <div class="check" id="request-email-public-field"><input id="request-email-public" type="checkbox"><label for="request-email-public" style="font-weight:400">Jag vill också visa min e-postadress offentligt på förfrågan.</label></div>
        <div class="field" id="request-phone-field"><label for="request-phone">Telefonnummer (visas offentligt)</label><input id="request-phone" name="phone" type="tel" required maxlength="24" autocomplete="tel" inputmode="tel" pattern="[+0-9() .-]{7,24}" title="Ange 7–15 siffror, med valfritt +, mellanslag, parentes eller bindestreck" placeholder="t.ex. 070-123 45 67"></div>
        <div class="field">
          <label for="typ">Typ av förfrågning</label>
          <select id="typ" name="typ">
            <option value="formedling">Förmedling (privatpersoner emellan)</option>
            <option value="affar">Affär &amp; uppdrag</option>
            <option value="bolag">Bolag &amp; etablering</option>
            <option value="fastighet">Fastighet &amp; mäkleri</option>
            <option value="samakning">Samåkning (erbjuder eller söker skjuts)</option>
            <option value="annons">Annons (erbjudan/eftersökan)</option>
            <option value="tjanst">Tips om tjänst (privatpersoner)</option>
            <option value="evenemang">Evenemang</option>
            <option value="faktarattelse">Rättelse av faktauppgift</option>
            <option value="annat">Annat</option>
          </select>
          <small id="request-help" class="field-help">Förfrågan publiceras direkt och får en egen delbar länk.</small>
        </div>
        <div class="field">
          <label id="request-text-label" for="text">Beskrivning</label>
          <textarea id="text" name="text" rows="5" maxlength="2000" required aria-describedby="request-help" placeholder="Vad gäller förfrågan och vad vill du att mottagaren ska veta?"></textarea>
        </div>
        <div class="field" id="source-field">
          <label for="source-url">Källa eller belägg (krävs för faktarättelse)</label>
          <input id="source-url" name="source_url" type="url" placeholder="https://…">
        </div>
        <div class="notice" style="margin:14px 0"><strong>Offentlig publicering:</strong> förfråganstexten och telefonnumret du anger visas för alla via en egen länk. E-postadressen är privat som standard; om du markerar rutan ovan visas även den offentligt. E-posten används för ett utgångsmejl efter sju dagar. Skriv inte hemadress, personnummer, känsliga uppgifter eller annat du inte vill sprida. Förfrågan tas sedan bort och kan publiceras på nytt.</div>
        <div class="notice" id="request-backend-warning" hidden role="status">Publiceringstjänsten är inte ansluten ännu. Inga uppgifter skickas från det här formuläret just nu.</div>
        <div class="check">
          <input id="godkann" name="godkann" type="checkbox" required>
          <label for="godkann" style="font-weight:400">Jag samtycker till att texten och mitt telefonnummer publiceras öppet i sju dagar. E-postadressen är privat om jag inte väljer separat att visa den.</label>
        </div>
        <div style="display:none" aria-hidden="true"><label for="website">Lämna tomt</label><input id="website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
        <button class="btn-sub" type="submit">Publicera förfrågan</button>
        <div class="notice blue" id="request-preview" hidden style="margin-top:14px">
          <p id="request-status" role="status" aria-live="polite"></p>
          <p id="request-share" hidden><a id="request-share-link" href="#">Öppna och kopiera länk till din förfrågan</a></p>
          <p id="request-expiry"></p>
          <pre id="request-preview-text" hidden style="white-space:pre-wrap;overflow-wrap:anywhere"></pre>
        </div>
        <div class="notice" id="request-public-view" hidden style="margin-top:14px"><h2 id="public-request-title"></h2><p id="public-request-meta"></p><div id="public-request-text" style="white-space:pre-wrap;overflow-wrap:anywhere"></div><p id="public-request-email"></p><p id="public-request-phone"></p><p id="public-request-expiry"></p></div>
      </form>
    </div>
    <div>
      <span class="kicker">Andra vägar</span>
      <h2>Hitta rätt direkt</h2>
      <ul class="ext">
        <li><a href="kontakt.html">Hitta hit &amp; kontakt<span>Vägbeskrivning, telefon och adresser till aktörer i byn</span></a></li>
        <li><a href="foretag.html">Affär &amp; bolag<span>Företagskatalog, lokaler och etablering</span></a></li>
        <li><a href="annonser.html">Annonstavla<span>Erbjudanden och eftersökningar</span></a></li>
        <li><a href="kopsalj.html">Köp &amp; sälj<span>Varor mellan privatpersoner</span></a></li>
        <li><a href="tjanster.html">Tjänster &amp; tips<span>Privattips om snickare, bygg, VVS, el m.m.</span></a></li>
        <li><a href="evenemang.html">Evenemang<span>Anmäl och se vad som händer</span></a></li>
      </ul>
      <div class="notice">För brådskande ärenden: Örebro kommun Servicecenter 019-21 100 00. För hamnfrågor: hamnvärden, se <a href="kontakt.html">kontakt</a>.</div>
    </div>
  </div>
</section>
"""

ANNONSER = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Anslagstavla</span>
    <h1>Erbjudan &amp; eftersökan</h1>
    <p class="lead">Här samlas vad boende, företag och föreningar erbjuder och söker – från båtplats och sommarjobb till hantverkare och boende.</p>
    <a class="btn" href="forfragan.html#formular">Lägg in en annons</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="notice">Annonstavlan är en <strong>statisk demosida</strong> – publicering sker manuellt. Skicka in din annonstext via <a href="forfragan.html">Förfrågningar</a> (välj typen "Annons"), så granskas och publiceras den här.</div>
    <div class="posts">
      <div>
        <div class="col-title"><span class="chip erb">Erbjudanden</span><h3>Vad som erbjuds</h3></div>
        <div class="notice">📢 <strong>Inga erbjudanden publicerade ännu.</strong> När någon erbjuder något i byn läggs det upp här.</div>
      </div>
      <div>
        <div class="col-title"><span class="chip eft">Eftersökningar</span><h3>Vad som efterfrågas</h3></div>
        <div class="notice">🔍 <strong>Inga eftersökningar publicerade ännu.</strong> Söker du något? Skicka in din eftersökan så visas den här.</div>
      </div>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap">
    <div class="sec-head">
      <span class="kicker">Så gör du</span>
      <h2>Lägg in din annons</h2>
    </div>
    <div class="steps">
      <div class="step"><h4>Skicka texten</h4><p>Rubrik, typ (erbjudan/eftersökan), kort beskrivning och hur man når dig – via förfrågningsformuläret.</p></div>
        <div class="step"><h4>Publiceras automatiskt</h4><p>Din annons publiceras på tavlan så snart den skickats – utan manuell granskning. Innehåll som bryter mot reglerna tas bort, och orsaken till borttagningen anges alltid tydligt.</p></div>
      <div class="step"><h4>30 dagars publicering</h4><p>Annonsen ligger uppe i 30 dagar och kan förnyas. Publiceringen är kostnadsfri.</p></div>
    </div>
    <div class="notice blue">
      <strong>Regler för tavlan:</strong> privata och näringsmässiga annonser tillåtna – publiceringen sker automatiskt. Innehåll som bryter mot reglerna tas bort, och orsaken anges alltid tydligt. Det som leder till borttagning är:
      <ul class="list tight" style="margin-top:8px;margin-bottom:8px">
        <li><strong>Olämpligt innehåll</strong> – sexuellt, hotfullt eller diskriminerande material</li>
        <li><strong>Svindel &amp; missledande</strong> – vilseledande uppgifter eller bedrägeri</li>
        <li><strong>Olagliga tjänster</strong> – allt som strider mot svensk lag</li>
        <li><strong>Spam &amp; dubbletter</strong> – samma annons upprepad gång</li>
      </ul>
      Kontakten sker direkt mellan parterna – Hampetorp-sidan är inte part i affären.
    </div>
      <div class="band">
        <p>Redo att lägga in en erbjudan eller eftersökan? Sök och sälj varor mellan privatpersoner i <a href="kopsalj.html">Köp &amp; sälj</a>.</p>
        <a class="btn dark" href="forfragan.html#formular">Skicka in annonsen</a>
      </div>
  </div>
</section>
"""

TJANSTER = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Privattips</span>
    <h1>Tips om tjänster</h1>
    <p class="lead">Privatpersoner tipsar varandra om bra hjälp i Hampetorp – snickare, bygg, VVS, el och mycket mer.</p>
    <a class="btn" href="forfragan.html#formular">Skicka in ett tips</a>
  </div>
</header>

<section>
  <div class="wrap">
    <div class="notice">Här samlas <strong>tips från privatpersoner till privatpersoner</strong> om tjänster och hantverkare – snickare, bygg, VVS, el och mer. Skicka in ditt tips via <a href="forfragan.html#formular">Förfrågningar</a> (välj "Tips om tjänst"), så publiceras det här.</div>
    <div class="sec-head">
      <span class="kicker">Kategorier</span>
      <h2>Vad du kan tipsa om</h2>
    </div>
    <div class="cards">
      <div class="card"><span class="ico">🔨</span><h3>Snickare &amp; bygg</h3><p>Altan, tillbyggnad, dörrar, fönster, renovering och småjobb.</p></div>
      <div class="card"><span class="ico">🔧</span><h3>VVS</h3><p>Rör, läckage, varmtvattensberedare, toalett och badrum.</p></div>
      <div class="card"><span class="ico">⚡</span><h3>El</h3><p>Säkringar, elcentral, belysning, laddbox och elarbeten.</p></div>
      <div class="card"><span class="ico">🎨</span><h3>Målare &amp; ytbehandling</h3><p>Inom- och utomhusmålning, panel, fönster och tak.</p></div>
      <div class="card"><span class="ico">🌿</span><h3>Trädgård &amp; mark</h3><p>Gräsklippning, häckklippning, röjning och grusning.</p></div>
      <div class="card"><span class="ico">❄️</span><h3>Värme &amp; energi</h3><p>Värmepump, isolering, ved och energitips inför vintern.</p></div>
      <div class="card"><span class="ico">🌨️</span><h3>Snöskottning &amp; vinter</h3><p>Snöskottning, islossning, sandning och hjälp vintern igenom.</p></div>
      <div class="card"><span class="ico">🚗</span><h3>Transport &amp; körtjänster</h3><p>Lift till Odensbacken, körning till färjan eller affären, flyttlass och hjälp med transporter.</p></div>
      <div class="card"><span class="ico">🚚</span><h3>Flytt &amp; transport</h3><p>Flytt inom och utom byn, bortforsling och hjälp med lass.</p></div>
      <div class="card"><span class="ico">🧹</span><h3>Städ &amp; service</h3><p>Städning, fönsterputs, tvätt och löpande hjälp i hushållet.</p></div>
    </div>
  </div>
</section>

<section class="tint">
  <div class="wrap grid2 wide-left">
    <div>
      <span class="kicker">Tipsvågen</span>
      <h2>Publicerade tips</h2>
      <div class="notice">💡 <strong>Inga tips publicerade ännu.</strong> Så snart någon i byn tipsar om en bra hantverkare eller tjänst läggs det upp här – organiserat efter yrke och område.</div>
      <p style="font-size:.95rem;color:#5b7180">Vill du vara först med ett tips? Skicka det via <a href="forfragan.html#formular">formuläret</a> – det tar bara ett par minuter.</p>
    </div>
    <div>
      <span class="kicker">Så tipsar du</span>
      <h2>Tre steg till ditt tips</h2>
      <div class="steps">
        <div class="step"><h4>Skicka tipset</h4><p>Yrke eller område, en kort beskrivning av jobbet, pris (eller "pris efter överenskommelse") och ditt omdöme – via formuläret.</p></div>
        <div class="step"><h4>Vi granskar</h4><p>Tipset läses igenom så att innehållet håller god ton och är relevant för byn.</p></div>
        <div class="step"><h4>Publiceras</h4><p>Tipset ligger uppe i 30 dagar och kan förnyas när du vill uppdatera det.</p></div>
      </div>
      <div class="notice blue">
        <strong>Regler:</strong> tips ska bygga på personlig erfarenhet mellan privatpersoner; inga smutskastningar eller osanna uppgifter; inga betalda annonser (använd i så fall <a href="foretag.html">Affär &amp; bolag</a> eller <a href="annonser.html">Annonstavlan</a>); vi förbehåller oss rätten att avvisa tips; kontakten sker direkt mellan parterna.
      </div>
      <div class="notice">🔧 <strong>Vill du själv erbjuda tjänster?</strong> Skicka in den via <a href="annonser.html">Annonstavlan</a> eller <a href="forfragan.html#formular">Förfrågningar</a> – ange pris eller "pris efter överenskommelse".</div>
      <div class="band">
        <p>Söker du själv en hantverkare? Se <a href="annonser.html">annonstavlan</a> eller <a href="foretag.html">företagskatalogen</a>.</p>
        <a class="btn dark" href="forfragan.html#formular">Skicka tips</a>
      </div>
    </div>
  </div>
</section>
"""

KONTAKT = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Praktiskt</span>
    <h1>Hitta hit &amp; kontakt</h1>
    <p class="lead">Adresser, vägbeskrivning, transport och färja – samt kontakter till aktörerna i Hampetorp och till sidan.</p>
    <a class="btn" href="#lankar">Länkar</a>
  </div>
</header>

<section>
  <div class="wrap grid2">
    <div>
      <span class="kicker">Vägbeskrivning</span>
      <h2>Så hittar du till Hampetorp</h2>
      <div class="notice blue"><strong>Färjan idag:</strong> kontrollera <a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Vinöledens aktuella tidtabell</a> och <a href="https://www.trafikverket.se/trafikinformation/vag/?map_x=539467.02&amp;map_y=6558453.88&amp;map_z=8&amp;map_l=100001000000000" target="_blank" rel="noopener">trafikläget</a> hos Trafikverket före avresa. Uppgifter kan ändras; sidan visar inte liveavgångar.</div>
      <dl class="dl">
        <dt>Adress</dt><dd>Lännäs 163, 71593 Hampetorp (fritidsby/camping)</dd>
        <dt>Koordinater</dt><dd>59.1449° N, 15.6641° E</dd>
        <dt>Bil</dt><dd>Riksväg 52 mot Katrineholm – Hampetorps fritidsby är skyltad. Cirka 1 mil öster om Odensbacken.</dd>
        <dt>Buss</dt><dd>Bussen går inte längre ända till Hampetorp – närmaste hållplats är Odensbacken (ca 1 mil västerut). Behöver du transport resten av vägen? Se <a href="tjanster.html">Tjänster &amp; tips</a> för körtjänser.</dd>
        <dt>Färja</dt><dd>Vinöleden är avgiftsfri, 5 km lång och tar cirka 30 minuter. <a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Se aktuell tidtabell</a> och <a href="https://www.trafikverket.se/trafikinformation/vag/?map_x=539467.02&amp;map_y=6558453.88&amp;map_z=8&amp;map_l=100001000000000" target="_blank" rel="noopener">trafikläge</a>.</dd>
        <dt>Parkering</dt><dd>Parkering finns vid fritidsbyn och badplatsen.</dd>
      </dl>
      <div class="map" style="margin-top:20px">
        <h3 style="margin-top:0">Interaktiv karta</h3>
        <iframe title="OpenStreetMap-karta med kartpunkt i Hampetorp" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="https://www.openstreetmap.org/export/embed.html?bbox=15.61%2C59.12%2C15.72%2C59.18&amp;layer=mapnik&amp;marker=59.1449%2C15.6641"></iframe>
        <p style="font-size:.85rem;color:#5b7180">Kartan visar en orienterande kartpunkt. Välj en plats nedan för att söka efter den på kartan.</p>
        <ul class="map-links">
          <li><a href="https://www.openstreetmap.org/search?query=Hampetorp%20badplats" target="_blank" rel="noopener">Badplatsen</a></li>
          <li><a href="https://www.openstreetmap.org/search?query=Vin%C3%B6leden%20Hampetorp" target="_blank" rel="noopener">Färjeläget</a></li>
          <li><a href="https://www.openstreetmap.org/search?query=Hampetorp%20g%C3%A4sthamn" target="_blank" rel="noopener">Gästhamnen</a></li>
          <li><a href="https://www.openstreetmap.org/search?query=Hampetorps%20camping" target="_blank" rel="noopener">Campingen</a></li>
        </ul>
        <p><a href="https://www.openstreetmap.org/?mlat=59.1449&amp;mlon=15.6641#map=16/59.1449/15.6641" target="_blank" rel="noopener">Öppna större karta hos OpenStreetMap →</a></p>
      </div>
    </div>
    <div>
      <span class="kicker">Kontakter</span>
      <h2>Vem du kontaktar</h2>
      <div class="actors" style="grid-template-columns:1fr">
        <div class="actor"><span class="chip">Badplats &amp; service</span><h3>Örebro kommun – Servicecenter</h3><p class="who"><a href="tel:+46192110000">019-21 100 00</a> · <a href="mailto:211000@orebro.se">211000@orebro.se</a></p><p><a href="https://www.orebro.se/kultur--fritid/fritid--aktiviteter/badplatser/hampetorp.html" target="_blank" rel="noopener">Badplatsens skötsel och aktuell information →</a></p></div>
        <div class="actor"><span class="chip">Camping &amp; restaurang</span><h3>Hampetorps restaurang &amp; camping</h3><p class="who">Lännäs 163, Hampetorp · <a href="tel:+4619453015">019-453 015</a></p><p><a href="https://www.openstreetmap.org/search?query=Hampetorps%20camping" target="_blank" rel="noopener">Visa på karta →</a></p></div>
        <div class="actor"><span class="chip">Hamn</span><h3>Gästhamnen – hamnvärd</h3><p class="who">Torbjörn Axberg · <a href="tel:+4619583315">019-58 33 15</a> / <a href="tel:+46705583315">0705-58 33 15</a></p><p><a href="https://www.maringuiden.se/gasthamnar/;hamn=175" target="_blank" rel="noopener">Hamninformation och aktuella villkor →</a></p></div>
        <div class="actor"><span class="chip">Förening</span><h3>Hampetorps Föreningsgård</h3><p class="who"><a href="https://www.hampetorpsforeningsgard.se" target="_blank" rel="noopener">Föreningsgårdens webbplats</a></p><p>Information om aktiviteter, lokaluthyrning och medlemskap.</p></div>
        <div class="actor"><span class="chip">Färja</span><h3>Vinöleden – Trafikverket</h3><p>Avgångar, trafikinformation och resevillkor för färjan mellan Hampetorp och Vinön.</p><p><a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Tidtabell och reseinformation →</a></p></div>
        <div class="actor"><span class="chip">Sidan</span><h3>Annons, evenemang &amp; förfrågan</h3><p>Skicka via <a href="forfragan.html#formular">formuläret på Förfrågningar</a> – vi publicerar och förmedlar.</p></div>
      </div>
      <div class="notice">Telefonuppgifter är hämtade från offentliga källor och kan ha ändrats – verifiera hos mottagaren.</div>
    </div>
  </div>
</section>

<section class="tint" id="lankar">
  <div class="wrap grid2">
    <div>
      <span class="kicker">Länkar</span>
      <h2>Aktuella uppgifter &amp; källor</h2>
      <ul class="ext">
        <li><a href="https://www.orebro.se/kultur--fritid/fritid--aktiviteter/badplatser/hampetorp.html" target="_blank" rel="noopener">Örebro kommun – badplatsen Hampetorp<span>Vattenprov, skötsel och kontakt till Servicecenter</span></a></li>
        <li><a href="https://www.havochvatten.se/badplatser-och-badvatten/kommuner/badplatser-i-orebro-kommun/hampetorp-hjalmaren.html" target="_blank" rel="noopener">Havs- och vattenmyndigheten<span>Badvattenkvalitet, provsvar och klassificering</span></a></li>
        <li><a href="https://www.naturkartan.se/sv/orebro-lan/hampetorp" target="_blank" rel="noopener">Naturkartan – Hampetorp<span>Tillgänglighet, bilder och omdömen</span></a></li>
        <li><a href="https://www.maringuiden.se/gasthamnar/;hamn=175" target="_blank" rel="noopener">Maringuiden – gästhamnen<span>Hamnens tjänster, priser och hamnvärd</span></a></li>
        <li><a href="https://www.campingkartan.se/053544/Hampetorps_camping" target="_blank" rel="noopener">Campingkartan – Hampetorps camping<span>Recensioner, aktiviteter och kontakt</span></a></li>
        <li><a href="http://www.hampetorpsforeningsgard.se" target="_blank" rel="noopener">Hampetorps Föreningsgård<span>Aktiviteter, uthyrning och medlemskap</span></a></li>
        <li><a href="https://www.lanstrafiken.se/" target="_blank" rel="noopener">Länstrafiken<span>Buss till Odensbacken – närmaste hållplats till Hampetorp</span></a></li>
        <li><a href="https://www.scb.se/MI0810" target="_blank" rel="noopener">SCB – tätorter och småorter<span>Officiell statistik om befolkning och landareal</span></a></li>
        <li><a href="https://www.smhi.se/kunskapsbanken/hydrologi/de-stora-sjoarna/fakta-om-hjalmaren" target="_blank" rel="noopener">SMHI – fakta om Hjälmaren<span>Medelarea, djup och vattenstånd</span></a></li>
        <li><a href="https://www.trafikverket.se/resa-och-trafik/farjetrafik/vinoleden/" target="_blank" rel="noopener">Trafikverket – Vinöleden<span>Tidtabell och aktuell reseinformation</span></a></li>
        <li><a href="https://www.smhi.se/" target="_blank" rel="noopener">SMHI<span>Väderprognos för Hjälmen</span></a></li>
      </ul>
    </div>
    <div>
      <span class="kicker">Om sidan</span>
      <h2>En översikt över Hampetorp</h2>
      <p class="lead2">Den här sidan samlar vad som finns att göra, evenemang, affär &amp; bolag, tjänstetips, förfrågningar (förmedling mellan privatpersoner, affär, bolag och fastighet) och en anslagstavla med erbjudanden och eftersökningar.</p>
      <p>Innehållet är sammanställt från källor som Örebro kommun, Havs- och vattenmyndigheten, Naturkartan, Maringuiden, Campingkartan och pressmeddelanden från kommunen – se länkarna ovan. Uppgifter kan ha ändrats; verifiera hos källan innan du fattar beslut.</p>
      <div class="notice blue"><strong>Uppdaterad:</strong> december 2026. Har du synpunkter eller vill att din verksamhet ska stå i katalogen? Skicka en <a href="forfragan.html#formular">förfrågan</a>.</div>
      <div class="band">
        <p>Vill du synas här – som aktör, annons eller evenemang?</p>
        <a class="btn dark" href="forfragan.html#formular">Kontakta oss</a>
      </div>
    </div>
  </div>
</section>
"""


# ============================================================ UPPROP
UPPROP = """
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Öppet upprop</span>
    <h1>Satsa på landsorten – inte på konst ingen frågar efter</h1>
    <p>Ett upprop från Hampetorp till Örebro kommun: lägg pengarna där människor bor, umgås och vistas.</p>
  </div>
</header>
<section>
  <div class="wrap" style="max-width:840px">
    <p class="lead">Hampetorp är en av kommunens södra orter vid Hjälmaren. Här bor människor året
    runt, men kollektivtrafiken når inte längre hela vägen och bilen är ofta nödvändig för arbete,
    skola, vård och inköp. När el- och bränslekostnaderna stiger märks det direkt i hushållens
    ekonomi. Vi ber kommunen och regionen att väga in den verkligheten när de planerar service,
    vägar och kollektivtrafik – och att låta boende vara med innan större beslut fattas.</p>

    <h2>Beslut och prioriteringar som märks på landsbygden</h2>
    <p>Här samlar vi de beslut och uppgifter som ligger bakom uppropet: kommunens sparkrav,
    större investeringar, vägunderhåll, indragna busslinjer och skolnedläggningar. Varje notis
    länkar till sina källor. Vi skiljer på vad källan uppger och vilka frågor vi tycker att
    beslutsfattarna behöver besvara; uppgifterna i notiserna är inte i sig bevis för att en
    viss satsning har orsakat en annan nedskärning.</p>
    {{BESLUT_RADER}}
    <p style="font-size:.85rem;color:#8aa0ad">Uppdaterad: {{BESLUT_STAMP}}</p>

    <h2>Det här vill vi ha satsningar på</h2>
    <ul>
      <li><strong>Stränder, stigar och lekplatser</strong> – skötsel av badplats, gångvägar,
      grillplatser och lekplatser som används dagligen av boende och besökare.</li>
      <li><strong>Tillgänglighet och trygghet</strong> – belysning, rullstolsvänliga vägar ner till
      vattnet, god buss- och vägstandard, och förutsättningar för räddning vid sjön.</li>
      <li><strong>Kommunikation som når fram</strong> – idag når ingen buss Hampetorp:
      linje 822 lades ner 2024 och bussen slutar i Odensbacken. Kollektivtrafik och
      servicefunktioner måste faktiskt nå byn – inte bara staden.</li>
      <li><strong>Dåliga vägar</strong> – underhållsskulden för vägarna i länet är nästan
      1 miljard kronor och var fjärde väg är i dåligt skick. Riksväg 52 genom byn och
      lokalvägarna ska hållas i skick – inte eftersättas.</li>
      <li><strong>Markskötsel med lokala ungdomar</strong> – det är dåligt skött vid markerna.
      I stället för att låta det förfalla: hyr in lokala ungdomar som håller efter, klipper
      och trimmar och tar bort grenar och vass – arbete, vana och stolthet i byn på köpet.</li>
      <li><strong>Bostäder och små verksamheter</strong> – möjligheter att bo och driva företag i
      landsorten, inte bara i tätorten.</li>
      <li><strong>Natur och vatten</strong> – skydd av Hjälmen, Kvismaren och de naturvärden som
      redan drar hit besökare.</li>
      <li><strong>Föreningslivet</strong> – stötta dem som arrangerar evenemang och håller byn
      levande: föreningar, hembygd och idrott.</li>
    </ul>

    <h2>Varför inte konst för konstens skull?</h2>
    <p>Vi är inte emot konst. Vi är emot när skattemedel läggs på dyra installationer,
    uppmärksamhetsprojekt och utredningar som ingen i byn har bett om – medan badplatsen,
    belysningen och vägarna väntar på underhåll. <strong>Innan kommunen spenderar på sånt:
    fråga invånarna först.</strong> En enkel undersökning räcker. De flesta som bor och vistas
    här vill ha rena stränder, fungerande service och trygga vägar – saker som används varje dag,
    inte konstverk som ingen efterfrågar.</p>
    <div class="notice">📌 Principen är enkel: <strong>först det som används, sedan det som
    imponerar.</strong> Skattemedel ska synas i vardagen – inte bara på pressbilder.</div>

    <h2>Förtroendevalda ska företräda invånarna</h2>
    <p>Politiker är valda för att arbeta för folket och det gemensamma bästa. De ska lyssna på
    invånarnas vilja och behov, vara öppna med sina prioriteringar och inte sätta en egen agenda
    framför dem som berörs.</p>

    <h2>Det här ber vi kommunen att göra</h2>
    <ol>
      <li><strong>Redovisa läget öppet.</strong> Visa vilka behov och underhållsbrister som finns
      i landsbygden, vad åtgärderna kostar och vilka som ansvarar för dem.</li>
      <li><strong>Fråga dem som berörs.</strong> Ta in synpunkter från boende och föreningar innan
      nya större satsningar beslutas – även när det gäller konst och gestaltning.</li>
      <li><strong>Ta vardagskostnaderna på allvar.</strong> El- och bränslepriser sätts inte av
      kommunen, men de påverkar särskilt dem som saknar fungerande alternativ till bilen. Redovisa
      hur kommunen och regionen väger in hushållens kostnader när service och kollektivtrafik planeras.</li>
      <li><strong>Prioritera efter nytta och skick.</strong> Beskriv hur kommunen väger säkerhet,
      tillgänglighet, användning och underhåll mot nya investeringar.</li>
      <li><strong>Återkom med en plan.</strong> Publicera vad som ska göras, när det ska ske och
      hur invånarna kan följa upp resultatet.</li>
    </ol>
    <p>Det här är en uppmaning till dialog och tydliga prioriteringar – inte ett krav på att
    kommunen ska avstå från all konst eller kultur.</p>

    <h2 style="margin-top:30px">Skriv på uppropet</h2>
    <p>Var och en räknas. Det tar tio sekunder och kostar ingenting – ingen avgift, ingen
    prenumeration, inget krångel.</p>
    <div class="notice" style="background:#fff;border-color:#0b4f6c">
      <div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:6px">
        <span><span id="up-raknare">0</span> av 1&nbsp;000 underskrifter</span>
        <span id="up-procent">0 %</span>
      </div>
      <div style="background:#e3edf2;border-radius:99px;height:14px;overflow:hidden">
        <div id="up-stapel" style="background:linear-gradient(90deg,#0b4f6c,#e29a2d);height:100%;width:0%;border-radius:99px;transition:width .4s"></div>
      </div>
    </div>
    <form id="up-form" class="kontakt-form" style="margin-top:14px" novalidate>
      <div class="form-row">
        <input type="text" id="up-namn" placeholder="Ditt namn" required>
        <input type="email" id="up-epost" placeholder="Din e-post (hindrar dubbla underskrifter)" required>
      </div>
      <input type="text" id="up-ort" placeholder="Ort – t.ex. Hampetorp, Odensbacken, Örebro">
      <button class="btn-sub" type="submit">✍️ Skriv på uppropet</button>
      <div class="ok" id="up-ok" style="display:none"></div>
    </form>
    <p style="font-size:.82rem;color:#5b7180">E-postadressen används för att hindra dubbla underskrifter. Den visas inte och skickas inte vidare till politikerna.</p>
    <p style="font-size:.85rem;color:#5b7180">När den globala räknaren är ansluten och utskick är aktiverade skickas en uppdatering till politikerna vid 500 och därefter var 500:e underskrift. Inga namn eller e-postadresser skickas. Dessutom skickas press-tips till NA vid 1&nbsp;000 och därefter var 500:e, Aftonbladet vid 2&nbsp;500, Expressen vid 3&nbsp;500, P4 Örebro vid 5&nbsp;000 samt TV4 och SVT vid 10&nbsp;000 underskrifter. Tipsen sammanfattar uppropets önskemål och länkar till sidan – inga namn eller e-postadresser skickas.</p>

    <p style="margin-top:24px;font-size:.9rem;color:#5b7180">Manuella utskick till politikerna från uppropssidan är avstängda. I stället får de automatiskt en uppdatering när uppropet når 500 underskrifter och därefter var 500:e, när skarpa utskick är aktiverade.</p>

    <p style="margin-top:18px"><a class="more" href="index.html">← Tillbaka till startsidan</a></p>
  </div>
</section>
<script>
(function(){
  var MAX=1000, KEY='hampetorp_upprop';
  /* Global räknare: först egen server om den körs, annars Google (ENDPOINT – klistra in
     webb-appens URL här, se upprop-backend/LÄS-MIG.md), annars lokal räknare. */
  var ENDPOINT={{UPPROP_ENDPOINT}}, BACKEND=false;
  function api(vag,data){
    return fetch(vag,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data||{})}).then(function(r){
        if(!r.ok) throw new Error('ej tillgänglig');
        return r.json();
      });
  }
  function las(){ try{return JSON.parse(localStorage.getItem(KEY)||'[]');}catch(e){return [];} }
  function spara(a){ try{localStorage.setItem(KEY,JSON.stringify(a));}catch(e){} }
  function rita(n){
    document.getElementById('up-raknare').textContent=n;
    var proc=Math.min(Math.round(100*n/MAX),100);
    document.getElementById('up-procent').textContent=proc+' %';
    document.getElementById('up-stapel').style.width=proc+'%';
  }
  var form=document.getElementById('up-form');
  form.addEventListener('submit',function(e){
    e.preventDefault();
    var ok=document.getElementById('up-ok');
    var namn=document.getElementById('up-namn').value.trim();
    var epost=document.getElementById('up-epost').value.trim();
    var ort=document.getElementById('up-ort').value.trim();
    if(!namn||!epost||epost.indexOf('@')<1){
      ok.style.display='block'; ok.style.background='#fde8e8'; ok.style.borderColor='#f5c2c2'; ok.style.color='#8a1f1f';
      ok.textContent='⚠️ Fyll i namn och en giltig e-post.';
      return;
    }
    var a=las();
    if(a.some(function(x){return x.epost.toLowerCase()===epost.toLowerCase();})){
      ok.style.display='block'; ok.style.background='#fff7e6'; ok.style.borderColor='#f0d9a8'; ok.style.color='#8a5a00';
      ok.textContent='✅ Du har redan skrivit på uppropet – tack!';
      return;
    }
    a.push({namn:namn, epost:epost, ort:ort, datum:new Date().toISOString().slice(0,10)});
    spara(a);
    function tack(antal){
      ok.style.display='block'; ok.style.background=''; ok.style.borderColor=''; ok.style.color='';
      ok.innerHTML='✅ <strong>Tack – du har skrivit på!</strong> Din underskrift är räknad.';
      form.reset();
      rita(typeof antal==='number'?antal:las().length);
    }
    if(BACKEND){
      api('/api/underskrift',{namn:namn,epost:epost,ort:ort}).then(function(d){
        if(d.finns){
          ok.style.display='block'; ok.style.background='#fff7e6'; ok.style.borderColor='#f0d9a8'; ok.style.color='#8a5a00';
          ok.textContent='✅ Du har redan skrivit på uppropet – tack!';
          return;
        }
        tack(d.antal);
      }).catch(function(){ tack(); });
    } else {
      if(ENDPOINT){
        try{
          fetch(ENDPOINT,{method:'POST',mode:'no-cors',headers:{'Content-Type':'text/plain;charset=utf-8'},
            body:JSON.stringify({action:'underskrift',namn:namn,epost:epost,ort:ort})});
          fetch(ENDPOINT+'?action=antal').then(function(r){return r.json();}).then(function(d){
            if(d&&typeof d.antal==='number')rita(d.antal);
          }).catch(function(){});
        }catch(err){}
      }
      tack();
    }
  });
  rita(las().length);
  api('/api/antal',{}).then(function(d){
    if(typeof d.antal==='number'){
      BACKEND=true;
      if(d.endpoint)ENDPOINT=d.endpoint;
      rita(d.antal);
    }
  }).catch(function(){
    if(ENDPOINT){
      fetch(ENDPOINT+'?action=antal').then(function(r){return r.json();}).then(function(d){
        if(d&&typeof d.antal==='number') rita(d.antal);
      }).catch(function(){});
    }
  });
})();
</script>
"""


# ============================================================ ANNONS-SIDOR
def _ad_status_sv(ad: dict) -> str:
    """Livscykel-status för en äldre annons (högst sju dagar)."""
    today = date.today()
    sald = ad.get("markerad_sald") or ""
    if sald:
        try:
            sd = date.fromisoformat(sald)
            kvar = max(3 - (today - sd).days, 0)
            return ('<p class="notice" style="border-color:#bfe3d2;background:#eefaf4">'
                    f"<strong>✅ SÅLD</strong> – markerad {sd.day} {MAN[sd.month - 1]} {sd.year}. "
                    f"Tar bort från sidan om {kvar} dagar.</p>")
        except ValueError:
            pass
    try:
        u = date.fromisoformat(ad.get("uppsatt", ""))
        d = (today - u).days
        if d >= 7:
            return '<p class="notice">Annonsen har löpt ut efter sju dagar.</p>'
        return f'<p class="notice">Osåld – tas bort om {max(7 - d, 0)} dagar (sju dagar från uppsättning).</p>'
    except ValueError:
        return ""



def annons_sida(ad: dict) -> str:
    """Bygger sidans kropp för en enskild annons (statisk sida)."""
    rubrik = html.escape(ad.get("rubrik", ""))
    pris = html.escape(ad.get("pris", "")) or "Pris enligt överenskommelse"
    kategori = html.escape(ad.get("kategori", ""))
    inriktning = html.escape(ad.get("inriktning", "Säljer"))
    ort = html.escape(ad.get("ort", ""))
    agare = html.escape(ad.get("agare", ""))
    epost = ad.get("epost", "")
    beskr = html.escape(ad.get("beskrivning", "")) or "Ingen beskrivning angiven."
    uppsatt = ad.get("uppsatt", "")
    try:
        d = date.fromisoformat(uppsatt)
        uppsatt_sv = f"{d.day} {MAN[d.month - 1]} {d.year}"
    except ValueError:
        uppsatt_sv = uppsatt or "–"
    bilder = ad.get("bilder") or []
    if bilder:
        galleri = ('<div style="display:flex;gap:8px;flex-wrap:wrap;margin:14px 0">' +
                   "".join(f'<img src="{b}" alt="{rubrik} – bild {i + 1}" '
                           f'style="width:150px;height:110px;object-fit:cover;border-radius:10px;border:1px solid var(--line);cursor:zoom-in">'
                           for i, b in enumerate(bilder)) + "</div>")
    else:
        galleri = '<p style="color:#8aa0ad"><em>Inga bilder på annonsen.</em></p>'
    kontakt = ""
    mask = ad_epost_mask(epost)
    if mask:
        kontakt = (
            '<details class="kontakt" style="margin-top:14px"><summary>📩 Skicka meddelande till ägaren</summary>'
            '<form class="kontakt-form" novalidate>'
            '<input type="text" placeholder="Ditt namn" required>'
            '<input type="email" placeholder="Din e-post" required>'
            '<textarea rows="3" placeholder="Din fråga om annonsen..."></textarea>'
            '<button class="btn-sub" type="submit">Skicka till annonsägaren</button>'
            f'<div class="ok">✅ Meddelandet går till annonsägarens e-post: <strong>{html.escape(mask)}</strong>. '
            '<strong>Demosida:</strong> i skarp drift skickas det automatiskt till den adressen.</div>'
            "</form></details>"
        )
    kategori_txt = f'<p style="color:#5b7180;margin:.2em 0">{kategori}</p>' if kategori else ""
    return f"""
<header class="hero sub">
  <div class="wrap">
    <span class="kicker">Köp &amp; sälj · {inriktning}</span>
    <h1>{rubrik}</h1>
    <p>{pris} · {ort or "Hampetorp"}</p>
  </div>
</header>
<section>
  <div class="wrap" style="max-width:860px">
    <article class="card" style="padding:20px 22px">
      {kategori_txt}
      {galleri}
      <p>{beskr}</p>
      <p><strong>Pris:</strong> {pris}<br>
         <strong>Uppsatt:</strong> {uppsatt_sv}<br>
         <strong>Ägare:</strong> {agare or "–"}<br>
         <strong>Plats:</strong> {ort or "Hampetorp"}</p>
      {_ad_status_sv(ad)}
      <p style="color:#8aa0ad;font-size:.85rem">Alla meddelanden om annonsen går till ägarens e-post –
      han eller hon ser dem, inte någon annan.</p>
      {kontakt}
      <p style="margin-top:16px"><a class="more" href="kopsalj.html">← Tillbaka till Köp &amp; sälj</a></p>
    </article>
  </div>
</section>
"""


def annons_ld(ad: dict) -> str:
    """Strukturerad data (Product + breadcrumbs) för annonsens sida."""
    ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": ad.get("rubrik", ""),
        "description": (ad.get("beskrivning") or "")[:300],
        "category": ad.get("kategori", "") or "Begagnat",
        "offers": {"@type": "Offer", "priceCurrency": "SEK",
                   "availability": "https://schema.org/InStock"},
    }
    m = re.search(r"(\d[\d\s.,]*)", ad.get("pris", "") or "")
    if m:
        tal = re.sub(r"[^\d.]", "", m.group(1).replace(",", "."))
        try:
            ld["offers"]["price"] = str(float(tal))
        except ValueError:
            ld.pop("offers", None)
    else:
        ld.pop("offers", None)
    br = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Hem", "item": f"{DOMÄN}/index.html"},
            {"@type": "ListItem", "position": 2, "name": "Köp & sälj", "item": f"{DOMÄN}/kopsalj.html"},
            {"@type": "ListItem", "position": 3, "name": ad.get("rubrik", ""),
             "item": f"{DOMÄN}/{ad_slug(ad)}.html"},
        ],
    }
    return ('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"
            '<script type="application/ld+json">' + json.dumps(br, ensure_ascii=False) + "</script>")


ANNONS_DYN = """
<header class="hero sub">
  <div class="wrap"><span class="kicker">Köp &amp; sälj</span><h1>Annons</h1><p>Privat annons i Hampetorp.</p></div>
</header>
<section><div class="wrap" id="dyn-annons" style="max-width:860px"><p>Laddar annons…</p></div></section>
<script>
(function(){
  var ENDPOINT={{UPPROP_ENDPOINT}},box=document.getElementById('dyn-annons');
  var id=new URLSearchParams(location.search).get('id')||'';
  function node(tag,value){var el=document.createElement(tag);if(value)el.textContent=value;return el;}
  function showMessage(value){box.replaceChildren(node('p',value));}
  if(!ENDPOINT){showMessage('Annonsvisningen är inte ansluten ännu.');return;}
  if(!/^[a-f0-9]{32}$/.test(id)){showMessage('Ogiltig annonslänk.');return;}
  fetch(ENDPOINT+'?action=public-ad&id='+encodeURIComponent(id),{cache:'no-store'})
    .then(function(r){return r.json();}).then(function(data){
      if(!data.ok){showMessage(data.expired?'Annonsen har löpt ut och tagits bort.':'Annonsen hittades inte.');return;}
      var ad=data.ad,article=node('article');article.className='card';article.style.padding='20px 22px';
      var details=node('small',[ad.intent,ad.category,ad.createdAt?'Publicerad '+new Date(ad.createdAt).toLocaleDateString('sv-SE'):''].filter(Boolean).join(' · '));
      article.appendChild(details);article.appendChild(node('h1',ad.title));
      article.appendChild(node('p',(ad.price||'Pris enligt överenskommelse')+' · '+(ad.place||'Hampetorp')));
      (ad.images||[]).slice(0,5).forEach(function(src){
        if(typeof src!=='string'||src.indexOf('https://drive.google.com/uc?export=view&id=')!==0)return;
        var image=node('img');image.src=src;image.alt=ad.title+' – annonsbild';image.loading='lazy';image.style.cssText='display:inline-block;width:min(100%,260px);height:190px;object-fit:cover;border-radius:10px;margin:5px';article.appendChild(image);
      });
      var desc=node('p',ad.description||'Ingen beskrivning angiven.');desc.style.whiteSpace='pre-wrap';article.appendChild(desc);
      article.appendChild(node('p','Ägare: '+(ad.name||'–')+' · Plats: '+(ad.place||'Hampetorp')));
      if(ad.phone){var phoneLine=node('p','Telefon: '),phoneLink=node('a',ad.phone);phoneLink.href='tel:'+ad.phone.replace(/[^+0-9]/g,'');phoneLine.appendChild(phoneLink);article.appendChild(phoneLine);}
      if(ad.email){var mailLine=node('p','E-post: '),mailLink=node('a',ad.email);mailLink.href='mailto:'+ad.email;mailLine.appendChild(mailLink);article.appendChild(mailLine);}
      article.appendChild(node('p','Annonsen tas bort efter sju dagar, '+new Date(ad.expiresAt).toLocaleString('sv-SE')+'. Telefonnummer visas offentligt; e-post visas bara om annonsören har valt det.'));
      var contact=node('details');contact.style.marginTop='18px';var summary=node('summary','📩 Skicka en fråga till annonsägaren');contact.appendChild(summary);
      var form=node('form');form.className='kontakt-form';form.noValidate=true;
      var name=node('input');name.type='text';name.required=true;name.maxLength=80;name.placeholder='Ditt namn';
      var email=node('input');email.type='email';email.required=true;email.maxLength=254;email.placeholder='Din e-postadress';
      var message=node('textarea');message.required=true;message.maxLength=2000;message.rows=4;message.placeholder='Din fråga om annonsen';
      var trapWrap=node('div');trapWrap.style.display='none';trapWrap.setAttribute('aria-hidden','true');
      var trap=node('input');trap.type='text';trap.tabIndex=-1;trap.autocomplete='off';trapWrap.appendChild(trap);
      var button=node('button','Skicka frågan');button.type='submit';button.className='btn-sub';
      var result=node('p','');result.setAttribute('role','status');result.setAttribute('aria-live','polite');
      [name,email,message,trapWrap,button,result].forEach(function(el){form.appendChild(el);});
      form.addEventListener('submit',function(event){
        event.preventDefault();if(!form.reportValidity())return;
        button.disabled=true;result.textContent='Skickar…';
        fetch(ENDPOINT,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
          body:JSON.stringify({action:'public-ad-message',adId:id,name:name.value.trim(),email:email.value.trim(),message:message.value.trim(),website:trap.value})})
          .then(function(r){return r.json();}).then(function(response){
            if(!response.ok)throw new Error(response.fel||'Frågan kunde inte skickas.');
            result.textContent='Frågan skickades till annonsägaren. Din e-post delas endast med annonsägaren för svar.';form.reset();
          }).catch(function(error){result.textContent=error.message||'Kunde inte skicka frågan just nu.';})
          .then(function(){button.disabled=false;});
      });
      contact.appendChild(form);article.appendChild(contact);
      var back=node('a','← Tillbaka till Köp & sälj');back.href='kopsalj.html';back.style.display='inline-block';back.style.marginTop='18px';article.appendChild(back);
      box.replaceChildren(article);document.title=ad.title+' – Köp & sälj i Hampetorp';
      var robots=document.querySelector('meta[name="robots"]');if(robots)robots.content='noindex, nofollow';
    }).catch(function(){showMessage('Annonsen kunde inte hämtas just nu. Försök igen senare.');});
})();
</script>
"""


def skriv_sitemap_llms(pages, ads_lista):
    """Skriver om sitemap.xml och llms.txt (SEO + AI-källor)."""
    dagens = date.today().isoformat()
    prio = {"index.html": "1.0", "aktiviteter.html": "0.9", "kopsalj.html": "0.8",
            "evenemang.html": "0.8", "foretag.html": "0.8", "faq.html": "0.8",
            "annonser.html": "0.7", "forfragan.html": "0.7", "tjanster.html": "0.7",
            "upprop.html": "0.7", "kontakt.html": "0.6"}
    alla = [s for s, *_ in pages if s not in ("bw-admin.html", "annons.html")] + \
           [ad_slug(a) + ".html" for a in ads_lista]
    urlar = "\n".join(
        f"  <url><loc>{DOMÄN}/{s}</loc><lastmod>{dagens}</lastmod>"
        f"<changefreq>{'daily' if s in ('kopsalj.html', 'evenemang.html', 'annonser.html') else 'weekly'}</changefreq>"
        f"<priority>{prio.get(s, '0.7')}</priority></url>"
        for s in alla
    )
    (BASE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- Genereras av build_site.py. Primär publicerad adress: https://tokke2.github.io/Hampetorp/ -->\n"
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urlar + "\n</urlset>\n",
        encoding="utf-8",
    )
    sektioner = "\n".join(
        f"- [{p[1]}]({p[0]}): {p[2]}" for p in pages if p[0] != "bw-admin.html"
    )
    annonser_rader = "\n".join(
        f"- [{a.get('rubrik', 'Annons')}]({ad_slug(a)}.html)" for a in ads_lista
    ) or "- (inga annonser publicerade ännu)"
    try:
        content_fields = json.loads(SITE_CONTENT.read_text(encoding="utf-8"))["fields"]
        coord_lat, coord_lon = (part.strip() for part in content_fields["coordinates"]["value"].split(","))
        service_phone = content_fields["service_phone"]["value"]
        lake_area = content_fields["hjalmaren_mean_area"]["value"]
        ferry_length = content_fields["vinoleden_length"]["value"]
        ferry_duration = content_fields["vinoleden_duration"]["value"]
        coord_checked = content_fields["coordinates"].get("checked_at", "")[:10]
        lake_checked = content_fields["hjalmaren_mean_area"].get("checked_at", "")[:10]
        ferry_checked = content_fields["vinoleden_length"].get("checked_at", "")[:10]
    except (OSError, ValueError, KeyError, TypeError):
        coord_lat, coord_lon, service_phone = "59.14492", "15.66381", "019-21 100 00"
        lake_area, ferry_length, ferry_duration = "464 km²", "5 km", "cirka 30 minuter"
        coord_checked = lake_checked = ferry_checked = "datum saknas"
    llms = f"""# Hampetorp – översiktssida

> En lokal översikt över Hampetorp, tätort vid Hjälmarens södra strand i Örebro kommun, Sverige. Sidan samlar vad som finns att göra, evenemang, affär & bolag, tjänstetips, förfrågningar, köp & sälj och ett upprop till kommunen.

## Fakta med källor (Örebro kommun, SMHI, Trafikverket)
- Tätort i Örebro kommun, Örebro län, landskapet Närke, Lännäs distrikt
- Koordinater: {coord_lat}° N, {coord_lon}° E (Örebro kommun; kontrollerad {coord_checked}); genomfart av riksväg 52
- Badplats vid Hjälmaren; Hjälmarens medelarea {lake_area} (SMHI; kontrollerad {lake_checked})
- Fritidsby med camping, restaurang, discgolf (9 hål), minigolf och beachvolleyboll
- Småbåtshamn med gästbrygga (djup ca 1,8 m) och färjeläge
- Avgiftsfri vägfärja Vinöleden till Vinön ({ferry_length}, {ferry_duration}, Trafikverket; kontrollerad {ferry_checked})
- Närmaste centrum: Odensbacken (ca 1 mil); Örebro ca 25–30 min med bil

## Sidor
{sektioner}

## Aktuella annonser (Köp & sälj)
{annonser_rader}

## Upprop
- [Satsa på landsorten – inte på konst ingen frågar efter](upprop.html): öppet upprop till Örebro kommun om skattemedel i landsorten

## Kontakt
- Örebro kommun Servicecenter: {service_phone}
- Förfrågningar och annons skickas via sidan forfragan.html
- Strukturerad data (JSON-LD) finns på varje sida: WebSite, TouristAttraction, FAQPage, Event, Product
"""
    (BASE / "llms.txt").write_text(llms, encoding="utf-8")


def main() -> None:
    aktiviteter = AKTIVITETER.replace("__DISCGOLF__", DISCGOLF).replace("__HAMN__", HAMN)
    evenemang = EVENEMANG.replace("__UTESERVER__", UTESERVER)
    pages = [
        ("index.html",
         "Hampetorp – bad, natur och fritid vid Hjälmen",
         "Översikt över Hampetorp i Örebro kommun: vad som finns att göra, evenemang, affär och bolag, tjänstetips, förfrågningar och en anslagstavla med erbjudanden och eftersökningar.",
         INDEX, HERO),
        ("aktiviteter.html",
         "Vad som finns att göra i Hampetorp | Aktiviteter",
         "Badplats, discgolf, campingaktiviteter, paddling, fiske, gästhamn och färja – allt att göra i Hampetorp vid Hjälmen.",
         aktiviteter, HERO),
        ("evenemang.html",
         "Evenemang & tillställningar i Hampetorp | Kalender",
         "Kalender för evenemang och tillställningar i hela Hampetorp med omnejd – lägg in ditt evenemang, öppet för boende och besökare. Kalendern hålls aktuell med kommande evenemang.",
         evenemang, UTESERVER),
        ("foretag.html",
         "Affär & bolag i Hampetorp | Företag, lokaler och etablering",
         "Företagskatalog, lediga lokaler, fastigheter och information om att etablera verksamhet i Hampetorp.",
         FORETAG, HAMN),
        ("forfragan.html",
         "Förfrågningar – samåkning, förmedling, affär, bolag och fastighet | Hampetorp",
         "Publicera förfrågningar om samåkning, förmedling mellan privatpersoner, affär, bolag eller fastighet i Hampetorp. Varje inlägg får en egen länk och tas bort efter sju dagar.",
         FORFRAGAN, HERO),
        ("kopsalj.html",
         "Köp & sälj mellan privatpersoner | Hampetorp",
         "Lokal marknadsplats i Hampetorp: köp och sälj mellan privatpersoner – bostäder, fordon, båtar, möbler och prylar. Gratis att lägga in annons.",
         KOPSALJ.replace("{{UPPROP_ENDPOINT}}", json.dumps(UPPROP_ENDPOINT)), HERO),
        ("annonser.html",
         "Erbjudan & eftersökan | Annonstavla i Hampetorp",
         "Annonstavla med erbjudanden och eftersökningar från boende, företag och föreningar i Hampetorp. Så lägger du in din annons.",
         ANNONSER, UTESERVER),
        ("tjanster.html",
         "Tips om tjänster – snickare, bygg, VVS, el | Hampetorp",
         "Privattips om tjänster i Hampetorp: snickare, bygg, VVS, el, målare, trädgård och mer – tips från privatpersoner till privatpersoner.",
         TJANSTER, DISCGOLF),
        ("faq.html",
         "FAQ – vanliga frågor om Hampetorp",
         "Svar på vanliga frågor om badplats, transport, färja, hamn, camping, annonser och förfrågningar i Hampetorp.",
         FAQ, HERO),
        ("kontakt.html",
         "Hitta hit & kontakt | Hampetorp",
         "Vägbeskrivning till Hampetorp, GPS, transport och färja – samt kontaktuppgifter till aktörer och länkar till aktuella uppgifter.",
         KONTAKT, HAMN),
        ("upprop.html",
         "Upprop till kommunen – satsa på landsorten | Hampetorp",
         "Öppet upprop från Hampetorp till Örebro kommun: satsa på stränder, stigar, tillgänglighet och föreningsliv – fråga invånarna innan pengar läggs på konst ingen frågar efter.",
         UPPROP.replace("{{UPPROP_ENDPOINT}}", json.dumps(UPPROP_ENDPOINT)), HERO),
        ("annons.html",
         "Annons | Köp & sälj i Hampetorp",
         "Enskild annons på Köp & sälj i Hampetorp – bilder, pris, ägare och information om annonsens livscykel.",
         ANNONS_DYN.replace("{{UPPROP_ENDPOINT}}", json.dumps(UPPROP_ENDPOINT)), HERO, "noindex, follow"),
    ]
    for p in pages:
        slug, title, desc, body, hero = p[:5]
        robots = p[5] if len(p) > 5 else "index, follow"
        body = apply_verified_site_content(body)
        build(slug, title, desc, body, hero, robots=robots)

    # Egen sida per annons (från kopsalj.json) – rensa bort gamla sidor först
    for gammal in BASE.glob("annons-*.html"):
        gammal.unlink()
    ads_lista = []
    ads_p = BASE / "kopsalj.json"
    if ads_p.exists():
        ads_lista = json.loads(ads_p.read_text(encoding="utf-8")).get("annonser", [])
    for ad in ads_lista:
        slug = ad_slug(ad) + ".html"
        rubrik = ad.get("rubrik", "Annons")
        beskrivning = ad.get("beskrivning") or f"Annons i Hampetorp: {rubrik}. Pris, bilder och ägare."
        build(slug,
              f"{rubrik} | Köp & sälj i Hampetorp",
              html.escape(beskrivning[:155]),
              annons_sida(ad), HERO,
              extra_ld=annons_ld(ad))

    # Hemlig admin-sida (ej i meny/sitemap, noindex)
    st = admin_status()
    admin_body = (ADMIN
                  .replace("{{ANTAL_EVENEMANG}}", str(st["evenemang"]))
                  .replace("{{ANTAL_ANNONSER}}", str(st["annonser"]))
                  .replace("{{ARKIV_EVENEMANG}}", str(st["ev_arkiv"]))
                  .replace("{{ARKIV_ANNONSER}}", str(st["ad_arkiv"]))
                  .replace("{{FEL_ANTAL}}", str(st["fel"]))
                  .replace("{{FEL_RADER}}", st["fel_html"])
                  .replace("{{ARKIV_LOGGAR}}", str(st["arkiv_loggar"]))
                  .replace("{{DAGENS_LOGGAR}}", st["dagens"])
                  .replace("{{SENASTE_INFO}}", st["senaste"]))
    build("bw-admin.html",
          "🔐 Administration – Hampetorp",
          "Administrativ sida för Hampetorp.",
          admin_body, HERO, robots="noindex, nofollow")
    # Stöd den korta URL:en utan .html; aliaset indexeras inte och exponeras inte i någon länklista.
    admin_alias = BASE / "bw-admin" / "index.html"
    admin_alias.parent.mkdir(parents=True, exist_ok=True)
    admin_alias.write_text('''<!doctype html><html lang="sv"><head><meta charset="utf-8">
<meta name="robots" content="noindex, nofollow"><meta http-equiv="refresh" content="0;url=../bw-admin.html">
<title>Administration – Hampetorp</title></head><body><p>Öppnar administrationssidan…</p>
<script>location.replace('../bw-admin.html');</script></body></html>''', encoding="utf-8")
    # GitHub Pages serves this custom 404 for /index.html/bw-admin; redirect that legacy path.
    (BASE / "404.html").write_text(r'''<!doctype html><html lang="sv"><head><meta charset="utf-8">
<meta name="robots" content="noindex, nofollow"><meta name="viewport" content="width=device-width,initial-scale=1">
<link id="site-icon" rel="icon" type="image/svg+xml" href="brand/hampetorp-icon.svg">
<title>Sidan hittades inte – Hampetorp</title></head><body style="font-family:system-ui,sans-serif;max-width:680px;margin:12vh auto;padding:24px;color:#20303a">
<a id="brand-link" href="index.html" aria-label="Hampetorp – startsidan"><img id="site-logo" src="brand/hampetorp-logo.svg" alt="Hampetorp – vid Hjälmaren" style="display:block;width:min(240px,70vw);height:auto;margin-bottom:32px"></a>
<h1>Sidan hittades inte</h1><p id="not-found">Vi hittar inte sidan du söker.</p><p><a id="home-link">Till startsidan</a></p>
<script>
(function(){
  var path=location.pathname.replace(/\/+$/,'');
  var suffix='/index.html/bw-admin';
  var at=path.lastIndexOf(suffix);
  if(at>=0 && at+suffix.length===path.length){
    location.replace(path.slice(0,at)+'/bw-admin.html');
    return;
  }
  var prefix=path.split('/').filter(Boolean)[0]==='Hampetorp'?'/Hampetorp/':'';
  document.getElementById('home-link').href=prefix+'index.html';
  document.getElementById('brand-link').href=prefix+'index.html';
  document.getElementById('site-logo').src=prefix+'brand/hampetorp-logo.svg';
  document.getElementById('site-icon').href=prefix+'brand/hampetorp-icon.svg';
})();
</script></body></html>''', encoding="utf-8")
    skriv_sitemap_llms(pages, ads_lista)
    print("klart!")


if __name__ == "__main__":
    main()
