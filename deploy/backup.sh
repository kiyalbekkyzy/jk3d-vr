#!/bin/sh
# Daily database and audio backup, keeps 14 days. Cron: 0 3 * * * /opt/jk3d-vr/deploy/backup.sh
set -e
cd "$(dirname "$0")/.."
DIR=${BACKUP_DIR:-/var/backups/jk3d}; mkdir -p "$DIR"; TS=$(date +%Y%m%d-%H%M)
C="docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml"
$C exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > "$DIR/db-$TS.dump"
$C exec -T api tar czf - -C /data audio > "$DIR/audio-$TS.tgz"
find "$DIR" -type f -mtime +14 -delete
echo "backup $TS ok"
