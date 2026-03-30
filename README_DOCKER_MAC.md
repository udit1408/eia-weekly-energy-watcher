# Docker Installation on Mac

This file is only about installing Docker on **macOS**.

## Official Docker guide

Use Docker's official Mac installation page:

[Install Docker Desktop on Mac](https://docs.docker.com/desktop/setup/install/mac-install/)

## Before you install

Check which Mac you have:

- `Apple silicon` (M1, M2, M3, M4)
- `Intel`

Download the matching installer from the official Docker page.

## Steps

1. Download Docker Desktop for Mac from the official page.
2. Open the downloaded `Docker.dmg`.
3. Drag `Docker.app` into the `Applications` folder.
4. Open `Docker.app` from `Applications`.
5. Accept the license and finish the first-run setup.
6. Wait until Docker Desktop shows that Docker is running.

## Verify installation

Open `Terminal` and run:

```bash
docker --version
docker compose version
docker run --rm hello-world
```

If all three commands work, Docker is installed correctly.

## If Docker does not start

- Make sure Docker Desktop is open.
- Wait until the whale icon says Docker is running.
- If prompted, allow any permissions Docker asks for.

## Next step

After Docker is installed, go back to the project README and run the EIA watcher.
