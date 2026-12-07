#!/bin/bash
# Hourly backup, run by cron in the "backup" service.
#
# Writes the same flat layout as the app's own backups, so these appear in
# Admin -> Backups and can be downloaded or restored there:
#   backup_hourly_<timestamp>.sql.gz         database dump
#   backup_hourly_<timestamp>.json           metadata read by the admin page
#   backup_hourly_<timestamp>_redis.rdb      Redis snapshot
#   backup_hourly_<timestamp>_uploads.tar.gz uploads, only when they changed
#
# Retention: MAX_BACKUPS hourly backups, and MAX_UPLOAD_ARCHIVES uploads archives.
set -euo pipefail

# Backups hold every flag and user record: owner-only.
umask 077

BACKUP_DIR="${BACKUP_FOLDER:-/var/backups/cyberarena}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_NAME="backup_hourly_${TIMESTAMP}"
PREFIX="${BACKUP_DIR}/${BACKUP_NAME}"
LOG="${BACKUP_DIR}/backup.log"
UPLOADS_DIR="${UPLOADS_DIR:-/var/uploads}"
REDIS_DIR="${REDIS_DIR:-/var/redis}"
REDIS_HOST="${REDIS_HOST:-cache}"

# MySQL credentials from environment
DB_HOST="${DB_HOST:-db}"
DB_USER="${DATABASE_USER:-blackbox_user}"
DB_PASSWORD="${DATABASE_PASSWORD:-blackbox_password}"
DB_NAME="${DATABASE_NAME:-ctf_platform}"

MAX_BACKUPS="${MAX_BACKUPS:-48}"
MAX_UPLOAD_ARCHIVES="${MAX_UPLOAD_ARCHIVES:-6}"
# The app runs as this user and must be able to list, download and delete backups.
BACKUP_OWNER="${BACKUP_OWNER:-}"

log() { echo "$*" | tee -a "${LOG}"; }

mkdir -p "${BACKUP_DIR}"
log "==========================================="
log "Starting backup: ${BACKUP_NAME}"
log "Time: $(date)"

cleanup_partial() {
    rm -f "${PREFIX}.sql.gz.partial" "${PREFIX}_uploads.tar.gz.partial"
}
trap cleanup_partial EXIT

# Database. Written under a temporary name and renamed, so the admin page never
# lists a half-written dump.
log "Backing up MySQL database..."
if MYSQL_PWD="${DB_PASSWORD}" mysqldump -h"${DB_HOST}" -u"${DB_USER}" "${DB_NAME}" \
    --single-transaction \
    --routines \
    --triggers \
    --events \
    --quick \
    --hex-blob \
    --default-character-set=utf8mb4 \
    --lock-tables=false \
    | gzip > "${PREFIX}.sql.gz.partial"; then
    mv "${PREFIX}.sql.gz.partial" "${PREFIX}.sql.gz"
    log "Database backup completed"
else
    log "✗ Database backup failed!"
    exit 1
fi

# Uploads: archive only when something changed since the last archive. Every
# hourly backup otherwise repeats the same (possibly large) files.
uploads_archived=false
if [ -d "${UPLOADS_DIR}" ]; then
    manifest=$(cd "${UPLOADS_DIR}" && find . -type f -printf '%P %s %T@\n' | LC_ALL=C sort | sha256sum | cut -d' ' -f1)
    last_manifest=$(cat "${BACKUP_DIR}/.uploads_manifest" 2>/dev/null || true)
    have_archive=$(find "${BACKUP_DIR}" -maxdepth 1 -name 'backup_*_uploads.tar.gz' -print -quit)
    if [ "${manifest}" != "${last_manifest}" ] || [ -z "${have_archive}" ]; then
        log "Backing up uploads..."
        if tar -czf "${PREFIX}_uploads.tar.gz.partial" -C "${UPLOADS_DIR}" .; then
            mv "${PREFIX}_uploads.tar.gz.partial" "${PREFIX}_uploads.tar.gz"
            echo "${manifest}" > "${BACKUP_DIR}/.uploads_manifest"
            uploads_archived=true
            log "Uploads backup completed"
        else
            log "Uploads backup failed (continuing)"
        fi
    else
        log "Uploads unchanged since the last archive; skipped"
    fi
else
    log "No uploads directory found"
fi

# Redis snapshot.
log "Backing up Redis data..."
if redis-cli -h "${REDIS_HOST}" SAVE > /dev/null 2>&1 && [ -f "${REDIS_DIR}/dump.rdb" ]; then
    cp "${REDIS_DIR}/dump.rdb" "${PREFIX}_redis.rdb"
    log "Redis backup completed"
else
    log "Redis backup skipped (could not connect or no dump file)"
fi

size_mb() {
    if [ -f "$1" ]; then
        awk -v bytes="$(stat -c %s "$1")" 'BEGIN { printf "%.2f", bytes / 1048576 }'
    else
        echo 0
    fi
}
exists() { [ -f "$1" ] && echo true || echo false; }

database_mb=$(size_mb "${PREFIX}.sql.gz")
cat > "${PREFIX}.json" <<EOF
{
    "backup_name": "${BACKUP_NAME}",
    "timestamp": "$(date +%Y-%m-%dT%H:%M:%S)",
    "size_mb": ${database_mb},
    "auto_backup": true,
    "source": "hourly",
    "database": "${DB_NAME}",
    "components": {
        "database": $(exists "${PREFIX}.sql.gz"),
        "uploads": ${uploads_archived},
        "redis": $(exists "${PREFIX}_redis.rdb")
    },
    "sizes": {
        "database_mb": ${database_mb},
        "uploads_mb": $(size_mb "${PREFIX}_uploads.tar.gz"),
        "redis_mb": $(size_mb "${PREFIX}_redis.rdb")
    }
}
EOF

# Retention. Names sort by time, newest last.
remove_oldest() {
    local pattern="$1" keep="$2"
    find "${BACKUP_DIR}" -maxdepth 1 -type f -name "${pattern}" -printf '%f\n' \
        | LC_ALL=C sort | head -n "-${keep}"
}
removed=0
while IFS= read -r dump; do
    [ -n "${dump}" ] || continue
    name="${dump%.sql.gz}"
    rm -f "${BACKUP_DIR}/${name}.sql.gz" "${BACKUP_DIR}/${name}.json" "${BACKUP_DIR}/${name}_redis.rdb"
    removed=$((removed + 1))
done < <(remove_oldest 'backup_hourly_*.sql.gz' "${MAX_BACKUPS}")
while IFS= read -r archive; do
    [ -n "${archive}" ] && rm -f "${BACKUP_DIR}/${archive}"
done < <(remove_oldest 'backup_hourly_*_uploads.tar.gz' "${MAX_UPLOAD_ARCHIVES}")
log "Removed ${removed} old hourly backup(s); keeping up to ${MAX_BACKUPS}"

if [ -n "${BACKUP_OWNER}" ]; then
    chown "${BACKUP_OWNER}:${BACKUP_OWNER}" "${PREFIX}".* "${PREFIX}"_* 2>/dev/null || true
fi

log "Backup completed successfully: ${BACKUP_NAME}"
log "==========================================="
