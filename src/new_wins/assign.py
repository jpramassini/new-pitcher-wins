from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from typing import Iterable

from .models import PitcherGameLine


PITCHER_GAME_FIELDS = [
    "source",
    "source_player_id_type",
    "game_id",
    "season",
    "date",
    "team_id",
    "opponent_id",
    "home_away",
    "team_won",
    "pitcher_id",
    "pitcher_name",
    "pitcher_seq",
    "ip_outs",
    "ip_decimal",
    "official_win_flag",
    "official_loss_flag",
    "official_save_flag",
    "new_win_flag",
    "new_win_share",
    "most_outs_new_win_flag",
    "most_outs_new_win_share",
    "most_ip_tie_flag",
    "most_outs_tie_flag",
    "official_winner_missing_flag",
    "source_file",
]

PITCHER_SEASON_FIELDS = [
    "source",
    "source_player_id_type",
    "season",
    "pitcher_id",
    "pitcher_name",
    "official_wins",
    "new_wins",
    "most_outs_new_wins",
    "wins_delta",
    "most_outs_wins_delta",
    "games_pitched",
    "team_wins_pitched_in",
]

COVERAGE_FIELDS = [
    "source",
    "game_id",
    "season",
    "date",
    "winning_team_id",
    "winning_team_pitcher_lines",
    "has_official_winner",
    "official_winner_in_pitcher_lines",
    "new_winner_count",
    "most_outs_new_winner_count",
    "most_ip_tie_flag",
    "most_outs_tie_flag",
]

QUALIFYING_NEW_WIN_OUTS = 15


def assign_new_wins(
    lines: Iterable[PitcherGameLine],
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    by_game: dict[str, list[PitcherGameLine]] = defaultdict(list)
    for line in lines:
        by_game[line.game_id].append(line)

    pitcher_game_rows: list[dict[str, object]] = []
    coverage_rows: list[dict[str, object]] = []

    for game_id, game_lines in sorted(by_game.items()):
        winning_lines = [line for line in game_lines if line.team_won is True]
        qualified_winners, tie_flag = _select_new_winners(
            winning_lines,
            minimum_outs=QUALIFYING_NEW_WIN_OUTS,
        )
        most_outs_winners, most_outs_tie_flag = _select_new_winners(
            winning_lines,
            minimum_outs=0,
        )
        new_winners = qualified_winners
        new_winner_ids = {line.pitcher_id for line in new_winners}
        most_outs_new_winner_ids = {line.pitcher_id for line in most_outs_winners}
        official_win_ids = {line.pitcher_id for line in game_lines if line.official_win_flag}
        official_winner_in_lines = bool(official_win_ids)
        winning_team_id = winning_lines[0].team_id if winning_lines else None

        for line in game_lines:
            row = asdict(line)
            row["ip_decimal"] = line.ip_decimal
            row["new_win_flag"] = line.pitcher_id in new_winner_ids
            row["new_win_share"] = 1 if row["new_win_flag"] else 0
            row["most_outs_new_win_flag"] = line.pitcher_id in most_outs_new_winner_ids
            row["most_outs_new_win_share"] = 1 if row["most_outs_new_win_flag"] else 0
            row["most_ip_tie_flag"] = tie_flag
            row["most_outs_tie_flag"] = most_outs_tie_flag
            row["official_winner_missing_flag"] = not official_winner_in_lines
            pitcher_game_rows.append(row)

        first = game_lines[0]
        coverage_rows.append(
            {
                "source": first.source,
                "game_id": game_id,
                "season": first.season,
                "date": first.date,
                "winning_team_id": winning_team_id,
                "winning_team_pitcher_lines": len(winning_lines),
                "has_official_winner": any(line.official_win_flag for line in game_lines),
                "official_winner_in_pitcher_lines": official_winner_in_lines,
                "new_winner_count": len(new_winners),
                "most_outs_new_winner_count": len(most_outs_winners),
                "most_ip_tie_flag": tie_flag,
                "most_outs_tie_flag": most_outs_tie_flag,
            }
        )

    season_acc: dict[tuple[str, str, int, str], dict[str, object]] = {}
    for row in pitcher_game_rows:
        key = (
            str(row["source"]),
            str(row["source_player_id_type"]),
            int(row["season"]),
            str(row["pitcher_id"]),
        )
        acc = season_acc.setdefault(
            key,
            {
                "source": row["source"],
                "source_player_id_type": row["source_player_id_type"],
                "season": row["season"],
                "pitcher_id": row["pitcher_id"],
                "pitcher_name": row["pitcher_name"],
                "official_wins": 0.0,
                "new_wins": 0.0,
                "most_outs_new_wins": 0.0,
                "wins_delta": 0.0,
                "most_outs_wins_delta": 0.0,
                "games_pitched": 0,
                "team_wins_pitched_in": 0,
            },
        )
        acc["official_wins"] = float(acc["official_wins"]) + (
            1.0 if row["official_win_flag"] else 0.0
        )
        acc["new_wins"] = float(acc["new_wins"]) + float(row["new_win_share"])
        acc["most_outs_new_wins"] = float(acc["most_outs_new_wins"]) + float(
            row["most_outs_new_win_share"]
        )
        acc["games_pitched"] = int(acc["games_pitched"]) + 1
        acc["team_wins_pitched_in"] = int(acc["team_wins_pitched_in"]) + (
            1 if row["team_won"] else 0
        )

    pitcher_season_rows = []
    for acc in season_acc.values():
        acc["wins_delta"] = round(float(acc["new_wins"]) - float(acc["official_wins"]), 6)
        acc["most_outs_wins_delta"] = round(
            float(acc["most_outs_new_wins"]) - float(acc["official_wins"]), 6
        )
        acc["official_wins"] = round(float(acc["official_wins"]), 6)
        acc["new_wins"] = round(float(acc["new_wins"]), 6)
        acc["most_outs_new_wins"] = round(float(acc["most_outs_new_wins"]), 6)
        pitcher_season_rows.append(acc)

    pitcher_season_rows.sort(
        key=lambda row: (
            str(row["source"]),
            int(row["season"]),
            str(row["pitcher_name"] or row["pitcher_id"]),
        )
    )
    return pitcher_game_rows, pitcher_season_rows, coverage_rows


def _select_new_winners(
    winning_lines: list[PitcherGameLine],
    minimum_outs: int,
) -> tuple[list[PitcherGameLine], bool]:
    eligible_lines = [line for line in winning_lines if line.ip_outs >= minimum_outs]
    max_outs = max((line.ip_outs for line in eligible_lines), default=None)
    tied_winners = [
        (idx, line)
        for idx, line in enumerate(winning_lines)
        if max_outs is not None and line.ip_outs == max_outs and line.ip_outs >= minimum_outs
    ]
    tied_winners.sort(
        key=lambda item: (
            item[1].pitcher_seq if item[1].pitcher_seq is not None else 999,
            item[0],
        )
    )
    winners = [tied_winners[0][1]] if tied_winners else []
    return winners, len(tied_winners) > 1
