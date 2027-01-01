import unittest
from datetime import date, timedelta
from pathlib import Path

import robot

ROOT = Path(__file__).resolve().parents[1]


class MarketplaceExpiryTests(unittest.TestCase):
    def test_manual_marketplace_imports_are_removed_by_seven_day_limit(self):
        today = date.today()
        data = {
            "annonser": [
                {"rubrik": "Utgången osåld", "uppsatt": (today - timedelta(days=7)).isoformat()},
                {"rubrik": "Aktiv", "uppsatt": (today - timedelta(days=6)).isoformat()},
                {"rubrik": "Såld utgången", "uppsatt": (today - timedelta(days=4)).isoformat(),
                 "markerad_sald": (today - timedelta(days=3)).isoformat()},
                {"rubrik": "Nyligen såld", "uppsatt": (today - timedelta(days=4)).isoformat(),
                 "markerad_sald": (today - timedelta(days=2)).isoformat()},
            ],
            "arkiv": [],
        }
        removed = robot.prune_ads(data)
        self.assertEqual(removed, 2)
        self.assertEqual({ad["rubrik"] for ad in data["annonser"]}, {"Aktiv", "Nyligen såld"})
        self.assertEqual({ad["rubrik"] for ad in data["arkiv"]}, {"Utgången osåld", "Såld utgången"})

    def test_site_and_admin_guide_cover_self_publication_for_both_types(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        backend = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        guide = (ROOT / "upprop-backend/LÄS-MIG.md").read_text(encoding="utf-8")
        self.assertIn("PUBLIC_REQUEST_TTL_MS = 7 * 24 * 60 * 60 * 1000", backend)
        self.assertIn("expiresAt: now + PUBLIC_REQUEST_TTL_MS", backend)
        self.assertIn("action:'public-ad'", source)
        self.assertIn("action=public-ads", source)
        self.assertIn("action:'public-ad-message'", source)
        self.assertIn("authorizePublicRequestExpiry", source)
        self.assertIn("https://script.google.com/home", source)
        self.assertIn("https://github.com/Tokke2/Hampetorp/settings/variables/actions", source)
        self.assertIn("&lt;&gt;</code>-ikonen", source)
        self.assertIn("Körningen har slutförts", source)
        self.assertIn("Utlösare", source)
        self.assertIn("annons.html?id=", source)
        self.assertIn('id="ks-telefon" name="telefon" type="tel" required', source)
        self.assertIn("phone:form.querySelector('#ks-telefon').value.trim()", source)
        self.assertIn("emailPublic:form.querySelector('#ks-epost-offentlig').checked", source)
        self.assertIn('id="ks-epost-offentlig" type="checkbox"', source)
        self.assertIn("Telefonnummer (visas offentligt)", source)
        self.assertIn("publicRequestGet", backend)
        self.assertIn("phone: String(record.phone || '')", backend)
        self.assertIn("if (record.emailPublic === true)", backend)
        self.assertIn("visas offentligt som klickbar ringlänk", guide)
        self.assertIn("E-postadressen är privat som standard för båda typerna", guide)
        self.assertIn("privat", guide)


if __name__ == "__main__":
    unittest.main()
