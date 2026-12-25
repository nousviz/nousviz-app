#!/usr/bin/env bash
# ClickHouse health check: prints {"ok": bool, "version"?, "error"?} as JSON.
#
# NousViz itself checks the ClickHouse utility through its saved default
# connection (ClickHouse → Settings), not through this script. This script is
# for a manual check from the server, with the settings given as
# CLICKHOUSE_HOST, CLICKHOUSE_PORT, CLICKHOUSE_USER, CLICKHOUSE_PASSWORD
# (environment, or .env as written by install.sh). The password goes in a
# header, never on the command line; errors name no host.

NOUSVIZ_DIR="${NOUSVIZ_DIR:-$(cd "$(dirname "$0")/../../../.." && pwd)}"

if [ -z "${CLICKHOUSE_PORT:-}" ] && [ -f "$NOUSVIZ_DIR/.env" ]; then
  while IFS='=' read -r key value; do
    value="${value%\"}"; value="${value#\"}"
    export "$key=$value"
  done < <(grep -E '^CLICKHOUSE_(HOST|PORT|USER|PASSWORD)=' "$NOUSVIZ_DIR/.env")
fi

HOST="${CLICKHOUSE_HOST:-127.0.0.1}"
PORT="${CLICKHOUSE_PORT:-8123}"
USER_NAME="${CLICKHOUSE_USER:-default}"

if ! curl -sf --max-time 5 "http://${HOST}:${PORT}/ping" | grep -q "Ok"; then
  echo "{\"ok\": false, \"error\": \"ClickHouse is not responding on port ${PORT}.\"}"
  exit 1
fi

VERSION=$(curl -sf --max-time 5 -H "X-ClickHouse-User: ${USER_NAME}" -H "X-ClickHouse-Key: ${CLICKHOUSE_PASSWORD:-}" \
  "http://${HOST}:${PORT}/?query=SELECT+version()" | head -1)
if [ -z "$VERSION" ]; then
  echo '{"ok": false, "error": "ClickHouse refused the user name or password."}'
  exit 1
fi
echo "{\"ok\": true, \"version\": \"ClickHouse ${VERSION}\"}"
