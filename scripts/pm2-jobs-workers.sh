#!/usr/bin/env bash
# scripts/pm2-jobs-workers.sh — run NOUSVIZ_JOBS_WORKERS jobs-workers under pm2.
#
# ecosystem.config.js sets `instances` for a fresh `pm2 start`, but pm2 keeps
# an app's instance count across `pm2 reload` (by name or of the ecosystem
# file), so an install that already runs jobs-worker is moved to the wanted
# count here. update.sh and deploy-local.sh call this after reloading; it is
# safe to run by hand at any time. Never fails the caller: it says what it
# found instead.
#
# Same rule as ecosystem.config.js: unset or empty → 2; anything that is not
# a whole number of at least 1 → 1.
set -uo pipefail

raw="${NOUSVIZ_JOBS_WORKERS:-2}"
if [[ "$raw" =~ ^[0-9]+$ ]] && (( 10#$raw >= 1 )); then
    want=$((10#$raw))
else
    want=1
fi

running() { pm2 pid jobs-worker 2>/dev/null | grep -c '^[1-9]'; }

if ! command -v pm2 >/dev/null 2>&1; then
    echo "pm2 not found: jobs-worker count not changed"
    exit 0
fi
have=$(running)
if (( have == 0 )); then
    echo "jobs-worker is not running under pm2. Start it with: pm2 start ecosystem.config.js --only jobs-worker && pm2 save"
    exit 0
fi
if (( have != want )); then
    # `pm2 scale` exits 1 when the count is already right; the count below is what matters.
    pm2 scale jobs-worker "$want" >/dev/null 2>&1 || true
    sleep 2
    have=$(running)
    pm2 save >/dev/null 2>&1 || true    # so a reboot (pm2 resurrect) brings back the same count
fi
if (( have == want )); then
    echo "jobs-worker: $have running"
else
    echo "jobs-worker: $have running, expected $want (check: pm2 status)"
fi
exit 0
