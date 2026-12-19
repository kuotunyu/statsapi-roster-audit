import unittest

from rosteraudit import (
    capacity_flags,
    dedupe_games,
    number_change_watch,
    roster_vs_appearances,
    same_day_in_out,
)


MLB_TEAM_IDS = {9101, 9102}
TEAM_NAMES = {9101: "Nebula Foxes", 9102: "Harbor Owls", 9901: "Minor Comets"}


def tx(person_id, code, date, *, effective=None, desc="", to_team=9101, from_team=None):
    to_obj = {"id": to_team, "name": TEAM_NAMES.get(to_team, "Unknown Team")} if to_team else None
    from_obj = (
        {"id": from_team, "name": TEAM_NAMES.get(from_team, "Unknown Team")} if from_team else None
    )
    return {
        "person": {"id": person_id},
        "typeCode": code,
        "date": date,
        "effectiveDate": effective or date,
        "description": desc,
        "toTeam": to_obj,
        "fromTeam": from_obj,
    }


def game(game_pk, official_date, state, home=9101, away=9102):
    return {
        "gamePk": game_pk,
        "officialDate": official_date,
        "status": {"detailedState": state},
        "teams": {
            "home": {"team": {"id": home, "name": TEAM_NAMES.get(home, "Unknown Team")}},
            "away": {"team": {"id": away, "name": TEAM_NAMES.get(away, "Unknown Team")}},
        },
    }


class SyntheticCases(unittest.TestCase):
    def test_t1_pattern_num_plus_missing_after_change(self):
        events = [tx(7001, "NUM", "2026-04-15"), tx(7001, "NUM", "2026-04-16")]
        watch = number_change_watch(events)
        reconciliation = roster_vs_appearances([8001, 8002], [7001, 8001], out_ids=[])

        self.assertEqual(watch[7001], ["2026-04-15", "2026-04-16"])
        self.assertEqual(reconciliation["missing"], [7001])

    def test_t1_boundary_num_without_missing(self):
        events = [tx(7002, "NUM", "2026-05-01")]
        watch = number_change_watch(events)
        reconciliation = roster_vs_appearances([7002, 8003], [7002], out_ids=[])

        self.assertEqual(watch[7002], ["2026-05-01"])
        self.assertEqual(reconciliation["missing"], [])

    def test_t2_pattern_sustained_missing_span(self):
        team_day = [
            roster_vs_appearances([8101, 8102], [8101, 7100]),
            roster_vs_appearances([8101, 8102], [8102, 7100]),
            roster_vs_appearances([8101, 8102], [8101, 7100]),
            roster_vs_appearances([8101, 8102], [8102, 7100]),
        ]
        missing_days = sum(1 for day in team_day if 7100 in day["missing"])

        self.assertEqual(missing_days, 4)

    def test_t2_counterexample_partial_missing_only(self):
        team_day = [
            roster_vs_appearances([8201, 8202, 7200], [8201, 7200]),
            roster_vs_appearances([8201, 8202], [8202, 7200]),
            roster_vs_appearances([8201, 8202, 7200], [8202, 7200]),
        ]
        missing_days = sum(1 for day in team_day if 7200 in day["missing"])

        self.assertEqual(missing_days, 1)

    # T3: compare a same-day snapshot (used as the reference set) with a later date lookup.
    def test_t3_pattern_snapshot_and_rebuilt_disagree(self):
        snapshot = [8301, 8302]
        rebuilt_by_date = [8301, 8302, 7300]
        diff = roster_vs_appearances(rebuilt_by_date, snapshot, out_ids=[7300])

        self.assertEqual(diff["missing"], [])
        self.assertEqual(diff["residual"], [7300])

    def test_t3_counterexample_snapshot_and_rebuilt_match(self):
        snapshot = [8401, 7400]
        rebuilt_by_date = [8401, 7400]
        diff = roster_vs_appearances(rebuilt_by_date, snapshot)

        self.assertEqual(diff, {"missing": [], "residual": [], "residual_and_appeared": []})

    def test_t4_pattern_same_day_in_out_same_effective_true(self):
        rows = [
            tx(7500, "CU", "2026-06-08", to_team=9101),
            tx(7500, "OPT", "2026-06-08", to_team=9901, from_team=9101),
        ]
        got = same_day_in_out(rows, MLB_TEAM_IDS)

        self.assertEqual(len(got), 1)
        self.assertTrue(got[0]["same_effective"])
        self.assertEqual(got[0]["effective_dates"], ["2026-06-08"])

    def test_t4_boundary_fake_same_day_effective_diff_false(self):
        rows = [
            tx(7600, "CU", "2026-06-08", effective="2026-06-09", to_team=9101),
            tx(7600, "OPT", "2026-06-08", effective="2026-06-08", to_team=9901, from_team=9101),
        ]
        got = same_day_in_out(rows, MLB_TEAM_IDS)

        self.assertEqual(len(got), 1)
        self.assertFalse(got[0]["same_effective"])
        self.assertEqual(got[0]["effective_dates"], ["2026-06-08", "2026-06-09"])

    def test_t5_pattern_exact_cap_but_residual_exists(self):
        flags = capacity_flags(26, "2026-05-12")
        reconciliation = roster_vs_appearances(
            [8501, 8502, 8503, 8504, 8505, 8506, 8507, 8508, 8509, 8510, 8511, 8512, 8513,
             8514, 8515, 8516, 8517, 8518, 8519, 8520, 8521, 8522, 8523, 8524, 8525, 7700],
            [8501, 8502, 8503],
            out_ids=[7700],
        )

        self.assertTrue(flags["exact_cap"])
        self.assertEqual(flags["short"], 0)
        self.assertEqual(reconciliation["residual"], [7700])

    def test_t5_counterexample_over_cap_detectable_by_size_rule(self):
        flags = capacity_flags(27, "2026-05-12")
        reconciliation = roster_vs_appearances([8601, 8602, 8603], [8601, 8602], out_ids=[])

        self.assertEqual(flags["over"], 1)
        self.assertFalse(flags["exact_cap"])
        self.assertEqual(reconciliation["residual"], [])

    def test_t6_pattern_same_gamepk_postponed_then_makeup_and_overlap_window(self):
        schedule = {
            "dates": [
                {"games": [game(50001, "2026-06-10", "Postponed"), game(50002, "2026-06-10", "Final")]},
                {"games": [game(50001, "2026-06-11", "Final"), game(50002, "2026-06-10", "Final")]},
                {"games": [game(50001, "2026-06-11", "Final")]},
            ]
        }
        got = dedupe_games(schedule)

        self.assertEqual([row["gamePk"] for row in got], [50002, 50001])
        self.assertEqual(sum(1 for row in got if row["gamePk"] == 50001), 1)

    def test_t6_boundary_keep_distinct_finals_and_drop_nonfinal(self):
        schedule = {
            "dates": [
                {"games": [game(51001, "2026-07-01", "Final"), game(51002, "2026-07-01", "Suspended")]},
                {"games": [game(51003, "2026-07-02", "Completed Early"), game(51001, "2026-07-01", "Final")]},
            ]
        }
        got = dedupe_games(schedule)

        self.assertEqual([row["gamePk"] for row in got], [51001, 51003])


if __name__ == "__main__":
    unittest.main()
