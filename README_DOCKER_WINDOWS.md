# Docker Installation on Windows

This file is only about installing Docker on **Windows**.

## Official Docker guide

Use Docker's official Windows installation page:

[Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

## Important note

Docker Desktop on Windows typically uses **WSL 2** underneath for Linux containers.

If Docker asks you to enable WSL 2 or related Windows features, follow the official Docker instructions on that page.

Helpful Docker WSL page:

[Use WSL with Docker Desktop](https://docs.docker.com/desktop/features/wsl/use-wsl/)

## Steps

1. Download Docker Desktop for Windows from the official page.
2. Run the installer.
3. If asked, keep the recommended options enabled.
4. Restart the computer if Docker requests it.
5. Open Docker Desktop.
6. Wait until Docker Desktop shows that Docker is running.

## Verify installation

Open `PowerShell` and run:

```powershell
docker --version
docker compose version
docker run --rm hello-world
```

If all three commands work, Docker is installed correctly.

## If Docker does not start

- Make sure Docker Desktop is open.
- If WSL 2 setup is incomplete, finish that setup first.
- Restart Windows after installation if needed.

## Next step

After Docker is installed, go back to the project README and run the EIA watcher.
