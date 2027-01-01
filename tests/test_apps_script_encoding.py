import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AppsScriptEncodingTests(unittest.TestCase):
    def test_swedish_entities_are_decoded_before_email_html_escaping(self):
        script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const context = {};
vm.runInNewContext(source, context);
const cases = [
  ['Gemensam n&#228;mnd f&#246;r f&#246;retagsh&#228;lsov&#229;rd', 'Gemensam nämnd för företagshälsovård'],
  ['&#197;ngstr&#246;m &amp; &#214;rebro', 'Ångström & Örebro'],
  ['&aring; &auml; &ouml; &Aring; &Auml; &Ouml;', 'å ä ö Å Ä Ö'],
  ['hex: &#xE5;&#xE4;&#xF6;', 'hex: åäö']
];
for (const [input, expected] of cases) {
  const actual = context.forskningsRenText(input);
  if (actual !== expected) throw new Error(JSON.stringify({input, expected, actual}));
}
"""
        result = subprocess.run(
            ["node", "-e", script, str(ROOT / "upprop-backend/UPPROP.gs")],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_html_metadata_is_normalized_before_being_added_to_email(self):
        source = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        self.assertIn("var title = forskningsRenText(forskningsMeta", source)
        self.assertIn("var summary = forskningsRenText(forskningsMeta", source)


if __name__ == "__main__":
    unittest.main()
