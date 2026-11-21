#!/bin/sh
# Daily backup of the database and uploaded files; keeps the last 14 days.
#   crontab -e  →  30 2 * * * /opt/collex-hr/deploy/backup.sh >> /var/log/collex-backup.log 2>&1
set -e
cd "$(dirname "$0")"
. ./.env
DIR=/opt/collex-hr-backups
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p "$DIR"

docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom > "$DIR/db-$STAMP.dump"
docker compose exec -T api tar -C /app -czf - media > "$DIR/media-$STAMP.tar.gz"

find "$DIR" -type f -mtime +14 -delete
echo "$STAMP backup done: $(du -sh "$DIR" | cut -f1)"
