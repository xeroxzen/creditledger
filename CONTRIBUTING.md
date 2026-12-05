# Contributing to Bhuku (Creditledger)

Welcome to the Econet E-Novate Hackathon 2026 repo! Keep things fast, clean, and easy to review.

## Branching Strategy

- `main` is protected. Never push directly to `main`.
- Use descriptive branch names with conventional prefixes:
  - `feat/<short-name>` — new features (e.g., `feat/whatsapp-voice-notes`)
  - `fix/<short-name>` — bug fixes (e.g., `fix/zig-currency-parse`)
  - `chore/<short-name>` — tooling, deps, CI
  - `docs/<short-name>` — documentation updates

## Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
feat(api): add Shona command aliases for statement and undo
fix(web): refresh ledger table after webchat reply
docs(safety): document expiring share token TTL
```

## Pull Requests

- Keep PRs small and focused on one issue.
- Every PR must pass CI (`ruff`, `black`, `pytest`, the eval gate, the migration check, `eslint`, `typecheck`, web tests, the web build and both Docker builds) and receive at least 1 approval before merging. CI skips the API jobs when only web files changed, and the other way round.
- Link the issue in your PR description (`Closes #12`).

## Local Quality Checks

Before opening a PR, run:

```bash
make check
```

This is what CI runs for Creditledger, through the same Makefile targets: a strict install from both lockfiles, `ruff`, `black --check`, `pytest`, the extraction eval gate (at least 90% on the mock provider), `eslint`, `tsc`, the web tests and a production web build. Stop `next dev` first, because the build writes to the same `.next` folder. Each step can also be run alone, for example `make lint`, `make test` or `make eval-gate`.

If you added or changed a migration, or touched `apps/api/models.py`, also run the migration check against an empty database. It drops every table in the database it is given, so never point it at one you care about:

```bash
createdb creditledger_migrations_check
make check-migrations MIGRATIONS_DATABASE_URL=postgresql+psycopg://localhost:5432/creditledger_migrations_check
dropdb creditledger_migrations_check
```

The Python version is pinned in `apps/api/.python-version`; `uv` and CI both read it.

Optional: `pre-commit install` runs `ruff`, `black` and `eslint` on each commit, using the versions from the lockfiles.
