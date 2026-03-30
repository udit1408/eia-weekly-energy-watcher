# EIA Weekly Energy Watcher: Mac Setup

This guide is for students using **macOS**.

## What this project creates

After a successful run, these files will appear inside your project folder:

- `data/raw/`
- `data/processed/`
- `reports/eia_weekly_summary.html`
- `state/latest_state.json`

If your folder is:

```bash
/Users/yourname/Desktop/eia_weekly_energy_watcher
```

then the report will be here:

```bash
/Users/yourname/Desktop/eia_weekly_energy_watcher/reports/eia_weekly_summary.html
```

## Option A: Run with Docker

Use this option if you want the easiest “same environment for everyone” setup.

### Step 1: Install Docker Desktop

Install Docker Desktop for Mac:

[https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/)

Then open Docker Desktop once and wait until it says Docker is running.

### Step 2: Open Terminal

Go to the project folder:

```bash
cd /Users/yourname/Desktop/eia_weekly_energy_watcher
```

### Step 3: Create the environment file

```bash
cp .env.example .env
```

### Step 4: Run the watcher once

```bash
docker compose run --rm eia-watch
```

### Step 5: Open the HTML report

Open this file in your browser:

```bash
/Users/yourname/Desktop/eia_weekly_energy_watcher/reports/eia_weekly_summary.html
```

### Optional: Keep checking automatically

Start the background watcher:

```bash
docker compose --profile scheduler up -d eia-loop
```

Stop it later:

```bash
docker compose --profile scheduler down
```

## Option B: Run with Python only

Use this option if you do not want to install Docker.

### Step 1: Install Python 3

Check whether Python is already available:

```bash
python3 --version
```

If needed, install Python 3 from:

[https://www.python.org/downloads/](https://www.python.org/downloads/)

### Step 2: Open Terminal and go to the project folder

```bash
cd /Users/yourname/Desktop/eia_weekly_energy_watcher
```

### Step 3: Create a virtual environment

```bash
python3 -m venv .venv
```

### Step 4: Activate it

```bash
. .venv/bin/activate
```

### Step 5: Install the required libraries

```bash
pip install -r requirements.txt
```

### Step 6: Run the watcher

```bash
python src/run_weekly_update.py
```

### Step 7: Open the report

```bash
open reports/eia_weekly_summary.html
```

## Helpful commands

Run again from local files only:

```bash
python src/run_weekly_update.py --skip-download
```

Force a fresh download:

```bash
python src/run_weekly_update.py --force
```

## Which option should I choose?

- Choose `Docker` if you want the least setup conflict.
- Choose `Python only` if you are comfortable creating a virtual environment.
