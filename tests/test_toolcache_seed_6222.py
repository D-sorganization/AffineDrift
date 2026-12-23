"""Behavioral tests for the collate-changes Python tool-cache seed (#6222).

Each test runs the workflow step's ``run`` body, extracted from the YAML, under
bash. Only ``/.dockerenv`` is redirected to a temporary file. Fault injection
uses shell functions exported to the step, which shadow ``cp`` and ``mv`` in the
seed script too.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

pytestmark = [
    pytest.mark.unit,
    pytest.mark.headless_safe,
    pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux container step"),
]

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "collate-changes.yml"
ENTRY = Path("Python") / "3.12.8" / "x64"
FAKE_PYTHON = "#!/bin/sh\necho 3.12.8\n"
SHEBANG = "#!{}/bin/python3\nimport pip\n"
BLOCKED_PROXY = "http://127.0.0.1:9"


def _steps() -> list[dict[str, Any]]:
    data = cast("dict[str, Any]", yaml.safe_load(WORKFLOW.read_text("utf-8")))
    return cast("list[dict[str, Any]]", data["jobs"]["collate"]["steps"])


def _seed_body() -> str:
    name = "Isolate Python tool cache (prevent shared-cache races)"
    return cast("str", next(s for s in _steps() if s.get("name") == name)["run"])


class Lane:
    """A fake container runner: shared tool cache, job temp dir and env files."""

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.src = tmp / "toolcache"
        self.runner_temp = tmp / "runner-temp"
        self.dst = self.runner_temp / "hostedtoolcache"
        self.env_file = tmp / "github_env"
        self.out_file = tmp / "github_output"
        self.dockerenv = tmp / "dockerenv"
        self.runner_temp.mkdir()
        self.dockerenv.touch()
        entry = self.src / ENTRY
        (entry / "bin").mkdir(parents=True)
        (entry / "lib").mkdir()
        python = entry / "bin" / "python3"
        python.write_text(FAKE_PYTHON, encoding="utf-8")
        python.chmod(0o755)
        (entry / "bin" / "python").symlink_to("python3")
        (entry / "bin" / "pip").write_text(SHEBANG.format(entry), encoding="utf-8")
        (entry / "lib" / "payload.so").write_bytes(b"payload")
        (entry.parent / "x64.complete").touch()

    def run(self, shim: str = "") -> subprocess.CompletedProcess[str]:
        self.env_file.write_text("", encoding="utf-8")
        self.out_file.write_text("", encoding="utf-8")
        step = self.tmp / "step.sh"
        step.write_text(_seed_body().replace("/.dockerenv", str(self.dockerenv)), encoding="utf-8")
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.tmp),
            "RUNNER_TEMP": str(self.runner_temp),
            "RUNNER_TOOL_CACHE": str(self.src),
            "PYTHON_VERSION": "3.12",
            "GITHUB_ENV": str(self.env_file),
            "GITHUB_OUTPUT": str(self.out_file),
        }
        export = "export -f $(compgen -A function)" if shim else ""
        script = f'{shim}\n{export}\nbash -eo pipefail "{step}"\n'
        return subprocess.run(
            ["/bin/bash", "-c", script],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
        )

    def assert_refused(
        self, done: subprocess.CompletedProcess[str], code: int, *needles: str
    ) -> None:
        """The step failed as specified and left nothing setup-python could use."""
        log = done.stdout + done.stderr
        assert done.returncode == code, f"exit {done.returncode}: {log}"
        for needle in needles:
            assert needle in log, log
        assert self.env_file.read_text("utf-8") == "", "cache redirected after a failed seed"
        assert self.out_file.read_text("utf-8") == ""
        assert not list(self.runner_temp.glob("toolcache-stage.*")), "staging left behind"
        if not self.dst.is_symlink() and self.dst != self.src:
            assert not list(self.dst.rglob("*.complete")), "half-published cache visible"


@pytest.fixture(name="lane")
def lane_fixture(tmp_path: Path) -> Lane:
    return Lane(tmp_path)


# cp that drops the payload yet exits 0, as a cross-device link pass does.
PARTIAL_CP = """
cp() {
  command cp "$@" || return
  local last="${!#}"
  echo attempt >> "$HOME/cp-calls"
  if [ "$(wc -l < "$HOME/cp-calls")" -le %d ]; then rm -f "${last%%/}/lib/payload.so"; fi
}
"""


def test_success_publishes_a_private_copy_and_cleans_staging(lane: Lane) -> None:
    done = lane.run()
    assert done.returncode == 0, done.stdout + done.stderr
    published = lane.dst / ENTRY
    assert (published / "bin" / "python3").is_file()
    assert (lane.dst / ENTRY.parent / "x64.complete").is_file()
    assert (published / "lib" / "payload.so").stat().st_nlink == 1, "hard link into shared cache"
    (published / "lib" / "payload.so").write_bytes(b"job wrote this")
    assert (lane.src / ENTRY / "lib" / "payload.so").read_bytes() == b"payload"
    assert (published / "bin" / "pip").read_text("utf-8") == SHEBANG.format(published)
    assert not list(lane.runner_temp.glob("toolcache-stage.*"))
    env = lane.env_file.read_text("utf-8")
    assert f"RUNNER_TOOL_CACHE={lane.dst}\n" in env
    assert f"AGENT_TOOLSDIRECTORY={lane.dst}\n" in env


@pytest.mark.parametrize("alias", ["symlink", "same_path", "nested"])
def test_coincident_source_and_destination_is_refused(lane: Lane, alias: str) -> None:
    if alias == "symlink":
        lane.dst.symlink_to(lane.src)
    elif alias == "same_path":
        shutil.move(lane.src, lane.dst)
        lane.src = lane.dst
    else:
        shutil.move(lane.src, lane.dst / "shared")
        lane.src = lane.dst / "shared"
    done = lane.run()
    assert done.returncode == 7, done.stdout + done.stderr
    assert "coincide" in done.stdout + done.stderr
    assert (lane.src / ENTRY / "lib" / "payload.so").read_bytes() == b"payload", "source damaged"
    assert lane.env_file.read_text("utf-8") == ""


def test_missing_source_is_refused(lane: Lane) -> None:
    shutil.rmtree(lane.src)
    lane.assert_refused(lane.run(), 3, "missing", str(lane.src))


def test_empty_source_is_refused(lane: Lane) -> None:
    shutil.rmtree(lane.src)
    lane.src.mkdir()
    lane.assert_refused(lane.run(), 5, "empty", str(lane.src))


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permission bits")
@pytest.mark.parametrize("locked", ["root", "payload"])
def test_unreadable_source_is_refused(lane: Lane, locked: str) -> None:
    target = lane.src if locked == "root" else lane.src / ENTRY / "lib" / "payload.so"
    target.chmod(0)
    try:
        lane.assert_refused(lane.run(), 4, "unreadable")
    finally:
        target.chmod(0o755)


def test_unlistable_source_is_refused_even_as_root(lane: Lane) -> None:
    shim = 'find() { case "$1" in "$RUNNER_TOOL_CACHE"*) return 1;; esac; command find "$@"; }'
    lane.assert_refused(lane.run(shim), 4, "unreadable")


def test_partial_copy_is_retried_and_completed(lane: Lane) -> None:
    done = lane.run(PARTIAL_CP % 1)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (lane.dst / ENTRY / "lib" / "payload.so").read_bytes() == b"payload"
    assert "attempt 1" in done.stdout + done.stderr
    assert not list(lane.runner_temp.glob("toolcache-stage.*"))


def test_persistently_partial_copy_is_refused(lane: Lane) -> None:
    lane.assert_refused(lane.run(PARTIAL_CP % 9), 8, "partial")


@pytest.mark.parametrize("body", ["exit 1", "echo 3.11.9"], ids=["crashes", "wrong_version"])
def test_broken_interpreter_is_refused(lane: Lane, body: str) -> None:
    (lane.src / ENTRY / "bin" / "python3").write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    lane.assert_refused(lane.run(), 9, "bin/python3")


def test_link_escaping_the_entry_is_refused(lane: Lane) -> None:
    (lane.src / ENTRY / "lib" / "escape").symlink_to(lane.src / ENTRY / "lib" / "payload.so")
    lane.assert_refused(lane.run(), 9, "lib/escape")


def test_failed_publish_leaves_nothing_visible(lane: Lane) -> None:
    lane.assert_refused(lane.run("mv() { return 1; }"), 10, "publish")


def test_occupied_destination_is_refused(lane: Lane) -> None:
    (lane.dst / "stale").mkdir(parents=True)
    lane.assert_refused(lane.run(), 11, "not empty")


def test_missing_marker_stops_without_download_and_names_the_path(lane: Lane) -> None:
    marker = lane.src / ENTRY.parent / "x64.complete"
    marker.unlink()
    lane.assert_refused(lane.run(), 6, str(marker))


def test_marker_lost_in_publish_is_caught_and_named(lane: Lane) -> None:
    shim = 'mv() { command mv "$@" && rm -f "${!#}"/Python/*/x64.complete; }'
    done = lane.run(shim)
    assert done.returncode == 10, done.stdout + done.stderr
    assert str(lane.dst / ENTRY.parent / "x64.complete") in done.stdout + done.stderr
    assert lane.env_file.read_text("utf-8") == ""
    assert not lane.dst.exists()


def test_seeded_lane_runs_setup_python_with_downloads_blocked(lane: Lane) -> None:
    done = lane.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert lane.out_file.read_text("utf-8") == "seeded=true\npython_version=3.12.8\n"
    setup = [s for s in _steps() if str(s.get("uses", "")).startswith("actions/setup-python@")]
    seeded = next(s for s in setup if "== 'true'" in s.get("if", ""))
    assert seeded["env"] == {
        "http_proxy": BLOCKED_PROXY,
        "https_proxy": BLOCKED_PROXY,
        "no_proxy": "none.invalid",
    }
    assert seeded["with"]["python-version"] == "${{ steps.toolcache.outputs.python_version }}"
    assert seeded["with"]["check-latest"] is False
    (unseeded,) = [s for s in setup if s is not seeded]
    assert unseeded["if"] == "steps.toolcache.outputs.seeded != 'true'"


def test_non_container_runner_is_left_alone(lane: Lane) -> None:
    lane.dockerenv.unlink()
    done = lane.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert not lane.dst.exists()
    assert lane.env_file.read_text("utf-8") == lane.out_file.read_text("utf-8") == ""


def test_seed_has_one_canary_consumer() -> None:
    users = [
        p.name
        for p in (ROOT / ".github" / "workflows").glob("*.yml")
        if "seed_python_toolcache.sh" in p.read_text("utf-8")
    ]
    assert users == ["collate-changes.yml"]
