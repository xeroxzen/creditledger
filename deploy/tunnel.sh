#!/bin/sh
# Laptop fallback: run the stack locally and expose the API through a
# Cloudflare quick tunnel. Prints a https://<random>.trycloudflare.com URL.
# Usage (from the repo root): sh deploy/tunnel.sh
set -eu
docker compose up --build -d postgres api
exec cloudflared tunnel --url http://localhost:8000
