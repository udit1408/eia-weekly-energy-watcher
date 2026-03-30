# EIA Weekly Energy Watcher: Windows Setup

This guide is for students using **Windows**.

## What this project creates

After a successful run, these files will appear inside your project folder:

- `data\\raw\\`
- `data\\processed\\`
- `reports\\eia_weekly_summary.html`
- `state\\latest_state.json`

If your folder is:

```powershell
C:\Users\YourName\Desktop\eia_weekly_energy_watcher
```

then the report will be here:

```powershell
C:\Users\YourName\Desktop\eia_weekly_energy_watcher\reports\eia_weekly_summary.html
```

## Option A: Run with Docker

Use this option if you want the easiest “same environment for everyone” setup.

### Step 1: Install Docker Desktop

Install Docker Desktop for Windows:

[https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/)

Open Docker Desktop once and wait until it says Docker is running.

### Step 2: Open PowerShell

Go to the project folder:

```powershell
cd C:\Users\YourName\Desktop\eia_weekly_energy_watcher
```

### Step 3: Create the environment file

```powershell
copy .env.example .env
```

### Step 4: Run the watcher once

```powershell
docker compose run --rm eia-watch
```

### Step 5: Open the report

Open this file in your browser:

```powershell
C:\Users\YourName\Desktop\eia_weekly_energy_watcher\reports\eia_weekly_summary.html
```

### Optional: Keep checking automatically

Start the background watcher:

```powershell
docker compose --profile scheduler up -d eia-loop
```

Stop it later:

```powershell
docker compose --profile scheduler down
```

## Option B: Run with Python only

Use this option if you do not want to install Docker.

### Step 1: Install Python 3

Install Python from:

[https://www.python.org/downloads/windows/](https://www.python.org/downloads/windows/)

During installation, make sure you enable:

- `Add Python to PATH`

### Step 2: Open PowerShell

Go to the project folder:

```powershell
cd C:\Users\YourName\Desktop\eia_weekly_energy_watcher
```

### Step 3: Create a virtual environment

```powershell
python -m venv .venv
```

### Step 4: Activate it

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks this, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

and then activate again:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 5: Install the required libraries

```powershell
pip install -r requirements.txt
```

### Step 6: Run the watcher

```powershell
python src\run_weekly_update.py
```

### Step 7: Open the report

Double-click:

```powershell
reports\eia_weekly_summary.html
```

or open it from PowerShell:

```powershell
start reports\eia_weekly_summary.html
```

## Helpful commands

Run again from local files only:

```powershell
python src\run_weekly_update.py --skip-download
```

Force a fresh download:

```powershell
python src\run_weekly_update.py --force
```

## Which option should I choose?

- Choose `Docker` if you want the least setup conflict.
- Choose `Python only` if you are comfortable using PowerShell and virtual environments.
