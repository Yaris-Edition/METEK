#!/usr/bin/env bash
set -euo pipefail
# Требуются pg_dump и настроенный ~/.pgpass (chmod 600) либо PGPASSWORD.
# Usage: PGHOST=... PGUSER=... PGDATABASE=... ./pg_backup.sh /safe/backup/dir
backup_dir="${1:?Укажите папку для резервных копий}"
: "${PGDATABASE:?Укажите PGDATABASE}"
mkdir -p "$backup_dir"
chmod 700 "$backup_dir"
file="$backup_dir/metek-$(date -u +%Y%m%dT%H%M%SZ).dump"
umask 077
pg_dump --format=custom --file="$file" --no-owner "$PGDATABASE"
pg_restore --list "$file" >/dev/null
printf 'Резервная копия создана и проверена по оглавлению: %s\n' "$file"
