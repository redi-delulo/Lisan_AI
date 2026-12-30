#!/usr/bin/env bash
# Restore a backup into an EMPTY scratch database and check it, to prove backups work. Never touches DATABASE_URL.
#
#   RESTORE_URL=postgresql://.../lisan_restore_test ./ops/restore_drill.sh backups/lisan-20270101T020000Z.dump
#
# Do this once before launch and then every month. Write down the date and how long it took (docs/LAUNCH_CHECKLIST.md).
# For a real recovery, follow "Restore after a problem" in docs/OPERATIONS.md instead.
set -euo pipefail
file="${1:?Give the backup file}"
: "${RESTORE_URL:?Set RESTORE_URL to an empty scratch database}"
target="${RESTORE_URL/postgresql+psycopg:/postgresql:}"
if [ -n "${DATABASE_URL:-}" ] && [ "${DATABASE_URL/postgresql+psycopg:/postgresql:}" = "$target" ]; then
  echo "RESTORE_URL is the live database. Use an empty scratch database." >&2; exit 1
fi
if [ -f "$file.sha256" ]; then (cd "$(dirname "$file")" && sha256sum --check --quiet "$(basename "$file").sha256"); fi
tables=$(psql "$target" -tAc "select count(*) from information_schema.tables where table_schema='public'")
if [ "$tables" != "0" ]; then echo "The scratch database is not empty ($tables tables)." >&2; exit 1; fi
start=$(date +%s)
# A newer pg_dump writes settings an older server doesn't know (PostgreSQL 17 adds "SET transaction_timeout").
# Drop only those lines; anything else that fails still stops the restore, and nothing is half-restored.
pg_restore --no-owner --no-privileges --file=- "$file" \
  | sed -E '/^SET transaction_timeout = /d' \
  | psql "$target" -X -q -v ON_ERROR_STOP=1 --single-transaction > /dev/null
echo "Restored in $(( $(date +%s) - start ))s. Database version: $(psql "$target" -tAc 'select version_num from alembic_version')"
for t in users notices bookings payments siltigna_entries; do
  printf '  %-18s %s rows\n' "$t" "$(psql "$target" -tAc "select count(*) from $t")"
done
