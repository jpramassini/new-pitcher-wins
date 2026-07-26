from __future__ import annotations

from pathlib import Path

from .processed_files import selected_processed_files


TABLE_KINDS = {
    "pitcher_games": "pitcher_games",
    "pitcher_seasons": "pitcher_seasons",
    "coverage": "coverage",
}


def build_duckdb(processed_dir: Path, raw_dir: Path, out_path: Path) -> Path:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is required for the primary local store. Install with "
            "`python3 -m pip install duckdb` or `python3 -m pip install -e .`."
        ) from exc

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()

    conn = duckdb.connect(str(out_path))
    try:
        for table_name, kind in TABLE_KINDS.items():
            paths = selected_processed_files(processed_dir, kind)
            if paths:
                union_sql = " UNION ALL ".join(
                    f"SELECT * FROM read_csv_auto('{_sql_path(path)}', header=true)"
                    for path in paths
                )
                conn.execute(f"CREATE TABLE {table_name} AS {union_sql}")
            else:
                conn.execute(f"CREATE TABLE {table_name} (empty INTEGER)")

        raw_rows = _raw_file_rows(raw_dir)
        conn.execute(
            "CREATE TABLE raw_files (path VARCHAR, source VARCHAR, kind VARCHAR, bytes UBIGINT)"
        )
        if raw_rows:
            conn.executemany("INSERT INTO raw_files VALUES (?, ?, ?, ?)", raw_rows)

        conn.execute(
            "CREATE VIEW season_deltas AS "
            "SELECT source, source_player_id_type, season::INTEGER AS season, "
            "pitcher_id, pitcher_name, "
            "official_wins::DOUBLE AS official_wins, "
            "new_wins::DOUBLE AS new_wins, "
            "most_outs_new_wins::DOUBLE AS most_outs_new_wins, "
            "wins_delta::DOUBLE AS wins_delta, "
            "most_outs_wins_delta::DOUBLE AS most_outs_wins_delta, "
            "games_pitched::INTEGER AS games_pitched, "
            "team_wins_pitched_in::INTEGER AS team_wins_pitched_in "
            "FROM pitcher_seasons"
        )
    finally:
        conn.close()
    return out_path


def _raw_file_rows(raw_dir: Path) -> list[tuple[str, str, str, int]]:
    rows: list[tuple[str, str, str, int]] = []
    if not raw_dir.exists():
        return rows
    for path in sorted(raw_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(raw_dir)
        source = rel.parts[0] if rel.parts else ""
        kind = rel.parts[1] if len(rel.parts) > 1 else ""
        rows.append((str(path), source, kind, path.stat().st_size))
    return rows


def _sql_path(path: Path) -> str:
    return str(path).replace("'", "''")
