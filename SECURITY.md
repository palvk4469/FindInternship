# Security Policy

FindIntern stores sensitive data: resumes, email credentials and job-portal sessions. We take security reports seriously.

## Reporting a vulnerability

**Please do not open a public issue.** Use GitHub's [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) on this repository. We aim to acknowledge reports within 72 hours.

## Supported versions

Only the latest release receives security fixes while the project is pre-1.0.

## Hardening notes for self-hosters

- Set strong, unique `SECRET_KEY` and `ENCRYPTION_KEY` values. The API refuses to start in `prod` without them.
- Docker Compose binds every port to `127.0.0.1` by default. Put a TLS reverse proxy in front before exposing the app.
- Use an app-specific password for SMTP (e.g. a Gmail App Password), never your main account password.
- Use `docker-compose.prod.yml` for anything reachable from the internet (HTTPS, no exposed database/Redis, production settings).

## What's in place

- Passwords hashed with Argon2; one-time codes stored as HMACs with expiry and attempt limits; login lockout; no account enumeration on sign-up or reset.
- Session cookies are HttpOnly, SameSite=Lax and Secure over HTTPS; cross-origin writes are rejected (Origin check).
- SMTP passwords, AI keys and personal access tokens are encrypted or hashed at rest.
- Rate limits on authentication, uploads, AI calls and email links; request-size limit; security headers on API and web responses.
- An automated test calls every id-bearing endpoint as another user and requires a refusal.
- The form browser only opens allow-listed ATS hosts that resolve to public IP addresses (no SSRF into your network).
- Student mail settings can't target private addresses in production, and must use TLS. The job fetcher and form browser refuse private addresses too, including through redirects.
- Links from scraped listings are limited to http(s) and mailto, at ingestion and again when displayed. A strict Content-Security-Policy limits what a page can load (inline scripts are allowed because pages are prerendered).
- Job text sent to AI providers is marked as untrusted, and AI output can't add facts (see the guard in `docs/architecture.md`). Auto mode never emails a personal address without review.
- Production refuses to start with default secrets, a default database password or a non-HTTPS `APP_URL`. Containers run as non-root with capabilities dropped and no-new-privileges. Python dependencies are pinned in `backend/constraints.txt`.
- Dependencies are audited in CI (`pip-audit`, `pnpm audit`) and kept current by Dependabot.
