"""Turn a list of commits into days, streaks and totals."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, tzinfo

from .scan import Commit

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def local_day(c: Commit, tz: tzinfo | None) -> date:
    return c.time.astimezone(tz).date()


def per_day(commits: list[Commit], tz: tzinfo | None = None) -> Counter:
    return Counter(local_day(c, tz) for c in commits)


def streaks(days: Counter, today: date) -> dict:
    """Current streak (today may still be empty) and the longest one ever seen."""
    current = 0
    d = today if days.get(today) else today - timedelta(days=1)
    while days.get(d):
        current += 1
        d -= timedelta(days=1)
    longest, start, end = 0, None, None
    run, run_start, prev = 0, None, None
    for d in sorted(k for k, v in days.items() if v):
        if prev is not None and d == prev + timedelta(days=1):
            run += 1
        else:
            run, run_start = 1, d
        if run > longest:
            longest, start, end = run, run_start, d
        prev = d
    return {"current": current, "today_done": bool(days.get(today)), "longest": longest,
            "longest_from": start.isoformat() if start else None,
            "longest_to": end.isoformat() if end else None}


GOAL_WEEKS = 12   # finished weeks shown next to the weekly goal


def goal(days: Counter, today: date, target: int, weeks: int = GOAL_WEEKS) -> dict | None:
    """Active days this week against a goal of `target` days a week (Monday to Sunday), and how
    the last `weeks` finished weeks did. None when the goal is switched off (0)."""
    if not target:
        return None
    monday = today - timedelta(days=today.weekday())

    def active(start: date, end: date) -> int:
        return sum(1 for i in range((end - start).days + 1) if days.get(start + timedelta(days=i)))

    now = active(monday, today)
    left = 6 - today.weekday()          # days after today in this week
    past = []
    for i in range(weeks, 0, -1):
        start = monday - timedelta(days=7 * i)
        past.append({"from": start.isoformat(), "active_days": active(start, start + timedelta(days=6))})
    run = 0
    for w in reversed(past):
        if w["active_days"] < target:
            break
        run += 1
    return {"target": target, "active_days": now, "met": now >= target,
            "needed": max(0, target - now),
            "reachable": now + left + (0 if days.get(today) else 1) >= target,
            "weeks": past, "weeks_met": sum(w["active_days"] >= target for w in past), "weeks_streak": run}


# What a commit was about, from its subject. A conventional prefix ("fix(scan): ...") wins;
# otherwise the first matching keyword rule. Order of KINDS is the display order.
KINDS = ("feature", "fix", "security", "docs", "tests", "deps", "ci", "refactor", "release", "other")
PREFIX = {"feat": "feature", "feature": "feature", "fix": "fix", "bugfix": "fix", "hotfix": "fix",
          "docs": "docs", "doc": "docs", "readme": "docs", "test": "tests", "tests": "tests",
          "deps": "deps", "build": "deps", "bump": "deps", "ci": "ci", "refactor": "refactor",
          "perf": "refactor", "style": "refactor", "release": "release", "security": "security",
          "sec": "security"}
_PREFIX_RE = re.compile(r"^([a-z]+)(?:\([^)]*\))?!?:\s")
RULES = (
    # "Olympos 0.10: the Chronos panel": a version that ships new work
    ("feature", re.compile(r"^[\w.-]+ v?\d+\.\d+(\.\d+)?: ")),
    ("release", re.compile(r"^(v\d+\.\d+|version \d|release\b)|\brelease\b")),
    ("security", re.compile(r"\b(security|secur\w*|vulnerab\w*|cve-\d+|harden\w*|escape\w*|csp)\b")),
    ("deps", re.compile(r"\b(deps?|dependenc\w*|bump\w*|cargo update|npm update|upgrade\w*|lockfile)\b")),
    ("fix", re.compile(r"\b(fix(?:e[sd]|ing)?|bugs?|crash\w*|typos?|broken|regression)\b")),
    ("tests", re.compile(r"\btests?\b")),
    ("ci", re.compile(r"\b(ci|workflows?|github actions)\b")),
    ("docs", re.compile(r"\b(readme|docs?|screenshots?|guide|explain\w*|changelog)\b")),
    ("refactor", re.compile(r"\b(refactor\w*|clean ?up|rename\w*|simplif\w*|faster|smaller)\b")),
    ("feature", re.compile(r"^(add|new|support|show|let|allow|implement)\b|\b(adds?|new)\b")),
)


def kind(subject: str) -> str:
    s = subject.strip().lower()
    m = _PREFIX_RE.match(s)
    if m and m.group(1) in PREFIX:
        return PREFIX[m.group(1)]
    if m and m.group(1) == "chore":
        return "deps" if "dep" in s else "other"
    for name, rule in RULES:
        if rule.search(s):
            return name
    return "other"


def kinds(commits: list[Commit]) -> list[dict]:
    """Commits per kind, most first (ties in KINDS order), empty kinds left out."""
    n = Counter(kind(c.subject) for c in commits)
    return [{"kind": k, "commits": n[k]} for k in sorted((k for k in KINDS if n[k]), key=lambda k: -n[k])]


def levels(days: Counter) -> dict[date, int]:
    """0 for no commits, 1-4 by quarters of the busy days (like a contribution graph)."""
    counts = sorted(v for v in days.values() if v)
    if not counts:
        return {}
    cuts = [counts[min(len(counts) - 1, int(len(counts) * q))] for q in (0.25, 0.5, 0.75)]

    def level(n: int) -> int:
        if n <= 0:
            return 0
        return 1 + sum(n > c for c in cuts)

    return {d: level(n) for d, n in days.items()}


def by_repo(commits: list[Commit], tz: tzinfo | None = None) -> list[dict]:
    rows: dict[str, dict] = defaultdict(lambda: {"commits": 0, "added": 0, "deleted": 0, "days": set(),
                                                  "last": None})
    for c in commits:
        r = rows[c.repo]
        r["commits"] += 1
        r["added"] += c.added
        r["deleted"] += c.deleted
        r["days"].add(local_day(c, tz))
        if r["last"] is None or c.time > r["last"]:
            r["last"] = c.time
    out = [{"repo": name, "commits": r["commits"], "added": r["added"], "deleted": r["deleted"],
            "active_days": len(r["days"]), "last": r["last"].isoformat()} for name, r in rows.items()]
    out.sort(key=lambda r: (-r["commits"], r["repo"].lower()))
    return out


def window(commits: list[Commit], start: date, end: date, tz: tzinfo | None = None) -> list[Commit]:
    """Commits whose local day is in [start, end]."""
    return [c for c in commits if start <= local_day(c, tz) <= end]


def period(commits: list[Commit], start: date, end: date, tz: tzinfo | None = None) -> dict:
    sel = window(commits, start, end, tz)
    days = per_day(sel, tz)
    return {"from": start.isoformat(), "to": end.isoformat(), "commits": len(sel),
            "active_days": len(days), "repos": len({c.repo for c in sel}),
            "added": sum(c.added for c in sel), "deleted": sum(c.deleted for c in sel),
            "top": by_repo(sel, tz)[:5]}


def summarize(commits: list[Commit], now: datetime, days: int = 365, repos_scanned: int = 0,
              tz: tzinfo | None = None, recent: int = 30, week_goal: int = 0) -> dict:
    """Everything the terminal, the page and the JSON output show."""
    tz = tz or now.tzinfo
    today = now.astimezone(tz).date()
    first = today - timedelta(days=days - 1)
    sel = sorted(window(commits, first, today, tz), key=lambda c: c.time)
    daily = per_day(sel, tz)
    week_start = today - timedelta(days=today.weekday())
    last_week_start = week_start - timedelta(days=7)
    hours = Counter(c.time.astimezone(tz).hour for c in sel)
    weekdays = Counter(c.time.astimezone(tz).weekday() for c in sel)
    busiest = max(daily.items(), key=lambda kv: (kv[1], kv[0]), default=None)
    lv = levels(daily)
    return {
        "today": today.isoformat(),
        "range": {"from": first.isoformat(), "to": today.isoformat(), "days": days},
        "repos_scanned": repos_scanned,
        "totals": {"commits": len(sel), "active_days": len(daily), "repos": len({c.repo for c in sel}),
                   "added": sum(c.added for c in sel), "deleted": sum(c.deleted for c in sel)},
        "streak": streaks(daily, today),
        "busiest_day": {"date": busiest[0].isoformat(), "commits": busiest[1]} if busiest else None,
        "today_commits": daily.get(today, 0),
        "this_week": period(sel, week_start, today, tz),
        # The goal looks at every commit given, not only the chosen range (12 weeks even for "30 days").
        "goal": goal(per_day(commits, tz), today, week_goal),
        "last_week": period(sel, last_week_start, week_start - timedelta(days=1), tz),
        "hours": [hours.get(h, 0) for h in range(24)],
        "weekdays": [weekdays.get(w, 0) for w in range(7)],
        "days": {d.isoformat(): [n, lv.get(d, 0)] for d, n in sorted(daily.items())},
        "repos": by_repo(sel, tz),
        "kinds": kinds(sel),
        "recent": [{"repo": c.repo, "time": c.time.isoformat(), "subject": c.subject,
                    "added": c.added, "deleted": c.deleted} for c in reversed(sel[-recent:])],
    }


# Two periods side by side ("chronos compare").
SPANS = ("week", "month")


def spans(today: date, span: str) -> tuple[tuple[date, date], tuple[date, date]]:
    """The period ending today and the one before it, of the same length.

    "week": Monday to today against the same days of last week; "month": the 1st to today
    against the same days of last month (cut at its end); a number N: the last N days
    against the N days before them."""
    if span == "week":
        start = today - timedelta(days=today.weekday())
        return (start, today), (start - timedelta(days=7), today - timedelta(days=7))
    if span == "month":
        prev_end = today.replace(day=1) - timedelta(days=1)
        prev_start = prev_end.replace(day=1)
        return (today.replace(day=1), today), (prev_start, prev_start.replace(day=min(today.day, prev_end.day)))
    if not span.isdigit() or not 1 <= int(span) <= 1830:
        raise ValueError("span must be week, month or a number of days from 1 to 1830")
    n = int(span)
    start = today - timedelta(days=n - 1)
    return (start, today), (start - timedelta(days=n), start - timedelta(days=1))


def parse_range(text: str) -> tuple[date, date]:
    """'2026-11-01:2026-11-30' -> (first, last); raises ValueError."""
    a, sep, b = text.partition(":")
    if not sep:
        raise ValueError(f"{text!r}: write a range as FROM:TO, e.g. 2026-11-01:2026-11-30")
    first, last = date.fromisoformat(a.strip()), date.fromisoformat(b.strip())
    if last < first:
        raise ValueError(f"{text!r}: the range ends before it starts")
    return first, last


def _change(now: float, before: float) -> dict:
    return {"diff": round(now - before, 2), "percent": round(100 * (now - before) / before) if before else None}


def compare(commits: list[Commit], a: tuple[date, date], b: tuple[date, date],
            tz: tzinfo | None = None) -> dict:
    """Period a (usually the recent one) next to period b, with the change from b to a."""
    out = {}
    for key, (start, end) in (("a", a), ("b", b)):
        p = period(commits, start, end, tz)
        length = (end - start).days + 1
        p["days"] = length
        p["per_day"] = round(p["commits"] / length, 2)
        p["kinds"] = kinds(window(commits, start, end, tz))
        out[key] = p
    out["change"] = {k: _change(out["a"][k], out["b"][k])
                     for k in ("commits", "active_days", "repos", "added", "deleted", "per_day")}
    return out
