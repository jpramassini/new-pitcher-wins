from __future__ import annotations

import csv
import re
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

from .assign import (
    COVERAGE_FIELDS,
    PITCHER_GAME_FIELDS,
    PITCHER_SEASON_FIELDS,
    assign_new_wins,
)
from .io_utils import download, ensure_dir, fetch_bytes, iter_zip_text, url_join, write_csv
from .models import GameMeta, PitcherGameLine


RETROSHEET_GAMELOG_INDEX = "https://www.retrosheet.org/gamelogs/index.html"
RETROSHEET_EVENT_INDEX = "https://www.retrosheet.org/game.htm"
RETROSHEET_BIOFILE_URL = "https://www.retrosheet.org/downloads/biodata.zip"


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        attrs_dict = dict(attrs)
        self._href = attrs_dict.get("href")
        self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None
            self._text = []


def discover_retrosheet_links() -> dict[str, list[str]]:
    gamelog_html = fetch_bytes(RETROSHEET_GAMELOG_INDEX).decode("latin-1")
    event_html = fetch_bytes(RETROSHEET_EVENT_INDEX).decode("latin-1")
    gamelog_parser = LinkParser()
    event_parser = LinkParser()
    gamelog_parser.feed(gamelog_html)
    event_parser.feed(event_html)

    gamelog_zips = [
        url_join(RETROSHEET_GAMELOG_INDEX, href)
        for href, text in gamelog_parser.links
        if href.endswith(".zip") and "1871-2025" in text
    ]
    if not gamelog_zips:
        gamelog_zips = ["https://www.retrosheet.org/gamelogs/gl1871_2025.zip"]

    box_decade_zips = [
        url_join(RETROSHEET_EVENT_INDEX, href)
        for href, text in event_parser.links
        if href.endswith("box.zip") and re.match(r"^\d{4}-\d{4}$", text)
    ]
    if not box_decade_zips:
        box_decade_zips = [
            "https://www.retrosheet.org/events/1890sbox.zip",
            "https://www.retrosheet.org/events/1900sbox.zip",
            "https://www.retrosheet.org/events/1910sbox.zip",
            "https://www.retrosheet.org/events/1920sbox.zip",
            "https://www.retrosheet.org/events/1930sbox.zip",
            "https://www.retrosheet.org/events/1940sbox.zip",
            "https://www.retrosheet.org/events/1950sbox.zip",
            "https://www.retrosheet.org/events/1960sbox.zip",
            "https://www.retrosheet.org/events/1970sbox.zip",
            "https://www.retrosheet.org/events/1980sbox.zip",
            "https://www.retrosheet.org/events/1990sbox.zip",
            "https://www.retrosheet.org/events/2000sbox.zip",
            "https://www.retrosheet.org/events/2010sbox.zip",
            "https://www.retrosheet.org/events/2020sbox.zip",
        ]

    return {
        "game_logs": gamelog_zips,
        "box_scores": sorted(set(box_decade_zips)),
        "bio": [RETROSHEET_BIOFILE_URL],
    }


def download_retrosheet(raw_dir: Path, overwrite: bool = False) -> dict[str, list[Path]]:
    ensure_dir(raw_dir)
    links = discover_retrosheet_links()
    downloaded: dict[str, list[Path]] = {"game_logs": [], "box_scores": [], "bio": []}
    for kind, urls in links.items():
        for url in urls:
            dest = raw_dir / kind / Path(url).name
            downloaded[kind].append(download(url, dest, overwrite=overwrite))
    return downloaded


def parse_int(value: str) -> int | None:
    value = value.strip()
    if value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def parse_game_logs(zip_paths: list[Path], start_year: int, end_year: int) -> dict[str, GameMeta]:
    games: dict[str, GameMeta] = {}
    for zip_path in zip_paths:
        for member_name, text in iter_zip_text(zip_path, (".txt",)):
            for row in csv.reader(text.splitlines()):
                if len(row) < 161:
                    continue
                date = row[0]
                if not date or not date[:4].isdigit():
                    continue
                season = int(date[:4])
                if season < start_year or season > end_year:
                    continue
                game_number = row[1]
                home_team = row[6]
                away_team = row[3]
                away_score = parse_int(row[9])
                home_score = parse_int(row[10])
                winning_team = None
                if away_score is not None and home_score is not None and away_score != home_score:
                    winning_team = away_team if away_score > home_score else home_team
                game_id = f"{home_team}{date}{game_number}"
                games[game_id] = GameMeta(
                    game_id=game_id,
                    season=season,
                    date=date,
                    game_number=game_number,
                    away_team_id=away_team,
                    home_team_id=home_team,
                    away_score=away_score,
                    home_score=home_score,
                    winning_team_id=winning_team,
                    official_win_pitcher_id=row[93] or None,
                    official_win_pitcher_name=row[94] or None,
                    official_loss_pitcher_id=row[95] or None,
                    official_save_pitcher_id=row[97] or None,
                    source="retrosheet",
                )
    return games


def _csv_fields(line: str) -> list[str]:
    return next(csv.reader([line]))


def parse_bio_names(zip_paths: list[Path]) -> dict[str, str]:
    names: dict[str, str] = {}
    for zip_path in zip_paths:
        for member_name, text in iter_zip_text(zip_path, (".csv",)):
            if Path(member_name).name.lower() != "biofile0.csv":
                continue
            for row in csv.DictReader(text.splitlines()):
                player_id = row.get("id", "")
                use_name = row.get("usename", "")
                last_name = row.get("lastname", "")
                full_name = row.get("fullname", "")
                display_name = f"{use_name} {last_name}".strip() or full_name
                if player_id and display_name:
                    names[player_id] = display_name
    return names


def parse_box_score_pitching(
    zip_paths: list[Path],
    games: dict[str, GameMeta],
    player_names: dict[str, str],
    start_year: int,
    end_year: int,
) -> list[PitcherGameLine]:
    lines: list[PitcherGameLine] = []
    for zip_path in zip_paths:
        for member_name, text in iter_zip_text(zip_path, (".eba", ".ebn", ".ebf", ".ebr")):
            current_game_id: str | None = None
            fallback_info: dict[str, str] = {}
            for raw_line in text.splitlines():
                if not raw_line:
                    continue
                fields = _csv_fields(raw_line)
                if fields[0] == "id":
                    current_game_id = fields[1]
                    fallback_info = {}
                    continue
                if current_game_id is None:
                    continue
                if fields[0] == "info" and len(fields) >= 3:
                    fallback_info[fields[1]] = fields[2]
                    continue
                if len(fields) < 8 or fields[0] != "stat" or fields[1] != "pline":
                    continue
                season = int(current_game_id[3:7])
                if season < start_year or season > end_year:
                    continue

                meta = games.get(current_game_id)
                if meta is None:
                    meta = _fallback_meta(current_game_id, fallback_info)
                if meta.winning_team_id is None:
                    continue

                side = fields[3]
                team_id = meta.away_team_id if side == "0" else meta.home_team_id
                opponent_id = meta.home_team_id if side == "0" else meta.away_team_id
                ip_outs = parse_int(fields[5]) or 0
                pitcher_id = fields[2]
                lines.append(
                    PitcherGameLine(
                        game_id=current_game_id,
                        season=season,
                        date=meta.date,
                        team_id=team_id,
                        opponent_id=opponent_id,
                        home_away="away" if side == "0" else "home",
                        team_won=team_id == meta.winning_team_id,
                        pitcher_id=pitcher_id,
                        pitcher_name=player_names.get(pitcher_id),
                        pitcher_seq=parse_int(fields[4]),
                        ip_outs=ip_outs,
                        official_win_flag=pitcher_id == meta.official_win_pitcher_id,
                        official_loss_flag=pitcher_id == meta.official_loss_pitcher_id,
                        official_save_flag=pitcher_id == meta.official_save_pitcher_id,
                        source="retrosheet",
                        source_player_id_type="retrosheet",
                        source_file=f"{zip_path.name}:{member_name}",
                    )
                )
    return _fill_official_winner_names(lines, games)


def _fallback_meta(game_id: str, info: dict[str, str]) -> GameMeta:
    home_team = game_id[:3]
    date = game_id[3:11]
    away_team = info.get("visteam", "")
    away_score = parse_int(info.get("visteam_score", ""))
    home_score = parse_int(info.get("hometeam_score", ""))
    winning_team = None
    if away_score is not None and home_score is not None and away_score != home_score:
        winning_team = away_team if away_score > home_score else home_team
    return GameMeta(
        game_id=game_id,
        season=int(date[:4]),
        date=date,
        game_number=game_id[-1],
        away_team_id=away_team,
        home_team_id=home_team,
        away_score=away_score,
        home_score=home_score,
        winning_team_id=winning_team,
        official_win_pitcher_id=info.get("wp") or None,
        official_win_pitcher_name=None,
        official_loss_pitcher_id=info.get("lp") or None,
        official_save_pitcher_id=info.get("save") or None,
        source="retrosheet",
    )


def _fill_official_winner_names(
    lines: list[PitcherGameLine], games: dict[str, GameMeta]
) -> list[PitcherGameLine]:
    names: dict[str, str] = {}
    for game in games.values():
        if game.official_win_pitcher_id and game.official_win_pitcher_name:
            names.setdefault(game.official_win_pitcher_id, game.official_win_pitcher_name)
    return [
        replace(line, pitcher_name=line.pitcher_name or names.get(line.pitcher_id))
        for line in lines
    ]


def build_retrosheet(
    raw_dir: Path,
    out_dir: Path,
    start_year: int,
    end_year: int,
    download_missing: bool = True,
    overwrite_downloads: bool = False,
) -> tuple[Path, Path, Path]:
    if download_missing:
        download_retrosheet(raw_dir, overwrite=overwrite_downloads)

    game_log_zips = sorted((raw_dir / "game_logs").glob("*.zip"))
    box_score_zips = sorted((raw_dir / "box_scores").glob("*.zip"))
    bio_zips = sorted((raw_dir / "bio").glob("*.zip"))
    if not game_log_zips:
        raise FileNotFoundError(f"No Retrosheet game log ZIP files found under {raw_dir}")
    if not box_score_zips:
        raise FileNotFoundError(f"No Retrosheet box score ZIP files found under {raw_dir}")

    games = parse_game_logs(game_log_zips, start_year=start_year, end_year=end_year)
    player_names = parse_bio_names(bio_zips)
    lines = parse_box_score_pitching(
        box_score_zips,
        games=games,
        player_names=player_names,
        start_year=start_year,
        end_year=end_year,
    )
    pitcher_games, pitcher_seasons, coverage = assign_new_wins(lines)

    prefix = f"retrosheet_{start_year}_{end_year}"
    pitcher_games_path = out_dir / f"{prefix}_pitcher_games.csv"
    pitcher_seasons_path = out_dir / f"{prefix}_pitcher_seasons.csv"
    coverage_path = out_dir / f"{prefix}_coverage.csv"
    write_csv(pitcher_games_path, pitcher_games, PITCHER_GAME_FIELDS)
    write_csv(pitcher_seasons_path, pitcher_seasons, PITCHER_SEASON_FIELDS)
    write_csv(coverage_path, coverage, COVERAGE_FIELDS)
    return pitcher_games_path, pitcher_seasons_path, coverage_path
