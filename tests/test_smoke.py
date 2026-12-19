"""Minimal smoke tests with invented IDs. More cases: tests/test_cases.py, tests/test_edges.py."""
import unittest
from rosteraudit import (same_day_in_out, dedupe_games, roster_vs_appearances,
                         capacity_flags, number_change_watch, classify_transaction)

T = {1, 2}


def tx(pid, code, date, eff=None, desc="", to=1, frm=None):
    return {"person": {"id": pid}, "typeCode": code, "date": date, "effectiveDate": eff or date,
            "description": desc, "toTeam": {"id": to} if to else None,
            "fromTeam": {"id": frm} if frm else None}


class Smoke(unittest.TestCase):
    def test_same_day_pair_and_fake(self):
        rows = [tx(10, "SC", "2025-06-07", desc="X activated Y"),
                tx(10, "OPT", "2025-06-07", to=99, frm=1),
                tx(11, "CU", "2025-06-07", eff="2025-06-08"),
                tx(11, "OPT", "2025-06-07", to=99, frm=1)]
        got = {r["person_id"]: r["same_effective"] for r in same_day_in_out(rows, T)}
        self.assertEqual(got, {10: True, 11: False})

    def test_ambiguous_sc_is_ignored(self):
        self.assertIsNone(classify_transaction(tx(1, "SC", "2025-01-01", desc="A roster status changed by B")))

    def test_dedupe(self):
        g = lambda pk, d, s: {"gamePk": pk, "officialDate": d, "status": {"detailedState": s},
                             "teams": {"home": {"team": {"id": 1}}, "away": {"team": {"id": 2}}}}
        sched = {"dates": [{"games": [g(5, "2025-04-25", "Postponed"), g(6, "2025-04-25", "Final")]},
                           {"games": [g(5, "2025-04-26", "Final"), g(6, "2025-04-25", "Final")]}]}
        self.assertEqual([r["gamePk"] for r in dedupe_games(sched)], [6, 5])

    def test_roster_vs_appearances(self):
        self.assertEqual(roster_vs_appearances([1, 2, 3], [3, 4], out_ids=[2]),
                         {"missing": [4], "residual": [2], "residual_and_appeared": []})

    def test_exact_cap_is_not_a_pass(self):
        f = capacity_flags(26, "2025-06-09")
        self.assertTrue(f["exact_cap"]); self.assertEqual((f["short"], f["over"]), (0, 0))
        self.assertEqual(capacity_flags(28, "2025-09-10")["cap"], 28)

    def test_number_watch(self):
        self.assertEqual(number_change_watch([tx(7, "NUM", "2025-04-16"), tx(7, "NUM", "2025-04-15")]),
                         {7: ["2025-04-15", "2025-04-16"]})


if __name__ == "__main__":
    unittest.main()
