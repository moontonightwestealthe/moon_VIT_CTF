#!/bin/sh
# Run by the nginx image's /docker-entrypoint.sh before nginx starts.
# Starts a small background watcher that reloads nginx when the certificate changes
# (first Let's Encrypt issuance replacing the self-signed bootstrap, and renewals).
set -eu

CERT=/etc/letsencrypt/live/cyberarena/fullchain.pem
INTERVAL="${CERT_RELOAD_INTERVAL:-300}"

fingerprint() {
    cat "$CERT" 2>/dev/null | md5sum | cut -d' ' -f1
}

(
    last=$(fingerprint)
    while sleep "$INTERVAL"; do
        current=$(fingerprint)
        if [ -n "$current" ] && [ "$current" != "$last" ]; then
            # nginx -t first: a half-written certificate must not take the site down.
            if nginx -t -q >/dev/null 2>&1 && nginx -s reload; then
                echo "$0: certificate changed, nginx reloaded"
                last=$current
            fi
        fi
    done
) >/proc/1/fd/1 2>/proc/1/fd/2 &

echo "$0: watching $CERT for changes every ${INTERVAL}s"
