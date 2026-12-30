#!/usr/bin/env bash
# Back up the PostgreSQL database to one file (pg_dump custom format) and keep the newest BACKUP_KEEP files.
#
#   DATABASE_URL=postgresql://... BACKUP_DIR=/backups ./ops/backup_db.sh
#
# - The file is checked (pg_restore --list) before it is kept, and gets a .sha256 next to it.
# - Files are readable by the owner only. Some columns (2-step secrets, payout account numbers) are encrypted with
#   SECRET_KEY: keep SECRET_KEY in your password manager too, or a restored backup can't read them.
# - Copy the files somewhere else as well (another provider or an offline disk): a backup on the same server is lost
#   with the server.
set -euo pipefail
: "${DATABASE_URL:?Set DATABASE_URL}"
dir="${BACKUP_DIR:-./backups}"
keep="${BACKUP_KEEP:-14}"
url="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
umask 077
mkdir -p "$dir"
file="$dir/lisan-$(date -u +%Y%m%dT%H%M%SZ).dump"
client=$(pg_dump --version | grep -oE '[0-9]+' | head -1)
server=$(psql "$url" -X -tAc 'show server_version_num' | cut -c1-2)
if [ "$client" -lt "$server" ]; then echo "pg_dump $client is older than the server ($server). Install a newer client." >&2; exit 1; fi
pg_dump --format=custom --no-owner --no-privileges --dbname="$url" --file="$file.part"
pg_restore --list "$file.part" > /dev/null
mv "$file.part" "$file"
(cd "$dir" && sha256sum "$(basename "$file")" > "$(basename "$file").sha256")
ls -1t "$dir"/lisan-*.dump | tail -n +"$((keep + 1))" | while read -r old; do rm -f -- "$old" "$old.sha256"; done
echo "Backup written: $file ($(du -h "$file" | cut -f1))"
