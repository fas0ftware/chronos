# Chronos

[![CI](https://github.com/fas0ftware/chronos/actions/workflows/ci.yml/badge.svg)](https://github.com/fas0ftware/chronos/actions/workflows/ci.yml)
![Version](https://img.shields.io/badge/version-0.6.0-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)

A diary of your commits across every repository on your machine: how many you made today
and this week, how long your streak is, which projects got your time, and at what hours.
Private and unpushed work counts too, because it reads the local repositories, not GitHub.

Named after the Greek god of time.

![Chronos page (demo data)](docs/page.png)

<details>
<summary>Phone, terminal</summary>

![Phone](docs/page-mobile.png)
![Terminal summary](docs/summary-demo.svg)
![Two periods side by side](docs/compare-demo.svg)

</details>

The screenshots use the built-in demo data (`--demo`): made-up commits on the author's public
project names.

## Contents

- [What it shows](#what-it-shows)
- [Quick start](#quick-start)
- [Two periods side by side](#two-periods-side-by-side)
- [A heatmap for your profile README](#a-heatmap-for-your-profile-readme)
- [Reminders and the weekly summary](#reminders-and-the-weekly-summary)
- [A status file for dashboards](#a-status-file-for-dashboards)
- [Settings](#settings)
- [Security and privacy](#security-and-privacy)
- [Testing](#testing)
- [Project layout](#project-layout)
- [Roadmap](#roadmap)

## What it shows

| | |
|---|---|
| **Totals** | commits, active days, projects, lines added and removed in the chosen period (30 days to a year) |
| **Streak** | days in a row with at least one commit. An empty *today* does not break it yet: it says "nothing yet today" until midnight |
| **Longest streak** | with its first and last day |
| **This week** | Monday to today, against the whole of last week |
| **Weekly goal** | a ring with this week's active days against `week_goal` (default 5 days a week), how many more days reach it, and the last 12 finished weeks as squares: met, partly, empty. Weeks run Monday to Sunday |
| **Heatmap** | one square per day, darker for busier days (the four shades are quarters of your own busy days, so a quiet year still shows its pattern) |
| **Hours and weekdays** | when your commits happen |
| **What the commits were about** | feature, fix, security, docs, tests, deps, CI, refactor, release or other, read from each subject: a conventional prefix (`fix(scan): ...`) first, otherwise words such as "fix", "README", "tests", "deps". A "Project 0.4: ..." subject counts as a feature. Also the last line of the terminal summary |
| **Projects** | commits, active days, lines and last commit per repository |
| **Latest commits** | the last 30, newest first |

Each commit is counted once even if it sits in two clones or on several branches. Merge
commits are left out. Days follow your computer's time zone.

## Quick start

Python 3.11 or newer, no packages to install.

```bash
git clone https://github.com/fas0ftware/chronos && cd chronos
python -m chronos --demo                 # try it on made-up commits
cp chronos.example.toml chronos.toml     # then set roots (and authors)
python -m chronos                        # summary in the terminal
python -m chronos week                   # this week against last week
python -m chronos compare month          # this month against the same days of last month
python -m chronos serve                  # the page on http://127.0.0.1:8747
python -m chronos json                   # everything as JSON
```

Without a settings file it looks at the current folder and the folders under it.
`--days N` changes the period (default 365).

## Two periods side by side

```bash
python -m chronos compare                # last 30 days against the 30 before (any number: compare 90)
python -m chronos compare week           # Monday to today against the same days of last week
python -m chronos compare month          # the 1st to today against the same days of last month
python -m chronos compare --a 2026-11-01:2026-11-30 --b 2026-10-01:2026-10-31
python -m chronos compare month --json   # the same as JSON
```

The page has the same table above the heatmap (*Against the period before*: last 30 days,
this week, this month or last 90 days), from `GET /api/compare?span=30|week|month|90`.

```
Chronos · 30 days against 30 days
                 2026-11-07 → 2026-12-06  2026-10-08 → 2026-11-06  change
  commits        59                       68                       -9 (-13%)
  active days    22                       22                       same
  projects       12                       13                       -1 (-8%)
  lines added    9,054                    8,877                    +177 (+2%)
  lines removed  2,527                    2,957                    -430 (-15%)
  commits a day  1.97                     2.27                     -0.30 (-13%)
  top projects   olympos 12               olympos 11
                 cerberus 7               cerberus 10
                 janus 7                  lynceus 8

  about: fix 8 (+3) · security 3 (-1) · docs 9 (-5) · ...
```

*Week* and *month* compare the same number of days, so a half-finished month is not set
against a whole one (on the 31st, a shorter month before it is taken whole). The change is
the first period minus the second; there is no percentage when the second one is empty.

## A heatmap for your profile README

```bash
python -m chronos svg -o heatmap.svg --title "Commits"
```

![Heatmap (demo data)](docs/heatmap-demo.svg)

The image holds only dates and counts, never project names or commit messages, so it is
safe to publish even when some of the work is in private repositories. It follows the
reader's light or dark theme on its own.

## Reminders and the weekly summary

Both send a message to [Iris](https://github.com/fas0ftware/iris) (or any ntfy-compatible
address) set as `iris_url`; with `--dry-run`, or with no address set, they print it instead.

- `chronos remind`: in the evening (after `remind_after`, default 20:00), when a streak is
  running and today has no commit yet: *"No commit yet today. One commit before midnight
  keeps the 6-day streak going."* With Iris 0.3+ this is a **task** (`PUT /api/tasks/chronos`):
  it opens once, and the next run closes it by itself as soon as you committed (or the day is
  over). An older Iris or another ntfy server gets a plain message instead.
- `chronos weekly`: last week's commits, active days, projects and the three busiest
  projects, and whether the weekly goal was met (in how many of the last 12 weeks). Meant for Monday morning.

Ready-made systemd user units are in [`contrib/systemd/`](contrib/systemd): the streak check
every hour from 20:00 to 23:00 and at 00:05, the summary on Monday at 09:05, and the page as a service. Edit `WorkingDirectory`,
copy them to `~/.config/systemd/user/`, then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now chronos-remind.timer chronos-weekly.timer
```

## A status file for dashboards

`chronos status` prints the streak, today's commits, this week and last week (with the three
busiest projects), the weekly goal and the last seven days as a small JSON document; `chronos status --save`
writes it to `~/.local/state/chronos/status.json` (or `--save PATH`), atomically and readable
by you only. [Olympos](https://github.com/fas0ftware/olympos) 0.10+ shows it as a panel. It
holds counts and project names only: no commit messages, no addresses.

`contrib/systemd/chronos-status.{service,timer}` refresh it every 30 minutes:

```bash
systemctl --user enable --now chronos-status.timer
```

## Settings

`chronos.toml` next to the checkout, `~/.config/chronos/config.toml`, or `--config FILE`
(`CHRONOS_CONFIG` works too). See [`chronos.example.toml`](chronos.example.toml).

| Key | Default | Meaning |
|---|---|---|
| `roots` | current folder | folders that hold your repositories |
| `depth` | `2` | how many levels under each root to look (0–4); `node_modules`, `.venv`, `target` and hidden folders are skipped |
| `authors` | each repository's `user.email` | your commit e-mail addresses. Add every one you use: GitHub's noreply address, a work address, the address an assistant commits with in your repositories |
| `exclude` | none | folder names to skip |
| `private` | none | folder names shown only as "private project" |
| `all_branches` | `true` | count every local branch, or only the checked-out one |
| `iris_url` | none | where `remind` and `weekly` send to |
| `remind_after` | `20` | the reminder stays quiet before this hour |
| `lang` | `en` | `tr` for Turkish reminder texts |
| `week_goal` | `5` | active days a week to aim for (1–7); `0` hides the goal |

## Security and privacy

- **Read-only.** It runs `git log` and `git config user.email` with a fixed argument list, no
  shell. A repository's own config cannot make it run a program: every call passes
  `core.fsmonitor=false` (tested with a repository whose fsmonitor would create a file).
  It never fetches, never writes to a repository.
- **Only your commits.** When no address matches a repository, it counts nothing there
  rather than everybody's work.
- **E-mail addresses stay out of every output**: the terminal, JSON, page and image only
  hold project names, times, messages and line counts. The SVG image holds dates and counts
  only.
- **The page** listens on 127.0.0.1 only, checks the `Host` header (DNS rebinding), accepts
  its one POST (`/api/refresh`) only from itself with JSON, sends a strict
  Content-Security-Policy and inserts every value as text.
- **Notifications** go over plain http only to this machine; anything else must be https.
- Your settings (folders, addresses) stay in the ignored `chronos.toml`.

![Static analysis](docs/security-scan.svg)

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The tests build real git repositories in a temporary folder (other authors, a second
branch, a nested folder, a `node_modules` to skip, a hostile `core.fsmonitor`), check the
streak and week arithmetic across time zones, the image's privacy, the page's Host and
Origin checks, and the command line.

![Test results](docs/test-results.svg)

## Project layout

```
chronos/
  scan.py      find repositories, read git log (safe flags), keep only your commits
  stats.py     days, streaks, shades, weeks, per-project totals, kinds of commits
  render.py    terminal summary and heatmap, the SVG image
  notify.py    reminder and weekly messages, sending to Iris
  status.py    the small status file Olympos reads
  web.py       the page's API (cached for a minute)
  web_base.py  the small 127.0.0.1-only server shared by FA Software tools
  demo.py      made-up commits, the same every run
  static/      the page
contrib/systemd/  reminder, weekly summary, status file and page units
```

## Roadmap

- [x] A Chronos panel in [Olympos](https://github.com/fas0ftware/olympos): streak and this week next to the project list
- [x] Goals: "5 active days a week", shown as a ring (0.4)
- [x] Compare two periods side by side (0.6)
- [x] Kinds of commits from their messages (fix, docs, deps, ...) as a breakdown (0.5)
