# New Wins Project Context

This project explores an alternate MLB pitcher-win stat:

> Award each game win to the pitcher on the winning team who recorded the most outs,
> with the default view requiring at least 5 innings pitched.

If multiple winning-team pitchers tie for the most outs, award the New W to the
tied pitcher who appeared earliest in the game. The alternate UI mode removes
the innings minimum and always awards one whole New W per game.

## Current App

- Public URL: https://wins.baseballinterest.com/
- Fly app: `mlb-new-wins`
- Local Docker URL: http://127.0.0.1:8000/
- The web app is a static site in `web/`.
- The Docker image serves only `web/`; raw data and local databases are not
  baked into the image.

## Key Files

- `web/index.html`: static page shell.
- `web/app.js`: filtering, leaderboard rendering, career/season toggle, direct
  BBRef links when the generated data includes `bbref_id`.
- `web/styles.css`: BBRef-ish dense table styling and tooltip styles.
- `web/data/results.json`: generated viewer payload.
- `web/favicon.webp`: baseball favicon.
- `src/new_wins/`: Python data pipeline.
- `data/processed/`: generated CSV outputs.
- `data/new_wins.duckdb`: primary local analytical store.
- `data/new_wins.sqlite`: optional lightweight web/cache store only.
- `Dockerfile`, `docker-compose.yml`: static viewer container.
- `fly.toml`, `deploy/fly-deploy.sh`: Fly deployment.

## Data Pipeline

Primary source is Retrosheet:

- Game logs provide official winning pitcher and game metadata.
- Box-score event files provide pitcher game lines, including innings as outs.
- Retrosheet biofile supplies player display names.

Modern supplement:

- MLB Stats API can produce bounded modern slices using MLBAM IDs.
- Retrosheet IDs and MLBAM IDs are intentionally kept separate in raw outputs.
- Chadwick Register files in `data/raw/chadwick/people-*.csv` map Retrosheet
  and MLBAM IDs to `bbref_id` for direct Baseball-Reference links in the viewer.
- The public viewer defaults to seasons through the latest completed Retrosheet
  season and omits partial current-season MLB Stats API slices.

Common commands:

```bash
PYTHONPATH=src python3 -m new_wins.cli retrosheet --start-year 1871 --end-year 2025
PYTHONPATH=src python3 -m new_wins.cli statsapi --start-date 2026-07-01 --end-date 2026-07-11
PYTHONPATH=src python3 -m new_wins.cli viewer
PYTHONPATH=src python3 -m new_wins.cli duckdb
PYTHONPATH=src python3 -m unittest discover -s tests
```

## Local Run

```bash
docker compose up -d --build
```

Open http://127.0.0.1:8000/.

## Deploy

```bash
sh deploy/fly-deploy.sh mlb-new-wins
```

The deploy helper regenerates `web/data/results.json` before deploying.

## UI Notes

- Default view is Career leaders sorted by New W.
- Rule dropdown defaults to the 5-inning minimum calculation and can switch to the
  alternate no-minimum `Most outs` calculation.
- `View` dropdown switches between career and season leaderboards.
- The leaderboard has one table; users sort by clicking columns such as New W,
  +/- or Official W.
- Player names link directly to Baseball-Reference in a new tab when `bbref_id`
  is present. Search URL fallback remains for unmapped players.
- The top blurb includes a hover/focus tooltip explaining the methodology.
- The blurb should describe completed-season Retrosheet data, not live/current
  season data.
- Summary stat cards are currently hidden. New W should be displayed as a whole
  number under the current tie-breaker rule.
- The active sort column is highlighted.
- Source columns/filters are hidden from users, but source remains in data.

## DNS Notes

Porkbun records for `wins.baseballinterest.com` should be:

```text
A     wins    66.241.124.80
AAAA  wins    2a09:8280:1::148:b97f:0
```

Fly cert for `wins.baseballinterest.com` is active. A previous connection issue
was caused by NextDNS blocking the domain as `nrd~hour` and returning `0.0.0.0`.
If the custom domain appears down while `mlb-new-wins.fly.dev` works, check DNS
resolution first.

## Current Caveats

- Historical coverage depends on Retrosheet box-score/event availability.
- Career totals currently treat Retrosheet and MLBAM IDs as separate identities.
