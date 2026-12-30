#!/usr/bin/env bash
# Back up uploaded files (textbooks, tutor documents, photos, Siltigna recordings) to one .tar.gz.
#
#   UPLOAD_DIR=/data/uploads BACKUP_DIR=/backups ./ops/backup_uploads.sh
set -euo pipefail
: "${UPLOAD_DIR:?Set UPLOAD_DIR}"
dir="${BACKUP_DIR:-./backups}"
keep="${BACKUP_KEEP:-14}"
umask 077
mkdir -p "$dir"
file="$dir/lisan-uploads-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
tar -czf "$file.part" -C "$UPLOAD_DIR" .
tar -tzf "$file.part" > /dev/null
mv "$file.part" "$file"
(cd "$dir" && sha256sum "$(basename "$file")" > "$(basename "$file").sha256")
ls -1t "$dir"/lisan-uploads-*.tar.gz | tail -n +"$((keep + 1))" | while read -r old; do rm -f -- "$old" "$old.sha256"; done
echo "Uploads backup written: $file ($(du -h "$file" | cut -f1))"
