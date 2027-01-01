import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HeaderScrollPerformanceTests(unittest.TestCase):
    def test_scroll_handler_avoids_layout_measurements_and_writes(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        match = re.search(
            r"window\.addEventListener\('scroll',function\(\)\{(.*?)\},\{passive:true\}\);",
            source,
            re.S,
        )
        self.assertIsNotNone(match, "Expected a passive, throttled header scroll handler")
        handler = match.group(1)
        self.assertIn("window.requestAnimationFrame", handler)
        self.assertNotIn("getBoundingClientRect", handler)
        self.assertNotIn("updateStickyOffset", handler)
        self.assertIn("applyCompactHeader()", handler)

    def test_compact_header_does_not_change_layout_dimensions(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertNotIn(".site-header.is-compact .header-inner", source)
        self.assertNotIn(".site-header.is-compact .brand img", source)
        self.assertNotIn(".site-header.is-compact .main-nav", source)
        self.assertIn("alreadyCompact?y>32:y>48", source)


if __name__ == "__main__":
    unittest.main()
