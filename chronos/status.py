"""A small status file for dashboards (Olympos): streak, today, this week. No messages, no addresses."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

DEFAULT_PATH = Path("~/.local/state/chronos/status.json")


def snapshot(s: dict, now: datetime) -> dict:
    """The parts of a summary a dashboard needs: counts and project names only, never commit messages."""
    today = date.fromisoformat(s["today"])
    days = s.get("days") or {}
    last7 = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]

    def week(w: dict) -> dict:
        return {"from": w["from"], "commits": w["commits"], "active_days": w["active_days"], "repos": w["repos"],
                "top": [{"repo": r["repo"], "commits": r["commits"]} for r in w.get("top", [])[:3]]}

    return {
        "version": s.get("version"),
        "time": now.isoformat(timespec="seconds"),
        "today": s["today"],
        "today_commits": s["today_commits"],
        "streak": {k: s["streak"][k] for k in ("current", "today_done", "longest")},
        "this_week": week(s["this_week"]),
        "last_week": week(s["last_week"]),
        "last_7_days": [days.get(d, [0, 0])[0] for d in last7],
        "goal": ({k: s["goal"][k] for k in ("target", "active_days", "met", "needed", "reachable", "weeks_met",
                                             "weeks_streak")} if s.get("goal") else None),
        "demo": bool(s.get("demo")),
    }


def save(snap: dict, path: Path) -> Path:
    """Write atomically (a reader never sees half a file), readable by the user only."""
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".status-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=2)
            f.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path
