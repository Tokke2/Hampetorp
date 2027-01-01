import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import content_refresh
import build_site


class ContentRefreshTests(unittest.TestCase):
    def test_coordinates_require_labeled_single_pair_and_local_bounds(self):
        self.assertEqual(
            content_refresh.extract_coordinates(
                "GPS-koordinater: latitud 59.14492, longitud 15.66381"
            ),
            "59.14492, 15.66381",
        )
        self.assertIsNone(content_refresh.extract_coordinates(
            "GPS-koordinater: latitud 59.14492, longitud 15.66381; "
            "GPS-koordinater: latitud 59.14492, longitud 15.66381"
        ))
        self.assertIsNone(content_refresh.extract_coordinates(
            "GPS-koordinater: latitud 61.14492, longitud 15.66381"
        ))

    def test_contact_requires_unique_servicecenter_context(self):
        self.assertEqual(
            content_refresh.extract_service_contact(
                "Kontakta Servicecenter: 019-21 100 00, 211000@orebro.se"
            ),
            ("019-21 100 00", "211000@orebro.se"),
        )
        self.assertEqual(content_refresh.extract_service_contact(
            "Telefon 010-123 45 67, info@orebro.se"
        ), (None, None))

    def test_refresh_retains_values_when_source_has_no_unambiguous_candidate(self):
        original = {
            "version": 1,
            "fields": {
                key: {"value": value, "source": content_refresh.OFFICIAL_URL,
                      "checked_at": "old", "status": "verified"}
                for key, value in {
                    "coordinates": "59.14492, 15.66381",
                    "service_phone": "019-21 100 00",
                    "service_email": "211000@orebro.se",
                }.items()
            },
        }
        original["fields"]["manually_verified_fact"] = {
            "value": "464 km²", "source": "SMHI", "checked_at": "2026-12-13",
            "status": "verified_manual",
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "content.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(content_refresh, "DATA", path), patch.object(
                content_refresh, "fetch_official_page", return_value="<p>Ingen kontakttext</p>"
            ):
                result = content_refresh.refresh()
            after = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["changes"], [])
        for key in ("coordinates", "service_phone", "service_email"):
            field = after["fields"][key]
            self.assertEqual(field["value"], original["fields"][key]["value"])
            self.assertEqual(field["status"], "source_unavailable")
            self.assertNotEqual(field["checked_at"], "old")
        self.assertEqual(after["fields"]["manually_verified_fact"], original["fields"]["manually_verified_fact"])

    def test_build_uses_only_recorded_values_and_keeps_phone_link_valid(self):
        data = {
            "fields": {
                "coordinates": {"value": "59.12345, 15.67890", "checked_at": "2026-12-13T01:00:00+00:00"},
                "service_phone": {"value": "019-22 300 00"},
                "service_email": {"value": "service@orebro.se"},
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "content.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(build_site, "SITE_CONTENT", path):
                body = build_site.apply_verified_site_content(
                    "59.1449 / 15.6641 tel:+46192110000 019-21 100 00 "
                    "211000@orebro.se Kontrollerad {{COORD_CHECKED}}. "
                    "SCB:s folkmängds- och arealuppgifter har utelämnats tills Hampetorp-raden är verifierad."
                )
        self.assertIn("59.12345 / 15.67890", body)
        self.assertIn("tel:+46192230000", body)
        self.assertIn("019-22 300 00", body)
        self.assertIn("service@orebro.se", body)
        self.assertIn("2026-12-13", body)

    def test_fetch_rejects_official_page_redirect_outside_allowlist(self):
        class Response:
            def geturl(self):
                return "https://example.invalid/"
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, _limit):
                return b""

        with patch.object(content_refresh.urllib.request, "urlopen", return_value=Response()):
            with self.assertRaises(ValueError):
                content_refresh.fetch_official_page()


if __name__ == "__main__":
    unittest.main()
