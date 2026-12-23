"""Tests for the datasets catalog generator (WEB-07.7, #4549).

Covers the acceptance criteria from issue #4549: no truncated text, no
third-party thumbnail host, every entry carries licence and access fields,
and AffineDrift's own artefacts are listed with real SHA-256 checksums.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.tools.datasets_catalog import (
    AFFINEDRIFT_REQUIRED_FIELDS,
    THIRD_PARTY_REQUIRED_FIELDS,
    DatasetCatalogError,
    compute_directory_checksums,
    load_catalog,
    render_updated_qmd,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_CATALOG_PATH = REPO_ROOT / "data" / "datasets.yml"
REAL_QMD_PATH = REPO_ROOT / "resources" / "resources-datasets.qmd"


def _write_catalog(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "datasets.yml"
    path.write_text(content, encoding="utf-8")
    return path


def _third_party_yaml(**extra: str) -> str:
    """A minimal single-entry catalog YAML; extra keys are appended to the entry."""
    lines = [
        "third_party:",
        "  - id: sportspose",
        "    name: SportsPose",
        "    description: A dynamic 3D sports pose dataset.",
        "    paper_url: https://arxiv.org/abs/2304.01865",
        "    licence: Unknown",
        "    size: 176,000 poses",
        "    modality: Multi-view video, 3D pose",
        "    access: Project website",
        "    citation: Ingwersen et al.",
    ]
    lines.extend(f"    {key}: {value}" for key, value in extra.items())
    lines.append("affinedrift: []")
    return "\n".join(lines)


def _qmd_page_with_markers(tmp_path: Path) -> Path:
    qmd_path = tmp_path / "page.qmd"
    qmd_path.write_text(
        "before\n"
        "<!-- GENERATED:BEGIN datasets-catalog -->\n"
        "stale content\n"
        "<!-- GENERATED:END datasets-catalog -->\n"
        "after",
        encoding="utf-8",
    )
    return qmd_path


@pytest.mark.unit
def test_load_catalog_reads_optional_audit_note(tmp_path: Path) -> None:
    """An entry may carry an audit_note recording a resource-audit finding."""
    path = _write_catalog(
        tmp_path,
        _third_party_yaml(audit_note="Resource audit found zero golf content."),
    )
    catalog = load_catalog(path)
    assert catalog.third_party[0].audit_note == "Resource audit found zero golf content."


@pytest.mark.unit
def test_load_catalog_audit_note_defaults_to_none(tmp_path: Path) -> None:
    """Entries without an audit_note parse cleanly and carry no note."""
    catalog = load_catalog(_write_catalog(tmp_path, _third_party_yaml()))
    assert catalog.third_party[0].audit_note is None


@pytest.mark.unit
def test_render_third_party_card_includes_audit_note_row(tmp_path: Path) -> None:
    """The rendered card surfaces the audit note as its own definition row."""
    catalog = load_catalog(
        _write_catalog(
            tmp_path,
            _third_party_yaml(audit_note="Resource audit found zero golf content."),
        )
    )

    updated = render_updated_qmd(_qmd_page_with_markers(tmp_path), catalog, tmp_path)

    assert "<dt>Audit Note</dt>" in updated
    assert "Resource audit found zero golf content." in updated


@pytest.mark.unit
def test_render_third_party_card_omits_absent_audit_note(tmp_path: Path) -> None:
    """Cards for entries without an audit note render no Audit Note row."""
    catalog = load_catalog(_write_catalog(tmp_path, _third_party_yaml()))

    updated = render_updated_qmd(_qmd_page_with_markers(tmp_path), catalog, tmp_path)

    assert "<dt>Audit Note</dt>" not in updated


@pytest.mark.unit
def test_load_catalog_rejects_third_party_entry_missing_required_field(tmp_path: Path) -> None:
    """A third-party entry missing a required field fails loudly (DbC boundary check)."""
    path = _write_catalog(
        tmp_path,
        "third_party:\n  - id: golfdb\n    name: GolfDB\n",
    )
    with pytest.raises(DatasetCatalogError) as exc_info:
        load_catalog(path)
    assert "golfdb" in str(exc_info.value)
    for field in THIRD_PARTY_REQUIRED_FIELDS:
        if field not in {"id", "name"}:
            assert field in str(exc_info.value)


@pytest.mark.unit
def test_load_catalog_rejects_affinedrift_entry_missing_required_field(tmp_path: Path) -> None:
    """An AffineDrift artefact entry missing a required field fails loudly."""
    path = _write_catalog(
        tmp_path,
        "affinedrift:\n  - id: ztcf-fixtures\n    name: ZTCF\n",
    )
    with pytest.raises(DatasetCatalogError) as exc_info:
        load_catalog(path)
    assert "ztcf-fixtures" in str(exc_info.value)
    for field in AFFINEDRIFT_REQUIRED_FIELDS:
        if field not in {"id", "name"}:
            assert field in str(exc_info.value)


@pytest.mark.unit
def test_load_catalog_parses_real_data_file() -> None:
    """The committed data/datasets.yml parses into non-empty third-party and affinedrift lists."""
    catalog = load_catalog(REAL_CATALOG_PATH)
    assert len(catalog.third_party) == 10
    assert len(catalog.affinedrift) == 3


@pytest.mark.unit
def test_issue_6272_coit_zenodo_datasets_are_catalogued() -> None:
    """Issue #6272: both vetted Coit Zenodo preview datasets are catalogued accurately."""
    by_id = {entry.id: entry for entry in load_catalog(REAL_CATALOG_PATH).third_party}
    expected = {
        "coit-pga-strokes-gained": (
            "PGA Tour Strokes Gained and Golf Shot Telemetry (30-Day Preview, Nov-Dec 2026)",
            "https://doi.org/10.5281/zenodo.25460732",
            "7 files, 243.7 KB (CSV + Parquet + datapackage.json + CITATION.cff)",
        ),
        "coit-golf-course-layouts": (
            "Golf Course Layouts and Hole-by-Hole Scoring Difficulty (30-Day Preview, Nov-Dec 2026)",
            "https://doi.org/10.5281/zenodo.25460787",
            "7 files, 29.3 KB (CSV + Parquet + datapackage.json + CITATION.cff)",
        ),
    }
    for entry_id, (name, paper_url, size) in expected.items():
        entry = by_id[entry_id]
        assert entry.name == name
        assert entry.paper_url == paper_url
        assert entry.size == size
        assert entry.licence == "CC BY 4.0 (per the Zenodo record)"
        assert entry.repo_url is None
        assert "30-day preview" in entry.description.lower()
        assert "commercial" in entry.access.lower()
        assert "citoapi.com" not in entry.paper_url
        assert "?" not in entry.paper_url  # clean DOI URL, no UTM parameters


@pytest.mark.unit
def test_audit_issue_5997_registers_new_golf_datasets() -> None:
    """The 32-resource audit (#5997) found three golf-bearing resources; all are catalogued."""
    ids = {entry.id for entry in load_catalog(REAL_CATALOG_PATH).third_party}
    assert {"multisensegolf", "cmu-subject-64", "zenodo-putting-gcquad"} <= ids


@pytest.mark.unit
def test_zero_golf_datasets_carry_audit_notes() -> None:
    """#5997: SportsPose and AthletePose3D hold zero golf content and say so on the page."""
    by_id = {entry.id: entry for entry in load_catalog(REAL_CATALOG_PATH).third_party}
    for entry_id in ("sportspose", "athletepose3d"):
        note = by_id[entry_id].audit_note
        assert note is not None, entry_id
        assert "zero golf content" in note.lower(), entry_id


@pytest.mark.unit
def test_audit_notes_end_with_sentence_punctuation() -> None:
    """Audit notes are reader-facing prose and must not be truncated like descriptions."""
    for entry in load_catalog(REAL_CATALOG_PATH).third_party:
        if entry.audit_note:
            assert entry.audit_note.strip().endswith((".", "!", "?")), entry.id


@pytest.mark.unit
def test_compute_directory_checksums_matches_real_sha256(tmp_path: Path) -> None:
    """Checksums are real SHA-256 digests of the actual file bytes, not fabricated."""
    (tmp_path / "a.json").write_bytes(b'{"x": 1}')
    (tmp_path / "b.json").write_bytes(b'{"y": 2}')

    checksums = compute_directory_checksums(tmp_path, ".")

    assert [c.filename for c in checksums] == ["a.json", "b.json"]
    import hashlib

    assert checksums[0].sha256 == hashlib.sha256(b'{"x": 1}').hexdigest()
    assert checksums[1].sha256 == hashlib.sha256(b'{"y": 2}').hexdigest()


@pytest.mark.unit
def test_compute_directory_checksums_raises_for_missing_directory(tmp_path: Path) -> None:
    """A dataset entry pointing at a nonexistent directory fails loudly, not silently."""
    with pytest.raises(DatasetCatalogError, match="not found"):
        compute_directory_checksums(tmp_path, "does-not-exist")


@pytest.mark.unit
def test_compute_directory_checksums_raises_for_empty_directory(tmp_path: Path) -> None:
    """A directory with no JSON files fails loudly rather than rendering an empty table."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    with pytest.raises(DatasetCatalogError, match="no JSON files"):
        compute_directory_checksums(tmp_path, "empty")


@pytest.mark.unit
def test_render_updated_qmd_preserves_content_outside_markers(tmp_path: Path) -> None:
    """Regeneration only touches the marked block; sidebar/script content is untouched."""
    catalog_path = _write_catalog(
        tmp_path,
        "\n".join(
            [
                "third_party:",
                "  - id: golfdb",
                "    name: GolfDB",
                "    description: A golf video database.",
                "    paper_url: https://arxiv.org/abs/1903.06528",
                "    licence: CC BY-NC 4.0",
                "    size: 1400 videos",
                "    modality: Video",
                "    access: Public",
                "    citation: McNally et al.",
                "affinedrift: []",
            ]
        ),
    )
    qmd_path = tmp_path / "page.qmd"
    qmd_path.write_text(
        "before\n"
        "<!-- GENERATED:BEGIN datasets-catalog -->\n"
        "stale content\n"
        "<!-- GENERATED:END datasets-catalog -->\n"
        "after",
        encoding="utf-8",
    )
    catalog = load_catalog(catalog_path)

    updated = render_updated_qmd(qmd_path, catalog, tmp_path)

    assert updated.startswith("before\n<!-- GENERATED:BEGIN datasets-catalog -->")
    assert updated.endswith("<!-- GENERATED:END datasets-catalog -->\nafter")
    assert "stale content" not in updated
    assert "GolfDB" in updated


@pytest.mark.unit
def test_render_updated_qmd_raises_without_markers(tmp_path: Path) -> None:
    """A page missing the generated-block markers fails loudly instead of silently no-op-ing."""
    catalog_path = _write_catalog(tmp_path, "third_party: []\naffinedrift: []\n")
    qmd_path = tmp_path / "page.qmd"
    qmd_path.write_text("no markers here", encoding="utf-8")
    catalog = load_catalog(catalog_path)

    with pytest.raises(DatasetCatalogError, match="no .* block"):
        render_updated_qmd(qmd_path, catalog, tmp_path)


@pytest.mark.unit
def test_render_third_party_entries_have_no_truncated_description() -> None:
    """Every third-party description ends with sentence punctuation, not a mid-word cutoff."""
    catalog = load_catalog(REAL_CATALOG_PATH)
    for entry in catalog.third_party:
        assert entry.description.strip()[-1] in ".!?"
        assert len(entry.description) > 100


@pytest.mark.unit
def test_every_third_party_entry_has_licence_and_access() -> None:
    """Acceptance criterion: every third-party entry carries licence and access fields."""
    catalog = load_catalog(REAL_CATALOG_PATH)
    for entry in catalog.third_party:
        assert entry.licence.strip()
        assert entry.access.strip()


@pytest.mark.unit
def test_every_affinedrift_entry_has_licence_and_access() -> None:
    """Acceptance criterion: every AffineDrift artefact entry carries licence and access fields."""
    catalog = load_catalog(REAL_CATALOG_PATH)
    for entry in catalog.affinedrift:
        assert entry.licence.strip()
        assert entry.access.strip()


@pytest.mark.integration
def test_generated_page_has_no_third_party_thumbnail_host() -> None:
    """Acceptance criterion: no third-party thumbnail host appears on the rendered page."""
    content = REAL_QMD_PATH.read_text(encoding="utf-8")
    assert "mini.s-shot.ru" not in content


@pytest.mark.integration
def test_generated_page_lists_affinedrift_artifacts_with_checksums() -> None:
    """Acceptance criterion: the site's own artefacts are listed with SHA-256 checksums."""
    content = REAL_QMD_PATH.read_text(encoding="utf-8")
    assert "AffineDrift Data Artefacts" in content
    assert "resource-checksums" in content
    assert "SHA-256 checksums" in content


@pytest.mark.integration
def test_real_page_is_up_to_date_with_real_catalog() -> None:
    """The committed page matches what the generator produces from data/datasets.yml (--check)."""
    catalog = load_catalog(REAL_CATALOG_PATH)
    updated = render_updated_qmd(REAL_QMD_PATH, catalog, REPO_ROOT)
    current = REAL_QMD_PATH.read_text(encoding="utf-8")
    assert updated == current
