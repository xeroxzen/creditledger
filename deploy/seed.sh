#!/bin/sh
# Seed demo data into the running prod API container.
# Usage (on the server, from the repo root): sh deploy/seed.sh
set -eu
docker compose -f docker-compose.prod.yml exec api uv run --no-sync python -m scripts.seed
