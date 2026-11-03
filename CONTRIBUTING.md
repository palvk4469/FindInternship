# Contributing to FindIntern

Thanks for helping students land internships! All kinds of contributions are welcome: new job sources, bug fixes, docs, UI polish and translations.

## Getting set up

See [Development](README.md#development) in the README. In short: `docker compose up -d postgres redis mailpit`, then run the backend and web dev servers.

## Workflow

1. Open an issue first for anything bigger than a small fix, so we can agree on the approach.
2. Fork, then create a branch: `feat/internshala-source`, `fix/otp-expiry`, …
3. Keep pull requests focused. Add or update tests.
4. Make sure checks pass locally:
   - backend: `ruff check . && ruff format --check . && mypy app && pytest`
   - web: `pnpm lint && pnpm typecheck && pnpm build`
5. Use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages, e.g. `feat(sources): add lever board api`.

Install the git hooks once with `pip install pre-commit && pre-commit install`.

## Adding a job source

Most contributions will be new sources. Follow [docs/adding-a-source.md](docs/adding-a-source.md). Source pull requests must:

- prefer an official or public API, or public listing pages, over scraping logged-in pages;
- include saved fixtures (HTML/JSON) and parser tests, so tests never hit the live site;
- respect the rules in [docs/ethics.md](docs/ethics.md): no CAPTCHA solving, no bot-wall evasion, polite rate limits.

## Tests must never contact real recruiters

Application tests run against the local mock job board and the Mailpit inbox. Never put real company email addresses or live application URLs in tests.

## Code of conduct

By participating you agree to follow our [Code of Conduct](CODE_OF_CONDUCT.md).
