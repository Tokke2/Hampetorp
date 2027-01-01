#!/usr/bin/env python3
"""Källsäker uppdatering av en liten, uttryckligen tillåten mängd sidinnehåll.

Ändringar sker bara när en enskild, validerad uppgift kan extraheras från den
konfigurerade officiella källan. Annars behålls senast kända värde och statusen
markeras för granskning.
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
DATA = BASE / "site-content.json"
OFFICIAL_URL = "https://www.orebro.se/kultur--fritid/fritid--aktiviteter/badplatser/hampetorp.html"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def fetch_official_page() -> str:
    parsed = urlparse(OFFICIAL_URL)
    if parsed.scheme != "https" or parsed.hostname not in {"orebro.se", "www.orebro.se"}:
        raise ValueError("källa är inte tillåten")
    req = urllib.request.Request(OFFICIAL_URL, headers={"User-Agent": "Hampetorp-content-check/1.0"})
    with urllib.request.urlopen(req, timeout=15) as response:
        final = urlparse(response.geturl())
        if final.scheme != "https" or final.hostname not in {"orebro.se", "www.orebro.se"}:
            raise ValueError("officiella källan omdirigerade till en otillåten värd")
        raw = response.read(2_000_000)
    return raw.decode("utf-8", "replace")


def parse_page(raw: str) -> str:
    parser = TextExtractor()
    parser.feed(raw)
    return " ".join(parser.parts)


def extract_coordinates(text: str) -> str | None:
    matches = re.findall(
        r"Gps-koordinater\s*:\s*latitud\s*(\d{1,2}\.\d+)\s*,?\s*longitud\s*(\d{1,3}\.\d+)",
        text, flags=re.IGNORECASE,
    )
    if len(matches) != 1:
        return None
    lat, lon = map(float, matches[0])
    if not (58.0 <= lat <= 60.0 and 14.0 <= lon <= 17.0):
        return None
    return f"{lat:.5f}, {lon:.5f}"


def extract_service_contact(text: str) -> tuple[str | None, str | None]:
    # Require the value close to the Servicecenter label; never scrape arbitrary
    # phone numbers/emails elsewhere on the municipal site.
    contexts = [m.group(0) for m in re.finditer(r".{0,240}Servicecenter.{0,240}", text, re.I)]
    if len(contexts) != 1:
        return None, None
    context = contexts[0]
    phones = set(re.findall(r"(?<!\d)0\d{1,3}[ -]?(?:\d[ -]?){5,8}\d(?!\d)", context))
    emails = set(x.lower() for x in re.findall(r"[\w.+-]+@orebro\.se", context, re.I))
    phone = next(iter(phones)) if len(phones) == 1 else None
    email = next(iter(emails)) if len(emails) == 1 else None
    # Normalize only whitespace; do not guess country codes or digits.
    return (re.sub(r"\s+", " ", phone).strip() if phone else None, email)


def refresh() -> dict:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fields = data.setdefault("fields", {})
    changes: list[str] = []
    try:
        raw = fetch_official_page()
        text = parse_page(raw)
        candidates = {
            "coordinates": extract_coordinates(text),
        }
        phone, email = extract_service_contact(text)
        candidates["service_phone"] = phone
        candidates["service_email"] = email
        for name, candidate in candidates.items():
            entry = fields[name]
            entry["checked_at"] = now
            if candidate:
                entry["status"] = "verified"
                if candidate != entry.get("value"):
                    entry["previous_value"] = entry.get("value")
                    entry["value"] = candidate
                    changes.append(name)
            else:
                # Leave the displayed value untouched. The last good value is
                # retained; this status makes an absent/ambiguous source visible.
                entry["status"] = "source_unavailable"
        data["last_error"] = None
    except Exception as exc:
        # Avoid exception strings that may echo request URLs or response data.
        data["last_error"] = f"Källkontroll misslyckades ({type(exc).__name__}); befintliga värden behålls."
        for name in ("coordinates", "service_phone", "service_email"):
            entry = fields.get(name)
            if entry is not None:
                entry["checked_at"] = now
                entry["status"] = "source_error"
    data["checked_at"] = now
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"changes": changes, "error": data.get("last_error"), "checked_at": now}


if __name__ == "__main__":
    print(json.dumps(refresh(), ensure_ascii=False))
