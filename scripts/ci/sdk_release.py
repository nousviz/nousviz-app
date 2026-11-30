#!/usr/bin/env python3
"""NousViz — checks for an SDK-only release (tag ``sdk-vX.Y.Z``, P233).

Usage:
    scripts/ci/sdk_release.py check-version <X.Y.Z>   # the tag's version
    scripts/ci/sdk_release.py changelog <X.Y.Z>       # print that version's notes

``check-version`` fails unless the tag, ``sdk/pyproject.toml`` and
``nousviz_sdk.__version__`` all name the same version: PyPI never takes a
version twice, so a wrong number cannot be corrected after the upload.

``changelog`` prints the ``## [X.Y.Z]`` section of ``sdk/CHANGELOG.md``,
which becomes the body of the GitHub release. It fails when the section is
missing or empty, before anything is published.

Standard library only. Exit codes: 0 fine, 1 the check failed, 2 usage.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_DIR = REPO_ROOT / "sdk"

_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def pyproject_version(sdk_dir: Path = SDK_DIR) -> str:
    """``version`` from the ``[project]`` table of sdk/pyproject.toml."""
    in_project = False
    for line in (sdk_dir / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            in_project = stripped == "[project]"
        elif in_project:
            m = re.match(r"""version\s*=\s*["']([^"']+)["']""", stripped)
            if m:
                return m.group(1)
    raise ValueError("no version in the [project] table of sdk/pyproject.toml")


def init_version(sdk_dir: Path = SDK_DIR) -> str:
    """``__version__`` from nousviz_sdk/__init__.py, read without importing
    the package (its imports need FastAPI and a database driver)."""
    text = (sdk_dir / "nousviz_sdk" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r"""^__version__\s*=\s*["']([^"']+)["']""", text, flags=re.M)
    if not m:
        raise ValueError("no __version__ in sdk/nousviz_sdk/__init__.py")
    return m.group(1)


def version_problems(tag_version: str, sdk_dir: Path = SDK_DIR) -> list[str]:
    """Every reason this tag must not be released; empty when it may."""
    problems = []
    if not _VERSION.match(tag_version):
        problems.append(
            f"the tag version {tag_version!r} is not X.Y.Z (tag the release as sdk-vX.Y.Z)"
        )
    for where, read in (("sdk/pyproject.toml", pyproject_version),
                        ("nousviz_sdk.__version__", init_version)):
        try:
            found = read(sdk_dir)
        except (OSError, ValueError) as exc:
            problems.append(f"{where}: {exc}")
            continue
        if found != tag_version:
            problems.append(f"{where} says {found}, the tag says {tag_version}")
    return problems


def changelog_section(version: str, sdk_dir: Path = SDK_DIR) -> str:
    """The body of ``## [version]`` in sdk/CHANGELOG.md, without the heading."""
    lines: list[str] = []
    found = False
    for line in (sdk_dir / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if found:
                break
            found = line.startswith(f"## [{version}]")
            continue
        if found:
            lines.append(line)
    return "\n".join(lines).strip()


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("check-version", "changelog"):
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    command, version = argv[1], argv[2]
    if command == "check-version":
        problems = version_problems(version)
        for problem in problems:
            print(f"::error::SDK release {version}: {problem}", file=sys.stderr)
        if problems:
            print("Set the same version in sdk/pyproject.toml and "
                  "sdk/nousviz_sdk/__init__.py, then tag that commit.", file=sys.stderr)
            return 1
        print(f"SDK version {version}: the tag, pyproject.toml and __version__ agree.")
        return 0
    body = changelog_section(version)
    if not body:
        print(f"::error::No '## [{version}]' section with content in sdk/CHANGELOG.md. "
              "Add it before tagging.", file=sys.stderr)
        return 1
    print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
