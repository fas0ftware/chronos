"""python -m chronos [summary | week | compare | json | status | svg | serve | weekly | remind]"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from . import __version__, config, notify, render, scan, stats, status


GOAL_DAYS = 7 * (stats.GOAL_WEEKS + 1)


def load(settings: config.Settings | None, demo: bool, days: int, now: datetime) -> tuple[list, int]:
    """Commits of the last `days` days (and a little more) and how many repositories were read."""
    if demo:
        from .demo import commits as demo_commits
        return demo_commits(now, days + 7), 13
    return scan.collect(settings, days + 1, now)


def build(settings: config.Settings | None, demo: bool, days: int, now: datetime | None = None) -> dict:
    now = now or datetime.now().astimezone()
    # Extra days so "last week" and the weekly goal's finished weeks are complete for short ranges.
    found, repos = load(settings, demo, max(days, GOAL_DAYS), now)
    goal = settings.week_goal if settings else config.Settings().week_goal
    summary = stats.summarize(found, now, days, repos, week_goal=goal)
    summary["version"] = __version__
    summary["demo"] = demo
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="chronos", description="A diary of your commits across every local repository.")
    p.add_argument("--version", action="version", version=f"chronos {__version__}")
    p.add_argument("--config", type=Path, help="settings file (default: chronos.toml or ~/.config/chronos/config.toml)")
    p.add_argument("--demo", action="store_true", help="made-up commits instead of your repositories")
    p.add_argument("--days", type=int, default=365, help="how far back (default 365)")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("summary", help="totals, streaks, heatmap and projects (default)")
    sub.add_parser("week", help="this week against last week")
    cmp = sub.add_parser("compare", help="two periods side by side (default: last 30 days against the 30 before)")
    cmp.add_argument("span", nargs="?", default="30", help="week, month or a number of days (default 30)")
    cmp.add_argument("--a", metavar="FROM:TO", help="first period, e.g. 2026-11-01:2026-11-30 (needs --b)")
    cmp.add_argument("--b", metavar="FROM:TO", help="second period to set against it")
    cmp.add_argument("--json", action="store_true", help="as JSON")
    sub.add_parser("json", help="everything as JSON")
    svg = sub.add_parser("svg", help="heatmap image without project names (for a README)")
    svg.add_argument("-o", "--output", type=Path, help="write here instead of stdout")
    svg.add_argument("--title", default="Commits")
    srv = sub.add_parser("serve", help="the page on http://127.0.0.1:8747")
    srv.add_argument("--port", type=int, default=8747)
    st = sub.add_parser("status", help="streak, today and this week as a small JSON file (for Olympos)")
    st.add_argument("--save", nargs="?", const=status.DEFAULT_PATH, type=Path, metavar="PATH",
                    help=f"write it here instead of stdout (default {status.DEFAULT_PATH})")
    wk = sub.add_parser("weekly", help="send last week's summary to Iris")
    wk.add_argument("--dry-run", action="store_true", help="print instead of sending")
    rm = sub.add_parser("remind", help="tell Iris when today would break a streak")
    rm.add_argument("--dry-run", action="store_true", help="print instead of sending")
    args = p.parse_args(argv)
    cmd = args.cmd or "summary"
    if not 1 <= args.days <= 3660:
        p.error("--days must be from 1 to 3660")

    try:
        settings = None if args.demo else config.load(args.config)
    except config.ConfigError as exc:
        print(f"chronos: {exc}", file=sys.stderr)
        return 2

    if cmd == "serve":
        from .web import Cache, serve
        serve(Cache(lambda days: build(settings, args.demo, days)), args.port,
              Cache(lambda span: compare_build(settings, args.demo, span)))
        return 0

    if cmd == "compare":
        return compare(p, args, settings)

    s = build(settings, args.demo, args.days)
    color = render.color_on()
    if cmd == "summary":
        print(render.summary_text(s, color))
    elif cmd == "week":
        print(render.week_text(s, color))
    elif cmd == "json":
        json.dump(s, sys.stdout, indent=2)
        print()
    elif cmd == "status":
        snap = status.snapshot(s, datetime.now().astimezone())
        if args.save:
            status.save(snap, args.save)
        else:
            json.dump(snap, sys.stdout, indent=2)
            print()
    elif cmd == "svg":
        text = render.heatmap_svg(s, args.title)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
    elif cmd in ("weekly", "remind"):
        if cmd == "weekly":
            msg = notify.weekly_message(s)
        else:
            after = settings.remind_after if settings else 20
            now = datetime.now().astimezone()
            url = settings.iris_url if settings else ""
            if url and not args.dry_run:
                # Iris with tasks: open the task while the streak is at risk, close it once it is not.
                import urllib.error
                try:
                    r = notify.sync_tasks(url, notify.streak_tasks(s, now, after, settings.lang))
                    print(f"Iris: {r.get('new', 0)} new, {r.get('gone', 0)} closed")
                    return 0
                except urllib.error.HTTPError as exc:
                    if exc.code != 404:      # 404: an older Iris without tasks, send a message instead
                        print(f"chronos: Iris refused the task: {exc}", file=sys.stderr)
                        return 1
                except (OSError, ValueError) as exc:
                    print(f"chronos: could not reach Iris: {exc}", file=sys.stderr)
                    return 1
            msg = notify.reminder(s, now, after)
            if msg is None:
                return 0
        url = settings.iris_url if settings else ""
        if args.dry_run or not url:
            if not url and not args.dry_run:
                print("chronos: iris_url is not set; printing instead", file=sys.stderr)
            print(f"{msg[0]}\n{msg[1]}")
            return 0
        try:
            notify.send(url, *msg)
        except (OSError, ValueError) as exc:
            print(f"chronos: could not send: {exc}", file=sys.stderr)
            return 1
    return 0


def compare_periods(settings: config.Settings | None, demo: bool, a: tuple, b: tuple, now: datetime) -> dict:
    first = min(a[0], b[0])
    found, _ = load(settings, demo, (now.date() - first).days + 1, now)
    out = stats.compare(found, a, b, now.tzinfo)
    out["demo"] = demo
    return out


def compare_build(settings: config.Settings | None, demo: bool, span: str) -> dict:
    """For the page: the period ending today against the one before it."""
    now = datetime.now().astimezone()
    a, b = stats.spans(now.date(), span)
    out = compare_periods(settings, demo, a, b, now)
    out["span"] = span
    return out


def compare(p: argparse.ArgumentParser, args: argparse.Namespace, settings: config.Settings | None) -> int:
    now = datetime.now().astimezone()
    today = now.date()
    try:
        if args.a or args.b:
            if not (args.a and args.b):
                p.error("--a and --b go together")
            a, b = stats.parse_range(args.a), stats.parse_range(args.b)
        else:
            a, b = stats.spans(today, args.span)
    except ValueError as exc:
        p.error(str(exc))
    first = min(a[0], b[0])
    if max(a[0], b[0]) > today or (today - first).days > 3660:
        p.error("periods must start within the last 10 years and not in the future")
    c = compare_periods(settings, args.demo, a, b, now)
    if args.json:
        json.dump(c, sys.stdout, indent=2)
        print()
    else:
        print(render.compare_text(c, render.color_on()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
