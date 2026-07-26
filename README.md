# New Wins

This project builds a reproducible dataset for a counterfactual pitcher-win stat:

> Credit a win to the pitcher on the winning team who recorded the most outs.
> By default, require at least 5 innings pitched. If tied, credit the tied
> pitcher who appeared earliest in the game.

The primary historical source is Retrosheet. Modern MLB Stats API exports can be
used from 2019 onward as a supplement/audit path. Baseball-Reference is best
treated as a spot-checking source unless we explicitly decide to maintain a
scraper.

## Data Sources

- Retrosheet game logs: official game metadata and official winning pitcher.
- Retrosheet box-score event files: pitcher game lines, including `ip*3`
  (innings pitched expressed as outs).
- MLB Stats API: modern game boxscores and decisions using MLBAM player IDs.

Retrosheet IDs and MLBAM IDs are intentionally kept separate in the raw pitcher
game outputs. The viewer can join them to Chadwick Register files in
`data/raw/chadwick/people-*.csv` to produce direct Baseball-Reference player
links.

## Quick Start

Build Retrosheet outputs:

```bash
PYTHONPATH=src python3 -m new_wins.cli retrosheet --start-year 1871 --end-year 2025
```

Build MLB Stats API supplement for 2019 onward:

```bash
PYTHONPATH=src python3 -m new_wins.cli statsapi --start-year 2019 --end-year 2025
```

Use a bounded MLB Stats API refresh for current-season work:

```bash
PYTHONPATH=src python3 -m new_wins.cli statsapi --start-date 2026-07-01 --end-date 2026-07-11
```

Run both:

```bash
PYTHONPATH=src python3 -m new_wins.cli all --start-year 1871 --end-year 2025 --statsapi-start-year 2019
```

Generate data for the static viewer:

```bash
PYTHONPATH=src python3 -m new_wins.cli viewer
PYTHONPATH=src python3 -m new_wins.cli validate
python3 -m http.server 8000 --directory web
```

By default, the viewer includes seasons through the latest completed Retrosheet
season found in `data/processed`, which keeps partial current-season MLB Stats
API slices out of the public leaderboard.

Then open `http://localhost:8000`.

## Docker

The Docker image serves only the static viewer in `web/`. It intentionally does
not include `data/`, DuckDB, SQLite, raw ZIPs, or processed CSVs. Regenerate
`web/data/results.json` on the host before building when the data changes.

```bash
PYTHONPATH=src python3 -m new_wins.cli viewer
docker compose up --build
```

Then open `http://localhost:8000`.

To stop it:

```bash
docker compose down
```

## Fly.io

The Fly deployment uses the same Docker image as local Docker. It serves only
the generated static viewer from `web/`, so refresh `web/data/results.json`
before deploying.

Production URL:

- https://wins.baseballinterest.com/

```bash
flyctl auth login
sh deploy/fly-deploy.sh mlb-new-wins
flyctl open --app mlb-new-wins
```

See [deploy/README.md](/Users/jpr/projects/baseball/new-wins/deploy/README.md)
for the longer version.

Load processed CSVs and a raw-file manifest into the primary DuckDB store:

```bash
PYTHONPATH=src python3 -m new_wins.cli duckdb
```

SQLite is optional and meant only as a lightweight web-serving cache if we need
one:

```bash
PYTHONPATH=src python3 -m new_wins.cli sqlite
```

By default, files are written under:

- `data/raw/...`
- `data/processed/...`

## Outputs

Each source writes:

- `*_pitcher_games.csv`: one row per pitcher per game.
- `*_pitcher_seasons.csv`: pitcher-season official wins vs. new wins.
- `*_coverage.csv`: game-level coverage and tie flags.

Important columns:

- `ip_outs`: innings pitched as outs.
- `official_win_flag`: whether the source credited the official win.
- `new_win_flag`: whether this rule credits the pitcher.
- `new_win_share`: `1` for the credited pitcher, `0` for everyone else.
- `most_outs_new_wins`: alternate no-minimum version shown by the site toggle.
- `most_ip_tie_flag`: true when more than one winning-team pitcher tied for most
  outs.
- `source_player_id_type`: `retrosheet` or `mlbam`.

## Tie Policy

If two or more pitchers on the winning team tie for most outs, the New W goes to
the tied pitcher who appeared earliest in the game. The game is still marked
with `most_ip_tie_flag=true` for auditability.

This makes leaderboards reproducible while keeping all New W totals whole.
