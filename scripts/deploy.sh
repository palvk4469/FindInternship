#!/bin/sh
# Build on this computer and start FindIntern on a small server, which is too small to build there.
# Usage: scripts/deploy.sh user@server        See docs/deploy-azure.md.
set -eu
[ $# -eq 1 ] || { echo "Usage: $0 user@server" >&2; exit 2; }
server=$1
cd "$(dirname "$0")/.."

docker compose -f docker-compose.yml build api web

echo "Copying images to $server (this is about 1 GB the first time)..."
docker save findintern-backend:dev findintern-web:latest | gzip | ssh "$server" 'gunzip | docker load'

ssh "$server" 'mkdir -p findintern'
tar -czf - docker-compose.yml docker-compose.prod.yml docker-compose.small.yml docker-compose.shared-proxy.yml \
  deploy scripts .env.example \
  | ssh "$server" 'tar -xzf - -C findintern'

# shellcheck disable=SC2016
ssh "$server" 'cd findintern
  if [ ! -e .env ]; then
    ./scripts/init-env.sh
    echo "Now edit ~/findintern/.env on the server (docs/deploy-azure.md, step 6), then run this again."
    exit 0
  fi
  # COMPOSE_FILE in .env picks other files, such as docker-compose.shared-proxy.yml.
  if grep -q "^COMPOSE_FILE=" .env; then
    docker compose up -d --no-build --remove-orphans
  else
    docker compose -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.small.yml up -d --no-build
  fi
  docker image prune -f >/dev/null
  docker compose ps'
