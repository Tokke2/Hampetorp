import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AppsScriptSyncWorkflowTests(unittest.TestCase):
    def test_daily_job_is_limited_to_default_branch_and_has_explicit_auth_gate(self):
        workflow = (ROOT / ".github/workflows/apps-script-sync.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "17 4 * * *"', workflow)
        self.assertIn("github.event.repository.default_branch", workflow)
        self.assertIn("secrets.CLASP_CREDENTIALS", workflow)
        self.assertIn("vars.CLASP_SCRIPT_ID", workflow)
        self.assertIn("vars.CLASP_DEPLOYMENT_ID", workflow)
        self.assertIn("configured=false", workflow)

    def test_sync_compares_source_and_redeploys_existing_deployment_only_when_needed(self):
        workflow = (ROOT / ".github/workflows/apps-script-sync.yml").read_text(encoding="utf-8")
        self.assertIn("clasp pull", workflow)
        self.assertIn("-name '*.gs' -o -name '*.js'", workflow)
        self.assertIn("BACKEND_VERSION", workflow)
        self.assertIn("cmp -s", workflow)
        self.assertIn("clasp push --force", workflow)
        self.assertIn("clasp create-deployment --deploymentId", workflow)
        self.assertIn("GitHub source sha256:", workflow)
        self.assertIn("steps.compare.outputs.deploy == 'true'", workflow)

    def test_deployment_setup_documentation_warns_about_live_source_of_truth(self):
        docs = (ROOT / "upprop-backend/LÄS-MIG.md").read_text(encoding="utf-8")
        self.assertIn("CLASP_CREDENTIALS", docs)
        self.assertIn("CLASP_SCRIPT_ID", docs)
        self.assertIn("CLASP_DEPLOYMENT_ID", docs)
        self.assertIn("standardgrenen", docs)
        self.assertIn("OAuth-uppdateringstoken", docs)


if __name__ == "__main__":
    unittest.main()
