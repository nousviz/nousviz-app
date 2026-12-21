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
import time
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
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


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


def test_invalid_utf8_does_not_stop_pipe_drain():
    code = (
        "import os\n"
        "for _ in range(20000): os.write(1, b'x' * 64)\n"
        "for _ in range(20000): os.write(2, b'y' * 64)\n"
        "os.write(1, b'\\xff')\n"
        "os.write(2, b'\\xfe')\n"
    )
    proc = _spawn(code)
    out, err = _TailReader(proc.stdout), _TailReader(proc.stderr)
    assert proc.wait(timeout=10) == 0
    assert "\ufffd" in out.text()
    assert "\ufffd" in err.text()


def test_inherited_pipe_does_not_delay_or_hide_parent_tail():
    # The child keeps both descriptors open after the plugin exits. The
    # parent's final lines must be captured without waiting for child EOF.
    code = (
        "import subprocess, sys\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(2)'])\n"
        "print('final stdout line', flush=True)\n"
        "print('final error line', file=sys.stderr, flush=True)\n"
    )
    proc = _spawn(code)
    out, err = _TailReader(proc.stdout), _TailReader(proc.stderr)
    assert proc.wait(timeout=5) == 0
    started = time.monotonic()
    stdout, stderr = out.text(), err.text()
    assert time.monotonic() - started < 1
    assert "final stdout line" in stdout
    assert "final error line" in stderr


def test_backlog_in_pipe_is_fully_read_after_stop():
    # text() was called while ~50 KB still sat unread in the pipe: the tail
    # (where the error message usually is) must survive, not just one chunk.
    import collections
    import threading
    proc = subprocess.Popen(
        [sys.executable, "-c",
         "import os; os.write(1, b'a' * 50000); os.write(1, b'END\\n')"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    proc.wait(timeout=10)
    r = _TailReader.__new__(_TailReader)
    r._stream, r._chunks, r._size = proc.stdout, collections.deque(), 0
    r._lock, r._stop = threading.Lock(), threading.Event()
    r._stop.set()
    r._thread = threading.Thread(target=r._drain, daemon=True)
    r._thread.start()
    assert r.text().endswith("END\n")
