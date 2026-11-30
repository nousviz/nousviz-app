"""P233 part 4 — SDK-only releases and the SDK's core requirement.

Covers:
- ``nousviz_sdk.REQUIRES_CORE`` and core's check at plugin load
  (``apps/api/src/sdk_compat.py``): a clear message when core is older,
  nothing raised, plugins still load.
- ``scripts/ci/sdk_release.py``: the version and changelog checks an
  ``sdk-v*`` tag runs before anything is published.
- ``.github/workflows/release.yml``: which jobs a core tag and an SDK tag
  run, and that PyPI publishing carries no token.
- Core's own update checks look at core tags only.
"""

from __future__ import annotations

import importlib.util
import logging
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sdk"))   # this checkout's SDK, not an older installed one

from apps.api.src import sdk_compat  # noqa: E402


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "sdk_release", REPO_ROOT / "scripts" / "ci" / "sdk_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sdk_release = _load_script()


def _sdk(version="9.0.0", requires=">=9.0.0"):
    fake = types.SimpleNamespace(__version__=version)
    if requires is not None:
        fake.REQUIRES_CORE = requires
    return fake


# ── REQUIRES_CORE ────────────────────────────────────────────────────


def test_sdk_states_the_oldest_core_it_works_with():
    import nousviz_sdk

    assert nousviz_sdk.REQUIRES_CORE == ">=1.1.0"
    assert "REQUIRES_CORE" in nousviz_sdk.__all__
    # The SDK in this checkout must work with the core in this checkout.
    core = (REPO_ROOT / "VERSION").read_text().strip()
    assert sdk_compat.satisfies(core, nousviz_sdk.REQUIRES_CORE) is True
    assert sdk_compat.core_problem(core, nousviz_sdk) is None


@pytest.mark.parametrize("version, requirement, expected", [
    ("1.1.0", ">=1.1.0", True),
    ("1.0.6", ">=1.1.0", False),
    ("1.10.0", ">=1.9.0", True),            # numbers, not text
    ("1.2.0-dev", ">=1.2.0", True),         # a dev checkout counts as its version
    ("1.2.0-rc1", ">=1.2.0", True),
    ("v1.2.0", ">= 1.2", True),
    ("1.5.0", ">=1.2.0,<2", True),
    ("2.0.0", ">=1.2.0,<2", False),
    ("1.2.0", "==1.2.0", True),
    ("1.2.1", "!=1.2.1", False),
    ("0.10.0.5", ">=0.10.0.4", True),       # the four-part versions core used before 1.0
])
def test_satisfies(version, requirement, expected):
    assert sdk_compat.satisfies(version, requirement) is expected


@pytest.mark.parametrize("version, requirement", [
    ("unknown", ">=1.1.0"),
    ("", ">=1.1.0"),
    ("1.1.0", ""),
    ("1.1.0", None),
    ("1.1.0", "~=1.1"),
    ("1.1.0", "newer please"),
    ("1.1.0", 5),
])
def test_what_cannot_be_read_is_not_a_problem(version, requirement):
    assert sdk_compat.satisfies(version, requirement) is None
    assert sdk_compat.core_problem(version, _sdk(requires=requirement)) is None


def test_an_older_core_gets_a_message_that_names_both_versions_and_the_fix():
    message = sdk_compat.core_problem("1.1.0", _sdk(version="1.4.0", requires=">=1.3.0"))
    assert message is not None
    for part in ("nousviz-sdk 1.4.0", ">=1.3.0", "NousViz 1.1.0", "Plugins are loaded",
                 "Update NousViz", "pip install -e sdk/"):
        assert part in message


def test_an_sdk_without_the_field_is_not_a_problem():
    assert sdk_compat.core_problem("1.1.0", _sdk(requires=None)) is None


def test_the_check_at_plugin_load_logs_once_and_keeps_the_message(monkeypatch, caplog):
    monkeypatch.setitem(sys.modules, "nousviz_sdk", _sdk(version="1.4.0", requires=">=1.3.0"))
    log = logging.getLogger("nousviz.plugin_loader")
    with caplog.at_level(logging.WARNING):
        message = sdk_compat.check_at_plugin_load(core_version="1.1.0", log=log)
    assert message and sdk_compat.CORE_PROBLEM == message
    records = [r for r in caplog.records if r.name == "nousviz.plugin_loader"]
    assert len(records) == 1 and records[0].levelno == logging.WARNING
    assert records[0].detail == {
        "event": "sdk_requires_newer_core", "sdk_version": "1.4.0",
        "requires_core": ">=1.3.0", "core_version": "1.1.0",
    }

    # A later load on a core that is new enough clears it.
    assert sdk_compat.check_at_plugin_load(core_version="1.3.0", log=log) is None
    assert sdk_compat.CORE_PROBLEM is None


def test_the_check_never_raises(monkeypatch):
    class Broken:
        __version__ = "1.4.0"

        @property
        def REQUIRES_CORE(self):
            raise RuntimeError("boom")

    monkeypatch.setitem(sys.modules, "nousviz_sdk", Broken())
    assert sdk_compat.check_at_plugin_load(core_version="1.1.0") is None
    assert sdk_compat.CORE_PROBLEM is None

    monkeypatch.setitem(sys.modules, "nousviz_sdk", None)   # import fails
    assert sdk_compat.check_at_plugin_load(core_version="1.1.0") is None


def test_plugins_still_load_when_core_is_older(monkeypatch, tmp_path, caplog):
    """The acceptance criterion: a clear message, not a crash, and the
    plugin's routes are registered."""
    from fastapi import FastAPI

    from apps.api.src import plugin_loader

    plugin = tmp_path / "hello-plugin"
    (plugin / "api").mkdir(parents=True)
    (plugin / "plugin.yaml").write_text("name: hello-plugin\nversion: 0.1.0\n")
    (plugin / "api" / "routes.py").write_text(
        "from fastapi import APIRouter\n"
        "router = APIRouter(prefix='/api/plugins/hello-plugin')\n"
        "@router.get('/ping')\n"
        "def ping():\n"
        "    return {'ok': True}\n"
    )
    monkeypatch.setattr(plugin_loader, "discover_plugins", lambda: [
        {"slug": "hello-plugin", "routes_file": plugin / "api" / "routes.py", "dir": plugin}])
    monkeypatch.setattr(plugin_loader, "_verify_plugin_integrity", lambda slug, d: True)
    monkeypatch.setattr(sdk_compat, "installed_core_version", lambda: "1.1.0")
    real_sdk = sys.modules.get("nousviz_sdk") or __import__("nousviz_sdk")
    monkeypatch.setattr(real_sdk, "REQUIRES_CORE", ">=99.0.0")

    app = FastAPI()
    with caplog.at_level(logging.WARNING):
        loaded = plugin_loader.load_plugin_routes(app)

    assert "hello-plugin" in loaded
    from fastapi.testclient import TestClient
    assert TestClient(app).get("/api/plugins/hello-plugin/ping").json() == {"ok": True}
    assert plugin_loader.LOAD_STATUS["hello-plugin"]["routes_registered"] is True
    warnings = [r.getMessage() for r in caplog.records if "needs NousViz >=99.0.0" in r.getMessage()]
    assert len(warnings) == 1 and "this is NousViz 1.1.0" in warnings[0]
    assert sdk_compat.CORE_PROBLEM == warnings[0]


# ── scripts/ci/sdk_release.py ────────────────────────────────────────


def _sdk_tree(tmp_path, pyproject="1.2.0", init="1.2.0", changelog=None):
    root = tmp_path / "sdk"
    (root / "nousviz_sdk").mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["setuptools>=68"]\n\n'
        f'[project]\nname = "nousviz-sdk"\nversion = "{pyproject}"\n\n'
        '[tool.other]\nversion = "0.0.1"\n')
    (root / "nousviz_sdk" / "__init__.py").write_text(
        f'"""doc"""\n# __version__ = "0.0.0" in a comment\n__version__ = "{init}"\n')
    (root / "CHANGELOG.md").write_text(changelog if changelog is not None else (
        "# Changelog\n\n## [Unreleased]\n\n## [1.2.0] — 2026-11-30\n\n### Added\n\n- A thing.\n\n"
        "## [1.0.0] — 2026-05-18\n\nFirst release.\n"))
    return root


def test_this_checkout_can_be_released_as_its_own_version():
    version = sdk_release.pyproject_version()
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert sdk_release.version_problems(version) == []
    assert sdk_release.changelog_section(version), (
        f"sdk/CHANGELOG.md needs a '## [{version}]' section before sdk-v{version} is tagged")


def test_version_check_passes_when_all_three_agree(tmp_path):
    assert sdk_release.version_problems("1.2.0", _sdk_tree(tmp_path)) == []


def test_version_check_names_the_file_that_disagrees(tmp_path):
    problems = sdk_release.version_problems("1.3.0", _sdk_tree(tmp_path, pyproject="1.3.0", init="1.2.0"))
    assert problems == ["nousviz_sdk.__version__ says 1.2.0, the tag says 1.3.0"]
    problems = sdk_release.version_problems("1.3.0", _sdk_tree(tmp_path / "b"))
    assert len(problems) == 2 and "sdk/pyproject.toml says 1.2.0" in problems[0]


@pytest.mark.parametrize("tag_version", ["1.2", "1.2.0-rc1", "v1.2.0", "latest", ""])
def test_version_check_refuses_a_tag_that_is_not_x_y_z(tmp_path, tag_version):
    problems = sdk_release.version_problems(tag_version, _sdk_tree(tmp_path))
    assert any("is not X.Y.Z" in p for p in problems)


def test_changelog_section_is_that_version_only(tmp_path):
    body = sdk_release.changelog_section("1.2.0", _sdk_tree(tmp_path))
    assert body == "### Added\n\n- A thing."
    assert sdk_release.changelog_section("1.0.0", _sdk_tree(tmp_path / "b")) == "First release."
    assert sdk_release.changelog_section("1.3.0", _sdk_tree(tmp_path / "c")) == ""
    assert sdk_release.changelog_section("Unreleased", _sdk_tree(tmp_path / "d")) == ""


def test_the_script_exits_non_zero_before_a_bad_release():
    script = str(REPO_ROOT / "scripts" / "ci" / "sdk_release.py")
    good = sdk_release.pyproject_version()
    run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True, text=True)  # noqa: E731
    assert run("check-version", good).returncode == 0
    bad = run("check-version", "0.0.1")
    assert bad.returncode == 1 and "::error::" in bad.stderr and "the tag says 0.0.1" in bad.stderr
    assert run("changelog", good).returncode == 0
    missing = run("changelog", "0.0.1")
    assert missing.returncode == 1 and missing.stdout == ""
    assert run().returncode == 2 and run("publish", good).returncode == 2


# ── .github/workflows/release.yml ────────────────────────────────────


def _workflow():
    doc = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "release.yml").read_text())
    return doc.get("on", doc.get(True)), doc["jobs"]


def _flat(text) -> str:
    return " ".join(str(text or "").split())


def test_release_runs_for_core_tags_and_sdk_tags():
    on, jobs = _workflow()
    assert on["push"]["tags"] == ["v*", "sdk-v*"]
    assert "workflow_dispatch" in on
    assert set(jobs) == {"build", "python-dists", "publish-sdk", "publish-client",
                         "sdk-release", "publish-npm"}


def test_an_sdk_tag_runs_no_core_release_and_no_client_publish():
    _, jobs = _workflow()
    # The core tarball and GitHub release: core tags only.
    assert "startsWith(github.ref_name, 'v')" in _flat(jobs["build"]["if"])
    # startsWith('v') is false for "sdk-v1.2.0".
    assert "startsWith(github.ref_name, 'v')" in _flat(jobs["publish-client"]["if"])
    assert jobs["publish-npm"]["needs"] == "build"      # skipped with it
    assert "startsWith(github.ref_name, 'sdk-v')" in _flat(jobs["sdk-release"]["if"])
    # Jobs downstream of the skipped `build` must not use the default
    # condition, or they would be skipped with it.
    for name in ("publish-sdk", "sdk-release"):
        assert "!cancelled()" in _flat(jobs[name]["if"])
    assert "needs.build.result == 'skipped' && startsWith(github.ref_name, 'sdk-v')" in _flat(
        jobs["publish-sdk"]["if"])


def test_a_manual_run_publishes_nothing():
    _, jobs = _workflow()
    for name in ("build", "publish-sdk", "publish-client", "sdk-release"):
        assert "github.event_name == 'push'" in _flat(jobs[name]["if"]), name
    assert "if" not in jobs["python-dists"]


def test_pypi_uses_trusted_publishing_with_no_token():
    text = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "PYPI_API_TOKEN" not in code and "TWINE_PASSWORD" not in code
    assert "twine upload" not in code
    _, jobs = _workflow()
    for name, project in (("publish-sdk", "nousviz-sdk"), ("publish-client", "nousviz-client")):
        job = jobs[name]
        assert job["environment"] == {"name": "pypi", "url": f"https://pypi.org/p/{project}"}
        assert job["permissions"] == {"id-token": "write"}
        publish = [s for s in job["steps"] if "pypa/gh-action-pypi-publish" in str(s.get("uses"))]
        assert len(publish) == 1, "one upload per job"
        # Built elsewhere: the job that holds the PyPI identity runs no build.
        assert not any("run" in s for s in job["steps"])
    assert jobs["publish-client"]["steps"][-1]["with"]["skip-existing"] is True
    # Core tag: skip an SDK version PyPI already has. SDK tag: it must be new.
    assert _flat(jobs["publish-sdk"]["steps"][-1]["with"]["skip-existing"]) == \
        "${{ startsWith(github.ref_name, 'v') }}"


def test_the_sdk_release_is_checked_first_and_is_not_marked_latest():
    _, jobs = _workflow()
    steps = jobs["python-dists"]["steps"]
    check = next(i for i, s in enumerate(steps) if "sdk_release.py check-version" in str(s.get("run")))
    build = next(i for i, s in enumerate(steps) if str(s.get("run", "")).strip() == "python -m build")
    assert check < build
    assert "sdk_release.py changelog" in steps[check]["run"]
    release = jobs["sdk-release"]["steps"][-1]
    assert release["uses"].startswith("softprops/action-gh-release@")
    assert release["with"]["make_latest"] == "false"
    assert release["with"]["body_path"] == "sdk-release-notes/notes.md"
    assert jobs["sdk-release"]["needs"] == "publish-sdk"


# ── Core's own update checks ignore sdk-v* tags ──────────────────────


def test_update_check_reads_core_tags_only():
    from apps.api.src.routes.health import _latest_core_tag

    assert _latest_core_tag(["sdk-v1.3.0", "v1.2.0", "v1.1.0"]) == "v1.2.0"
    assert _latest_core_tag(["v1.2.0", "sdk-v9.9.9"]) == "v1.2.0"
    assert _latest_core_tag(["sdk-v1.3.0"]) is None
    assert _latest_core_tag([]) is None
    assert _latest_core_tag([None, 3, "version-notes", "v1.2.0-rc1"]) == "v1.2.0-rc1"


@pytest.mark.parametrize("script", ["install.sh", "scripts/update.sh"])
def test_install_and_update_pick_the_newest_core_tag(script, tmp_path):
    line = next(ln for ln in (REPO_ROOT / script).read_text().splitlines()
                if "git tag" in ln and "head -1" in ln)
    command = line.split("$(", 1)[1].rsplit(")", 1)[0]
    assert "-l 'v[0-9]*'" in command

    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run([*git, "-C", str(tmp_path), "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    for tag in ("v1.1.0", "v1.2.0", "v1.10.0", "sdk-v1.2.0", "sdk-v9.9.9", "vendor-drop"):
        subprocess.run(["git", "-C", str(tmp_path), "tag", tag], check=True)
    out = subprocess.run(["bash", "-c", command], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "v1.10.0"
