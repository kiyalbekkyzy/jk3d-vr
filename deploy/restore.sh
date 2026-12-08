#!/bin/sh
# Restore (rollback) from a backup. Usage: ./deploy/restore.sh /var/backups/jk3d/db-YYYYMMDD-HHMM.dump [audio.tgz]
set -e
: "${1:?path to db dump}"
C="docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml"
$C exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < "$1"
[ -n "$2" ] && $C exec -T api tar xzf - -C /data < "$2"
echo "restored from $1"
