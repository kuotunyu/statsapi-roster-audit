"""Tests for the input helpers. Invented IDs only."""
import unittest

from rosteraudit import appeared_from_boxscore, moved_out_before, roster_vs_appearances


def tx(pid, code, date, eff=None, desc="", to=1, frm=None):
    return {"person": {"id": pid}, "typeCode": code, "date": date, "effectiveDate": eff or date,
            "description": desc, "toTeam": {"id": to} if to else None,
            "fromTeam": {"id": frm} if frm else None}


def player(pid, batting=0, pitching=0, fielding=0, season=0, status="A"):
    return {"person": {"id": pid}, "gameStatus": {"status": status},
            "stats": {"batting": {"gamesPlayed": batting} if batting else {},
                      "pitching": {"gamesPlayed": pitching} if pitching else {},
                      "fielding": {"gamesPlayed": fielding} if fielding else {}},
            "seasonStats": {"batting": {"gamesPlayed": season}}}


class Boxscore(unittest.TestCase):
    def test_only_game_stats_count(self):
        box = {"teams": {
            "home": {"team": {"id": 1}, "players": {
                "ID11": player(11, batting=1), "ID12": player(12, pitching=1),
                "ID13": player(13, fielding=1), "ID14": player(14, season=40)}},
            "away": {"team": {"id": 2}, "players": {"ID21": player(21, batting=1)}}}}
        self.assertEqual(appeared_from_boxscore(box), {1: [11, 12, 13], 2: [21]})

    def test_missing_parts(self):
        self.assertEqual(appeared_from_boxscore({}), {})
        self.assertEqual(appeared_from_boxscore({"teams": {"home": {"team": {"id": 1}}}}), {1: []})


class MovedOut(unittest.TestCase):
    def test_latest_move_wins(self):
        rows = [tx(5, "OPT", "2025-04-02", to=99, frm=1), tx(5, "CU", "2025-05-01"),
                tx(6, "CU", "2025-04-02"), tx(6, "OPT", "2025-05-01", to=99, frm=1)]
        self.assertEqual(moved_out_before(rows, 1, "2025-06-01"), [6])

    def test_same_day_activate_then_option_is_out(self):
        rows = [tx(7, "SC", "2025-06-07", desc="Club activated P7."), tx(7, "OPT", "2025-06-07", to=99, frm=1)]
        self.assertEqual(moved_out_before(rows, 1, "2025-06-09"), [7])

    def test_effective_date_after_day_is_ignored(self):
        rows = [tx(8, "OPT", "2025-06-07", eff="2025-06-10", to=99, frm=1)]
        self.assertEqual(moved_out_before(rows, 1, "2025-06-09"), [])
        self.assertEqual(moved_out_before(rows, 1, "2025-06-10"), [8])

    def test_other_team_ignored(self):
        rows = [tx(9, "OPT", "2025-06-07", to=99, frm=2)]
        self.assertEqual(moved_out_before(rows, 1, "2025-06-09"), [])

    def test_recalled_player_is_not_residual(self):
        rows = [tx(5, "OPT", "2025-04-02", to=99, frm=1), tx(5, "CU", "2025-05-01")]
        got = roster_vs_appearances([5, 6], [5], moved_out_before(rows, 1, "2025-06-01"))
        self.assertEqual(got["residual"], [])


if __name__ == "__main__":
    unittest.main()
