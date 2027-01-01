import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import maintenance_mode
import wait_for_pages
from build_site import JS


class MaintenanceStateTests(unittest.TestCase):
    def test_toggle_is_idempotent_and_unlocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "maintenance.json"
            path.write_text(json.dumps({"enabled": False, "message":
                "Webbplatsen uppdateras just nu. Försök igen om en liten stund.",
                "updated_at": "old"}), encoding="utf-8")
            self.assertTrue(maintenance_mode.set_maintenance(True, path))
            locked = json.loads(path.read_text(encoding="utf-8"))
            self.assertIs(locked["enabled"], True)
            self.assertNotEqual(locked["updated_at"], "old")
            stamp = locked["updated_at"]
            self.assertFalse(maintenance_mode.set_maintenance(True, path))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["updated_at"], stamp)
            self.assertTrue(maintenance_mode.set_maintenance(False, path))
            unlocked = json.loads(path.read_text(encoding="utf-8"))
            self.assertIs(unlocked["enabled"], False)

    def test_corrupt_state_is_replaced_with_requested_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "maintenance.json"
            path.write_text("not json", encoding="utf-8")
            self.assertTrue(maintenance_mode.set_maintenance(False, path))
            self.assertIs(json.loads(path.read_text(encoding="utf-8"))["enabled"], False)


class PagesWaitTests(unittest.TestCase):
    def test_shared_site_script_polls_status_and_reloads_after_unlock(self):
        self.assertIn("fetch(maintenanceUrl.href,{cache:'no-store'})", JS)
        self.assertIn("window.setInterval(updateMaintenance,12000)", JS)
        self.assertIn("window.location.reload()", JS)
        self.assertIn("role','alertdialog", JS)

    def test_only_matches_new_deployment_for_expected_main_commit(self):
        threshold = datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc)
        runs = [
            {"databaseId": 1, "workflowName": "pages-build-deployment",
             "headBranch": "main", "headSha": "abc", "createdAt": "2026-12-13T00:00:00Z"},
            {"databaseId": 2, "workflowName": "pages-build-deployment",
             "headBranch": "main", "headSha": "def", "createdAt": "2026-12-13T00:01:00Z"},
            {"databaseId": 3, "workflowName": "pages-build-deployment",
             "headBranch": "main", "headSha": "abc", "createdAt": "2026-12-13T00:02:00Z"},
        ]
        matched = wait_for_pages.page_runs_for_commit(runs, "main", "abc", threshold)
        self.assertEqual([r["databaseId"] for r in matched], [3])


if __name__ == "__main__":
    unittest.main()
