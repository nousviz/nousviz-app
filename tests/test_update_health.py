"""Run only the updater's final verification, without touching a deployment."""

import os
import subprocess
from pathlib import Path

import pytest

UPDATE = Path(__file__).resolve().parents[1] / "scripts/update.sh"
HEALTHY = '{"status":"healthy","detail":"private"}'


@pytest.mark.parametrize(
    "code, body, curl_exit, expected",
    [
        (200, HEALTHY, 0, "Update complete"),
        (200, '{"status":"degraded","db":{"status":"healthy"}}', 0, "degraded"),
        (503, HEALTHY, 0, "HTTP 503"),
        (0, "", 7, "request failed"),
        (200, HEALTHY, 28, "request failed"),
        (200, "private", 0, "invalid JSON"),
        (200, '{"db":{"status":"healthy"}}', 0, "unexpected status"),
        (200, '{"status":null}', 0, "unexpected status"),
        (200, '{"status":"Healthy"}', 0, "unexpected status"),
        (200, "[]", 0, "unexpected status"),
    ],
)
def test_update_health(tmp_path, code, body, curl_exit, expected):
    script = UPDATE.read_text()
    verify = script[script.index('echo "Verifying..."') :]
    harness = """
set -euo pipefail
sleep() { :; }
ok() { echo "$1"; }
fail() { echo "$1"; exit 1; }
curl() {
    echo "$*" >> calls
    while (( $# )); do
        if [[ $1 == -o ]]; then printf '%s' "$BODY" > "$2"; fi
        shift
    done
    printf '%03d' "$CODE"
    return "$CURL_EXIT"
}
"""
    result = subprocess.run(
        ["bash", "-c", harness + verify],
        cwd=tmp_path,
        env=dict(os.environ, BODY=body, CODE=str(code), CURL_EXIT=str(curl_exit)),
        capture_output=True,
        text=True,
    )
    calls = (tmp_path / "calls").read_text().splitlines()
    assert len(calls) == 1 and "http://127.0.0.1:8000/api/health" in calls[0]
    output = result.stdout + result.stderr
    assert "private" not in output
    assert expected in output
    assert (result.returncode == 0) == (expected == "Update complete")
    assert ("Update complete" in output) == (result.returncode == 0)
