"""B352 — @nousviz/client is staged on npm through Trusted Publishing.

Covers ``.github/workflows/release.yml`` job ``publish-npm``:
- no npm token anywhere in the workflows; the job holds the OIDC identity;
- the package is staged (``npm stage publish``), never published directly;
- an npm new enough for ``npm stage`` (11.15.0);
- a version npm already has is skipped, so a core release whose client
  version did not change does not fail; any other registry answer stops
  the job;
- the hand-run ``publish-sdk-npm.yml`` workflow is gone.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO_ROOT / ".github" / "workflows"


def _job():
    doc = yaml.safe_load((WORKFLOWS / "release.yml").read_text())
    return doc["jobs"]["publish-npm"]


def _code(path: Path) -> str:
    """The file without its comment lines."""
    return "\n".join(ln for ln in path.read_text().splitlines() if not ln.lstrip().startswith("#"))


def _step(job, name):
    return next(s for s in job["steps"] if s.get("name") == name)


def test_no_workflow_reads_an_npm_token():
    for path in WORKFLOWS.glob("*.y*ml"):
        code = _code(path)
        assert "NPM_TOKEN" not in code, path.name
        assert "NODE_AUTH_TOKEN" not in code, path.name


def test_the_hand_run_npm_workflow_is_gone():
    assert not (WORKFLOWS / "publish-sdk-npm.yml").exists()
    publishers = [p.name for p in WORKFLOWS.glob("*.y*ml") if re.search(r"npm\s+(stage\s+)?publish", _code(p))]
    assert publishers == ["release.yml"]


def test_the_job_holds_the_oidc_identity_and_nothing_more():
    job = _job()
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    assert job["needs"] == "build"
    for tag in ("-rc", "-alpha", "-beta"):
        assert f"!contains(github.ref_name, '{tag}')" in job["if"]
    assert "environment" not in job  # the npm trusted publisher names no environment


def test_the_package_is_staged_never_published_directly():
    job = _job()
    runs = [str(s.get("run", "")) for s in job["steps"]]
    assert any(r.strip() == "npm stage publish --access public --provenance" for r in runs)
    for r in runs:
        assert not re.search(r"(?<!stage )npm\s+publish", r), r


def test_npm_is_new_enough_for_npm_stage():
    run = _step(_job(), "Use npm 11.15 or later")["run"]
    m = re.search(r"npm install -g npm@\^?(\d+)\.(\d+)\.(\d+)", run)
    assert m, run
    assert tuple(int(x) for x in m.groups()) >= (11, 15, 0)


def test_build_and_stage_wait_for_the_version_check():
    job = _job()
    names = [s.get("name") for s in job["steps"]]
    check = names.index("Skip a version npm already has")
    assert job["steps"][check]["id"] == "existing"
    for name in ("Install dependencies + build", "Stage on npm"):
        assert names.index(name) > check
        assert _step(job, name)["if"] == "steps.existing.outputs.skip != 'true'"


def test_the_version_check_asks_the_registry_without_credentials():
    run = _step(_job(), "Skip a version npm already has")["run"]
    assert "https://registry.npmjs.org/" in run
    assert "npm view" not in run  # would send setup-node's placeholder token


# ── The version check itself, run with a stand-in curl ───────────────


def _run_check(tmp_path, status_for_url):
    """Run the step's script; a fake curl answers with the given status."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "urls").write_text("")
    fake = bin_dir / "curl"
    fake.write_text(
        "#!/bin/sh\n"
        'for a in "$@"; do url="$a"; done\n'  # the URL is the last argument
        f'echo "$url" >> "{tmp_path / "urls"}"\n'
        f"{status_for_url}\n"
    )
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "package.json").write_text('{"name": "@nousviz/client", "version": "1.2.0"}')
    out = tmp_path / "github_output"
    out.write_text("")
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(out)}
    script = _step(_job(), "Skip a version npm already has")["run"]
    result = subprocess.run(["bash", "-e", "-c", script], cwd=pkg, env=env, capture_output=True, text=True, timeout=30)
    return result, out.read_text(), (tmp_path / "urls").read_text().split()


needs_node = pytest.mark.skipif(
    shutil.which("node") is None or shutil.which("bash") is None, reason="needs node and bash"
)


@needs_node
def test_a_version_npm_already_has_is_skipped(tmp_path):
    result, output, urls = _run_check(tmp_path, "printf 200")
    assert result.returncode == 0, result.stderr
    assert output.strip() == "skip=true"
    assert "already on npm" in result.stdout
    assert urls == ["https://registry.npmjs.org/@nousviz%2Fclient/1.2.0"]


@needs_node
def test_a_new_version_is_staged(tmp_path):
    result, output, _ = _run_check(tmp_path, "printf 404")
    assert result.returncode == 0, result.stderr
    assert output.strip() == "skip=false"


@needs_node
@pytest.mark.parametrize("answer", ["printf 503", "printf 401", "exit 6"])
def test_any_other_registry_answer_stops_the_job(tmp_path, answer):
    result, output, _ = _run_check(tmp_path, answer)
    assert result.returncode != 0
    assert output == ""
    assert "::error::" in result.stdout
