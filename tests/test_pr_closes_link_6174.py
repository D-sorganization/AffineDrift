"""Failing-first TDD & DbC test suite for D-sorganization/AffineDrift#6174."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

from scripts.check_pr_closes_link import main as cli_main
from src.tools.pr_closes_link_check import (
    MAX_PAYLOAD_BYTES,
    ClosesLinkContractError,
    ClosesLinkRequest,
    ClosesLinkVerdict,
    evaluate_pr_closes_link,
    evaluate_pr_event_payload,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _eval(
    pr_number: object,
    title: object,
    body: object,
    head_ref: object,
    labels: object = (),
    author: str = "",
    event_name: str = "pull_request",
) -> ClosesLinkVerdict:
    """Build the single request object (DbC: >4 inputs travel as one record)."""
    request = ClosesLinkRequest(
        pr_number=pr_number,  # type: ignore[arg-type]
        title=title,  # type: ignore[arg-type]
        body=body,  # type: ignore[arg-type]
        head_ref=head_ref,  # type: ignore[arg-type]
        labels=labels,  # type: ignore[arg-type]
        author=author,
        event_name=event_name,
    )
    return evaluate_pr_closes_link(request)


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


@pytest.mark.parametrize(
    ("title", "head_ref", "body"),
    [
        ("feat: adopt closes gate", "feat/closes-gate-6174", "Résumé — Δv check\n\nCloses #6174\n"),
        ("feat(ci)!: crlf body", "feat/crlf-6174", "Header\r\ncloses: #6174\r\n"),
        ("fix(lint): synonym", "fix/lint-42", "Fixes D-sorganization/AffineDrift#42\r\n"),
        ("FIX: resolve synonym", "fix/resolve-7", "Resolves #7"),
    ],
)
def test_valid_feat_fix_unicode_and_crlf_pass(title: str, head_ref: str, body: str) -> None:
    v = _eval(pr_number=6180, title=title, body=body, head_ref=head_ref)
    _check(v.passed is True and v.exempt is False and v.waived is False, f"Unexpected verdict: {v}")
    _check(len(v.closing_refs) == 1, f"Expected 1 closing ref, got {v.closing_refs}")


def test_exemptions_waiver_merge_group_and_500_line_advisory() -> None:
    v_chore = _eval(12, "chore(deps): sync", "", "chore/sync-pins")
    _check(v_chore.passed is True and v_chore.exempt is True, f"Exempt chore failed: {v_chore}")

    v_bot = _eval(13, "feat(deps): bump", "", "dependabot/pip/pyyaml", author="dependabot[bot]")
    _check(v_bot.passed is True and v_bot.exempt is True, f"Bot exemption failed: {v_bot}")

    v_mg = _eval(14, "feat: queued", "", "gh-readonly-queue/main/pr-14", event_name="merge_group")
    _check(
        v_mg.passed is True and v_mg.skipped_event is True, f"merge_group must no-op pass: {v_mg}"
    )

    v_refs_fail = _eval(15, "feat: epic slice", "Refs #6174", "feat/slice-1")
    _check(
        v_refs_fail.passed is False and v_refs_fail.reason == "REFS_WITHOUT_WAIVER",
        f"Must fail: {v_refs_fail}",
    )

    v_waived = _eval(
        15, "feat: epic slice", "Refs #6174", "feat/slice-1", labels=("closes-waiver",)
    )
    _check(
        v_waived.passed is True and v_waived.waived is True, f"Waived Refs must pass: {v_waived}"
    )

    long_body = "\r\n".join(["line"] * 500 + ["Closes #6174"])
    v_adv = _eval(16, "fix: long body", long_body, "fix/long-body")
    _check(
        v_adv.passed is True and v_adv.body_line_count == 501 and len(v_adv.advisory_warnings) == 1,
        f"{v_adv}",
    )


@pytest.mark.parametrize(
    ("title", "head_ref", "body", "expected_reason"),
    [
        ("feat: html comment", "feat/c1", "<!-- Closes #6174 -->", "MISSING_CLOSES_LINK"),
        ("feat: unclosed comment", "feat/c2", "Text\n<!-- Closes #6174", "MISSING_CLOSES_LINK"),
        (
            "feat: fenced backticks",
            "feat/c3",
            "```markdown\nCloses #6174\n```",
            "MISSING_CLOSES_LINK",
        ),
        ("fix: fenced tildes", "fix/c4", "~~~\nFixes #6174\n~~~", "MISSING_CLOSES_LINK"),
        ("fix: inline code", "fix/c5", "Template example: `Closes #6174`.", "MISSING_CLOSES_LINK"),
        ("feat: zero issue", "feat/m1", "Closes #0", "MISSING_CLOSES_LINK"),
        ("feat: leading zero", "feat/m2", "Closes #06174", "MISSING_CLOSES_LINK"),
        ("feat: negative issue", "feat/m3", "Closes #-6174", "MISSING_CLOSES_LINK"),
        ("feat: trailing alpha", "feat/m4", "Closes #6174abc", "MISSING_CLOSES_LINK"),
        ("feat: overflow issue digits", "feat/m5", "Closes #9999999999", "MISSING_CLOSES_LINK"),
        ("feat: foreign org", "feat/x1", "Closes evil-org/AffineDrift#6174", "CROSS_REPO_MISMATCH"),
        ("feat: word prefix spoof", "feat/s1", "NotCloses #6174", "MISSING_CLOSES_LINK"),
        ("feat: zwsp spoof", "feat/s2", "Closes\u200b #6174", "MISSING_CLOSES_LINK"),
        ("feat: cyrillic homoglyph", "feat/s3", "\u0421loses #6174", "MISSING_CLOSES_LINK"),
        ("feat: empty body", "feat/e1", "", "MISSING_CLOSES_LINK"),
        ("fix: crlf whitespace body", "fix/e2", "  \r\n\t\r\n ", "MISSING_CLOSES_LINK"),
    ],
)
def test_forged_records_bypasses_and_empty_bodies_fail_closed(
    title: str, head_ref: str, body: str, expected_reason: str
) -> None:
    v = _eval(pr_number=99, title=title, body=body, head_ref=head_ref)
    _check(v.passed is False, f"Bypass unexpectedly passed: {v}")
    _check(v.reason == expected_reason, f"Expected {expected_reason}, got {v.reason}")
    _check(v.closing_refs == (), f"Fabricated closing refs: {v.closing_refs}")


@pytest.mark.parametrize(
    ("pr_number", "title", "body", "head_ref", "labels"),
    [
        (True, "feat: bool pr", "Closes #1", "feat/a", ()),
        (False, "feat: bool pr", "Closes #1", "feat/a", ()),
        (0, "feat: zero pr", "Closes #1", "feat/a", ()),
        (-5, "feat: neg pr", "Closes #1", "feat/a", ()),
        ("6174", "feat: str pr", "Closes #1", "feat/a", ()),
        (1, None, "Closes #1", "feat/a", ()),
        (1, "   ", "Closes #1", "feat/a", ()),
        (1, "feat: null body", None, "feat/a", ()),
        (1, "feat: int body", 6174, "feat/a", ()),
        (1, "feat: bytes body", b"Closes #1", "feat/a", ()),
        (1, "feat: nul byte", "Closes #1\x00", "feat/a", ()),
        (1, "feat: bad ref", "Closes #1", None, ()),
        (1, "feat: str labels", "Closes #1", "feat/a", "closes-waiver"),
        (1, "feat: bool label item", "Closes #1", "feat/a", [True]),
    ],
)
def test_dbc_rejects_bool_int_none_and_non_string_inputs(
    pr_number: object, title: object, body: object, head_ref: object, labels: object
) -> None:
    with pytest.raises(ClosesLinkContractError):
        _eval(pr_number, title, body, head_ref, labels=labels)


def test_deeply_nested_and_cyclic_json_payloads_fail_closed() -> None:
    deep_json = '{"a":' * 64 + "1" + "}" * 64
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(deep_json, target_repo="D-sorganization/AffineDrift")

    cyclic: dict[str, object] = {
        "pull_request": {"number": 1, "title": "feat: x", "body": "Closes #1"}
    }
    cyclic["self"] = cyclic
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(cyclic, target_repo="D-sorganization/AffineDrift")


def test_issue_6174_alignment_exempt_org_qualified_and_branch_neutral() -> None:
    """Branch alignment is not in #6174; exempt titles always pass; org targets count."""
    v_exempt = _eval(21, "chore: x", "", "feat/x")
    _check(v_exempt.passed is True and v_exempt.exempt is True, f"{v_exempt}")
    v_branch = _eval(22, "feat: x", "Closes #1", "claude/x")
    _check(v_branch.passed is True and v_branch.reason == "CLOSING_LINK_PRESENT", f"{v_branch}")
    v_org = _eval(23, "fix: y", "Fixes D-sorganization/OtherRepo#6174", "feat/y")
    _check(v_org.passed is True and v_org.reason == "CLOSING_LINK_PRESENT", f"{v_org}")
    v_mixed = _eval(24, "feat: z", "Closes evil-org/AffineDrift#9\nCloses #1", "feat/z")
    _check(v_mixed.passed is True, f"valid link must win over foreign tally: {v_mixed}")
    v_foreign = _eval(25, "feat: z", "Closes evil-org/AffineDrift#9", "feat/z")
    _check(v_foreign.passed is False and v_foreign.reason == "CROSS_REPO_MISMATCH", f"{v_foreign}")


def test_runtime_modules_contain_zero_assert_and_zero_print() -> None:
    for rel in ("src/tools/pr_closes_link_check.py", "scripts/check_pr_closes_link.py"):
        path = REPO_ROOT / rel
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            _check(
                not isinstance(node, ast.Assert),
                f"Forbidden assert in {rel}:{getattr(node, 'lineno', '?')}",
            )
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                _check(node.func.id != "print", f"Forbidden print() in {rel}:{node.lineno}")


@pytest.mark.parametrize(
    ("body", "refs"),
    [
        ("Closes #1, #2 and #3", (1, 2, 3)),
        ("Closes : #1", (1,)),
        ("Closes #0, #2", ()),
    ],
)
def test_closing_refs_follow_the_shared_grammar(body: str, refs: tuple[int, ...]) -> None:
    v = _eval(30, "feat: x", body, "feat/x")
    _check(v.closing_refs == refs, f"Expected {refs}, got {v.closing_refs}")


@pytest.mark.parametrize(
    "content",
    [
        None,
        b"\xff\xfe",
        b"NaN",
        b"{}",
        json.dumps(
            {"pull_request": {"number": 1, "title": "feat: x", "head": {"ref": "feat/x"}}}
        ).encode(),
    ],
)
def test_cli_report_only_never_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | None
) -> None:
    event = tmp_path / "event.json"
    if content is not None:
        event.write_bytes(content)
    args = ["--event-path", str(event)]
    _check(cli_main([*args, "--report-only"]) == 0, "report-only must exit 0")
    output = capsys.readouterr()
    _check("::warning" in output.err, f"Missing warning: {output.err}")
    _check(str(tmp_path) not in output.out, "event path leaked into the record")
    _check(cli_main([*args, "--enforce"]) in {1, 2}, "enforce must still fail")


def _pr_event(**overrides: object) -> dict[str, object]:
    """Build a minimal pull_request event mapping for DbC payload tests."""
    pr: dict[str, object] = {
        "number": 6174,
        "title": "feat: harden event payload contract",
        "body": "Closes #6174",
        "head": {"ref": "feat/affinedrift-6174-live"},
        "user": {"login": "octocat"},
        "labels": [],
    }
    pr.update(overrides)
    return {"pull_request": pr}


@pytest.mark.parametrize(
    "bad_labels",
    [
        "closes-waiver",
        "",
        b"closes-waiver",
        True,
        123,
        {"name": "closes-waiver"},
        None,
    ],
)
def test_event_payload_rejects_string_labels_waiver_bypass(bad_labels: object) -> None:
    """Non-sequence labels (especially str 'closes-waiver') must fail closed."""
    payload = _pr_event(body="Summary only", labels=bad_labels)
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(payload, target_repo="D-sorganization/AffineDrift")


@pytest.mark.parametrize(
    "bad_user",
    [
        {"login": False},
        {"login": 0},
        {"login": []},
        False,
        123,
        "dependabot[bot]",
    ],
)
def test_event_payload_rejects_wrong_type_user_and_falsy_login(bad_user: object) -> None:
    """Wrong-type user or falsy non-string login must raise, never coerce to ''."""
    payload = _pr_event(user=bad_user)
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(payload, target_repo="D-sorganization/AffineDrift")


@pytest.mark.parametrize("null_user", [None, {"login": None}])
def test_event_payload_accepts_null_user_or_null_login(null_user: object) -> None:
    """Absent or null GitHub user/login normalizes cleanly to empty author."""
    verdict = evaluate_pr_event_payload(
        _pr_event(user=null_user), target_repo="D-sorganization/AffineDrift"
    )
    _check(verdict.passed is True and verdict.reason == "CLOSING_LINK_PRESENT", f"{verdict}")


@pytest.mark.parametrize("bad_event", [False, 123, "", "   ", "pull_request\x00"])
def test_event_payload_rejects_invalid_embedded_event_name(bad_event: object) -> None:
    """An embedded event_name present in the payload must be a valid non-empty str."""
    payload = _pr_event()
    payload["event_name"] = bad_event
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(payload, target_repo="D-sorganization/AffineDrift")


@pytest.mark.parametrize("bad_key", [math.nan, math.inf, -math.inf])
def test_event_payload_rejects_non_finite_mapping_keys(bad_key: float) -> None:
    """In-process mappings carrying NaN/Infinity keys must fail closed."""
    payload: dict[object, object] = {
        "pull_request": _pr_event()["pull_request"],
        bad_key: "sentinel",
    }
    with pytest.raises(ClosesLinkContractError):
        evaluate_pr_event_payload(payload, target_repo="D-sorganization/AffineDrift")


def test_cli_bounds_event_file_read_to_payload_cap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI reads at most MAX_PAYLOAD_BYTES + 1 bytes so oversize files hit size cap."""
    oversize = tmp_path / "oversize.json"
    oversize.write_bytes(b"{" + b" " * MAX_PAYLOAD_BYTES + b"\xff\xfe")
    code = cli_main(["--event-path", str(oversize), "--enforce"])
    record = json.loads(capsys.readouterr().out)
    _check(code == 2, f"Expected exit 2, got {code}")
    _check(
        record["error"] == f"event payload exceeds {MAX_PAYLOAD_BYTES} bytes",
        f"Unbounded read hit decode error before size cap: {record}",
    )
