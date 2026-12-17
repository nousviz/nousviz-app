"""
The jobs worker must keep reading a sync's stdout/stderr while it runs.

Before this, the worker read both pipes only after the plugin exited. A plugin
that wrote more than the OS pipe buffer (about 64 KB) blocked on its next write,
never exited, and the run hung until its timeout. These tests start a real child
process that writes far more than that to both pipes.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from apps.worker.src.run_jobs import _OUTPUT_TAIL_CHARS, _TailReader  # noqa: E402

_CHATTY = (
    "import sys\n"
    "for i in range(20000):\n"
    "    sys.stdout.write(f'out {i:06d} ' + 'x' * 40 + '\\n')\n"
    "    sys.stderr.write(f'err {i:06d} ' + 'y' * 40 + '\\n')\n"
    "sys.stderr.write('LAST LINE\\n')\n"
)


def _spawn(code: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", code],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_chatty_plugin_exits_instead_of_hanging():
    proc = _spawn(_CHATTY)
    out, err = _TailReader(proc.stdout), _TailReader(proc.stderr)
    assert proc.wait(timeout=30) == 0     # used to block forever on a full pipe
    stdout, stderr = out.text(), err.text()
    assert stderr.endswith("LAST LINE\n")
    assert "out 019999" in stdout


def test_only_the_tail_is_kept():
    proc = _spawn(_CHATTY)                # ~1 MB per stream
    out, err = _TailReader(proc.stdout), _TailReader(proc.stderr)
    proc.wait(timeout=30)
    stdout, stderr = out.text(), err.text()
    assert len(stdout) <= _OUTPUT_TAIL_CHARS
    assert len(stderr) <= _OUTPUT_TAIL_CHARS
    assert "out 000000" not in stdout     # the start was dropped, the end kept


def test_quiet_plugin_output_is_complete():
    proc = _spawn("print('hello'); import sys; sys.stderr.write('warn\\n')")
    out, err = _TailReader(proc.stdout), _TailReader(proc.stderr)
    proc.wait(timeout=30)
    assert out.text() == "hello\n"
    assert err.text() == "warn\n"
