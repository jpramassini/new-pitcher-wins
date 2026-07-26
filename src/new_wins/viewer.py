from __future__ import annotations

import csv
from pathlib import Path

from .io_utils import ensure_dir, write_json
from .processed_files import selected_processed_files


def build_viewer_data(
    processed_dir: Path,
    out_path: Path,
    chadwick_dir: Path = Path("data/raw/chadwick"),
    max_season: int | None = None,
) -> Path:
    resolved_max_season = max_season or _default_max_season(processed_dir)
    bbref_ids = _load_bbref_ids(chadwick_dir)
    season_rows = _enrich_bbref_ids(
        _coerce_numeric(_read_matching_csvs(processed_dir, "*_pitcher_seasons.csv")),
        bbref_ids,
    )
    season_rows = _filter_rows_by_max_season(season_rows, resolved_max_season)
    coverage_rows = _read_matching_csvs(processed_dir, "*_coverage.csv")
    coverage_rows = _filter_rows_by_max_season(coverage_rows, resolved_max_season)

    payload = {
        "generated_from": str(processed_dir),
        "max_season": resolved_max_season,
        "sources": sorted({row.get("source", "") for row in season_rows if row.get("source")}),
        "leaderboards": {
            "new_wins": _top(season_rows, "new_wins", reverse=True),
            "most_outs_new_wins": _top(season_rows, "most_outs_new_wins", reverse=True),
            "wins_gained": _top(season_rows, "wins_delta", reverse=True),
            "most_outs_wins_gained": _top(season_rows, "most_outs_wins_delta", reverse=True),
            "wins_lost": _top(season_rows, "wins_delta", reverse=False),
            "most_outs_wins_lost": _top(season_rows, "most_outs_wins_delta", reverse=False),
            "official_wins": _top(season_rows, "official_wins", reverse=True),
        },
        "season_rows": season_rows,
        "career_rows": _career_rows(season_rows),
        "coverage": _summarize_coverage(coverage_rows),
    }
    ensure_dir(out_path.parent)
    write_json(out_path, payload)
    return out_path


def _read_matching_csvs(directory: Path, pattern: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    kind = pattern.removeprefix("*_").removesuffix(".csv")
    for path in selected_processed_files(directory, kind):
        with path.open(newline="", encoding="utf-8") as handle:
            rows.extend(csv.DictReader(handle))
    return rows


def _default_max_season(processed_dir: Path) -> int | None:
    retrosheet_years = []
    for path in selected_processed_files(processed_dir, "pitcher_seasons"):
        match = path.name.split("_")
        if not path.name.startswith("retrosheet_") or len(match) < 4:
            continue
        try:
            retrosheet_years.append(int(match[2]))
        except ValueError:
            continue
    return max(retrosheet_years) if retrosheet_years else None


def _filter_rows_by_max_season(
    rows: list[dict[str, object]],
    max_season: int | None,
) -> list[dict[str, object]]:
    if max_season is None:
        return rows
    filtered = []
    for row in rows:
        try:
            season = int(str(row.get("season", "")))
        except ValueError:
            filtered.append(row)
            continue
        if season <= max_season:
            filtered.append(row)
    return filtered


def _load_bbref_ids(chadwick_dir: Path) -> dict[tuple[str, str], str]:
    bbref_ids: dict[tuple[str, str], str] = {}
    for path in sorted(chadwick_dir.glob("people-*.csv")):
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                bbref_id = row.get("key_bbref", "").strip()
                if not bbref_id:
                    continue
                retro_id = row.get("key_retro", "").strip()
                mlbam_id = row.get("key_mlbam", "").strip()
                if retro_id:
                    bbref_ids[("retrosheet", retro_id)] = bbref_id
                if mlbam_id:
                    bbref_ids[("mlbam", mlbam_id)] = bbref_id
    return bbref_ids


def _enrich_bbref_ids(
    rows: list[dict[str, object]],
    bbref_ids: dict[tuple[str, str], str],
) -> list[dict[str, object]]:
    enriched = []
    for row in rows:
        item = dict(row)
        item.pop("team_wins_pitched_in", None)
        key = (
            str(item.get("source_player_id_type", "")),
            str(item.get("pitcher_id", "")),
        )
        item["bbref_id"] = bbref_ids.get(key, "")
        enriched.append(item)
    return enriched


def _coerce_numeric(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    coerced = []
    for row in rows:
        item: dict[str, object] = dict(row)
        for field in [
            "season",
            "official_wins",
            "new_wins",
            "most_outs_new_wins",
            "wins_delta",
            "most_outs_wins_delta",
            "games_pitched",
            "team_wins_pitched_in",
        ]:
            if field not in item:
                continue
            text = str(item[field])
            if text == "":
                continue
            item[field] = float(text) if "." in text else int(text)
        coerced.append(item)
    return coerced


def _top(rows: list[dict[str, object]], field: str, reverse: bool, limit: int = 200) -> list[dict[str, object]]:
    return sorted(
        rows,
        key=lambda row: float(row.get(field, 0) or 0),
        reverse=reverse,
    )[:limit]


def _career_rows(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str, str], dict[str, object]] = {}
    for row in rows:
        key = (
            str(row.get("source", "")),
            str(row.get("source_player_id_type", "")),
            str(row.get("pitcher_id", "")),
        )
        acc = grouped.setdefault(
            key,
            {
                "source": row.get("source", ""),
                "source_player_id_type": row.get("source_player_id_type", ""),
                "season": "Career",
                "pitcher_id": row.get("pitcher_id", ""),
                "pitcher_name": row.get("pitcher_name", ""),
                "official_wins": 0.0,
                "new_wins": 0.0,
                "most_outs_new_wins": 0.0,
                "wins_delta": 0.0,
                "most_outs_wins_delta": 0.0,
                "games_pitched": 0,
                "seasons": 0,
                "bbref_id": row.get("bbref_id", ""),
            },
        )
        if not acc.get("pitcher_name") and row.get("pitcher_name"):
            acc["pitcher_name"] = row["pitcher_name"]
        if not acc.get("bbref_id") and row.get("bbref_id"):
            acc["bbref_id"] = row["bbref_id"]
        acc["official_wins"] = float(acc["official_wins"]) + float(row.get("official_wins", 0) or 0)
        acc["new_wins"] = float(acc["new_wins"]) + float(row.get("new_wins", 0) or 0)
        acc["most_outs_new_wins"] = float(acc["most_outs_new_wins"]) + float(
            row.get("most_outs_new_wins", 0) or 0
        )
        acc["games_pitched"] = int(acc["games_pitched"]) + int(row.get("games_pitched", 0) or 0)
        acc["seasons"] = int(acc["seasons"]) + 1

    career_rows = []
    for acc in grouped.values():
        acc["official_wins"] = round(float(acc["official_wins"]), 6)
        acc["new_wins"] = round(float(acc["new_wins"]), 6)
        acc["most_outs_new_wins"] = round(float(acc["most_outs_new_wins"]), 6)
        acc["wins_delta"] = round(float(acc["new_wins"]) - float(acc["official_wins"]), 6)
        acc["most_outs_wins_delta"] = round(
            float(acc["most_outs_new_wins"]) - float(acc["official_wins"]), 6
        )
        career_rows.append(acc)
    return sorted(
        career_rows,
        key=lambda row: (str(row["source"]), str(row.get("pitcher_name") or row["pitcher_id"])),
    )


def _summarize_coverage(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    by_source: dict[tuple[str, int], dict[str, object]] = {}
    for row in rows:
        source = row.get("source", "")
        season = int(row.get("season") or 0)
        key = (source, season)
        acc = by_source.setdefault(
            key,
            {
                "source": source,
                "season": season,
                "games": 0,
                "official_winner_missing": 0,
                "official_winner_in_pitcher_lines": 0,
                "tie_games": 0,
            },
        )
        acc["games"] = int(acc["games"]) + 1
        acc["official_winner_missing"] = int(acc["official_winner_missing"]) + (
            0 if _truthy(row.get("has_official_winner")) else 1
        )
        acc["official_winner_in_pitcher_lines"] = int(
            acc["official_winner_in_pitcher_lines"]
        ) + (1 if _truthy(row.get("official_winner_in_pitcher_lines")) else 0)
        acc["tie_games"] = int(acc["tie_games"]) + (
            1 if _truthy(row.get("most_ip_tie_flag")) else 0
        )
    return sorted(by_source.values(), key=lambda row: (str(row["source"]), int(row["season"])))


def _truthy(value: str | None) -> bool:
    return str(value).lower() in {"1", "true", "yes"}
