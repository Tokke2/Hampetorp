import tempfile
import unittest
from pathlib import Path

from site_quality_check import SiteAudit


class SiteQualityAuditTests(unittest.TestCase):
    def test_local_links_fragments_and_empty_decorative_alt_are_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(
                '<html><body><a href="page.html#ok">Page</a>'
                '<img src="x.png" alt=""></body></html>', encoding="utf-8")
            (root / "page.html").write_text('<h2 id="ok">OK</h2>', encoding="utf-8")
            (root / "x.png").write_bytes(b"image")
            errors, external, count = SiteAudit(root).run()
        self.assertEqual(errors, [])
        self.assertEqual(external, set())
        self.assertEqual(count, 2)

    def test_missing_file_fragment_and_alt_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(
                '<a href="missing.html#nope">bad</a><img src="x.png">', encoding="utf-8")
            errors, _, _ = SiteAudit(root).run()
        self.assertTrue(any("saknad fil" in error for error in errors))
        self.assertTrue(any("saknar alt" in error for error in errors))

    def test_github_pages_absolute_url_is_checked_as_internal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(
                '<a href="https://tokke2.github.io/Hampetorp/kontakt.html">Kontakt</a>',
                encoding="utf-8")
            (root / "kontakt.html").write_text('<h1>Kontakt</h1>', encoding="utf-8")
            errors, external, _ = SiteAudit(root).run()
        self.assertEqual(errors, [])
        self.assertEqual(external, set())


if __name__ == "__main__":
    unittest.main()
