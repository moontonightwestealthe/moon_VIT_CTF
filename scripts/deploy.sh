#!/usr/bin/env bash
# Deploy the committed main branch to the EC2 test server.
# Usage: bash scripts/deploy.sh
# Requires the "blackbox-aws" host in ~/.ssh/config and the "aws" git remote.
set -euo pipefail

BRANCH=main
URL=https://3-25-104-123.sslip.io

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Warning: you have uncommitted changes; only committed work is deployed." >&2
fi

git push aws "$BRANCH"
ssh blackbox-aws "cd ~/Blackbox && sudo bash scripts/harden_challenge_network.sh && docker compose up -d --build --remove-orphans && docker image prune -f >/dev/null"

echo "Waiting for health check..."
for _ in $(seq 1 30); do
  if curl -fsS --max-time 5 "$URL/health" >/dev/null 2>&1; then
    echo "Deployed: $URL"
    exit 0
  fi
  sleep 3
done
echo "Deploy finished but $URL/health is not responding yet; check: ssh blackbox-aws 'cd ~/Blackbox && docker compose logs --tail 50 blackbox'" >&2
exit 1
