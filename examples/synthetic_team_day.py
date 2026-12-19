"""End-to-end walkthrough on one invented team-day. No real players, teams or MLB data.

Run from the repository root:  python examples/synthetic_team_day.py
"""
from rosteraudit import (appeared_from_boxscore, capacity_flags, classify_transaction, dedupe_games,
                         moved_out_before, number_change_watch, roster_vs_appearances,
                         same_day_in_out)

CLUBS = {9101, 9102}          # invented MLB club ids
FARM = 9901                   # invented minor-league affiliate


def tx(pid, code, date, eff=None, desc="", to=9101, frm=None, tid=None):
    return {"id": tid, "person": {"id": pid}, "typeCode": code, "date": date,
            "effectiveDate": eff or date, "description": desc,
            "toTeam": {"id": to} if to else None, "fromTeam": {"id": frm} if frm else None}


transactions = [
    tx(7001, "SC", "2025-06-07", desc="Club activated P7001 from the 15-day IL.", tid=1),
    tx(7001, "OPT", "2025-06-07", to=FARM, frm=9101, tid=2),          # true same-day pair
    tx(7002, "CU", "2025-06-07", eff="2025-06-08", tid=3),
    tx(7002, "OPT", "2025-06-07", to=FARM, frm=9101, tid=4),          # filed together, different days
    tx(7003, "NUM", "2025-06-05", tid=5),
    tx(7004, "SC", "2025-06-06", desc="P7004 roster status changed by club.", tid=6),
]

schedule = {"dates": [
    {"date": "2025-06-09", "games": [{"gamePk": 50001, "officialDate": "2025-06-09", "gameType": "R",
                                      "status": {"detailedState": "Final"},
                                      "teams": {"home": {"team": {"id": 9101}}, "away": {"team": {"id": 9102}}}}]},
    {"date": "2025-06-09", "games": [{"gamePk": 50001, "officialDate": "2025-06-09", "gameType": "R",
                                      "status": {"detailedState": "Final"},
                                      "teams": {"home": {"team": {"id": 9101}}, "away": {"team": {"id": 9102}}}}]},
]}

# The date= roster for 2025-06-09 still lists 7001 and has 26 names, but 7005 started and is absent.
roster = [7001] + list(range(8001, 8026))
boxscore = {"teams": {"home": {"team": {"id": 9101}, "players": {
    f"ID{p}": {"person": {"id": p}, "stats": {"batting": {"gamesPlayed": 1}}} for p in (8001, 8002, 8003, 7005)}}}}
played = appeared_from_boxscore(boxscore)[9101]
moved_out = moved_out_before(transactions, 9101, "2025-06-09")   # -> [7001]

print("== transactions ==")
for t in transactions:
    print(f"  {t['person']['id']} {t['typeCode']:<4} -> {classify_transaction(t)}")
print("\n== same-day in/out ==")
for r in same_day_in_out(transactions, CLUBS):
    print(f"  {r['person_id']} {r['codes']:<7} kinds={r['kinds']} net={r['net']} same_effective={r['same_effective']}")
print("\n== schedule ==")
print(f"  {len(dedupe_games(schedule, game_types=('R',)))} unique final game(s) from 2 rows")
print("\n== number-change watchlist ==")
print(f"  {number_change_watch(transactions)}")
print("\n== team-day 2025-06-09 ==")
print(f"  capacity: {capacity_flags(len(roster), '2025-06-09')}")
print(f"  reconcile: {roster_vs_appearances(roster, played, moved_out)}")
print("\nThe roster is exactly at the cap, yet it hides one stale and one missing player.")
