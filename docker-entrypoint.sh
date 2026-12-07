#!/bin/bash
set -eo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "  CyberArena - Docker Entrypoint"
echo ""

# Wait for database to be ready
echo -e "${YELLOW}Waiting for database...${NC}"
DB_HOST="${DATABASE_HOST:-db}"
DB_PORT="${DATABASE_PORT:-3306}"
TIMEOUT=60
COUNT=0

# First wait for port to be open
until nc -z "$DB_HOST" "$DB_PORT" 2>/dev/null; do
    COUNT=$((COUNT+1))
    if [ $COUNT -ge $TIMEOUT ]; then
        echo -e "${RED}  Database port connection timeout after ${TIMEOUT}s${NC}"
        exit 1
    fi
    echo -e "${YELLOW}  Database port is unavailable - sleeping (${COUNT}/${TIMEOUT})${NC}"
    sleep 1
done
echo -e "${GREEN}  Database port is open${NC}"

# Wait additional time for MySQL to fully initialize
echo -e "${YELLOW}  Waiting for MySQL to fully initialize...${NC}"
sleep 5
echo -e "${GREEN}  Database is ready${NC}"

# Wait for Redis to be ready
echo -e "${YELLOW}Waiting for Redis...${NC}"
REDIS_HOST="${REDIS_HOST:-cache}"
REDIS_PORT="${REDIS_PORT:-6379}"
TIMEOUT=60
COUNT=0

until nc -z "$REDIS_HOST" "$REDIS_PORT" 2>/dev/null; do
    COUNT=$((COUNT+1))
    if [ $COUNT -ge $TIMEOUT ]; then
        echo -e "${RED}  Redis connection timeout after ${TIMEOUT}s${NC}"
        exit 1
    fi
    echo -e "${YELLOW}  Redis is unavailable - sleeping (${COUNT}/${TIMEOUT})${NC}"
    sleep 1
done
echo -e "${GREEN}  Redis is ready${NC}"

# Nothing this process creates should be readable or writable by other users.
umask 027

# Create upload directories (with error handling for permission issues)
echo -e "${YELLOW}Setting up upload directories...${NC}"
UPLOAD_DIR="${UPLOAD_FOLDER:-/var/uploads}"
LOG_DIR="${LOG_FOLDER:-/var/log/CTFPlatform}"

# Try to create directories, ignore errors if they exist or we don't have permissions
mkdir -p "$UPLOAD_DIR/challenges" 2>/dev/null || true
mkdir -p "$UPLOAD_DIR/temp" 2>/dev/null || true
mkdir -p "$UPLOAD_DIR/avatars" 2>/dev/null || true
mkdir -p "$LOG_DIR" 2>/dev/null || true

# Check if we can write to upload directory
if [ -w "$UPLOAD_DIR" ]; then
    echo -e "${GREEN}  Upload directory is writable${NC}"
else
    echo -e "${YELLOW}  Upload directory has limited permissions, but may work with volume mount${NC}"
fi

# Earlier releases created these files world-writable (gunicorn umask 0 and
# chmod 777). Tighten everything this user owns in the persistent volumes.
for dir in "$UPLOAD_DIR" "${BACKUP_FOLDER:-}" "$LOG_DIR" "${DOCKER_UPLOAD_FOLDER:-/var/docker_uploads}"; do
    if [ -n "$dir" ] && [ -d "$dir" ]; then
        find "$dir" -xdev -user "$(id -u)" -perm /o=rwx,g=w -exec chmod g-w,o-rwx {} + 2>/dev/null || true
    fi
done

echo -e "${GREEN}  Directories setup complete${NC}"

# Initialize database if needed
echo -e "${YELLOW}Checking database initialization...${NC}"
if [ "${AUTO_INIT_DB:-false}" = "true" ]; then
    if [ "${WITH_SAMPLE_DATA:-false}" = "true" ]; then
        echo -e "${YELLOW}Initializing database with sample data...${NC}"
        python init_db.py
    else
        echo -e "${YELLOW}Initializing database without sample data...${NC}"
        python init_db.py --no-sample-data
    fi
    echo -e "${GREEN}  Database initialized${NC}"
else
    echo -e "${YELLOW}  Creating database tables only (no sample data)...${NC}"
    python -c "from app import create_app; from models import db; app = create_app(); app.app_context().push(); db.create_all(); print('Tables created')"
fi

echo ""
echo "  Starting CyberArena"
echo ""

echo -e "${YELLOW}Ensuring Docker settings schema exists...${NC}"
python scripts/ensure_docker_schema.py
echo -e "${GREEN}  Docker schema check complete${NC}"

exec gunicorn \
    --config gunicorn.conf.py \
    --bind 0.0.0.0:8000 \
    --workers "${WORKERS:-4}" \
    --timeout 120 \
    --access-logfile "${ACCESS_LOG:--}" \
    --error-logfile "${ERROR_LOG:--}" \
    --log-level info \
    --preload \
    "app:create_app()"
