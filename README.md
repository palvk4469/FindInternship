# FindIntern

**Find internships you can actually get, and apply in a minute or two. Free, and you stay in control.**

FindIntern is an open-source, self-hostable assistant for students, and it works just as well for people with years of experience: it reads your experience from your resume and shows roles at your level. You set your preferences once and upload the resumes you already have. FindIntern then:

1. **Finds** internships and jobs on Internshala and company career boards (Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Workable, Breezy HR), merging the same opening listed on several sites. Students can suggest companies to add.
2. **Matches** each one to you, skipping wrong-location, unpaid, wrong-batch or scammy listings, and ones asking for more experience than you have, and telling you why, and scores the rest with reasons ("Built REST APIs with FastAPI" / "No Docker experience").
3. **Tailors** your resume and cover letter for each job using **only facts you've confirmed**. A guard reverts anything the AI invents (new numbers, tools or skills) and shows you what it changed.
4. **Applies** where it can do so safely:
   - **Email applications** go from your own Gmail/Outlook with the tailored PDF attached, after you approve each one (or automatically in auto mode).
   - **Application forms** (Greenhouse, Lever, Ashby) are read and every answer prepared. On forms with bot protection, which is most of them, you submit, with the **browser extension** filling everything in for you.
   - **Everything else** gets a ready-to-go hand-off email. Many company sites want you to create an account first, which only you can do. Each job says up front whether it takes email, needs no account, uses your Internshala account, or may need an account on the company's site.
5. **Never applies twice**, across sites and channels, and survives crashes without double-sending.
6. **Tells you first.** Follow the companies you want and save searches: when a new job fits, you hear about it straight away by email or Telegram, plus a daily digest and a "needs you" inbox.

Signed-in students also get **Hiring now** (startups that just raised money or are hiring on Hacker News, with the hiring emails they published) and **Outreach** (short personal emails written from their confirmed facts, scored for reply-worthiness, sent from their own mailbox when they press Send).

Anyone can drop a resume or LinkedIn PDF at `/try` to see which open internships fit, or browse them all at `/internships`, without an account; signing up adds matching, alerts and applying.

**Two ways to use it**, with the same code: run your own copy with Docker (below), or host one for other people ([free on Azure for Students](docs/deploy-azure.md)).

> **Status: v2.0, feature-complete for self-hosting.** Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Principles

- **You stay in control.** Review mode is the default: nothing is sent until you press Send. Auto mode is opt-in and limited to strong AI-scored matches.
- **No fake claims.** Tailored resumes and answers only use facts you confirmed; names, titles, dates and grades always come straight from your profile.
- **No bot-wall evasion.** FindIntern never solves CAPTCHAs, uses stealth tricks or automates logged-in portals. When a site has bot protection, a human submits.
- **Your data stays with you.** Self-hosted by default; secrets are encrypted at rest; export or delete everything any time.
- **Be a good citizen.** Honest User-Agent, robots.txt, rate limits, daily caps and random gaps between applications.

Details: [docs/ethics.md](docs/ethics.md).

## Quick start

Requirements: Docker with Docker Compose.

```bash
git clone https://github.com/palvk4469/FindInternship.git
cd FindInternship
./scripts/init-env.sh       # creates .env with random secrets
docker compose up --build
```

| Service | URL |
| --- | --- |
| Web app | http://localhost:3000 |
| API docs | http://localhost:8000/docs |
| Mail inbox (dev) | http://localhost:8025 |

Then:

1. **Sign up.** The verification code arrives in the dev mail inbox. The first account becomes the admin.
2. **Onboarding:** details → upload resumes → confirm your facts → preferences → connect your email (Gmail App Password) and, optionally, an AI key (Gemini has a free tier).
3. Jobs are fetched automatically; open **Matches**, tailor, and **Apply**.
4. Optional: install the [browser extension](extension/README.md) to fill application forms in one click.

Ports already taken on your machine? Change the `*_HOST_PORT` values in `.env`. Going public? See [docs/self-hosting.md](docs/self-hosting.md#production) for HTTPS with Caddy, closed sign-ups and college-only sign-ups, or [docs/deploy-azure.md](docs/deploy-azure.md) for a free small server.

## Architecture

```
web (Next.js) ──/api──▶ api (FastAPI) ──▶ Postgres
      ▲                      │
browser extension            └──▶ Redis ──▶ worker (arq): harvest · match · read forms · send · digest · cleanup
```

- Job **sources** and **appliers** are plugins: adding a job board is one file ([docs/adding-a-source.md](docs/adding-a-source.md)).
- Pipeline, state machine, guard and form reader: [docs/architecture.md](docs/architecture.md).
- Maintainers: repository rules, going public and releasing in [docs/maintaining.md](docs/maintaining.md).

## Roadmap

- [x] **M0 Foundation:** monorepo, Docker Compose, CI, docs
- [x] **M1 Accounts & profile:** email OTP sign-up, onboarding, resume reading, confirmed facts, preferences
- [x] **M2 Job aggregation:** Greenhouse, Lever, Ashby, Careerlift, Internshala; cross-site dedupe; scam flags
- [x] **M3 Matching & tailoring:** filters with reasons, AI fit scores, guarded tailoring, ATS-friendly PDFs
- [x] **M4 Applying & email:** email applications from your mailbox, hand-offs, digest, history
- [x] **M5 Application forms:** form reading, prepared answers, remembered answers, submit-for-me where allowed
- [x] **M6 Hardening:** rate limits, isolation tests, security headers, observability, retention, production deploy
- [x] **Browser extension:** fills prepared answers into the form you have open
- [ ] Next ideas: more sources (with permission), interview tracking from replies (IMAP), Firefox packaging, translations

## Development

```bash
# backend
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && playwright install chromium
docker compose up -d postgres redis mailpit
alembic upgrade head && uvicorn app.main:app --reload
pytest && ruff check . && mypy app

# web
cd web && pnpm install && pnpm dev

# fetch jobs now instead of waiting for the worker
cd backend && python -m app.cli harvest all
```

## Disclaimer

Each job platform has its own terms of service, and you are responsible for how you use FindIntern on them. FindIntern only uses public APIs and pages that robots.txt allows, never automates logged-in portals, and leaves bot-protected forms to you.

## License

[MIT](LICENSE). Bundled third-party code and fonts keep their own licenses: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
