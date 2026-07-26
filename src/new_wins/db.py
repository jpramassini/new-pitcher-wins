from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from .processed_files import selected_processed_files


TABLE_PATTERNS = {
    "pitcher_games": "*_pitcher_games.csv",
    "pitcher_seasons": "*_pitcher_seasons.csv",
    "coverage": "*_coverage.csv",
}


def build_sqlite(processed_dir: Path, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    with sqlite3.connect(out_path) as conn:
        for table_name, pattern in TABLE_PATTERNS.items():
            kind = pattern.removeprefix("*_").removesuffix(".csv")
            _load_table(conn, table_name, selected_processed_files(processed_dir, kind))
        _create_indexes(conn)
    return out_path


def _load_table(conn: sqlite3.Connection, table_name: str, paths: list[Path]) -> None:
    fieldnames: list[str] | None = None
    rows: list[dict[str, str]] = []
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if fieldnames is None:
                fieldnames = list(reader.fieldnames or [])
            rows.extend(dict(row) for row in reader)

    if not fieldnames:
        conn.execute(f'CREATE TABLE "{table_name}" (empty INTEGER)')
        return

    columns = ", ".join(f'"{field}" TEXT' for field in fieldnames)
    conn.execute(f'CREATE TABLE "{table_name}" ({columns})')
    placeholders = ", ".join("?" for _ in fieldnames)
    quoted_fields = ", ".join(f'"{field}"' for field in fieldnames)
    conn.executemany(
        f'INSERT INTO "{table_name}" ({quoted_fields}) VALUES ({placeholders})',
        ([row.get(field, "") for field in fieldnames] for row in rows),
    )


def _create_indexes(conn: sqlite3.Connection) -> None:
    index_specs = [
        ("pitcher_games", "idx_pitcher_games_pitcher", ["source", "season", "pitcher_id"]),
        ("pitcher_games", "idx_pitcher_games_game", ["source", "game_id"]),
        ("pitcher_seasons", "idx_pitcher_seasons_pitcher", ["source", "season", "pitcher_id"]),
        ("coverage", "idx_coverage_source_season", ["source", "season"]),
    ]
    existing_tables = {
        row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    for table_name, index_name, fields in index_specs:
        if table_name not in existing_tables:
            continue
        table_columns = {
            row[1] for row in conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        }
        if not set(fields).issubset(table_columns):
            continue
        quoted_fields = ", ".join(f'"{field}"' for field in fields)
        conn.execute(f'CREATE INDEX "{index_name}" ON "{table_name}" ({quoted_fields})')
