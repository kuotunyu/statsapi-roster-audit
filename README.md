<h1 align="center">statsapi-roster-audit</h1>

<p align="center">
  <b>Is the roster you rebuilt for "day X" really the roster of day X?</b><br>
  Offline, dependency-free checks for MLB active rosters rebuilt after the fact with the Stats API <code>date=</code> parameter.
</p>

<p align="center">
  <a href="https://github.com/kuotunyu/statsapi-roster-audit/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/kuotunyu/statsapi-roster-audit/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.10%E2%80%933.14-blue">
  <img alt="dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://doi.org/10.5281/zenodo.25421951"><img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.25421951.svg"></a>
</p>

<p align="center">
  <img src="docs/media/same-day-in-out.gif" width="720" alt="Animation: activated and optioned on the same day; effectiveDate separates true pairs from false ones">
</p>

Backtests and analyses often call `teams/{id}/roster?rosterType=active&date=YYYY-MM-DD` to get
"the roster on day X". In a 2024–2026 audit that compared those rebuilt rosters with archived
snapshots of the same endpoint and with who actually played, we found several kinds of
disagreement; two of them rest on single-player cases. This package turns those patterns into
small checks you can run on data you fetch yourself. **It ships no MLB data.**

## Contents

- [Install](#install) · [How it fits in your pipeline](#how-it-fits-in-your-pipeline) · [What it checks](#what-it-checks) · [Quick start](#quick-start)
- [Three ideas in three animations](#three-ideas-in-three-animations) · [What we found](#what-we-found-summary) · [Practical advice](#practical-advice) · [License and data notices](#license-and-data-notices)

## Install

```
pip install git+https://github.com/kuotunyu/statsapi-roster-audit
```

The import name is `rosteraudit`. Python 3.10+, standard library only.

## How it fits in your pipeline

You fetch; the package only compares. Nothing here calls the network.

```mermaid
flowchart TB
    subgraph fetch["Your code (you fetch, you comply with MLBAM terms)"]
        R["date= active roster"]
        T["transactions<br/>date + effectiveDate"]
        S["schedule"]
        B["boxscore stats<br/>who actually played"]
    end
    subgraph pkg["rosteraudit (offline, pure functions)"]
        C["classify_transaction"]
        SD["same_day_in_out"]
        DG["dedupe_games"]
        AB["appeared_from_boxscore"]
        MO["moved_out_before"]
        RA["roster_vs_appearances"]
        CF["capacity_flags"]
        NW["number_change_watch"]
    end
    T --> C --> SD
    T --> NW
    S --> DG
    R --> RA
    B --> AB --> RA
    T --> MO --> RA
    R --> CF
    SD --> Q
    RA --> Q
    CF --> Q
    NW --> Q
    Q[["review queue<br/>flags, not fixes"]] --> H(("human<br/>review"))
```

A typical backtest step, and where the checks sit:

```mermaid
sequenceDiagram
    autonumber
    participant BT as Your backtest
    participant API as Stats API
    participant RA as rosteraudit
    participant RV as Reviewer
    BT->>API: roster?rosterType=active&date=X (fetched months later)
    API-->>BT: 26 names
    BT->>API: transactions, schedule, boxscores
    API-->>BT: raw rows
    BT->>RA: dedupe_games(schedule)
    BT->>RA: same_day_in_out(transactions, clubs)
    BT->>RA: appeared_from_boxscore(box), moved_out_before(tx, team, X)
    BT->>RA: roster_vs_appearances(roster, played, moved_out)
    BT->>RA: capacity_flags(len(roster), X)
    RA-->>BT: missing / residual / exact_cap / pairs
    alt any flag raised
        BT->>RV: send team-day for review
        RV-->>BT: keep, correct, or drop the day
    else no flags
        BT->>BT: use roster, record fetch time
    end
```

How to read one team-day:

```mermaid
flowchart TD
    A([team-day X]) --> B{"anyone played but<br/>not on the date roster?"}
    B -- yes --> M["missing: review"]
    B -- no --> C{"anyone listed whose latest<br/>move before X was out?"}
    C -- yes --> D{"did they also play on X?"}
    D -- yes --> W["residual_and_appeared:<br/>your out list is probably wrong"]
    D -- no --> RS["residual: review"]
    C -- no --> E{"size vs cap"}
    E -- over --> O["over: review"]
    E -- short --> SH["short: review"]
    E -- exactly at cap --> X["NOT a pass:<br/>errors can cancel out"]
    M & RS & O & SH & X --> Q[["review queue"]]
```

## What it checks

| Function | Flags | Why it matters |
|---|---|---|
| `roster_vs_appearances(roster_ids, appeared_ids, out_ids)` | `missing`: played but not on the date roster. `residual`: still listed although `out_ids` says they were moved out. `residual_and_appeared`: residual players who also played, which usually means `out_ids` is wrong. | In one case a date roster omitted a regular starter for over four months. |
| `same_day_in_out(transactions, mlb_team_ids)` | One person moved in and out of one team on one filing `date`, with the move order (`kinds`, `net`) and `same_effective` (True, False, or None when an `effectiveDate` is missing). | Rebuilt rosters sometimes keep a player listed after an activate-then-option day. Rows filed together but effective on different days are a common false positive. |
| `capacity_flags(size, date, cap=None)` | `short`, `over`, `exact_cap`. The default cap is 26, or 28 in September. | A full roster is **not** a pass: a stale extra player and a missing player can cancel out exactly. The default cap is wrong for October regular-season dates, doubleheader days, pre-Opening-Day rosters and seasons before 2021; pass `cap=` for those. |
| `dedupe_games(schedule, game_types=None)` | One row per `gamePk`, finished games only, earliest `officialDate` kept. Use `game_types=("R",)` for regular season only. | A postponed or suspended game appears under more than one date, and overlapping query windows repeat games. |
| `number_change_watch(transactions, team_ids=None)` | People with uniform-number (`NUM`) transactions. | Some players dropped from date rosters after number changes, but most do not (757 of 771 such players in our 2025 data were not missing). Expect a long list with a low hit rate. |
| `appeared_from_boxscore(boxscore)` | `{team_id: [person ids]}` with game `gamesPlayed > 0` for batting, pitching or fielding. | The `appeared_ids` input, built from game stats rather than boxscore status `A`. |
| `moved_out_before(transactions, team_id, date)` | People whose latest move with the team, effective on or before `date`, was out. | The `out_ids` input. A player optioned in April and recalled in May is correctly **not** counted. |
| `classify_transaction(tx)` | `in`, `out` or `None`. | `None` means either a type this package does not cover (trades, releases, claims, signings) or ambiguous wording (`roster status changed by`, `reassigned to the minor leagues`). Keep the two apart. Note that code `DFA` means "elected free agency"; designation for assignment is `DES`. |

All functions take plain dicts shaped like Stats API responses and use only the standard
library. They do not know the season calendar: restrict inputs to the dates you are checking.

## Quick start

```python
from rosteraudit import roster_vs_appearances, capacity_flags

from rosteraudit import appeared_from_boxscore, moved_out_before

roster = [...]          # person ids from roster?rosterType=active&date=2025-06-09
boxscore = {...}        # game/{gamePk}/boxscore response for that team's game
transactions = [...]    # transactions response covering the season so far

played = appeared_from_boxscore(boxscore)[team_id]
moved_out = moved_out_before(transactions, team_id, "2025-06-09")

print(roster_vs_appearances(roster, played, moved_out))
print(capacity_flags(len(roster), "2025-06-09"))   # pass cap=27 on a doubleheader day
```

Run the tests (synthetic data only):

```
python -m unittest discover -s tests -v
```

## Three ideas in three animations

Rendered with [Manim](https://www.manim.community/) from [`docs/animations/scenes.py`](docs/animations/scenes.py). All players are invented.

**1. A full roster can hide two errors.** One stale player plus one missing player still counts 26.

<p align="center"><img src="docs/media/exact-cap.gif" width="720" alt="exact cap animation"></p>

**2. Same day, two answers.** A snapshot saved on the day and a later `date=` lookup disagree.

<p align="center"><img src="docs/media/snapshot-vs-lookup.gif" width="720" alt="snapshot versus date lookup animation"></p>

**3. Same filing date, different effect.** `effectiveDate` separates true same-day pairs from rows merely filed together.

<p align="center"><img src="docs/media/same-day-in-out.gif" width="720" alt="same-day in and out animation"></p>

To re-render: `pip install manim`, then `manim -qm docs/animations/scenes.py SameDayInOut`.

## End-to-end example

[`examples/synthetic_team_day.py`](examples/synthetic_team_day.py) runs every check on one invented team-day:

```
== same-day in/out ==
  7001 SC+OPT  kinds=['in', 'out'] net=out same_effective=True
  7002 CU+OPT  kinds=['in', 'out'] net=out same_effective=False

== team-day 2025-06-09 ==
  capacity: {'cap': 26, 'short': 0, 'over': 0, 'exact_cap': True}
  reconcile: {'missing': [7005], 'residual': [7001], 'residual_and_appeared': []}

The roster is exactly at the cap, yet it hides one stale and one missing player.
```

## What we found (summary)

These are reconciliation results from our own audit, not claims about MLB's systems:

- For players moved in and out of one team on the same day with the same effective date,
  22 of 172 probes (13%) were still listed seven days later in the rebuilt roster, versus 1 of
  379 for plain options. Probes where the player appeared in an MLB game during the window were counted
  separately as undetermined. This did
  not reach the threshold we set in advance, so treat it as a low-frequency pattern.
- Among 28 such residual cases, we found archived snapshots of the same endpoint for 14 (and
  none for the other 14, which does not show none exist). That gave 26 usable comparisons
  across 13 players, 12 of them from two players. The player was listed in none of the 26
  snapshots. These cases were selected because the later date lookup listed the player, so the
  lookup side is not an independent result. The snapshots were requested without `date=`, so
  this shows a mismatch, not that any data was rewritten.
- Of 61 residual probes, 16 were on rosters exactly at the cap, so ranking teams by roster
  shortfall would never pick them.
- Duplicate `gamePk`s across dates are a known issue in the community, for example
  [toddrob99/MLB-StatsAPI#137](https://github.com/toddrob99/MLB-StatsAPI/issues/137) and
  [#164](https://github.com/toddrob99/MLB-StatsAPI/issues/164).

**A real-data check.** On one real 2025 team-day, the helpers above flagged exactly the two
discrepancies we had found by hand in the `date=` lookup (one starter missing, one optioned
player still listed, at exactly 26), and returned no flags for a roster snapshot saved before
first pitch that day.

The audit inputs are not included here and the internal checks cannot be rerun from this
repository; the numbers above are reported for context.

## Practical advice

1. If you need "the roster on day X", prefer a snapshot saved on that day. If you rebuild from
   transactions, order same-day rows by `effectiveDate` and watch for retroactive IL dates.
2. Reconcile rosters against actual appearances, not head counts. Boxscore status `A` can be the
   union of two roster versions.
3. De-duplicate schedules by `gamePk` and final status, pick one `officialDate` per game by a
   fixed rule, filter by `gameType`, and handle resumed games separately.
4. In backtests, record when each input was fetched. A date lookup made later is a check, not a
   pre-game input.

## Citing

Archived on Zenodo: [10.5281/zenodo.25421951](https://doi.org/10.5281/zenodo.25421951) (all versions; v0.1.0 is
[10.5281/zenodo.25421952](https://doi.org/10.5281/zenodo.25421952)). See [`CITATION.cff`](CITATION.cff); GitHub's
"Cite this repository" button uses it.

## License and data notices

### Software license
The source code and synthetic test fixtures in this repository are released under the
[MIT License](LICENSE). The license covers only original code and synthetic fixtures; it grants
no rights to any third-party data.

### Unofficial project
This is an independent, unofficial tool. It is not affiliated with, endorsed by or sponsored by
Major League Baseball, MLB Advanced Media, L.P. (MLBAM), any MLB club, Retrosheet or the
Internet Archive. All trademarks belong to their owners.

### MLB Stats API data
This repository does not include or redistribute MLB Stats API responses. Data you retrieve from
the Stats API is subject to MLBAM's notice at <http://gdx.mlb.com/components/copyright.txt>,
which permits only individual, non-commercial, non-bulk use without written authorization from
MLBAM. You are responsible for complying with it.

### Retrosheet
Some starts in our audit were verified with Retrosheet game files:

> The information used here was obtained free of charge from and is copyrighted by Retrosheet.
> Interested parties may contact Retrosheet at "www.retrosheet.org".

### Internet Archive
Archived snapshots were retrieved from the Internet Archive's Wayback Machine
(<https://web.archive.org>) for non-commercial research verification. They remain subject to the
original owners' rights and the Internet Archive's terms.

### No warranty
The checks flag discrepancies for human review. They do not establish a player's eligibility,
the correctness of any game result, or that any API was changed.
