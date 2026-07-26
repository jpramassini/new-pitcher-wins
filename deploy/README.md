# Deployment

## Fly.io

This app deploys to Fly as a Dockerized static site. The Fly image serves only
`web/`; raw data, processed CSVs, DuckDB, and SQLite stay out of the image.

Production URL:

- https://wins.baseballinterest.com/

Install and log in:

```bash
flyctl auth login
```

The current Fly app is `mlb-new-wins`.

Create the app once if it does not already exist:

```bash
flyctl apps create mlb-new-wins
```

Deploy:

```bash
sh deploy/fly-deploy.sh mlb-new-wins
```

Open:

```bash
flyctl open --app mlb-new-wins
```

If you prefer not to pass `--app` through the helper, make sure `app = "mlb-new-wins"`
in `fly.toml` to your Fly app name and run:

```bash
PYTHONPATH=src python3 -m new_wins.cli viewer
flyctl deploy
```
