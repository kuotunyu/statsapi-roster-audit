# Changelog

## 0.2.0 (2026-12-20)

- New input helpers: `appeared_from_boxscore` (who actually played, from game stats) and
  `moved_out_before` (latest move with the team was out), so the two error-prone inputs of
  `roster_vs_appearances` no longer have to be built by hand.
- Checked on one real 2025 team-day: the helpers reproduce the two discrepancies found by hand
  in the `date=` lookup and give no flags for the same-day pre-game snapshot.
- 44 unit tests.

## 0.1.0 (2026-12-19)

First public release.

- Seven checks: `roster_vs_appearances`, `same_day_in_out`, `capacity_flags`, `roster_cap`,
  `dedupe_games`, `number_change_watch`, `classify_transaction`.
- 37 unit tests on synthetic data, plus an end-to-end example.
- Explainer animations (Manim) and diagrams in the README.
