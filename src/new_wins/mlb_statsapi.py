from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from .assign import (
    COVERAGE_FIELDS,
    PITCHER_GAME_FIELDS,
    PITCHER_SEASON_FIELDS,
    assign_new_wins,
)
from .io_utils import fetch_bytes, read_json, write_csv, write_json
from .models import PitcherGameLine


SCHEDULE_URL = (
    "https://statsapi.mlb.com/api/v1/schedule"
    "?sportId=1&gameTypes=R&startDate={start}&endDate={end}&hydrate=decisions"
)
BOXSCORE_URL = "https://statsapi.mlb.com/api/v1/game/{game_pk}/boxscore"


def parse_ip_outs(value: str | int | float | None) -> int:
    if value is None:
        return 0
    text = str(value)
    if "." not in text:
        return int(text) * 3
    innings, outs = text.split(".", 1)
    return int(innings or 0) * 3 + int(outs or 0)


def fetch_schedule_range(
    start: str,
    end: str,
    raw_dir: Path,
    cache_key: str,
    overwrite: bool = False,
) -> list[dict[str, Any]]:
    path = raw_dir / "schedule" / f"{cache_key}.json"
    if path.exists() and not overwrite:
        data = read_json(path)
    else:
        payload = fetch_bytes(SCHEDULE_URL.format(start=start, end=end))
        data = __import__("json").loads(payload.decode("utf-8"))
        write_json(path, data)

    games: list[dict[str, Any]] = []
    for day in data.get("dates", []):
        games.extend(day.get("games", []))
    return games


def fetch_schedule(year: int, raw_dir: Path, overwrite: bool = False) -> list[dict[str, Any]]:
    return fetch_schedule_range(
        start=f"{year}-01-01",
        end=f"{year}-12-31",
        raw_dir=raw_dir,
        cache_key=str(year),
        overwrite=overwrite,
    )


def fetch_boxscore(game_pk: int, raw_dir: Path, overwrite: bool = False) -> dict[str, Any]:
    path = raw_dir / "boxscore" / f"{game_pk}.json"
    if path.exists() and not overwrite:
        return read_json(path)  # type: ignore[return-value]
    payload = fetch_bytes(BOXSCORE_URL.format(game_pk=game_pk), pause_seconds=0.05)
    data = __import__("json").loads(payload.decode("utf-8"))
    write_json(path, data)
    return data


def iter_statsapi_pitcher_lines(
    raw_dir: Path,
    start_year: int,
    end_year: int,
    overwrite_downloads: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[PitcherGameLine]:
    lines: list[PitcherGameLine] = []
    if start_date and end_date:
        schedule_batches = [
            fetch_schedule_range(
                start=start_date,
                end=end_date,
                raw_dir=raw_dir,
                cache_key=f"{start_date}_{end_date}",
                overwrite=overwrite_downloads,
            )
        ]
    else:
        schedule_batches = [
            fetch_schedule(season, raw_dir, overwrite=overwrite_downloads)
            for season in range(start_year, end_year + 1)
        ]

    for games in schedule_batches:
        for game in games:
            if game.get("gameType") != "R":
                continue
            season = int(str(game.get("officialDate") or game.get("gameDate", ""))[:4])
            game_pk = int(game["gamePk"])
            game_id = f"MLBAM{game_pk}"
            game_date = str(game.get("officialDate") or game.get("gameDate", "")[:10])
            teams = game.get("teams", {})
            away = teams.get("away", {})
            home = teams.get("home", {})
            away_team_id = str(away.get("team", {}).get("id", ""))
            home_team_id = str(home.get("team", {}).get("id", ""))
            away_score = away.get("score")
            home_score = home.get("score")
            if away_score == home_score:
                continue
            winning_team_id = away_team_id if away_score > home_score else home_team_id
            decisions = game.get("decisions", {})
            official_win_id = _decision_player_id(decisions.get("winner"))
            official_loss_id = _decision_player_id(decisions.get("loser"))
            official_save_id = _decision_player_id(decisions.get("save"))

            boxscore = fetch_boxscore(game_pk, raw_dir, overwrite=overwrite_downloads)
            for side_name, team_id, opponent_id, home_away in [
                ("away", away_team_id, home_team_id, "away"),
                ("home", home_team_id, away_team_id, "home"),
            ]:
                team_box = boxscore.get("teams", {}).get(side_name, {})
                players = team_box.get("players", {})
                pitcher_ids = team_box.get("pitchers", [])
                for seq, mlbam_id in enumerate(pitcher_ids, start=1):
                    player = players.get(f"ID{mlbam_id}", {})
                    person = player.get("person", {})
                    pitching = player.get("stats", {}).get("pitching", {})
                    if not pitching:
                        continue
                    pitcher_id = str(person.get("id") or mlbam_id)
                    ip_outs = parse_ip_outs(pitching.get("inningsPitched"))
                    lines.append(
                        PitcherGameLine(
                            game_id=game_id,
                            season=season,
                            date=game_date.replace("-", ""),
                            team_id=team_id,
                            opponent_id=opponent_id,
                            home_away=home_away,
                            team_won=team_id == winning_team_id,
                            pitcher_id=pitcher_id,
                            pitcher_name=person.get("fullName"),
                            pitcher_seq=seq,
                            ip_outs=ip_outs,
                            official_win_flag=pitcher_id == official_win_id,
                            official_loss_flag=pitcher_id == official_loss_id,
                            official_save_flag=pitcher_id == official_save_id,
                            source="mlb_statsapi",
                            source_player_id_type="mlbam",
                            source_file=f"{game_pk}.json",
                        )
                    )
    return lines


def _decision_player_id(value: object) -> str | None:
    if not isinstance(value, dict):
        return None
    player_id = value.get("id")
    return str(player_id) if player_id is not None else None


def build_statsapi(
    raw_dir: Path,
    out_dir: Path,
    start_year: int,
    end_year: int | None = None,
    overwrite_downloads: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[Path, Path, Path]:
    if end_year is None:
        end_year = date.today().year
    lines = iter_statsapi_pitcher_lines(
        raw_dir=raw_dir,
        start_year=start_year,
        end_year=end_year,
        overwrite_downloads=overwrite_downloads,
        start_date=start_date,
        end_date=end_date,
    )
    pitcher_games, pitcher_seasons, coverage = assign_new_wins(lines)
    if start_date and end_date:
        prefix = f"mlb_statsapi_{start_date.replace('-', '')}_{end_date.replace('-', '')}"
    else:
        prefix = f"mlb_statsapi_{start_year}_{end_year}"
    pitcher_games_path = out_dir / f"{prefix}_pitcher_games.csv"
    pitcher_seasons_path = out_dir / f"{prefix}_pitcher_seasons.csv"
    coverage_path = out_dir / f"{prefix}_coverage.csv"
    write_csv(pitcher_games_path, pitcher_games, PITCHER_GAME_FIELDS)
    write_csv(pitcher_seasons_path, pitcher_seasons, PITCHER_SEASON_FIELDS)
    write_csv(coverage_path, coverage, COVERAGE_FIELDS)
    return pitcher_games_path, pitcher_seasons_path, coverage_path
