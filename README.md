# EIA Weekly Energy Watcher

This project watches two official U.S. Energy Information Administration weekly releases:

- the **Weekly Petroleum Status Report**
- the **Weekly Natural Gas Storage Report**

It does four things:

1. checks whether a new weekly release has appeared
2. downloads the newest official CSV, PDF, JSON, and HTML files
3. cleans a few high-signal tables into analysis-ready CSV files
4. rebuilds a local HTML summary with charts

## Platform guides

Use the guide that matches your computer:

- [Mac run guide](README_MAC.md)
- [Windows run guide](README_WINDOWS.md)
- [Docker installation on Mac](README_DOCKER_MAC.md)
- [Docker installation on Windows](README_DOCKER_WINDOWS.md)
- [Docker installation on Linux](README_DOCKER_LINUX.md)

## Why this approach is good for students

- It uses the **official public EIA files**
- It does **not** need an API key
- It is easy to run in Docker on a student laptop
- It only downloads fresh files when the release date changes

## Project layout

- `src/run_weekly_update.py`
  Main watcher script
- `docs/index.html`
  GitHub Pages version of the latest generated report
- `data/raw/`
  Release-specific raw downloads
- `data/processed/`
  Cleaned CSV outputs
- `reports/eia_weekly_summary.html`
  Student-friendly browser report
- `state/latest_state.json`
  The last release dates that were processed

## Quick start

For Mac or Windows, follow the platform-specific guides above.

If you just want the shortest version:

### Docker

```bash
cd /path/to/eia_weekly_energy_watcher
cp .env.example .env
docker compose run --rm eia-watch
```

### Python

```bash
cd /path/to/eia_weekly_energy_watcher
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python src/run_weekly_update.py
```

## Local Python run

```bash
cd /path/to/eia_weekly_energy_watcher
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python src/run_weekly_update.py
```

If you only want to rebuild the report from already-downloaded files:

```bash
python src/run_weekly_update.py --skip-download
```

If you want to force a fresh download of the current release:

```bash
python src/run_weekly_update.py --force
```

## Docker run

One-shot update:

```bash
cd /path/to/eia_weekly_energy_watcher
cp .env.example .env
docker compose run --rm eia-watch
```

Always-on polling container:

```bash
docker compose --profile scheduler up -d eia-loop
```

This loop checks for new releases every 6 hours by default. You can change the interval with:

```bash
POLL_INTERVAL_SECONDS=14400 docker compose --profile scheduler up -d eia-loop
```

Stop the loop:

```bash
docker compose --profile scheduler down
```

## Output files

After a successful run, look here:

- `reports/eia_weekly_summary.html`
- `data/processed/petroleum_table1_stocks_latest.csv`
- `data/processed/petroleum_table9_key_metrics_latest.csv`
- `data/processed/natural_gas_storage_latest.csv`

## GitHub Pages automation

The public site can also be refreshed automatically by GitHub Actions using:

- `.github/workflows/refresh-pages.yml`

That workflow is scheduled every 6 hours and can also be triggered manually from the GitHub Actions tab.

## Notes on schedule

As of March 30, 2026:

- the Weekly Petroleum Status Report is normally released on **Wednesday**
- the Weekly Natural Gas Storage Report is normally released on **Thursday**
- holiday weeks may shift those release days

That is why this project checks the official release banner each time instead of assuming one fixed weekday forever.
