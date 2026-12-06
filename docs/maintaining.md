# Maintaining FindIntern

Notes for maintainers: how the repository is set up and what to check before a release or a visibility change. Contributors don't need this; see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Repository rules

These live in GitHub's settings, not in the code. The contributing guide explains them to contributors.

| Setting | Value |
|---|---|
| Ruleset "FindIntern" on `main` | Pull request required, squash only, review threads resolved, checks `backend` `web` `docker` must pass on an up-to-date branch, linear history, no force-push, no deletion, Copilot review on push. No bypass, admins included. |
| Ruleset "Release tags" on `v*` | Tags can't be moved or deleted |
| Merging | Squash only; the commit takes the pull request's title. "Update branch" is on, and merged branches are deleted |
| Actions | GitHub-owned actions plus `pnpm/action-setup@*` only. The workflow token is read-only and can't approve pull requests |
| Wiki | Off: documentation lives in `docs/` and is reviewed like code |

Approvals aren't required (`required_approving_review_count: 0`) while there's a single maintainer, because GitHub doesn't let authors approve their own pull requests. Outside contributors can't merge anyway. Raise it to 1 once a second maintainer joins.

To see or change the rules: **Settings → Rules → Rulesets**, or `gh api repos/OWNER/REPO/rulesets`.

## Before making the repository public

1. **History has no secrets.** Scan every commit, not only the latest:
   ```bash
   git log --all --name-only --format= | sort -u | grep -iE '\.env($|\.)|\.pem$|\.key$|secret|credential|dump'
   git grep -nIE '(AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY)' $(git rev-list --all)
   ```
   Both must print nothing except `.env.example`. If a secret was ever committed, rotate it first; rewriting history doesn't make it safe.
2. **No personal data** in fixtures, screenshots or docs: test people are fictional (`Asha Verma`), and no real server addresses or domains are hard-coded.
3. **Commit e-mails are public.** Every commit shows its author's e-mail. To keep yours private from now on, turn on *Keep my email addresses private* in your GitHub e-mail settings and set `git config user.email` to your `…@users.noreply.github.com` address.
4. **Checks are green on `main`**: `gh run list --branch main --limit 1`.

## Right after making it public

Some protections exist only for public repositories, so they can't be turned on earlier. Run this once, from a shell signed in with `gh` as an admin:

```bash
R=repos/OWNER/REPO
# Private vulnerability reporting, which SECURITY.md tells people to use.
gh api -X PUT $R/private-vulnerability-reporting
# Secret scanning, and blocking pushes that contain a secret.
gh api -X PATCH $R --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"},
                           "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
# Workflows from people who haven't contributed before wait for a maintainer's approval.
gh api -X PUT $R/actions/permissions/fork-pr-contributor-approval -f approval_policy=all_external_contributors
```

Then check **Settings → Code security**: Dependabot alerts and security updates are already on.

## Releasing

1. Move the `[Unreleased]` notes in `CHANGELOG.md` under a new version heading, in a pull request.
2. After it's merged, tag `main`: `git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0`. Release tags can't be moved afterwards, so tag the right commit.
3. Create the GitHub release from the tag with the changelog section as its notes.
