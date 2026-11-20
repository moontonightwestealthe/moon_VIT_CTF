#!/usr/bin/env bash
set -euo pipefail

docker compose exec -T blackbox python scripts/ensure_docker_schema.py
