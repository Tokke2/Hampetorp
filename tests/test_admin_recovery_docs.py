import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AdminRecoveryTests(unittest.TestCase):
    def test_password_recovery_is_admin_only_and_not_blocked_by_campaign_pause(self):
        source = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        helper = re.search(r"function notifyAdminSecurity\(subject, text\)\s*\{(.*?)\n\}", source, re.S)
        reset = re.search(r"function adminResetRequest\(\)\s*\{(.*?)\n\}", source, re.S)
        self.assertIsNotNone(helper)
        self.assertIsNotNone(reset)
        self.assertIn("admin_email", helper.group(1))
        self.assertIn("MailApp.sendEmail", helper.group(1))
        self.assertNotIn("externalEmailsEnabled", helper.group(1))
        self.assertNotIn("externalEmailsEnabled", reset.group(1))
        self.assertIn("notifyAdminSecurity", reset.group(1))
        self.assertIn("admin_reset_expiry", reset.group(1))

    def test_reset_code_is_short_lived_and_single_use_after_password_change(self):
        source = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        self.assertIn("now + 15 * 60 * 1000", source)
        self.assertIn("attempts > 5", source)
        self.assertIn("'admin_reset_hash','admin_reset_salt','admin_reset_expiry','admin_reset_attempts'", source)
        self.assertIn("admin-robot-log-v19-public-contact-phone", source)


if __name__ == "__main__":
    unittest.main()
