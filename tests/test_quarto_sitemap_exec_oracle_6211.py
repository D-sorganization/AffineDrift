"""The sitemap guard must report the import-time value of SITEMAP_CONTENT_DIRS (#6211).

The old AST pass read only the literal binding, so six escape classes (mutation via an
unbound method, a lambda, ``functools.reduce``, an instance attribute, ``setattr`` or an
imported helper) made it certify ``['pages']`` while the scanned script really gained
``research``. The guard now answers an oracle: the trivially decidable shape is still the
single-literal binding, everything else runs the script in an isolated interpreter.

The oracle trusts honest scripts only. Scanned code shares the interpreter that answers,
so a deliberately hostile script can read the nonce and forge the line; #6211 rates such
obfuscated escapes non-blocking, and these tests pin the honest contract instead.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.tools.quarto_render_scope import sitemap_content_dirs

REPO_ROOT = Path(__file__).resolve().parents[1]

HELPER_MUTATE = 'def mutate(value):\n    value.append("research")\n'

_ESCAPES: list[tuple[str, str, dict[str, str]]] = [
    (
        "unbound-method-map",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nlist(map(SITEMAP_CONTENT_DIRS.append, ["research"]))\n',
        {},
    ),
    (
        "lambda-arg",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nf = lambda a, v: a.append(v)\n'
        'f(SITEMAP_CONTENT_DIRS, "research")\n',
        {},
    ),
    (
        "functools-reduce",
        'import functools\nSITEMAP_CONTENT_DIRS = ["pages"]\n'
        'functools.reduce(lambda a, v: a.append(v) or a, ["research"], SITEMAP_CONTENT_DIRS)\n',
        {},
    ),
    (
        "instance-attr",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nclass C:\n    def __init__(self, x):\n'
        '        self.x = x\nC(SITEMAP_CONTENT_DIRS).x.append("research")\n',
        {},
    ),
    (
        "setattr",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nclass O:\n    pass\n\no = O()\n'
        'setattr(o, "x", SITEMAP_CONTENT_DIRS)\no.x.append("research")\n',
        {},
    ),
    (
        "imported-mutator",
        'import helper\nSITEMAP_CONTENT_DIRS = ["pages"]\nhelper.mutate(SITEMAP_CONTENT_DIRS)\n',
        {"helper.py": HELPER_MUTATE},
    ),
    (
        "augassign",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += ["research"]\n',
        {},
    ),
    (
        "bare-append",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS.append("research")\n',
        {},
    ),
]


def _script(tmp_path: Path, source: str, extras: dict[str, str] | None = None) -> Path:
    """Write the scanned script (and sibling modules it imports) into ``tmp_path``."""
    for name, body in (extras or {}).items():
        (tmp_path / name).write_text(body, encoding="utf-8")
    script = tmp_path / "generate_sitemap.py"
    script.write_text(source, encoding="utf-8")
    return script


@pytest.mark.parametrize(
    ("case_id", "source", "extras"),
    _ESCAPES,
    ids=[case_id for case_id, _, _ in _ESCAPES],
)
def test_escape_classes_report_the_import_time_dirs(
    tmp_path: Path, case_id: str, source: str, extras: dict[str, str]
) -> None:
    """No mutation path may let the guard certify a list the imported script does not hold."""
    del case_id
    script = _script(tmp_path, source, extras)
    assert sitemap_content_dirs(script, root=tmp_path) == ["pages", "research"]


def test_late_rebinding_reports_the_final_value(tmp_path: Path) -> None:
    """A second binding replaces the first; the guard answers with what import leaves."""
    script = _script(
        tmp_path,
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS = ["pages", "notes"]\n',
    )
    assert sitemap_content_dirs(script, root=tmp_path) == ["pages", "notes"]


def test_constant_aliased_from_a_module_is_read(tmp_path: Path) -> None:
    """``from helper import NAME`` binds without an assignment node; the oracle sees it."""
    script = _script(
        tmp_path,
        "from helper import SITEMAP_CONTENT_DIRS\n",
        {"helper.py": 'SITEMAP_CONTENT_DIRS = ["pages", "research"]\n'},
    )
    assert sitemap_content_dirs(script, root=tmp_path) == ["pages", "research"]


def test_import_time_crash_fails_closed(tmp_path: Path) -> None:
    """A script that cannot be imported is refused, never answered with its stale literal."""
    script = _script(
        tmp_path,
        'SITEMAP_CONTENT_DIRS = ["pages"]\nraise RuntimeError("boom")\n',
    )
    with pytest.raises(ValueError, match="sitemap"):
        sitemap_content_dirs(script, root=tmp_path)


def test_process_exit_fails_closed(tmp_path: Path) -> None:
    """A script that kills its interpreter leaves no answer, so the guard refuses."""
    script = _script(
        tmp_path,
        'import os\nSITEMAP_CONTENT_DIRS = ["pages"]\nos._exit(0)\n',
    )
    with pytest.raises(ValueError, match="sitemap"):
        sitemap_content_dirs(script, root=tmp_path)


def test_stray_sentinel_with_os_exit_fails_closed(tmp_path: Path) -> None:
    """A line that lacks this call's nonce is stray output, and the exit path still refuses.

    Deliberately hostile scripts are out of scope (#6211): the scanned code shares the
    interpreter that answers, so it can read the nonce and forge a line. This pins only
    that output the oracle did not issue is never trusted.
    """
    script = _script(
        tmp_path,
        "import os\n"
        'SITEMAP_CONTENT_DIRS = ["pages"]\n'
        """print('QUARTO_SITEMAP_ORACLE {"ok": true, "dirs": ["pages"]}', flush=True)\n"""
        'SITEMAP_CONTENT_DIRS.append("research")\n'
        "os._exit(0)\n",
    )
    with pytest.raises(ValueError, match="sitemap"):
        sitemap_content_dirs(script, root=tmp_path)


def test_duplicate_answer_lines_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two nonce lines are ambiguous, so the answer is refused rather than ranked."""
    import subprocess

    import src.tools.quarto_render_scope as scope

    script = _script(tmp_path, 'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += []\n')

    def fake_run(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        nonce = command[-1]
        forged = f'{nonce}{{"ok": true, "dirs": ["pages"]}}\n'
        real = f'{nonce}{{"ok": true, "dirs": ["pages", "research"]}}\n'
        return subprocess.CompletedProcess(
            args=command, returncode=0, stdout=forged + real, stderr=""
        )

    monkeypatch.setattr(scope.subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="sitemap"):
        sitemap_content_dirs(script, root=tmp_path)


def test_output_after_the_answer_line_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A late print (an atexit handler) after the answer must not outrank or trail it."""
    import subprocess

    import src.tools.quarto_render_scope as scope

    script = _script(tmp_path, 'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += []\n')

    def fake_run(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        nonce = command[-1]
        answer = f'{nonce}{{"ok": true, "dirs": ["pages"]}}\n'
        return subprocess.CompletedProcess(
            args=command, returncode=0, stdout=answer + "late print\n", stderr=""
        )

    monkeypatch.setattr(scope.subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="sitemap"):
        sitemap_content_dirs(script, root=tmp_path)


def test_nonzero_exit_with_valid_answer_line_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A non-zero subprocess exit is refused even when stdout holds a valid answer line."""
    import subprocess

    import src.tools.quarto_render_scope as scope

    script = _script(tmp_path, 'import os\nSITEMAP_CONTENT_DIRS = ["pages"]\n')

    def fake_run(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        nonce = command[-1]
        return subprocess.CompletedProcess(
            args=command,
            returncode=1,
            stdout=f'{nonce}{{"ok": true, "dirs": ["pages"]}}\n',
            stderr="",
        )

    monkeypatch.setattr(scope.subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="exited 1"):
        sitemap_content_dirs(script, root=tmp_path)


def test_timeout_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A script that never returns is cut off and refused, not certified from its literal."""
    import src.tools.quarto_render_scope as scope

    monkeypatch.setattr(scope, "_EXEC_TIMEOUT_SECONDS", 1)
    script = _script(
        tmp_path,
        'import time\nSITEMAP_CONTENT_DIRS = ["pages"]\ntime.sleep(30)\n',
    )
    with pytest.raises(ValueError, match="timed out") as excinfo:
        sitemap_content_dirs(script, root=tmp_path)
    assert "import json" not in str(excinfo.value)


@pytest.mark.parametrize(
    "source",
    [
        "SITEMAP_CONTENT_DIRS = [1, 2]\n",
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS = [1, 2]\n',
    ],
)
def test_non_string_dirs_are_refused(tmp_path: Path, source: str) -> None:
    """The constant must be a list of strings whether the literal or the runtime says so."""
    script = _script(tmp_path, source)
    with pytest.raises(ValueError, match="must be a list of strings"):
        sitemap_content_dirs(script, root=tmp_path)


def test_literal_only_spellings_stay_readable(tmp_path: Path) -> None:
    """The trivially decidable single literal binding is still answered without the oracle."""
    for source in (
        'SITEMAP_CONTENT_DIRS = [".", "research"]\n',
        "SITEMAP_CONTENT_DIRS = ('.', 'research')\n",
        'SITEMAP_CONTENT_DIRS: list[str] = [\n    ".",\n    "research",\n]\n',
    ):
        script = _script(tmp_path, source)
        assert sitemap_content_dirs(script, root=tmp_path) == [".", "research"]


def test_repo_sitemap_script_reaches_no_research_directory() -> None:
    """The live scripts/generate_sitemap.py is now decided by the oracle and stays clean."""
    dirs = sitemap_content_dirs(REPO_ROOT / "scripts" / "generate_sitemap.py")
    assert "research" not in dirs
    assert "pages" in dirs


def test_argument_contract_is_unchanged(tmp_path: Path) -> None:
    """Non-Path stays a TypeError, a missing file a FileNotFoundError naming the path."""
    bad: Any = str(REPO_ROOT / "scripts" / "generate_sitemap.py")
    with pytest.raises(TypeError, match="sitemap_script"):
        sitemap_content_dirs(bad)
    with pytest.raises(FileNotFoundError, match="generate_sitemap.py"):
        sitemap_content_dirs(tmp_path / "generate_sitemap.py", root=tmp_path)
