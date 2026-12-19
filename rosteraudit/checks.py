"""Pure functions over plain dicts shaped like MLB Stats API responses. Standard library only.

The checks flag discrepancies for human review. They do not decide what the "true" roster
was, and they do not fetch anything.
"""
import datetime
import re
from collections import defaultdict

FINAL_STATES = ("Final", "Completed Early")
_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _as_date(date):
    """Accept datetime.date or an ISO 'YYYY-MM-DD...' string; raise ValueError otherwise."""
    if isinstance(date, datetime.datetime):
        return date.date()
    if isinstance(date, datetime.date):
        return date
    if not isinstance(date, str):
        raise TypeError("date must be a 'YYYY-MM-DD' string or datetime.date, got %r" % (date,))
    if not _ISO_DAY.match(date):
        raise ValueError("date must start with 'YYYY-MM-DD', got %r" % (date,))
    return datetime.date.fromisoformat(date[:10])


def roster_cap(date):
    """Default active-roster limit: 28 in September, otherwise 26.

    This default matches regular-season days from 2021 on, between a club's Opening Day and
    the end of September, on days without a doubleheader. It is wrong for, among others:
    regular-season dates in October (still the 28-man period), doubleheader days (one extra
    player), pre-Opening-Day rosters, and seasons before 2021. Pass `cap=` to
    `capacity_flags` for those days. Dates are calendar dates as the Stats API reports them
    (`officialDate`), not UTC timestamps.
    """
    return 28 if _as_date(date).month == 9 else 26


def classify_transaction(tx):
    """Return 'in', 'out' or None for one Stats API transaction.

    in:  CU (recalled), SE (selected), SC whose description says 'activated'.
    out: OPT (optioned), OUT (outrighted), DES (designated for assignment), SC whose
         description says 'placed'.
    None has two meanings, and callers should keep them apart:
      * a type this package does not cover, e.g. TR (trade), REL (release), CLW (waiver
        claim), SFA/SGN (signings), ASG (assignment), NUM (number change). Many of these are
        real moves; handle them yourself if they matter to you.
      * an SC row whose wording is ambiguous, such as 'roster status changed by' or
        'reassigned to the minor leagues'. Count these instead of guessing.
    Note: in Stats API data the code 'DFA' means 'elected free agency'; designation for
    assignment is 'DES'. SC 'placed on the 60-day injured list' is classified 'out' even
    though the player may already be off the active roster, and off-season 'activated' rows
    usually concern the 40-man roster; restrict inputs to the dates you are checking.
    """
    code, desc = tx.get("typeCode"), tx.get("description") or ""
    if code in ("CU", "SE") or (code == "SC" and " activated " in desc):
        return "in"
    if code in ("OPT", "OUT", "DES") or (code == "SC" and " placed " in desc):
        return "out"
    return None


def _team(tx, kind, mlb_team_ids):
    to_id = (tx.get("toTeam") or {}).get("id")
    from_id = (tx.get("fromTeam") or {}).get("id")
    if kind == "in":
        return to_id if to_id in mlb_team_ids else None
    if tx.get("typeCode") in ("OPT", "OUT"):
        return from_id if from_id in mlb_team_ids else None
    if to_id in mlb_team_ids:
        return to_id
    return from_id if from_id in mlb_team_ids else None


def same_day_in_out(transactions, mlb_team_ids, skipped=None):
    """Find a person moved both in and out of one MLB team on one filing `date`
    (the first 10 characters, so timestamps group by calendar day).

    Each result has:
      kinds:           'in'/'out' sequence in input order (input order is the only ordering
                       signal used; sort your rows first if order matters to you).
      net:             'out' if the last move is out, else 'in'. 'activated then optioned'
                       is net out; 'optioned then recalled' is net in.
      effective_dates: distinct effectiveDate values.
      same_effective:  True if all rows share one effectiveDate, False if they differ, None
                       if any row lacks effectiveDate. Rows filed together but effective on
                       different days are a common false positive (in one 2024-26 check,
                       38 of 260 candidate pairs); treat only True as the pattern.
    Rows are de-duplicated by transaction `id` when present. Rows that cannot be placed on
    an MLB team (no matching toTeam/fromTeam id), lack a person or a date, or classify as
    None are skipped; pass a list as `skipped` to collect them. The function does not know
    the season calendar: restrict inputs to regular-season dates yourself.
    """
    ids = set(mlb_team_ids or ())
    groups, seen = defaultdict(list), set()
    for tx in transactions:
        tid = tx.get("id")
        if tid is not None:
            if tid in seen:
                continue
            seen.add(tid)
        pid = (tx.get("person") or {}).get("id")
        kind = classify_transaction(tx)
        team = _team(tx, kind, ids) if kind else None
        if pid is None or kind is None or team is None or not tx.get("date"):
            if skipped is not None and kind is not None:
                skipped.append(tx)
            continue
        groups[(pid, team, str(tx["date"])[:10])].append((kind, tx))
    out = []
    for (pid, team, date), rows in sorted(groups.items(), key=lambda kv: tuple(map(str, kv[0]))):
        kinds = [k for k, _ in rows]
        if set(kinds) == {"in", "out"}:
            raw = [t.get("effectiveDate") for _, t in rows]
            effs = sorted({e for e in raw if e})
            same = None if None in raw or "" in raw else len(effs) == 1
            out.append({
                "person_id": pid, "team_id": team, "date": date,
                "codes": "+".join(t.get("typeCode", "?") for _, t in rows),
                "kinds": kinds, "net": kinds[-1],
                "effective_dates": effs, "same_effective": same,
            })
    return out


def dedupe_games(schedule, game_types=None):
    """Unique finished games from a Stats API schedule response, keyed by gamePk.

    The same gamePk can appear under several dates (postponed or suspended games) and in
    overlapping query windows. Keeps only Final / Completed Early (including suffixed
    states such as "Final: Tied" or "Completed Early: Rain"). When one gamePk appears
    as finished under more than one officialDate, the earliest officialDate is kept, so the
    result does not depend on input order. Pass `game_types=("R",)` to keep regular-season
    games only; by default spring training, exhibition and postseason games are kept too.
    Resumed (suspended) games still need separate handling for per-day questions.
    """
    seen = {}
    for day in schedule.get("dates") or []:
        for g in day.get("games") or []:
            state = (g.get("status") or {}).get("detailedState") or ""
            if state.split(":")[0].strip() not in FINAL_STATES:
                continue
            if game_types is not None and g.get("gameType") not in game_types:
                continue
            teams = g.get("teams") or {}
            row = {
                "gamePk": g["gamePk"], "officialDate": g.get("officialDate"),
                "home": ((teams.get("home") or {}).get("team") or {}).get("id"),
                "away": ((teams.get("away") or {}).get("team") or {}).get("id"),
            }
            old = seen.get(g["gamePk"])
            if old is None or (row["officialDate"] or "9999") < (old["officialDate"] or "9999"):
                seen[g["gamePk"]] = row
    return sorted(seen.values(), key=lambda r: (r["officialDate"] or "", r["gamePk"]))


def roster_vs_appearances(roster_ids, appeared_ids, out_ids=()):
    """Compare one team-day roster with who actually played.

    missing:  played that day but absent from the date roster.
    residual: on the date roster although `out_ids` says they were moved out.
    residual_and_appeared: residual players who also played that day. This almost always
              means `out_ids` is wrong (for example a player optioned and later recalled),
              so check these first.

    `out_ids` must hold people whose MOST RECENT move before that day was a move out (no
    later recall, selection or activation). This function does not work that out for you.
    Use batting/pitching/fielding appearances for `appeared_ids`; boxscore status 'A' can be
    the union of two roster versions. An empty roster (failed lookup, off day) makes every
    appearance 'missing'. Mixing int and str ids raises TypeError.
    """
    roster, appeared, gone = set(roster_ids), set(appeared_ids), set(out_ids)
    types = {type(x) for x in roster | appeared | gone}
    if len(types) > 1:
        raise TypeError("ids mix types %s; use one type (e.g. int)" % sorted(t.__name__ for t in types))
    residual = roster & gone
    return {"missing": sorted(appeared - roster), "residual": sorted(residual),
            "residual_and_appeared": sorted(residual & appeared)}


def capacity_flags(roster_size, date, cap=None):
    """Count-based flags for one team-day.

    short = cap - size (ranking by shortfall); over = size above cap.
    `exact_cap` is NOT a pass: a stale extra player and a missing player cancel out, and a
    stale player on an otherwise short roster brings the count exactly to the cap.
    `cap` defaults to `roster_cap(date)`; see its docstring for the days that need an
    explicit value (October regular-season dates, doubleheaders, pre-Opening-Day, pre-2021).
    """
    if roster_size < 0:
        raise ValueError("roster_size must be >= 0")
    cap = roster_cap(date) if cap is None else cap
    return {"cap": cap, "short": max(0, cap - roster_size), "over": max(0, roster_size - cap),
            "exact_cap": roster_size == cap}


def number_change_watch(transactions, team_ids=None):
    """People with a uniform-number change (NUM), with the distinct dates.

    Some players have dropped from date-based rosters after NUM rows, but most do not: in our 2025
    data, 757 of 771 players with NUM rows were not missing on the two days checked. Expect a long list
    with a low hit rate: this is a review watchlist, not a predicted error. Pass `team_ids`
    to keep only rows whose toTeam is one of them (e.g. MLB clubs).
    """
    hits = defaultdict(set)
    for tx in transactions:
        pid = (tx.get("person") or {}).get("id")
        if tx.get("typeCode") != "NUM" or pid is None or not tx.get("date"):
            continue
        if team_ids is not None and (tx.get("toTeam") or {}).get("id") not in team_ids:
            continue
        hits[pid].add(tx["date"])
    return {pid: sorted(d) for pid, d in sorted(hits.items())}


def appeared_from_boxscore(boxscore):
    """People who actually played, per team, from one Stats API boxscore response.

    Returns {team_id: sorted person ids} for players whose game stats show
    gamesPlayed > 0 for batting, pitching or fielding. Season stats and boxscore status
    are ignored on purpose: status 'A' can be the union of two roster versions.
    """
    out = {}
    for side in ("away", "home"):
        team = ((boxscore.get("teams") or {}).get(side)) or {}
        tid = (team.get("team") or {}).get("id")
        ids = set()
        for p in (team.get("players") or {}).values():
            stats = p.get("stats") or {}
            if any((stats.get(k) or {}).get("gamesPlayed", 0) for k in ("batting", "pitching", "fielding")):
                pid = (p.get("person") or {}).get("id")
                if pid is not None:
                    ids.add(pid)
        if tid is not None:
            out[tid] = sorted(ids)
    return out


def moved_out_before(transactions, team_id, date):
    """People whose most recent roster move with `team_id`, effective on or before `date`,
    was a move out (option, outright, designation, IL placement).

    Uses `classify_transaction`; moves are ordered by effectiveDate (falling back to the
    filing date), then by input order. Rows classified None are ignored, so a trade or
    release does not count either way; handle those yourself if they matter. The result
    is the `out_ids` argument for `roster_vs_appearances`.
    """
    day = _as_date(date)
    latest = {}
    for i, tx in enumerate(transactions):
        kind = classify_transaction(tx)
        pid = (tx.get("person") or {}).get("id")
        if kind is None or pid is None or _team(tx, kind, {team_id}) != team_id:
            continue
        when = tx.get("effectiveDate") or tx.get("date")
        if not when or not _ISO_DAY.match(str(when)):
            continue
        eff = datetime.date.fromisoformat(str(when)[:10])
        if eff > day:
            continue
        key = (eff, i)
        if pid not in latest or key >= latest[pid][0]:
            latest[pid] = (key, kind)
    return sorted(pid for pid, (_, kind) in latest.items() if kind == "out")
