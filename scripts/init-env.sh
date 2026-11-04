#!/bin/sh
# Create .env from .env.example with random secrets. Never overwrites an existing .env.
set -eu
cd "$(dirname "$0")/.."
if [ -e .env ]; then
  echo ".env already exists; leaving it alone." >&2
  exit 1
fi
secret_key=$(openssl rand -base64 48 | tr '+/' '-_' | tr -d '=\n')
encryption_key=$(openssl rand -base64 32 | tr '+/' '-_')
db_password=$(openssl rand -hex 24)
sed -e "s|^SECRET_KEY=.*|SECRET_KEY=$secret_key|" \
    -e "s|^ENCRYPTION_KEY=.*|ENCRYPTION_KEY=$encryption_key|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$db_password|" \
    -e "s|^DATABASE_URL=.*|DATABASE_URL=postgresql+psycopg://findintern:$db_password@postgres:5432/findintern|" \
    .env.example > .env
chmod 600 .env
echo "Created .env with random secrets. Back it up somewhere safe."
