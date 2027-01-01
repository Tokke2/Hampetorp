import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AdminTestmailEmailTests(unittest.TestCase):
    def test_authenticated_admin_email_is_returned_for_prefill(self):
        source = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        self.assertIn("email: props().getProperty('admin_email') || ''", source)
        self.assertIn("function hamta(d)", source)
        self.assertIn("if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'}", source)

    def test_admin_ui_prefills_test_recipient_after_login_or_backend_check(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("showAdmin(d.email)", source)
        self.assertIn("if(d.email){document.getElementById('server-testmail-till').value=d.email", source)
        self.assertIn("id=\"server-testmail-till\" type=\"email\"", source)
        self.assertIn("sessionStorage.setItem('htp_admin_email',d.email)", source)


if __name__ == "__main__":
    unittest.main()
