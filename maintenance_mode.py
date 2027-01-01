#!/usr/bin/env python3
"""Toggle the static-site maintenance overlay used by the daily publish workflow."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATUS_FILE = BASE / "maintenance.json"


def set_maintenance(enabled: bool, path: Path = STATUS_FILE) -> bool:
    """Set the requested state; return True only if the file changed."""
    current = {}
    if path.exists():
        try:
            current = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            # A corrupt state is treated as unlocked. The workflow writes a
            # complete replacement before it starts other site modifications.
            current = {}
    if current.get("enabled") is enabled and current.get("message") == (
        "Webbplatsen uppdateras just nu. Försök igen om en liten stund."
    ):
        return False
    payload = {
        "enabled": enabled,
        "message": "Webbplatsen uppdateras just nu. Försök igen om en liten stund.",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in {"enable", "disable"}:
        sys.exit("Användning: python3 maintenance_mode.py enable|disable")
    changed = set_maintenance(sys.argv[1] == "enable")
    print("Underhållsläge " + ("aktiverat" if sys.argv[1] == "enable" else "avslutat") +
          ("." if changed else " (oförändrat)."))


if __name__ == "__main__":
    main()
