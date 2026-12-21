"""Behavioral tests for the collate-changes tool-cache seed step (#6222).

The seed must never report success on a partially seeded cache: when
``cp -al`` fails mid-way (cross-device layouts link directory skeletons but
cannot link payloads), the step must complete the cache with a real copy,
and if that fails too it must surface a ``::warning::`` instead of leaving
``setup-python`` an empty-looking cache and a green step. Outside the Docker
path the step must not seed anything at all.

The run body is extracted verbatim from the workflow YAML and executed under
bash with a PATH shim for ``cp`` (System32's WSL bash is broken on this
fleet, so an explicit bash is discovered and health-checked first).
"""

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]
ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "collate-changes.yml"
STEP_NAME = "Isolate Python tool cache (prevent shared-cache races)"
PYTHON_REL = Path("Python") / "3.12.8" / "x64" / "bin" / "python3"


def _run_body() -> str:
    data = cast("dict[str, Any]", yaml.safe_load(WORKFLOW.read_text("utf-8")))
    steps = data["jobs"]["collate"]["steps"]
    step = next(step for step in steps if step.get("name") == STEP_NAME)
    return cast("str", step["run"])


def _find_bash() -> str | None:
    for candidate in (
        "/bin/bash",
        r"C:\Program Files\Git\bin\bash.exe",
        shutil.which("bash"),
    ):
        if not candidate:
            continue
        try:
            done = subprocess.run(
                [candidate, "-c", "echo ok"], capture_output=True, text=True, timeout=20
            )
        except OSError:
            continue
        if done.returncode == 0 and "ok" in done.stdout:
            return candidate
    return None


BASH = _find_bash()


@pytest.fixture(name="fixture_dirs")
def fixture_dirs(tmp_path: Path) -> dict[str, Path]:
    """Lay out a persistent tool cache with one pinned interpreter binary."""
    src = tmp_path / "toolcache"
    payload = src / PYTHON_REL
    payload.parent.mkdir(parents=True)
    payload.write_text("#!/bin/sh\necho fake-python\n", encoding="utf-8")
    return {
        "tmp": tmp_path,
        "src": src,
        "dst": tmp_path / "runner-temp" / "hostedtoolcache",
        "env_file": tmp_path / "github_env",
        "dockerenv": tmp_path / "dockerenv",
    }


def _shim_body() -> str:
    """Bash function that intercepts ``cp`` for the seed modes.

    A PATH shim is not portable (Git Bash resolves /usr/bin/cp regardless),
    but a shell function shadows PATH lookup on every host, so the step
    script's ``cp -al``/``cp -a`` calls are simulated deterministically.
    """
    return (
        "cp() {\n"
        '  if [ "$1" = "-al" ]; then\n'
        '    if [ "$SEED_LINK_MODE" = "partial_fail" ]; then\n'
        '      local src="$2" dst="$3"\n'
        '      ( cd "$src" && find . -type d ) | while read -r d; do mkdir -p "$dst/$d"; done\n'
        "      return 1\n"
        "    fi\n"
        '    if [ "$SEED_LINK_MODE" = "ok" ]; then\n'
        '      local src="$2" dst="$3"\n'
        '      ( cd "$src" && find . -type d ) | while read -r d; do mkdir -p "$dst/$d"; done\n'
        '      ( cd "$src" && find . -type f ) | while read -r f; do\n'
        '        if ! ln "$src/$f" "$dst/$f" 2>/dev/null; then command cp "$src/$f" "$dst/$f"; fi\n'
        "      done\n"
        "      return 0\n"
        "    fi\n"
        "    return 1\n"
        "  fi\n"
        '  if [ "$1" = "-a" ] && [ "$SEED_COPY_MODE" = "fail" ]; then\n'
        "    return 1\n"
        "  fi\n"
        '  command cp "$@"\n'
        "}\n"
    )


def _run_step(
    bash: str, dirs: dict[str, Path], link_mode: str, copy_mode: str
) -> subprocess.CompletedProcess[str]:
    body = _run_body().replace("/.dockerenv", dirs["dockerenv"].as_posix())
    script = dirs["tmp"] / "step.sh"
    script.write_text(body, encoding="utf-8", newline="\n")
    wrapper = dirs["tmp"] / "wrapper.sh"
    wrapper.write_text(_shim_body() + f'. "{script.as_posix()}"\n', encoding="utf-8", newline="\n")
    env = {
        "PATH": os.environ["PATH"],
        "SEED_LINK_MODE": link_mode,
        "SEED_COPY_MODE": copy_mode,
        "RUNNER_TEMP": dirs["tmp"].joinpath("runner-temp").as_posix(),
        "RUNNER_TOOL_CACHE": dirs["src"].as_posix(),
        "GITHUB_ENV": dirs["env_file"].as_posix(),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", "C:/Windows"),
        "HOME": os.environ.get("HOME", dirs["tmp"].as_posix()),
        "TMP": os.environ.get("TMP", str(dirs["tmp"])),
    }
    (dirs["tmp"] / "runner-temp").mkdir(exist_ok=True)
    dirs["env_file"].write_text("", encoding="utf-8")
    return subprocess.run(
        [bash, "-eo", "pipefail", wrapper.as_posix()],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


@pytest.mark.skipif(BASH is None, reason="no working bash on this host")
def test_partial_hard_link_seed_is_completed_by_copy_fallback(
    fixture_dirs: dict[str, Path],
) -> None:
    """A cp -al that linked directories but failed on payloads must leave a complete cache."""
    dirs = fixture_dirs
    dirs["dockerenv"].write_text("", encoding="utf-8")
    done = _run_step(cast(str, BASH), dirs, link_mode="partial_fail", copy_mode="ok")
    assert done.returncode == 0, done.stdout + done.stderr
    assert (
        dirs["dst"] / PYTHON_REL
    ).exists(), (
        f"green step masked a partial seed: {sorted(p.as_posix() for p in dirs['dst'].rglob('*'))}"
    )


@pytest.mark.skipif(BASH is None, reason="no working bash on this host")
def test_both_seed_failures_surface_a_warning(fixture_dirs: dict[str, Path]) -> None:
    """When link and copy both fail the step must be loud and leave no stale skeleton."""
    dirs = fixture_dirs
    dirs["dockerenv"].write_text("", encoding="utf-8")
    done = _run_step(cast(str, BASH), dirs, link_mode="partial_fail", copy_mode="fail")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "::warning::" in done.stdout, done.stdout
    assert not (dirs["dst"] / PYTHON_REL).exists()
    leftovers = [p for p in dirs["dst"].rglob("*") if p.is_dir() and (p / "bin").exists()]
    assert not leftovers, "partial skeleton survived after both seed paths failed"


@pytest.mark.skipif(BASH is None, reason="no working bash on this host")
def test_non_docker_runners_are_not_seeded(fixture_dirs: dict[str, Path]) -> None:
    """Without /.dockerenv the step must not build a tree the redirect never reads."""
    dirs = fixture_dirs
    assert not dirs["dockerenv"].exists()
    done = _run_step(cast(str, BASH), dirs, link_mode="ok", copy_mode="ok")
    assert done.returncode == 0, done.stdout + done.stderr
    assert not dirs["dst"].exists() or not list(
        dirs["dst"].iterdir()
    ), "seed ran outside the Docker branch: dead work on non-Docker runners"
    assert dirs["env_file"].read_text(encoding="utf-8") == ""


@pytest.mark.skipif(BASH is None, reason="no working bash on this host")
def test_missing_source_surfaces_a_warning(fixture_dirs: dict[str, Path]) -> None:
    """A missing persistent cache must be loud, never a silent green seed."""
    dirs = fixture_dirs
    dirs["dockerenv"].write_text("", encoding="utf-8")
    shutil.rmtree(dirs["src"])
    done = _run_step(cast(str, BASH), dirs, link_mode="ok", copy_mode="ok")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "::warning::" in done.stdout, f"missing source seeded silently: {done.stdout!r}"
    assert not list(dirs["dst"].rglob("*")), "payload appeared from a source that does not exist"


@pytest.mark.skipif(BASH is None, reason="no working bash on this host")
def test_docker_run_redirects_to_seeded_cache(fixture_dirs: dict[str, Path]) -> None:
    """The Docker path must end with a complete redirected cache (linked or copied)."""
    dirs = fixture_dirs
    dirs["dockerenv"].write_text("", encoding="utf-8")
    done = _run_step(cast(str, BASH), dirs, link_mode="ok", copy_mode="ok")
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"RUNNER_TOOL_CACHE={dirs['dst'].as_posix()}" in dirs["env_file"].read_text("utf-8")
    assert (dirs["dst"] / PYTHON_REL).exists()
    if platform.system() == "Linux":
        assert dirs["dst"].joinpath(PYTHON_REL).stat().st_nlink == 2
