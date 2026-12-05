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
- Every PR must pass CI (`ruff`, `black`, `pytest`, `eslint`, `typecheck`, web tests) and receive at least 1 approval before merging.
- Link the issue in your PR description (`Closes #12`).

## Local Quality Checks

Before opening a PR, run:

```bash
make lint
make test
make eval
```
