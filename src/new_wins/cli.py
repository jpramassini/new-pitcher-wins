from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from .db import build_sqlite
from .duckdb_store import build_duckdb
from .mlb_statsapi import build_statsapi
from .retrosheet import build_retrosheet
from .validate import validate_processed
from .viewer import build_viewer_data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="new-wins",
        description="Build alternate MLB pitcher wins by awarding wins to the winning-team pitcher with the most outs.",
    )
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    retro = subparsers.add_parser("retrosheet", help="Build from Retrosheet data.")
    retro.add_argument("--start-year", type=int, default=1871)
    retro.add_argument("--end-year", type=int, default=2025)
    retro.add_argument("--no-download", action="store_true")
    retro.add_argument("--overwrite-downloads", action="store_true")

    stats = subparsers.add_parser("statsapi", help="Build modern supplement from MLB Stats API.")
    stats.add_argument("--start-year", type=int, default=2019)
    stats.add_argument("--end-year", type=int, default=date.today().year)
    stats.add_argument("--start-date", help="Optional bounded fetch start date, YYYY-MM-DD.")
    stats.add_argument("--end-date", help="Optional bounded fetch end date, YYYY-MM-DD.")
    stats.add_argument("--overwrite-downloads", action="store_true")

    all_cmd = subparsers.add_parser("all", help="Build both Retrosheet and MLB Stats API outputs.")
    all_cmd.add_argument("--start-year", type=int, default=1871)
    all_cmd.add_argument("--end-year", type=int, default=2025)
    all_cmd.add_argument("--statsapi-start-year", type=int, default=2019)
    all_cmd.add_argument("--statsapi-end-year", type=int, default=date.today().year)
    all_cmd.add_argument("--overwrite-downloads", action="store_true")

    viewer = subparsers.add_parser("viewer", help="Generate JSON data for the static web viewer.")
    viewer.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    viewer.add_argument("--out", type=Path, default=Path("web/data/results.json"))
    viewer.add_argument("--chadwick-dir", type=Path, default=Path("data/raw/chadwick"))
    viewer.add_argument(
        "--max-season",
        type=int,
        help="Maximum season to include. Defaults to the latest completed Retrosheet season.",
    )

    sqlite_cmd = subparsers.add_parser("sqlite", help="Load processed CSV outputs into SQLite.")
    sqlite_cmd.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    sqlite_cmd.add_argument("--out", type=Path, default=Path("data/new_wins.sqlite"))

    duckdb_cmd = subparsers.add_parser("duckdb", help="Load processed outputs and raw manifest into DuckDB.")
    duckdb_cmd.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    duckdb_cmd.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    duckdb_cmd.add_argument("--out", type=Path, default=Path("data/new_wins.duckdb"))

    validate_cmd = subparsers.add_parser("validate", help="Validate processed CSV invariants.")
    validate_cmd.add_argument("--processed-dir", type=Path, default=Path("data/processed"))

    args = parser.parse_args(argv)
    raw_dir: Path = args.raw_dir
    out_dir: Path = args.out_dir

    if args.command == "retrosheet":
        outputs = build_retrosheet(
            raw_dir=raw_dir / "retrosheet",
            out_dir=out_dir,
            start_year=args.start_year,
            end_year=args.end_year,
            download_missing=not args.no_download,
            overwrite_downloads=args.overwrite_downloads,
        )
        _print_outputs(outputs)
        return 0

    if args.command == "statsapi":
        outputs = build_statsapi(
            raw_dir=raw_dir / "mlb_statsapi",
            out_dir=out_dir,
            start_year=args.start_year,
            end_year=args.end_year,
            overwrite_downloads=args.overwrite_downloads,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        _print_outputs(outputs)
        return 0

    if args.command == "all":
        retro_outputs = build_retrosheet(
            raw_dir=raw_dir / "retrosheet",
            out_dir=out_dir,
            start_year=args.start_year,
            end_year=args.end_year,
            download_missing=True,
            overwrite_downloads=args.overwrite_downloads,
        )
        stats_outputs = build_statsapi(
            raw_dir=raw_dir / "mlb_statsapi",
            out_dir=out_dir,
            start_year=args.statsapi_start_year,
            end_year=args.statsapi_end_year,
            overwrite_downloads=args.overwrite_downloads,
        )
        _print_outputs(retro_outputs + stats_outputs)
        return 0

    if args.command == "viewer":
        output = build_viewer_data(
            processed_dir=args.processed_dir,
            out_path=args.out,
            chadwick_dir=args.chadwick_dir,
            max_season=args.max_season,
        )
        _print_outputs((output,))
        return 0

    if args.command == "sqlite":
        output = build_sqlite(processed_dir=args.processed_dir, out_path=args.out)
        _print_outputs((output,))
        return 0

    if args.command == "duckdb":
        output = build_duckdb(
            processed_dir=args.processed_dir,
            raw_dir=args.raw_dir,
            out_path=args.out,
        )
        _print_outputs((output,))
        return 0

    if args.command == "validate":
        errors = validate_processed(processed_dir=args.processed_dir)
        if errors:
            for error in errors[:100]:
                print(f"ERROR: {error}")
            if len(errors) > 100:
                print(f"... and {len(errors) - 100} more errors")
            return 1
        print("processed data validation passed")
        return 0

    raise AssertionError(f"Unhandled command: {args.command}")


def _print_outputs(outputs: tuple[Path, ...]) -> None:
    for output in outputs:
        print(output)


if __name__ == "__main__":
    raise SystemExit(main())
