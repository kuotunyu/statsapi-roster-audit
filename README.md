# statsapi-roster-audit

Offline checks for one risky assumption: that an MLB active roster rebuilt **after the fact**
with the Stats API `teams/{id}/roster?rosterType=active&date=YYYY-MM-DD` matches the roster as it
actually stood that day.

In a 2024–2026 audit that compared those rebuilt rosters with archived snapshots of the same
endpoint and with who actually played, we found several kinds of disagreement; two of them rest
on single-player cases. This package turns those patterns into small, dependency-free checks
you can run on data you fetch yourself. **It ships no MLB data.**

## Install

```
pip install git+https://github.com/kuotunyu/statsapi-roster-audit
```

The import name is `rosteraudit`. Python 3.8+, no dependencies.

## What it checks

| Function | Flags | Why it matters |
|---|---|---|
| `roster_vs_appearances(roster_ids, appeared_ids, out_ids)` | `missing`: played but not on the date roster. `residual`: still listed although `out_ids` says they were moved out. `residual_and_appeared`: residual players who also played, which usually means `out_ids` is wrong. | In one case a date roster omitted a regular starter for over four months. |
| `same_day_in_out(transactions, mlb_team_ids)` | One person moved in and out of one team on one filing `date`, with the move order (`kinds`, `net`) and `same_effective` (True, False, or None when an `effectiveDate` is missing). | Rebuilt rosters sometimes keep a player listed after an activate-then-option day. Rows filed together but effective on different days are a common false positive. |
| `capacity_flags(size, date, cap=None)` | `short`, `over`, `exact_cap`. The default cap is 26, or 28 in September. | A full roster is **not** a pass: a stale extra player and a missing player can cancel out exactly. The default cap is wrong for October regular-season dates, doubleheader days, pre-Opening-Day rosters and seasons before 2021; pass `cap=` for those. |
| `dedupe_games(schedule, game_types=None)` | One row per `gamePk`, finished games only, earliest `officialDate` kept. Use `game_types=("R",)` for regular season only. | A postponed or suspended game appears under more than one date, and overlapping query windows repeat games. |
| `number_change_watch(transactions, team_ids=None)` | People with uniform-number (`NUM`) transactions. | Some players dropped from date rosters after number changes, but most do not (757 of 771 such players in our 2025 data were not missing). Expect a long list with a low hit rate. |
| `classify_transaction(tx)` | `in`, `out` or `None`. | `None` means either a type this package does not cover (trades, releases, claims, signings) or ambiguous wording (`roster status changed by`, `reassigned to the minor leagues`). Keep the two apart. Note that code `DFA` means "elected free agency"; designation for assignment is `DES`. |

All functions take plain dicts shaped like Stats API responses and use only the standard
library. They do not know the season calendar: restrict inputs to the dates you are checking.

## Quick start

```python
from rosteraudit import roster_vs_appearances, capacity_flags

roster = [...]     # person ids from roster?rosterType=active&date=...
played = [...]     # person ids with batting/pitching/fielding stats that day (not boxscore status 'A')
moved_out = [...]  # person ids whose MOST RECENT move before that day was out
                   # (option, outright, designation, IL placement) with no later recall or activation

print(roster_vs_appearances(roster, played, moved_out))
print(capacity_flags(len(roster), "2025-06-09"))   # pass cap=27 on a doubleheader day
```

Run the tests (synthetic data only):

```
python -m unittest discover -s tests -v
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
