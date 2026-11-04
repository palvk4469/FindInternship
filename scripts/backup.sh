#!/bin/sh
# Save the database and uploaded files, keeping the newest 7 backups. Run from cron on the server.
# The backups can't be read without ENCRYPTION_KEY from .env, so keep a copy of .env somewhere safe.
set -eu
cd "$(dirname "$0")/.."
dir=${BACKUP_DIR:-backups}
stamp=$(date +%Y%m%d-%H%M%S)
mkdir -p "$dir"
chmod 700 "$dir"
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
  | gzip > "$dir/db-$stamp.sql.gz.tmp"
docker compose exec -T api tar -C /app/data -czf - . > "$dir/files-$stamp.tar.gz.tmp"
mv "$dir/db-$stamp.sql.gz.tmp" "$dir/db-$stamp.sql.gz"
mv "$dir/files-$stamp.tar.gz.tmp" "$dir/files-$stamp.tar.gz"
for kind in db files; do
  ls -1t "$dir"/"$kind"-* | tail -n +8 | xargs -r rm --
done
echo "Saved $dir/db-$stamp.sql.gz and $dir/files-$stamp.tar.gz"
