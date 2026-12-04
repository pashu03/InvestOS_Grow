#!/bin/sh
# Nightly logical backup with 14-day retention. Restore with:
#   gunzip -c backups/investos-YYYYMMDD.sql.gz | psql -h postgres -U investos investos
set -eu
while true; do
  STAMP=$(date +%Y%m%d-%H%M)
  pg_dump -h postgres -U investos investos | gzip > "/backups/investos-${STAMP}.sql.gz"
  find /backups -name 'investos-*.sql.gz' -mtime +14 -delete
  echo "backup written: investos-${STAMP}.sql.gz"
  sleep 86400
done
