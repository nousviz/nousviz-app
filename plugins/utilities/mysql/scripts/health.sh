#!/usr/bin/env bash
# MySQL health check: prints {"ok": bool, "version"?, "error"?} as JSON.
#
# NousViz itself checks the MySQL utility through its saved default
# connection (MySQL → Settings), not through this script. This script is for
# a manual check from the server, with the settings given as MYSQL_HOST,
# MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD (environment or .env).
#
# It tries Python's pymysql (what NousViz uses), then the mysql client. The
# password is passed in the environment, never on the command line, and
# errors name no host or user: health output may be shown without sign-in.

NOUSVIZ_DIR="${NOUSVIZ_DIR:-$(cd "$(dirname "$0")/../../../.." && pwd)}"

# Settings from .env when not already in the environment.
if [ -z "${MYSQL_USER:-}" ] && [ -f "$NOUSVIZ_DIR/.env" ]; then
  while IFS='=' read -r key value; do
    case "$key" in
      MYSQL_HOST|MYSQL_PORT|MYSQL_USER|MYSQL_PASSWORD|MYSQL_DATABASE)
        value="${value%\"}"; value="${value#\"}"
        export "$key=$value" ;;
    esac
  done < <(grep -E '^MYSQL_(HOST|PORT|USER|PASSWORD|DATABASE)=' "$NOUSVIZ_DIR/.env")
fi

export MYSQL_HOST="${MYSQL_HOST:-localhost}"
export MYSQL_PORT="${MYSQL_PORT:-3306}"

if [ -z "${MYSQL_USER:-}" ]; then
  echo '{"ok": false, "error": "MySQL is not set up: enter the server in MySQL → Settings."}'
  exit 1
fi

PYTHON="$NOUSVIZ_DIR/.venv/bin/python"
[ -x "$PYTHON" ] || PYTHON="$(command -v python3 || true)"

if [ -n "$PYTHON" ] && "$PYTHON" -c "import pymysql" 2>/dev/null; then
  "$PYTHON" - <<'PY'
import json, os, sys
import pymysql
try:
    c = pymysql.connect(host=os.environ["MYSQL_HOST"], port=int(os.environ["MYSQL_PORT"]),
                        user=os.environ["MYSQL_USER"], password=os.environ.get("MYSQL_PASSWORD", ""),
                        connect_timeout=5)
    with c.cursor() as cur:
        cur.execute("SELECT VERSION()")
        version = cur.fetchone()[0]
    c.close()
    print(json.dumps({"ok": True, "version": f"MySQL {version}"}))
except pymysql.err.OperationalError as e:
    code = e.args[0] if e.args else None
    reason = ("The server refused the user name or password." if code in (1044, 1045)
              else "The server can't be reached." if code in (2003, 2005, 2013)
              else f"MySQL error {code}.")
    print(json.dumps({"ok": False, "error": reason}))
    sys.exit(1)
except Exception as e:  # noqa: BLE001
    print(json.dumps({"ok": False, "error": f"Check failed ({e.__class__.__name__})."}))
    sys.exit(1)
PY
  exit $?
fi

if command -v mysql >/dev/null 2>&1; then
  # MYSQL_PWD keeps the password out of the process list.
  if VERSION=$(MYSQL_PWD="${MYSQL_PASSWORD:-}" mysql -h "$MYSQL_HOST" -P "$MYSQL_PORT" -u "$MYSQL_USER" \
       -N -e "SELECT VERSION()" --connect-timeout=5 2>/dev/null); then
    echo "{\"ok\": true, \"version\": \"MySQL ${VERSION}\"}"
    exit 0
  fi
  echo '{"ok": false, "error": "The server can'"'"'t be reached, or it refused the user name or password."}'
  exit 1
fi

echo '{"ok": false, "error": "Neither Python pymysql nor the mysql client is available to check MySQL."}'
exit 1
