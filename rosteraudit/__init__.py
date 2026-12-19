"""Reconciliation checks for MLB roster histories rebuilt with the statsapi `date=` parameter.

The checks report discrepancies between data sources. A flag is a reason to review a
team-day; it is not proof that a player was eligible or ineligible, or that any API changed.
"""
from .checks import (
    classify_transaction, same_day_in_out, dedupe_games, roster_vs_appearances,
    capacity_flags, number_change_watch, roster_cap, appeared_from_boxscore, moved_out_before,
)

__all__ = [
    "classify_transaction", "same_day_in_out", "dedupe_games", "roster_vs_appearances",
    "capacity_flags", "number_change_watch", "roster_cap", "appeared_from_boxscore",
    "moved_out_before",
]
