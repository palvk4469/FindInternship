# Self-hosting

## 1. Configure

```bash
./scripts/init-env.sh   # creates .env from .env.example with random secrets
```

## 2. Email (SMTP)

FindIntern sends two kinds of email:

| Mailer | Used for | Configured in |
| --- | --- | --- |
| System | verification codes, "needs your action" alerts, daily digest | `.env` (`SMTP_*`) |
| Personal | applications sent to recruiters *from your own address* | Settings page in the app |

By default the system mailer points at the bundled **Mailpit** inbox (http://localhost:8025), so nothing leaves your machine. For real delivery with Gmail:

1. Turn on 2-Step Verification for your Google account.
2. Create an App Password (Google Account → Security → App passwords).
3. Set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_STARTTLS=true`, `SMTP_USER=you@gmail.com`, `SMTP_PASSWORD=<app password>`, `SMTP_FROM=FindIntern <you@gmail.com>`.

To try the personal mailer locally, use server `mailpit`, port `1025`, STARTTLS off and any address/password; the test email shows up in Mailpit.

Gmail allows roughly 500 messages per day; FindIntern's own daily caps keep you well below that.

## 3. LLM

Add a key for at least one provider to `.env` (each user can override it in Settings):

- **Gemini** (default, generous free tier): `GEMINI_API_KEY`
- OpenAI, Anthropic, Groq: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`
- **Ollama** (local, free, private): run Ollama on the host and set `LLM_PROVIDER=ollama`

## 4. Run

```bash
docker compose up -d --build
docker compose logs -f api worker
```

## Job sources

The worker checks every source automatically (APIs every 6 hours, listing sites every 12). The first account you verify is the **admin**: it can turn sources on or off, trigger a check, and add company boards on the **Sources** page. Find a company's board name in its careers URL: `jobs.lever.co/cred` → Lever `cred`, `boards.greenhouse.io/groww` → Greenhouse `groww`, `jobs.ashbyhq.com/sarvam` → Ashby `sarvam`.

You can also paste a careers link into the add-board form and FindIntern fills in the provider and board name. **Boards to review** on the same page collects boards worth adding: companies students suggest (FindIntern looks for each one's public board and shows how many open, student and India roles it lists), and boards that listings from job portals link to (checked daily). Press **Track** to follow one. To check a list of candidates yourself:

```bash
python -m app.cli discover-boards candidates.txt          # report what each board lists
python -m app.cli discover-boards candidates.txt --save   # and queue the ones with jobs for review
```

Each line is a careers link, `provider:token`, or a bare name tried on every provider.

To fetch jobs right away:

```bash
docker compose exec worker python -m app.cli harvest all
```

## Backups

All state lives in the `pgdata` and `appdata` volumes:

```bash
docker compose exec postgres pg_dump -U findintern findintern > backup.sql
```

## Production

For a public deployment (for example a college coding club hosting FindIntern for its students):

1. Point a domain at your server and open ports 80 and 443.
2. In `.env` set:
   - `DOMAIN=findintern.example.org` and `APP_URL=https://findintern.example.org`
   - `ADMIN_EMAIL=you@yourcollege.ac.in`, so nobody else can claim the admin role by signing up first
   - keep the random `SECRET_KEY`, `ENCRYPTION_KEY` and `POSTGRES_PASSWORD` from `init-env.sh`. In production the API refuses to start with default or weak values, or an `APP_URL` that isn't HTTPS
   - a real `SMTP_*` provider for verification codes and digests
   - optionally `ALLOWED_EMAIL_DOMAINS=["yourcollege.ac.in"]` to limit sign-ups to college addresses, or `SIGNUPS_OPEN=false` once everyone has joined
   - optionally `PUBLIC_JOBS=false` to hide the read-only `/internships` list (and `/try`) from visitors who aren't signed in
   - optionally `SIGNALS=false` to stop reading funding news and the HN hiring thread (the Hiring now page then stays empty)
   - optionally `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_USERNAME` (from @BotFather) so students can get instant job alerts, daily picks with buttons and quick commands (/picks, /status, /pause) on Telegram. Telegram only accepts https links on buttons, so "Edit on web" buttons appear when `APP_URL` is https
3. Start with the production override:

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```

   Caddy gets HTTPS certificates automatically; only ports 80/443 are exposed. Logs are JSON, the API docs page is off, and session cookies are `Secure`.

### Operations

- **Health:** `GET /api/health` (alive), `GET /api/health/ready` (database and Redis reachable; returns 503 otherwise).
- **System page:** admins see service status, the worker heartbeat, queue depth, recent job checks and email failures under **System**.
- **Logs:** `docker compose logs -f api worker`. Each request has an `X-Request-ID`; secrets and request bodies are never logged.
- **Mail settings:** students' SMTP settings must use TLS, a standard mail port and a public server, so they can't be used to probe your network. Set `ALLOW_PRIVATE_SMTP=true` only if you run a private mail server.
- **Back up `.env`:** without `ENCRYPTION_KEY`, stored mail passwords and AI keys can't be read, and students must enter them again.
- **Rate limits:** sign-up, login, verification codes, uploads, AI-heavy actions and email links are limited per IP, email or account (shared through Redis).
- **Retention:** a daily job removes closed jobs older than 90 days (unless you applied), email logs older than 180 days, old run records and expired codes.
- **Updates:** `git pull && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`. Database migrations run automatically when the API starts.
