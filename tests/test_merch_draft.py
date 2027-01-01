import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MerchDraftTests(unittest.TestCase):
    def test_merch_draft_is_kept_out_of_public_site_and_sitemap(self):
        draft = ROOT / "_drafts/merch.html"
        self.assertTrue(draft.is_file())
        self.assertFalse((ROOT / "merch.html").exists())
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        self.assertNotIn("merch", sitemap.lower())
        self.assertIn('name="robots" content="noindex, nofollow"', draft.read_text(encoding="utf-8"))

    def test_merch_draft_uses_placeholders_and_requires_public_contact_review(self):
        draft = (ROOT / "_drafts/merch.html").read_text(encoding="utf-8")
        self.assertIn("[Produktnamn]", draft)
        self.assertIn("[Bekräftat pris]", draft)
        self.assertIn("godkänd offentlig kontaktadress", draft)
        self.assertIn("Jekyll håller _drafts/ utanför den publicerade sajten", draft)


if __name__ == "__main__":
    unittest.main()
