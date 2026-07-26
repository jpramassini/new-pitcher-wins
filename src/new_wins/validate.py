from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from .processed_files import selected_processed_files


def validate_processed(processed_dir: Path) -> list[str]:
    errors: list[str] = []
    pitcher_game_paths = selected_processed_files(processed_dir, "pitcher_games")
    pitcher_season_paths = selected_processed_files(processed_dir, "pitcher_seasons")

    game_rows = _read_csvs(pitcher_game_paths)
    season_rows = _read_csvs(pitcher_season_paths)

    errors.extend(_validate_game_rows(game_rows))
    errors.extend(_validate_season_rows(season_rows))
    errors.extend(_validate_season_totals(game_rows, season_rows))
    return errors


def _read_csvs(paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            rows.extend(csv.DictReader(handle))
    return rows


def _validate_game_rows(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    by_game: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_game[(row["source"], row["game_id"])].append(row)
        share = _float(row["new_win_share"])
        most_outs_share = _float(row.get("most_outs_new_win_share", "0"))
        if share not in {0.0, 1.0}:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} has non-whole new_win_share={share}"
            )
        if most_outs_share not in {0.0, 1.0}:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} has non-whole most_outs_new_win_share={most_outs_share}"
            )
        if row["new_win_flag"] == "True" and share != 1.0:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} flagged new winner but share={share}"
            )
        if row["new_win_flag"] != "True" and share != 0.0:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} unflagged but share={share}"
            )
        if row.get("most_outs_new_win_flag") == "True" and most_outs_share != 1.0:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} flagged most-outs winner but share={most_outs_share}"
            )
        if row.get("most_outs_new_win_flag") != "True" and most_outs_share != 0.0:
            errors.append(
                f"{row['source']} {row['game_id']} {row['pitcher_id']} unflagged most-outs but share={most_outs_share}"
            )

    for (source, game_id), game_rows in by_game.items():
        winner_rows = [row for row in game_rows if row["new_win_flag"] == "True"]
        most_outs_winner_rows = [
            row for row in game_rows if row.get("most_outs_new_win_flag") == "True"
        ]
        share_total = sum(_float(row["new_win_share"]) for row in game_rows)
        most_outs_share_total = sum(
            _float(row.get("most_outs_new_win_share", "0")) for row in game_rows
        )
        if len(winner_rows) not in {0, 1}:
            errors.append(f"{source} {game_id} has {len(winner_rows)} New W winners")
        if len(most_outs_winner_rows) != 1:
            errors.append(f"{source} {game_id} has {len(most_outs_winner_rows)} most-outs New W winners")
            continue
        if share_total not in {0.0, 1.0}:
            errors.append(f"{source} {game_id} new_win_share total is {share_total}")
        if most_outs_share_total != 1.0:
            errors.append(f"{source} {game_id} most_outs_new_win_share total is {most_outs_share_total}")
        max_winning_outs = max(
            _int(row["ip_outs"]) for row in game_rows if row["team_won"] == "True"
        )
        if winner_rows:
            winner = winner_rows[0]
            if winner["team_won"] != "True":
                errors.append(f"{source} {game_id} New W winner is not on winning team")
            if _int(winner["ip_outs"]) < 15:
                errors.append(
                    f"{source} {game_id} New W winner has fewer than 15 outs: {winner['ip_outs']}"
                )
            if _int(winner["ip_outs"]) != max_winning_outs:
                qualifying_max = max(
                    (
                        _int(row["ip_outs"])
                        for row in game_rows
                        if row["team_won"] == "True" and _int(row["ip_outs"]) >= 15
                    ),
                    default=None,
                )
                if qualifying_max is not None and _int(winner["ip_outs"]) != qualifying_max:
                    errors.append(
                        f"{source} {game_id} New W winner has {winner['ip_outs']} outs, qualifying max is {qualifying_max}"
                    )
        most_outs_winner = most_outs_winner_rows[0]
        if most_outs_winner["team_won"] != "True":
            errors.append(f"{source} {game_id} most-outs New W winner is not on winning team")
        if _int(most_outs_winner["ip_outs"]) != max_winning_outs:
            errors.append(
                f"{source} {game_id} most-outs New W winner has {most_outs_winner['ip_outs']} outs, max is {max_winning_outs}"
            )
    return errors


def _validate_season_rows(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    for row in rows:
        new_wins = _float(row["new_wins"])
        most_outs_new_wins = _float(row.get("most_outs_new_wins", "0"))
        if new_wins != int(new_wins):
            errors.append(
                f"{row['source']} {row['season']} {row['pitcher_id']} has fractional new_wins={new_wins}"
            )
        if most_outs_new_wins != int(most_outs_new_wins):
            errors.append(
                f"{row['source']} {row['season']} {row['pitcher_id']} has fractional most_outs_new_wins={most_outs_new_wins}"
            )
        expected_delta = round(new_wins - _float(row["official_wins"]), 6)
        actual_delta = round(_float(row["wins_delta"]), 6)
        if actual_delta != expected_delta:
            errors.append(
                f"{row['source']} {row['season']} {row['pitcher_id']} wins_delta={actual_delta}, expected {expected_delta}"
            )
        expected_most_outs_delta = round(most_outs_new_wins - _float(row["official_wins"]), 6)
        actual_most_outs_delta = round(_float(row.get("most_outs_wins_delta", "0")), 6)
        if actual_most_outs_delta != expected_most_outs_delta:
            errors.append(
                f"{row['source']} {row['season']} {row['pitcher_id']} most_outs_wins_delta={actual_most_outs_delta}, expected {expected_most_outs_delta}"
            )
    return errors


def _validate_season_totals(
    game_rows: list[dict[str, str]], season_rows: list[dict[str, str]]
) -> list[str]:
    errors: list[str] = []
    game_totals: dict[tuple[str, str, str, str], float] = defaultdict(float)
    most_outs_game_totals: dict[tuple[str, str, str, str], float] = defaultdict(float)
    for row in game_rows:
        key = (row["source"], row["source_player_id_type"], row["season"], row["pitcher_id"])
        game_totals[key] += _float(row["new_win_share"])
        most_outs_game_totals[key] += _float(row.get("most_outs_new_win_share", "0"))

    season_totals = {
        (row["source"], row["source_player_id_type"], row["season"], row["pitcher_id"]): _float(
            row["new_wins"]
        )
        for row in season_rows
    }
    most_outs_season_totals = {
        (row["source"], row["source_player_id_type"], row["season"], row["pitcher_id"]): _float(
            row.get("most_outs_new_wins", "0")
        )
        for row in season_rows
    }

    for key, game_total in game_totals.items():
        season_total = season_totals.get(key)
        if season_total is None:
            errors.append(f"Missing pitcher-season row for {key}")
        elif round(game_total, 6) != round(season_total, 6):
            errors.append(f"{key} season new_wins={season_total}, game total={game_total}")
    for key, game_total in most_outs_game_totals.items():
        season_total = most_outs_season_totals.get(key)
        if season_total is None:
            errors.append(f"Missing pitcher-season row for {key}")
        elif round(game_total, 6) != round(season_total, 6):
            errors.append(
                f"{key} season most_outs_new_wins={season_total}, game total={game_total}"
            )
    return errors


def _float(value: str) -> float:
    return float(value or 0)


def _int(value: str) -> int:
    return int(float(value or 0))
