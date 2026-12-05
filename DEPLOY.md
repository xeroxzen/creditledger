# Deploying Creditledger

| Part | Where | URL |
| --- | --- | --- |
| Web (static Next.js export) | Cloudflare Pages, project `creditledger-zw` | https://creditledger-zw.pages.dev |
| API + Postgres | Coolify, `docker-compose.prod.yml` | https://api.creditledger.vectradynamics.com |

`creditledger.pages.dev` is owned by another Cloudflare account, so the project is `creditledger-zw`.

DNS: an `A` record `api.creditledger.vectradynamics.com -> 167.233.54.253` (the Coolify server). If the zone is on Cloudflare, set it to DNS only (grey cloud) so Coolify can issue the Let's Encrypt certificate.

## 1. API on Coolify

1. Coolify -> Project -> New Resource -> Public/Private Repository -> `xeroxzen/creditledger`, branch `main`.
2. Build Pack: **Docker Compose**. Docker Compose Location: `/docker-compose.prod.yml`.
3. On the `api` service, set Domains to `https://api.creditledger.vectradynamics.com:8000` (the `:8000` tells Coolify's proxy which container port to route to; the public URL stays plain `https://api.creditledger.vectradynamics.com`). Leave `postgres` without a domain.
4. Environment variables (Coolify -> Environment Variables):

   | Variable | Required | Value |
   | --- | --- | --- |
   | `POSTGRES_PASSWORD` | yes | long random string (`openssl rand -hex 24`) |
   | `PHONE_HASH_SALT` | yes | long random string; never change it after real data exists |
   | `PUBLIC_BASE_URL` | yes | `https://api.creditledger.vectradynamics.com` (used in statement share links) |
   | `CAIMEX_API_KEY` | yes for live AI | CAIMEx key |
   | `LLM_PROVIDER` | no | `caimex` (default). Set `mock` to demo without CAIMEx. |
   | `CORS_ORIGINS` | no | extra origins, comma separated. `https://creditledger-zw.pages.dev`, `*.creditledger-zw.pages.dev` previews and `http://localhost:3000` are always allowed. |
   | `CAIMEX_EXTRACT_MODEL` | no | `gemini-3.6-flash` (default) |
   | `CAIMEX_FALLBACK_MODELS` | no | `gemini-3.5-flash-lite` (default). Do not add `qwen3-omni-30b-a3b-instruct`: it ignores JSON mode and answers in prose |
   | `CAIMEX_AUDIO_MODEL` | no | `gemini-3.6-flash` (default) |
   | `CAIMEX_STT_MODEL` | no | `languages-lab-stt-large-1.3` (default); alternative `gpt-4o-transcribe` |
   | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | for WhatsApp voice notes | from the Twilio console |
   | `POSTGRES_USER`, `POSTGRES_DB` | yes | Postgres only reads these when the volume is first created. The live database was created as `bhuku`/`bhuku`, so production must keep those values until the role and database are renamed with `ALTER ROLE` / `ALTER DATABASE`. New installs can use `creditledger`. |

5. Deploy. Alembic migrations run automatically on every API container start (`alembic upgrade head` in the image CMD). Postgres data lives in the named volume `creditledger_pgdata`.
6. Seed demo data (once). In Coolify open the `api` container's Terminal and run:

   ```sh
   uv run --no-sync python -m scripts.seed
   ```

   Or over SSH on the server, from the deployed repo directory: `sh deploy/seed.sh`.

The API image includes `ffmpeg` for voice-note conversion.

### Without Coolify (any Docker host)

```sh
cp .env.example .env.prod   # then edit the values from the table above
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml exec api uv run --no-sync python -m scripts.seed
```

The prod compose only `expose`s port 8000; put a reverse proxy with TLS in front, or add `ports: ["8000:8000"]` locally.

## 2. Web on Cloudflare Pages

The web app is a static export (`output: "export"`) in `apps/web/out`. All data is fetched in the browser from `NEXT_PUBLIC_API_URL`, which is baked in at build time, so rebuild after changing it.

### Manual deploy

```sh
pnpm install
NEXT_PUBLIC_API_URL=https://api.creditledger.vectradynamics.com pnpm --filter @creditledger/web build
pnpm dlx wrangler pages deploy apps/web/out --project-name creditledger-zw --branch main
```

The first run asks you to log in (`wrangler login`) and creates the `creditledger-zw` project if it does not exist (production branch `main`).

### Automatic deploy (GitHub Actions)

`.github/workflows/deploy-web.yml` builds and deploys on every push to `main` that touches `apps/web/**`, and can be run by hand from the Actions tab (Run workflow).

One-time setup in GitHub -> repo -> Settings -> Secrets and variables -> Actions:

- **Secrets** tab:
  - `CLOUDFLARE_API_TOKEN`: Cloudflare dashboard -> My Profile -> API Tokens -> Create Token -> "Create Custom Token" with permission **Account / Cloudflare Pages / Edit**, scoped to your account.
  - `CLOUDFLARE_ACCOUNT_ID`: Cloudflare dashboard -> Workers & Pages -> the Account ID shown in the right sidebar.
- **Variables** tab:
  - `NEXT_PUBLIC_API_URL` = `https://api.creditledger.vectradynamics.com`

Or with the GitHub CLI:

```sh
gh secret set CLOUDFLARE_API_TOKEN
gh secret set CLOUDFLARE_ACCOUNT_ID
gh variable set NEXT_PUBLIC_API_URL --body https://api.creditledger.vectradynamics.com
```

## 3. Twilio WhatsApp sandbox

Twilio console -> Messaging -> Try it out -> Send a WhatsApp message -> Sandbox settings:

- **When a message comes in**: `https://api.creditledger.vectradynamics.com/channels/whatsapp/webhook`, method `POST`.

(The route is defined in `apps/api/channels/whatsapp_twilio.py`: prefix `/channels/whatsapp`, path `/webhook`.)

## 4. Smoke test

```sh
API=https://api.creditledger.vectradynamics.com

# Health: expect {"status":"ok",...,"llm_provider":"caimex"}
curl -fsS $API/health

# WebChat pipeline + CORS: expect a "Recorded: ..." reply and
# access-control-allow-origin: https://creditledger-zw.pages.dev
curl -fsS -i $API/channels/webchat \
  -H 'Origin: https://creditledger-zw.pages.dev' \
  -H 'Content-Type: application/json' \
  -d '{"phone":"+263771000001","text":"sold tomatoes 5 usd"}'

# Seeded trader exists
curl -fsS $API/api/traders
```

Then open https://creditledger-zw.pages.dev/demo, send a message, and check the browser devtools Network tab: requests should go to `https://api.creditledger.vectradynamics.com` and return 200 with no CORS errors. https://creditledger-zw.pages.dev/ should show the seeded trader's dashboard.

## 5. Fallback: laptop + Cloudflare quick tunnel

If the server is down, run the API on a laptop and expose it with a free quick tunnel (no Cloudflare account needed; install with `brew install cloudflared`).

```sh
# from the repo root, with .env filled in (LLM_PROVIDER, CAIMEX_API_KEY, ...)
docker compose up --build -d postgres api
make seed
cloudflared tunnel --url http://localhost:8000
```

`sh deploy/tunnel.sh` does the same minus the seed. cloudflared prints a URL like `https://<random-words>.trycloudflare.com`. Then:

1. Rebuild and redeploy the web app against it:

   ```sh
   NEXT_PUBLIC_API_URL=https://<random-words>.trycloudflare.com pnpm --filter @creditledger/web build
   pnpm dlx wrangler pages deploy apps/web/out --project-name creditledger-zw --branch main
   ```

2. Point the Twilio sandbox webhook at `https://<random-words>.trycloudflare.com/channels/whatsapp/webhook`.

CORS needs no change: the laptop API always allows `https://creditledger-zw.pages.dev`. The quick-tunnel URL changes every time cloudflared restarts, so keep it running for the whole demo.
