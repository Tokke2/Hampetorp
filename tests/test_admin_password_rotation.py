import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AdminPasswordRotationTests(unittest.TestCase):
    def test_backend_requires_rotation_after_sixty_days(self):
        script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const properties = {admin_password_changed: String(Date.now() - 59 * 24 * 60 * 60 * 1000)};
const context = {
  PropertiesService: {
    getScriptProperties: () => ({getProperty: key => properties[key] || ''})
  }
};
vm.runInNewContext(source, context);
if (context.passwordDue() !== false) throw new Error('Rotation must not be due before 60 days');
properties.admin_password_changed = String(Date.now() - 60 * 24 * 60 * 60 * 1000);
if (context.passwordDue() !== true) throw new Error('Rotation must be due at 60 days');
delete properties.admin_password_changed;
if (context.passwordDue() !== true) throw new Error('Missing password age must require rotation');
"""
        result = subprocess.run(
            ["node", "-e", script, str(ROOT / "upprop-backend/UPPROP.gs")],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ui_and_docs_describe_two_month_rotation_and_backend_version(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        docs = (ROOT / "upprop-backend/LÄS-MIG.md").read_text(encoding="utf-8")
        self.assertIn("var 60:e dag (ungefär varannan månad)", source)
        self.assertIn("admin-robot-log-v19-public-contact-phone", source)
        self.assertIn("60 dagar (ungefär varannan månad)", docs)
        self.assertIn("admin-robot-log-v19-public-contact-phone", docs)


if __name__ == "__main__":
    unittest.main()
