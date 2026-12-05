# Screenshots

Three captures at 1500x1000 (3:2), rendered at 2x for sharp text: `/`, `/demo`, and `/statement` from the live site. The script is [docs/screenshots.ts](../docs/screenshots.ts).

## Capture

```bash
pnpm --dir docs install --ignore-workspace
pnpm --dir docs exec playwright install chromium
pnpm --dir docs screenshots
```

Output lands in `submission/screenshots/`: `home.png`, `demo.png`, `statement.png`.

To capture a local build instead of the live site:

```bash
BASE_URL=http://localhost:3000 pnpm --dir docs screenshots
```

The script fails rather than saving a bad image if a page is not Creditledger: it checks for a non-200 status, or a title without "Creditledger". This catches a static host serving a fallback page for a route that doesn't exist.

## Before capturing

- Run `make seed` against the API the site points at, so the ledger and chart have 30 days of data.
- For `/demo`, send two or three messages first if you want a conversation in the shot. The script captures whatever state the page loads in.

## Shots

| File | Route | Use |
| :--- | :--- | :--- |
| `home.png` | `/` | Devpost cover image, README hero |
| `demo.png` | `/demo` | Chat simulator and live ledger side by side |
| `statement.png` | `/statement` | Statement a lender reads |
