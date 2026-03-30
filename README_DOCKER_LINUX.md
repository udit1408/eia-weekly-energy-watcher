# Docker Installation on Linux

This file is only about installing Docker on **Linux**.

## Official Docker guides

Docker has different install pages for different Linux distributions.

Start here:

[Install Docker Engine on Linux](https://docs.docker.com/engine/install/)

For Ubuntu specifically:

[Install Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

## Recommendation

If you are on:

- `Ubuntu`: use the Ubuntu guide above
- `Debian`, `Fedora`, `RHEL`, or another supported distribution: use the matching page from Docker's Linux install overview

## For Ubuntu users

The official Docker docs say to:

1. remove conflicting old packages if present
2. add Docker's official apt repository
3. install:
   - `docker-ce`
   - `docker-ce-cli`
   - `containerd.io`
   - `docker-buildx-plugin`
   - `docker-compose-plugin`

## Verify installation

Open a terminal and run:

```bash
docker --version
docker compose version
sudo docker run hello-world
```

If these work, Docker is installed correctly.

## Optional: run Docker without sudo

Docker's Linux docs also provide post-installation steps if you want to run Docker commands without `sudo`.

## Next step

After Docker is installed, go back to the project README and run the EIA watcher.
