# Host FindIntern for free on Azure for Students

This puts one copy of FindIntern online, so people can sign up on your website without installing anything. To run a private copy on your own computer instead, follow the [README](../README.md#quick-start).

It is built for a small group of people, not a public launch. Offers and prices below were checked in November 2026 and can change.

## What it costs

| What | Where it comes from | Cost |
|---|---|---|
| Server: `B2ats v2`, 2 vCPU, 1 GB memory, 750 hours a month | [Azure for Students](https://azure.microsoft.com/en-in/free/students/), for 12 months | Free |
| Disk and public IP address, if Azure bills them | The $100 student credit | Covered by credit |
| Domain name | [GitHub Student Pack](https://education.github.com/pack/offers): Name.com, .TECH or Namecheap `.me` | Free for the first year, then a paid renewal |
| HTTPS certificate | Let's Encrypt, through Caddy | Free |
| Sign-up and alert emails | A dedicated Gmail account, or Brevo's free plan | Free |
| AI | A shared Gemini key, or each student's own (Gemini has a free tier) | Free for you |

Azure needs no credit card for this offer, and you can renew each year while you're a full-time student. When your credit or eligibility ends, Azure asks whether to move to pay-as-you-go. If you don't, the server is disabled, so keep backups off the server.

## 1. Activate Azure

Sign up at [Azure for Students](https://azure.microsoft.com/en-in/free/students/) with your college email.

In the Azure portal, open **Cost Management** and add a budget alert of $5 a month. Look at it again after a day to see what's actually being charged.

## 2. Create the server

In the portal, go to **Virtual machines → Create**:

- **Image:** Ubuntu Server 24.04 LTS, x64
- **Size:** `Standard_B2ats_v2`. If your region doesn't offer it, try another nearby region. Don't choose the Arm size, `B2pts v2`: the images built by the deploy script are x64.
- **Authentication:** SSH public key
- **Inbound ports:** 22, 80 and 443
- **Disk:** the default 30 GB, Standard SSD
- **Public IP:** static

Restrict port 22 to your own IP address if you can.

## 3. Prepare the server

The containers need more than 1 GB at peak, so a swap file is required.

```bash
ssh azureuser@YOUR_SERVER_IP

sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
exit
```

Log in again afterwards so the Docker permission takes effect.

**Make swapping fast (recommended).** The disk swap file is slow: under load the server can spend most of its time waiting on it. Compressed swap in memory (zram) is much faster, and the swap file stays as overflow. Also tell the kernel to drop file cache before it swaps out the app, and stop services a cloud server doesn't need:

```bash
sudo tee /usr/local/sbin/zram-swap.sh >/dev/null <<'EOF2'
#!/bin/sh
set -e
modprobe zram
swapoff /dev/zram0 2>/dev/null || true
echo 1 > /sys/block/zram0/reset
echo zstd > /sys/block/zram0/comp_algorithm
echo 400M > /sys/block/zram0/disksize
mkswap /dev/zram0 >/dev/null
swapon -p 100 /dev/zram0
EOF2
sudo chmod 755 /usr/local/sbin/zram-swap.sh
printf '[Unit]\nDescription=Compressed swap in RAM\nAfter=local-fs.target\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/usr/local/sbin/zram-swap.sh\nExecStop=/sbin/swapoff /dev/zram0\n[Install]\nWantedBy=multi-user.target\n' \
  | sudo tee /etc/systemd/system/zram-swap.service >/dev/null
sudo systemctl daemon-reload && sudo systemctl enable --now zram-swap.service

printf 'vm.swappiness=10\nvm.page-cluster=0\nvm.vfs_cache_pressure=200\n' | sudo tee /etc/sysctl.d/90-zram.conf >/dev/null
sudo sysctl -p /etc/sysctl.d/90-zram.conf

sudo systemctl disable --now ModemManager udisks2 fwupd multipathd multipathd.socket

# Timers that wake fwupd and PackageKit (disabling fwupd alone doesn't stop the refresh timer),
# and Ubuntu's upgrade runs moved to the night. On 1 GB they can starve the app, and systemd
# with it, so a container fails to start mid-deploy. Security updates still install nightly.
sudo systemctl disable --now fwupd-refresh.timer update-notifier-download.timer motd-news.timer
sudo systemctl mask fwupd fwupd-refresh.service packagekit
for t in apt-daily:21:00 apt-daily-upgrade:21:30; do
  sudo mkdir -p /etc/systemd/system/${t%%:*}.timer.d
  printf '[Timer]\nOnCalendar=\nOnCalendar=*-*-* %s UTC\nRandomizedDelaySec=15m\n' "${t#*:}" |
    sudo tee /etc/systemd/system/${t%%:*}.timer.d/quiet-hours.conf >/dev/null
done
sudo systemctl daemon-reload
```

21:00 UTC is 02:30 in India; pick a quiet hour for your students.

## 4. Point a domain at it

Claim a domain from the Student Pack and add an **A record** pointing to your server's IP address. A free subdomain from [DuckDNS](https://www.duckdns.org) also works and never expires.

Wait until the name resolves (`dig +short your.domain`) before deploying, because the HTTPS certificate depends on it.

## 5. Set up the system email

FindIntern needs one mailbox for verification codes, password resets and alerts. Azure blocks outgoing port 25, so use port **587**.

With your own domain, send from it through a transactional provider such as [Brevo](https://www.brevo.com) (300 emails a day free) or [Resend](https://resend.com) (100 a day): verify the domain there, add the DNS records it gives you, and use its SMTP login with `SMTP_FROM=FindIntern <no-reply@your.domain>`. Mail from a domain that hasn't published those records lands in spam.

Without a domain of your own, a new Gmail account used only for this, with an [App Password](https://myaccount.google.com/apppasswords), works for a small group.

Students send their applications through their own email accounts, which they connect in Settings.

## 6. Deploy

Run this on your own computer, from the repository, with Docker running. The server is too small to build the images itself, so they're built locally and copied over.

```bash
./scripts/init-env.sh                     # only if you don't have a local .env yet
./scripts/deploy.sh azureuser@YOUR_SERVER_IP
```

The first run creates `~/findintern/.env` on the server with random secrets, then stops. Edit that file on the server:

```bash
ENV=prod
DOMAIN=your.domain
APP_URL=https://your.domain
LOG_FORMAT=json

ADMIN_EMAIL=you@example.com
OPERATOR_CONTACT=you@example.com   # shown publicly on the site
MAX_USERS=20                       # start small
# ALLOWED_EMAIL_DOMAINS=["yourcollege.ac.in"]   # optional: your college only

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_STARTTLS=true
SMTP_USER=your.system.mailbox@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=FindIntern <your.system.mailbox@gmail.com>
```

`GEMINI_API_KEY` is optional. A key set here is shared by every user without their own: they get AI with no setup, and when its quota runs out they're told to add their own key. Their resumes then go to Google under your account, and free-tier data may be used to improve Google's products, so check Google's current terms first. Leave it empty if you'd rather have each student add a key.

[OpenRouter](https://openrouter.ai) also has free models. Set `LLM_PROVIDER=openrouter`, `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`. FindIntern only sends requests to hosts that don't store or train on them, and falls back to any other free model when yours is busy. A free key has only 50 requests a day, so also set `SHARED_AI_MATCHING=false`, because scoring one student's matches can take 25 of them. Free models can take over a minute to read a resume.

Run the deploy script again to start everything, then sign up at `https://your.domain` using your `ADMIN_EMAIL`.

## 7. Back up

Run backups daily, and copy them off the server regularly. A backup on the server won't help if you lose the server.

```bash
# on the server: crontab -e
30 2 * * * cd ~/findintern && ./scripts/backup.sh >> backups.log 2>&1

# on your computer
scp -r azureuser@YOUR_SERVER_IP:findintern/backups ./findintern-backups
scp azureuser@YOUR_SERVER_IP:findintern/.env ./findintern-backups/env
```

To pull them automatically to another machine (for example the offload worker's), give it a key
that can only read the backups folder. On the server, add its public key to
`~/.ssh/authorized_keys` as
`command="/usr/bin/rrsync -ro /home/azureuser/findintern/backups",restrict ssh-ed25519 AAAA...`.
Then on the other machine, in `crontab -e`:

```bash
23 * * * * flock -n /tmp/findintern-backup.lock rsync -a -e "ssh -i $HOME/.ssh/findintern_backup -o BatchMode=yes" azureuser@YOUR_SERVER_IP: $HOME/findintern-backups/ >> $HOME/findintern-backups.log 2>&1 && find $HOME/findintern-backups -type f -mtime +30 -delete
```

Once in a while, restore the newest dump into a throwaway Postgres to check it works.

Keep the copy of `.env` private. Without its `ENCRYPTION_KEY`, the saved email passwords and AI keys in a backup can't be read, and with it they can.

To restore a database backup into a fresh server, start the stack, then:

```bash
gunzip -c backups/db-XXXX.sql.gz | docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

## Sharing the server with another site

Only one program can use ports 80 and 443. If the server already runs another site behind Caddy, let that Caddy serve FindIntern too instead of starting a second one:

1. Create the shared network once: `docker network create edge`.
2. In `~/findintern/.env` on the server, add:
   ```bash
   COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml:docker-compose.small.yml:docker-compose.shared-proxy.yml
   ```
   `deploy.sh` then starts FindIntern without its own Caddy, and the web app joins `edge` as `findintern-web`.
3. Put the other site's Caddy on `edge`: add the network to that service in its compose file, so it stays after the container is recreated:
   ```yaml
   services:
     caddy:
       networks: [default, edge]
   networks:
     edge:
       external: true
   ```
   then `docker compose up -d caddy` (a few seconds offline), or `docker network connect edge <caddy container>` to do it without a restart.
4. Add FindIntern to that Caddyfile and reload it, which drops no connections:
   ```
   your.domain, www.your.domain {
   	encode zstd gzip
   	header {
   		Strict-Transport-Security "max-age=31536000; includeSubDomains"
   		-Server
   	}
   	request_body {
   		max_size 12MB
   	}
   	@www host www.your.domain
   	redir @www https://your.domain{uri} permanent
   	reverse_proxy findintern-web:3000
   }
   ```
   `docker exec <caddy container> caddy reload --config /etc/caddy/Caddyfile`

Two sites share about 1 GB, so watch `docker stats` after a launch. Each FindIntern service has a memory limit (`docker-compose.small.yml`): if it runs out, that service restarts, not the other site.

## Offload worker (optional)

A second machine that is often but not always online (a lab or home server) can take the heaviest
background jobs off a 1 GB server: harvests, board mining, hiring signals, checking students'
inboxes for replies and syncing coding profiles. Matching stays on the main server: it reads every
open job (about five times slower across the tunnel) and can auto-apply with students' uploaded
files. Reading application forms and sending applications stay there too. While the
second machine's worker checks in (every 30 seconds), the main worker hands those jobs to it.
When it goes quiet for 90 seconds, the main worker runs them itself again.

1. Put both machines on one [Tailscale](https://tailscale.com) tailnet. On the main server:
   `curl -fsSL https://tailscale.com/install.sh | sh`, then `sudo tailscale up --accept-dns=false`.
2. On the main server, add `docker-compose.offload.yml` to `COMPOSE_FILE` in `.env` and run
   `docker compose up -d`. It puts Postgres and Redis on localhost ports 15432 and 16379.
   Share them with the tailnet only:
   `sudo tailscale serve --bg --tcp 15432 tcp://localhost:15432` and the same for 16379.
   Nothing new is opened to the internet.
3. On the second machine, build the backend image as `findintern-backend:offload`. Copy the
   main server's `.env` next to `deploy/offload-worker.compose.yml`, add
   `MAIN_HOST=<main server's Tailscale IP>`, and run
   `docker compose -f offload-worker.compose.yml up -d`.
4. System (admin) shows the offload worker as online.

While the second machine is offline, the main server harvests by itself. On a 1 GB server a
Greenhouse sweep then takes over 30 minutes and pushes the web and API services into swap, so
pages hang. Set `OFFLOAD_ONLY=true` in `.env` to keep the main server for the site alone:
harvests, board mining, hiring signals, mail sync and coding profiles then wait until the
offload worker is back, and the site keeps the jobs it already has (jobs a harvest hasn't seen
for 21 days close). If you would rather keep harvesting during short gaps, leave it off and set
`SOLO_HARVEST_EVERY_HOURS=6` instead, to run the hourly job boards at most every 6 hours.

Redis has no password, so anyone on the tailnet can reach it: keep the tailnet to your own
machines, or restrict ports 15432 and 16379 to the worker machine in the tailnet's access rules.

## Updating

Run `./scripts/deploy.sh azureuser@YOUR_SERVER_IP` again. Database migrations run when the API starts.

## Before you invite people

You'll be holding other people's resumes, phone numbers, email app passwords and AI keys. Take that seriously:

- **Tell them.** Keep `OPERATOR_CONTACT` accurate, and have them read `/privacy`. It describes the software; the promises you make as an operator are yours, so ask someone who knows data-protection law (India's DPDP Act, if your users are in India) before opening this widely.
- **Have them use App Passwords.** They can be cancelled at any time, and never expose the real password.
- **Keep the server updated.** Turn on Ubuntu's unattended security upgrades, and redeploy when dependencies change.
- **If the server is ever compromised,** assume the saved credentials are exposed: tell your users to revoke their App Passwords and AI keys.

## What to expect

- **Speed.** Browsing is fine, but form reading and job fetching use swap on this size of server and will be slow at times.
- **How many users.** Start with 20 and watch **System** in the admin menu and `docker stats` on the server. This is a starting estimate, not a measured limit. To grow, resize the server in the portal: this uses your credit, and a 4 GB `B2s` costs roughly $33 a month.
- **Blocked sites.** Some job sites and mail providers treat cloud servers with more suspicion than home connections. Expect some sources to report being blocked, and check the Sources page.
- **Automation has limits.** Most company forms have bot protection, which FindIntern won't get around, so those students submit by hand with the extension's help. The extension works with a hosted copy: enter your site's address in its popup and approve the permission it asks for.
