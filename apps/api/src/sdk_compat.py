"""
Does the installed SDK work with this core? (P233 D)

The SDK ships on its own between core releases (tag ``sdk-vX.Y.Z``), so an
install can end up with an SDK newer than its core: a ``pip install -U
nousviz-sdk`` in core's environment, or a plugin's requirements pulling
one in. Each SDK names the oldest core it works with in
``nousviz_sdk.REQUIRES_CORE`` (for example ``">=1.1.0"``).

Core compares that with its own version when it loads plugins. When core
is older it says so in the log and in ``/api/health`` (``runtime.sdk``),
naming both versions and the fix. Plugins still load: most of an SDK works
on an older core, and a plugin that is up is easier to diagnose than one
that is not.

Nothing here raises. An SDK without ``REQUIRES_CORE`` (1.0.0), a
requirement this module can't read, or a core version it can't read
(``unknown``) all count as "no problem found".
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("nousviz.sdk_compat")

# Set by check_at_plugin_load(); read by /api/health.
CORE_PROBLEM: Optional[str] = None

_CLAUSE = re.compile(r"^\s*(>=|<=|==|!=|>|<)\s*v?(\d+(?:\.\d+){0,3})\s*$")
_CORE_VERSION = re.compile(r"^\s*v?(\d+(?:\.\d+){0,3})")

_OPS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
}


def _numbers(text: str) -> tuple[int, ...]:
    parts = [int(p) for p in text.split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def satisfies(version: str, requirement: str) -> Optional[bool]:
    """Whether ``version`` meets ``requirement`` (``">=1.1.0"``, or several
    clauses separated by commas: ``">=1.2.0,<2"``).

    Only the numeric part of ``version`` counts, so ``1.2.0-dev`` and
    ``1.2.0-rc1`` are read as ``1.2.0``. Returns None when either side
    can't be read."""
    m = _CORE_VERSION.match(version or "")
    if not m or not isinstance(requirement, str) or not requirement.strip():
        return None
    have = _numbers(m.group(1))
    ok = True
    for clause in requirement.split(","):
        c = _CLAUSE.match(clause)
        if not c:
            return None
        ok = ok and _OPS[c.group(1)](have, _numbers(c.group(2)))
    return ok


def core_problem(core_version: str, sdk: Any) -> Optional[str]:
    """One sentence for the operator when ``sdk`` needs a newer core than
    ``core_version``; None when it doesn't, or when that can't be told."""
    requirement = getattr(sdk, "REQUIRES_CORE", None)
    if satisfies(core_version, requirement) is not False:
        return None
    sdk_version = getattr(sdk, "__version__", "unknown")
    return (
        f"The installed nousviz-sdk {sdk_version} needs NousViz {requirement}, and this is "
        f"NousViz {core_version}. Plugins are loaded, but SDK features added since may fail. "
        f"Update NousViz, or go back to the SDK that ships with this version "
        f"(pip install -e sdk/ from the NousViz folder)."
    )


def installed_core_version() -> str:
    """This checkout's VERSION file, the number every other part of core uses."""
    try:
        return (Path(__file__).resolve().parents[3] / "VERSION").read_text().strip()
    except OSError:
        return "unknown"


def check_at_plugin_load(core_version: Optional[str] = None,
                         log: Optional[logging.Logger] = None) -> Optional[str]:
    """Run the check once per plugin load, log the result and keep it for
    ``/api/health``. Returns the message, or None.

    ``log`` is the caller's logger: the plugin loader passes its own, which
    also writes to the Logs page."""
    global CORE_PROBLEM
    problem: Optional[str] = None
    try:
        import nousviz_sdk as sdk

        version = core_version if core_version is not None else installed_core_version()
        problem = core_problem(version, sdk)
        if problem:
            (log or logger).warning(
                problem,
                extra={"detail": {
                    "event": "sdk_requires_newer_core",
                    "sdk_version": getattr(sdk, "__version__", "unknown"),
                    "requires_core": getattr(sdk, "REQUIRES_CORE", None),
                    "core_version": version,
                }},
            )
    except Exception as exc:  # noqa: BLE001 — a version check never stops plugins loading
        logger.debug(f"sdk_compat: check skipped — {type(exc).__name__}: {exc}")
        problem = None
    CORE_PROBLEM = problem
    return problem
