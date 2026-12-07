#!/bin/bash

# Restore script for CTF Platform
# Restores database, uploads, and Redis data from a backup

set -e

BACKUP_DIR="${BACKUP_FOLDER:-/var/backups/cyberarena}"

# MySQL credentials from environment
DB_HOST="${DB_HOST:-db}"
DB_USER="${DATABASE_USER:-blackbox_user}"
DB_PASSWORD="${DATABASE_PASSWORD:-blackbox_password}"
DB_NAME="${DATABASE_NAME:-ctf_platform}"
ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-root_password}"

# Check if backup name is provided
if [ -z "$1" ]; then
    echo "Usage: $0 <backup_name>"
    echo ""
    echo "Available backups:"
    {
        find "${BACKUP_DIR}" -maxdepth 1 -type f -name "backup_*.sql.gz" -printf '%f\n' | sed 's/\.sql\.gz$//'
        find "${BACKUP_DIR}" -maxdepth 1 -type d -name "backup_*" -printf '%f\n'
    } | sort -r | head -20
    exit 1
fi

BACKUP_NAME="$1"
case "${BACKUP_NAME}" in
    backup_*) ;;
    *) echo "Error: backup names start with backup_"; exit 1 ;;
esac
case "${BACKUP_NAME}" in
    */*|*..*) echo "Error: invalid backup name"; exit 1 ;;
esac

# Two layouts exist: flat files (current: backup_<name>.sql.gz and companions, as
# written by backup.sh and the app) and one directory per backup (older backup.sh).
if [ -f "${BACKUP_DIR}/${BACKUP_NAME}.sql.gz" ]; then
    BACKUP_PATH="${BACKUP_DIR}"
    DB_FILE="${BACKUP_DIR}/${BACKUP_NAME}.sql.gz"
    METADATA_FILE="${BACKUP_DIR}/${BACKUP_NAME}.json"
    REDIS_FILE="${BACKUP_DIR}/${BACKUP_NAME}_redis.rdb"
    UPLOADS_FILE="${BACKUP_DIR}/${BACKUP_NAME}_uploads.tar.gz"
    if [ ! -f "${UPLOADS_FILE}" ]; then
        # Uploads are archived only when they change: use the newest archive taken
        # at or before this backup.
        UPLOADS_FILE=$(find "${BACKUP_DIR}" -maxdepth 1 -type f -name 'backup_*_uploads.tar.gz' -printf '%f\n' \
            | LC_ALL=C sort | awk -v cutoff="${BACKUP_NAME}_uploads.tar.gz" '$0 <= cutoff' | tail -n 1)
        [ -n "${UPLOADS_FILE}" ] && UPLOADS_FILE="${BACKUP_DIR}/${UPLOADS_FILE}"
    fi
elif [ -d "${BACKUP_DIR}/${BACKUP_NAME}" ]; then
    BACKUP_PATH="${BACKUP_DIR}/${BACKUP_NAME}"
    DB_FILE="${BACKUP_PATH}/database.sql.gz"
    METADATA_FILE="${BACKUP_PATH}/metadata.json"
    REDIS_FILE="${BACKUP_PATH}/redis.rdb"
    UPLOADS_FILE="${BACKUP_PATH}/uploads.tar.gz"
else
    echo "Error: Backup '${BACKUP_NAME}' not found in ${BACKUP_DIR}"
    exit 1
fi

echo "WARNING: This will restore from backup and"
echo "OVERWRITE ALL CURRENT DATA!"
echo ""
echo "Backup: ${BACKUP_NAME}"
echo "Location: ${BACKUP_PATH}"
echo ""

# Check what will be restored
if [ -f "${METADATA_FILE}" ]; then
    echo "Backup contents:"
    cat "${METADATA_FILE}" | grep -E '(timestamp|database|uploads|redis)' || true
    echo ""
fi

# Confirmation (skip if FORCE_RESTORE=1)
if [ "${FORCE_RESTORE}" != "1" ]; then
    echo "Type 'YES' to continue with restore:"
    read CONFIRM
    if [ "${CONFIRM}" != "YES" ]; then
        echo "Restore cancelled."
        exit 0
    fi
fi

echo "Starting restore..." | tee -a "${BACKUP_DIR}/restore.log"
echo "Time: $(date)" | tee -a "${BACKUP_DIR}/restore.log"

# Restore MySQL database
if [ -f "${DB_FILE}" ]; then
    echo "Restoring MySQL database..." | tee -a "${BACKUP_DIR}/restore.log"
    
    # Drop and recreate database
    mysql -h"${DB_HOST}" -uroot -p"${ROOT_PASSWORD}" -e "DROP DATABASE IF EXISTS ${DB_NAME};" 2>/dev/null || true
    mysql -h"${DB_HOST}" -uroot -p"${ROOT_PASSWORD}" -e "CREATE DATABASE ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    mysql -h"${DB_HOST}" -uroot -p"${ROOT_PASSWORD}" -e "GRANT ALL PRIVILEGES ON ${DB_NAME}.* TO '${DB_USER}'@'%';"
    
    # Restore from backup
    if gunzip < "${DB_FILE}" | mysql -h"${DB_HOST}" -u"${DB_USER}" -p"${DB_PASSWORD}" "${DB_NAME}"; then
        echo "Database restored successfully" | tee -a "${BACKUP_DIR}/restore.log"
    else
        echo "Database restore failed!" | tee -a "${BACKUP_DIR}/restore.log"
        exit 1
    fi
else
    echo "No database backup found, skipping" | tee -a "${BACKUP_DIR}/restore.log"
fi

# Restore uploads
if [ -n "${UPLOADS_FILE}" ] && [ -f "${UPLOADS_FILE}" ]; then
    echo "Restoring uploads from $(basename "${UPLOADS_FILE}")..." | tee -a "${BACKUP_DIR}/restore.log"
    if [ -w /var/uploads ]; then
        rm -rf /var/uploads/*
        tar -xzf "${UPLOADS_FILE}" -C /var/uploads/
        echo "Uploads restored successfully" | tee -a "${BACKUP_DIR}/restore.log"
    else
        # The backup service mounts uploads read-only so a bad backup run cannot damage them.
        echo "Uploads volume is read-only here. To restore it, run on the host:" | tee -a "${BACKUP_DIR}/restore.log"
        echo "  docker exec blackbox-ctf sh -c 'rm -rf /var/uploads/* && tar -xzf /var/backups/cyberarena/$(basename "${UPLOADS_FILE}") -C /var/uploads'" | tee -a "${BACKUP_DIR}/restore.log"
    fi
else
    echo "No uploads backup found, skipping" | tee -a "${BACKUP_DIR}/restore.log"
fi

# Restore Redis data
if [ -f "${REDIS_FILE}" ]; then
    echo "Restoring Redis data..." | tee -a "${BACKUP_DIR}/restore.log"
    if [ -w /var/redis ]; then
        redis-cli -h cache SHUTDOWN NOSAVE 2>/dev/null || true
        sleep 2
        cp "${REDIS_FILE}" /var/redis/dump.rdb
        # Redis will be restarted automatically by docker
        echo "Redis data copied (will load on next start)" | tee -a "${BACKUP_DIR}/restore.log"
    else
        # Redis only holds caches and rate-limit counters; the database is the record.
        echo "Redis volume is read-only here; skipped. Redis rebuilds its caches on its own." | tee -a "${BACKUP_DIR}/restore.log"
    fi
else
    echo "No Redis backup found, skipping" | tee -a "${BACKUP_DIR}/restore.log"
fi

echo ""
echo "Restore completed successfully!"
echo "Backup: ${BACKUP_NAME}"
echo "Time: $(date)"
echo ""
echo "NOTE: Please restart the application containers:"
echo "  docker-compose restart blackbox cache"

exit 0
