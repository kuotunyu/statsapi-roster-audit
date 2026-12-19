"""Edge cases found in a pre-release review. Invented IDs only."""
import datetime
import unittest

from rosteraudit import (capacity_flags, classify_transaction, dedupe_games, number_change_watch,
                         roster_cap, roster_vs_appearances, same_day_in_out)

T = {1, 2}


def tx(pid, code, date, eff="same", desc="", to=1, frm=None, tid=None):
    row = {"person": {"id": pid}, "typeCode": code, "date": date, "description": desc,
           "toTeam": {"id": to} if to else None, "fromTeam": {"id": frm} if frm else None}
    if eff == "same":
        row["effectiveDate"] = date
    elif eff is not None:
        row["effectiveDate"] = eff
    if tid is not None:
        row["id"] = tid
    return row


class Classification(unittest.TestCase):
    def test_codes(self):
        for code, want in [("CU", "in"), ("SE", "in"), ("OPT", "out"), ("OUT", "out"),
                           ("DES", "out"), ("TR", None), ("REL", None), ("DFA", None), ("NUM", None)]:
            self.assertEqual(classify_transaction(tx(1, code, "2025-05-01")), want, code)

    def test_sc_wording(self):
        self.assertEqual(classify_transaction(tx(1, "SC", "2025-05-01", desc="X placed Y on the 10-day IL")), "out")
        self.assertEqual(classify_transaction(tx(1, "SC", "2025-05-01", desc="X activated Y")), "in")
        self.assertIsNone(classify_transaction(tx(1, "SC", "2025-05-01", desc="X reassigned to the minor leagues")))

    def test_description_null(self):
        row = tx(1, "SC", "2025-05-01"); row["description"] = None
        self.assertIsNone(classify_transaction(row))


class SameDay(unittest.TestCase):
    def test_order_and_net(self):
        rows = [tx(5, "OPT", "2025-05-02", to=99, frm=1), tx(5, "CU", "2025-05-02")]
        got = same_day_in_out(rows, T)[0]
        self.assertEqual((got["kinds"], got["net"]), (["out", "in"], "in"))

    def test_missing_effective_date_is_unknown(self):
        rows = [tx(5, "CU", "2025-05-02", eff=None), tx(5, "OPT", "2025-05-02", to=99, frm=1)]
        self.assertIsNone(same_day_in_out(rows, T)[0]["same_effective"])

    def test_duplicate_rows_by_id(self):
        a = tx(5, "CU", "2025-05-02", tid=100)
        rows = [a, dict(a), tx(5, "OPT", "2025-05-02", to=99, frm=1, tid=101)]
        self.assertEqual(same_day_in_out(rows, T)[0]["codes"], "CU+OPT")

    def test_skipped_rows_are_reported(self):
        skipped = []
        rows = [tx(5, "CU", "2025-05-02"), tx(5, "OPT", "2025-05-02", to=99, frm=None)]
        self.assertEqual(same_day_in_out(rows, T, skipped=skipped), [])
        self.assertEqual(len(skipped), 1)

    def test_timestamp_dates_and_mixed_person_ids(self):
        rows = [tx(5, "CU", "2025-05-02T10:00:00Z"), tx(5, "OPT", "2025-05-02T18:00:00Z", to=99, frm=1),
                tx("6", "CU", "2025-05-02"), tx("6", "OPT", "2025-05-02", to=99, frm=1)]
        self.assertEqual(len(same_day_in_out(rows, T)), 2)

    def test_no_team_ids(self):
        self.assertEqual(same_day_in_out([tx(5, "CU", "2025-05-02")], None), [])


class Cap(unittest.TestCase):
    def test_september_boundary(self):
        self.assertEqual(roster_cap("2025-08-31"), 26)
        self.assertEqual(roster_cap("2025-09-01"), 28)
        self.assertEqual(roster_cap(datetime.date(2025, 9, 30)), 28)

    def test_bad_dates_raise(self):
        for bad in ("20250910", "2025-9-10"):
            with self.assertRaises(ValueError):
                roster_cap(bad)
        with self.assertRaises(TypeError):
            roster_cap(None)

    def test_cap_override(self):
        f = capacity_flags(27, "2025-06-14", cap=27)  # e.g. a doubleheader day
        self.assertEqual((f["over"], f["exact_cap"]), (0, True))

    def test_negative_size(self):
        with self.assertRaises(ValueError):
            capacity_flags(-1, "2025-06-14")


class Games(unittest.TestCase):
    def g(self, pk, d, state="Final", gt="R", teams=True):
        row = {"gamePk": pk, "officialDate": d, "status": {"detailedState": state}, "gameType": gt}
        if teams:
            row["teams"] = {"home": {"team": {"id": 1}}, "away": {"team": {"id": 2}}}
        return row

    def test_earliest_date_wins_regardless_of_order(self):
        a = {"dates": [{"games": [self.g(7, "2025-05-03")]}, {"games": [self.g(7, "2025-05-01")]}]}
        b = {"dates": list(reversed(a["dates"]))}
        self.assertEqual(dedupe_games(a), dedupe_games(b))
        self.assertEqual(dedupe_games(a)[0]["officialDate"], "2025-05-01")

    def test_suffixed_final_states(self):
        sched = {"dates": [{"games": [self.g(1, "2025-05-01", state="Final: Tied"),
                                      self.g(2, "2025-05-01", state="Completed Early: Rain"),
                                      self.g(3, "2025-05-01", state="Postponed")]}]}
        self.assertEqual([r["gamePk"] for r in dedupe_games(sched)], [1, 2])

    def test_game_types_and_missing_fields(self):
        sched = {"dates": [{"games": [self.g(1, "2025-03-01", gt="S"), self.g(2, "2025-04-01", teams=False),
                                      {"gamePk": 3, "status": None}]}, {"games": None}]}
        self.assertEqual([r["gamePk"] for r in dedupe_games(sched, game_types=("R",))], [2])
        self.assertEqual(dedupe_games({"dates": None}), [])


class Appearances(unittest.TestCase):
    def test_residual_and_appeared(self):
        got = roster_vs_appearances([1, 2, 3], [2, 3], out_ids=[2])
        self.assertEqual(got["residual_and_appeared"], [2])

    def test_mixed_id_types_raise(self):
        with self.assertRaises(TypeError):
            roster_vs_appearances([1, 2], ["1"])


class NumberWatch(unittest.TestCase):
    def test_dedupe_and_team_filter(self):
        rows = [tx(7, "NUM", "2025-04-15"), tx(7, "NUM", "2025-04-15"), tx(8, "NUM", "2025-04-15", to=99),
                {"person": {"id": 9}, "typeCode": "NUM"}]
        self.assertEqual(number_change_watch(rows, team_ids=T), {7: ["2025-04-15"]})


if __name__ == "__main__":
    unittest.main()
