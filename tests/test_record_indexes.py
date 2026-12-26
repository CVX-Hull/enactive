"""Generated dated-record indexes (S-DOCS, #402)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools import documents


def record(root: Path, name: str, date: str, scope: str, title: str, kind: str | None = "run",
           body: str = "## At a glance\n\nBody.") -> None:
    kind_line = f"kind: {kind}\n" if kind else ""
    (root / "docs/acceptance" / name).write_text(
        f"---\nowner: lead\nstatus: historical\n{kind_line}date: '{date}'\nscope: '{scope}'\n---\n\n# {title}\n\n{body}\n")


def metadata_root(tmp_path: Path) -> Path:
    for directory in ("docs/acceptance", "docs/design", "schemas"):
        (tmp_path / directory).mkdir(parents=True)
    (tmp_path / "schemas/document.schema.json").write_text((documents.ROOT / "schemas/document.schema.json").read_text())
    for name in documents.ROOT_DOCUMENTS:
        (tmp_path / name).write_text("---\nowner: lead\nstatus: active\nreview_trigger: x\n---\n")
    return tmp_path


def test_a_dated_record_names_its_kind_and_the_index_shows_it(tmp_path):
    root = metadata_root(tmp_path)
    name = "docs/acceptance/2026-01-01-kindless.md"
    record(root, "2026-01-01-kindless.md", "2026-01-01", "No kind", "Kindless", kind=None)
    assert documents.check_metadata(root) == [
        f"{name}: front matter needs kind: run | study | measurement | review ({documents.RECORD_RULE})"]
    record(root, "2026-01-01-kindless.md", "2026-01-01", "Wrong kind", "Kindless", kind="note")
    assert "kind" in "\n".join(documents.check_metadata(root))
    record(root, "2026-01-01-kindless.md", "2026-01-01", "A record", "Kindless", kind="study")
    assert documents.check_metadata(root) == []
    assert "| [Kindless](2026-01-01-kindless.md) | study | A record |" in documents.render_index(root, "docs/acceptance/index.md")
    (root / "docs/changes").mkdir()
    assert "| Kind |" not in documents.render_index(root, "docs/changes/index.md")
    # A record is evidence: a decision is a log row and a change is a pull request.
    glance = "## At a glance\n\nShort."
    for refused in ("decision", "change"):
        record(root, "2026-12-01-new.md", "2026-12-01", "New", "New", kind=refused, body=glance)
        [error] = documents.check_metadata(root)
        assert error.startswith("docs/acceptance/2026-12-01-new.md: schema violation at $.kind:")
    record(root, "2026-12-01-new.md", "2026-12-01", "New", "New", kind="review", body=glance)
    assert documents.check_metadata(root) == []
    page = root / "docs/design/page.md"
    page.write_text("---\nowner: lead\nstatus: active\nreview_trigger: x\nkind: run\n---\n\n# Page\n\n" + glance)
    assert documents.check_metadata(root) == ["docs/design/page.md: kind belongs to dated records under docs/acceptance only"]


def test_records_and_current_designs_open_with_at_a_glance(tmp_path):
    root = metadata_root(tmp_path)
    missing = f"the first section after the title must be '## At a glance' ({documents.REVIEWER_RULE})"
    # Not first, a deeper heading, or inside a code fence: none of these opens the page.
    for body in ("Body.", "## Method\n\nText.\n\n## At a glance\n\nLate.", "### At a glance\n\nDeeper.",
                 "```text\n## At a glance\n```\n\n## Method\n\nText.",
                 "~~~\n## At a glance\n~~~\n\n## Method\n\nText."):
        record(root, "2026-11-14-after.md", "2026-11-14", "After the rule", "After", body=body)
        assert documents.check_metadata(root) == [f"docs/acceptance/2026-11-14-after.md: {missing}"], body
    record(root, "2026-11-14-after.md", "2026-11-14", "After the rule", "After",
           body="Lead paragraph.\n\n- a list item with an example:\n\n  ```text\n## Not a heading\n  ```\n\n"
                "## At a glance\n\nThe answer.\n\n## Method\n\nText.")
    assert documents.check_metadata(root) == []
    design = root / "docs/design/note.md"
    design.write_text("---\nowner: lead\nstatus: proposed\nreview_trigger: x\n---\n\n# Note\n\nBody.\n")
    assert documents.check_metadata(root) == [f"docs/design/note.md: {missing}"]
    design.write_text("---\nowner: lead\nstatus: proposed\nreview_trigger: x\n---\n\n# Note\n\n## At a glance\n\nShort.\n")
    assert documents.check_metadata(root) == []
    design.write_text("---\nowner: lead\nstatus: active\nreview_trigger: x\n---\n\n# Note\n\nBody.\n")
    assert documents.check_metadata(root) == [f"docs/design/note.md: {missing}"]
    design.write_text(design.read_text() + "\n## At a glance\n\nShort.\n")
    (root / documents.DESIGN_INDEX).write_text(documents.render_index(root, documents.DESIGN_INDEX))
    assert documents.check_metadata(root) == []


def test_index_lists_records_newest_first_and_detects_staleness(tmp_path):
    (tmp_path / "docs/acceptance").mkdir(parents=True)
    (tmp_path / "docs/changes").mkdir()
    (tmp_path / "docs/decisions").mkdir()
    (tmp_path / "docs/design").mkdir()
    record(tmp_path, "2026-01-01-old.md", "2026-01-01", "First | piped", "Old record")
    record(tmp_path, "2026-02-01-new.md", "2026-02-01", "Second", "New record")
    assert documents.check_indexes(tmp_path) == [f"{i}: stale; run .venv/bin/python -m tools.documents --write"
                                                  for i in documents.INDEXES]
    for index in documents.INDEXES:
        (tmp_path / index).write_text(documents.render_index(tmp_path, index))
    assert documents.check_indexes(tmp_path) == []
    text = (tmp_path / "docs/acceptance/index.md").read_text()
    new, old = text.index("[New record](2026-02-01-new.md)"), text.index("[Old record](2026-01-01-old.md)")
    assert new < old and "First \\| piped" in text and "index.md)" not in text.split("| --- |")[-1]
    record(tmp_path, "2026-03-01-added.md", "2026-03-01", "Third", "Added")
    assert documents.check_indexes(tmp_path) == ["docs/acceptance/index.md: stale; run .venv/bin/python -m tools.documents --write"]


def test_decision_index_lists_only_numbered_records_and_links_replacements(tmp_path):
    index = "docs/decisions/index.md"
    directory = tmp_path / "docs/decisions"
    for generated in documents.INDEXES:
        (tmp_path / generated).parent.mkdir(parents=True)
    older = directory / "002-old.md"
    older.write_text("---\nowner: lead\nstatus: superseded\ndate: '2026-01-01'\nscope: First\n"
                     "replacement: docs/decisions/001-new.md\n---\n\n# Earlier ADR\n")
    (directory / "001-new.md").write_text(
        "---\nowner: lead\nstatus: historical\ndate: '2026-02-01'\nscope: Second\n---\n\n# Later ADR\n")
    for name in ("owner-decisions.md", "owner-decisions-archive.md", "1234-other.md", "other.md"):
        (directory / name).write_text("---\nowner: [bad\n---\n# Ignored\n")
    for generated in documents.INDEXES:
        (tmp_path / generated).write_text(documents.render_index(tmp_path, generated))
    text = (tmp_path / index).read_text()
    assert "# Decision records" in text
    assert [line for line in text.splitlines() if line.startswith("| ")] == [
        "| Date | Record | Status | Scope | Replaced by |",
        "| --- | --- | --- | --- | --- |",
        "| 2026-02-01 | [Later ADR](001-new.md) | historical | Second |  |",
        "| 2026-01-01 | [Earlier ADR](002-old.md) | superseded | First | [Later ADR](001-new.md) |",
    ]
    assert documents.check_indexes(tmp_path) == []
    (tmp_path / "docs/replacement reference.md").write_text("No heading.\n")
    older.write_text(older.read_text().replace("docs/decisions/001-new.md", "docs/replacement reference.md"))
    assert "[replacement reference.md](../replacement%20reference.md)" in documents.render_index(tmp_path, index)
    assert documents.check_indexes(tmp_path) == [f"{index}: stale; run .venv/bin/python -m tools.documents --write"]
    # A fragment stays on the link, and a file that is not Markdown is named, not titled.
    older.write_text(older.read_text().replace("docs/replacement reference.md", "docs/decisions/001-new.md#later"))
    assert "| [Later ADR](001-new.md#later) |" in documents.render_index(tmp_path, index)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/x.py").write_text("# a comment\n")
    older.write_text(older.read_text().replace("docs/decisions/001-new.md#later", "tools/x.py"))
    assert "[x.py](../../tools/x.py)" in documents.render_index(tmp_path, index)


def test_change_index_sorts_unnumbered_briefs_by_date_then_title(tmp_path):
    directory = tmp_path / "docs/changes"
    directory.mkdir(parents=True)
    for name, stamp, title in (
        ("early-topic.md", "2026-02-01", "Latest change"),
        ("later-topic.md", "2026-01-01", "Second change"),
        ("other-topic.md", "2026-01-01", "First change"),
    ):
        (directory / name).write_text(
            f"---\nstatus: historical\ndate: {stamp}\nscope: Change scope\n---\n\n# {title}\n")
    text = documents.render_index(tmp_path, "docs/changes/index.md")
    assert [line.split(" | ")[1:3] for line in text.splitlines() if line.startswith("| 2026-")] == [
        ["[Latest change](early-topic.md)", "Change scope"],
        ["[First change](other-topic.md)", "Change scope"],
        ["[Second change](later-topic.md)", "Change scope"],
    ]


def test_undated_or_statusless_records_sort_last_without_crashing(tmp_path):
    (tmp_path / "docs/acceptance").mkdir(parents=True)
    record(tmp_path, "2026-01-01-dated.md", "2026-01-01", "Dated", "Dated record")
    (tmp_path / "docs/acceptance/zz-undated.md").write_text("---\nowner: lead\n---\n\n# Undated\n")
    text = documents.render_index(tmp_path, "docs/acceptance/index.md")
    assert text.index("[Dated record]") < text.index("| undated | [Undated](zz-undated.md) |  |  |")


def test_an_unquoted_hash_in_front_matter_is_rejected(tmp_path):
    (tmp_path / "docs/acceptance").mkdir(parents=True)
    (tmp_path / "schemas").mkdir()
    (tmp_path / "schemas/document.schema.json").write_text((documents.ROOT / "schemas/document.schema.json").read_text())
    for name in documents.ROOT_DOCUMENTS:
        (tmp_path / name).write_text("---\nowner: lead\nstatus: active\nreview_trigger: x\n---\n")
    record(tmp_path, "2026-01-01-quoted.md", "2026-01-01", "Audit #400 of things", "Quoted")
    assert documents.check_metadata(tmp_path) == []
    (tmp_path / "docs/acceptance/2026-01-02-bare.md").write_text(
        "---\nowner: lead\nstatus: historical\nkind: review\ndate: '2026-01-02'\nscope: Audit #400 of things\n---\n\n# Bare\n\n## At a glance\n\nBody.\n")
    assert documents.check_metadata(tmp_path) == [
        "docs/acceptance/2026-01-02-bare.md: quote a front-matter value containing ' #'; YAML reads the rest as a comment"]


def note(root, name, status, stamp="", scope="A | scope", body="## At a glance\n", replacement=""):
    metadata = f"owner: lead\nstatus: {status}\n"
    if status in ("active", "proposed"):
        metadata += "review_trigger: changes\n"
    if stamp:
        metadata += f"date: {stamp}\n"
    if scope:
        metadata += f"scope: {scope}\n"
    if replacement:
        metadata += f"replacement: {replacement}\n"
    (root / name).write_text(f"---\n{metadata}---\n\n# {Path(name).stem}\n\n{body}")


def test_design_index_groups_by_status_then_orders_dates_and_filenames(tmp_path):
    root = metadata_root(tmp_path)
    for name, status, stamp in (
        ("b-active", "active", "2026-12-01"), ("a-active", "active", "2026-12-01"),
        ("new-active", "active", "2026-12-02"), ("undated", "active", ""),
        ("proposal", "proposed", "2026-12-03"), ("old", "historical", "2026-12-04"),
        ("retired", "superseded", "2026-12-05"),
    ):
        note(root, f"docs/design/{name}.md", status, stamp, replacement="docs/design/a-active.md" if name == "retired" else "")
    (root / documents.DESIGN_INDEX).write_text("---\nowner: [bad\n---\n")
    rendered = documents.render_index(root, documents.DESIGN_INDEX)
    rows = [line for line in rendered.splitlines() if line.startswith("| ")][2:]
    assert [line.split(" | ")[1] for line in rows] == [
        f"[{name}]({name}.md)" for name in ("new-active", "a-active", "b-active", "undated", "proposal", "old", "retired")
    ]
    assert rows[-1] == r"| superseded | [retired](retired.md) | 2026-12-05 | A \| scope | [a-active](a-active.md) |"


def test_research_metadata_applies_to_every_status_and_current_openings(tmp_path):
    root = metadata_root(tmp_path)
    name = "docs/research-example.md"
    for status in ("active", "proposed", "historical", "superseded"):
        replacement = "README.md" if status == "superseded" else ""
        note(root, name, status, replacement=replacement, body="")
        errors = documents.check_metadata(root)
        assert f"{name}: research front matter needs date" in errors
        note(root, name, status, "2026-12-01", scope="''", replacement=replacement)
        assert any("$.scope" in error for error in documents.check_metadata(root))
        note(root, name, status, "2026-12-01", scope="", replacement=replacement)
        assert f"{name}: research front matter needs scope" in documents.check_metadata(root)
        note(root, name, status, "2026-12-01", replacement=replacement, body="## Different\n")
        errors = documents.check_metadata(root)
        if status in ("active", "proposed"):
            assert len(errors) == 1 and "At a glance" in errors[0]
        else:
            assert errors == []
        note(root, name, status, "2026-12-01", replacement=replacement)
        assert documents.check_metadata(root) == []


@pytest.mark.parametrize("marker_order", [(), ("start",), ("end",), ("start", "start", "end"),
                                            ("start", "end", "end"), ("end", "start")])
def test_malformed_research_markers_are_rejected_without_writes(tmp_path, monkeypatch, capsys, marker_order):
    markers = {"start": documents.RESEARCH_TABLES_START, "end": documents.RESEARCH_TABLES_END}
    root = metadata_root(tmp_path)
    for index in documents.INDEXES:
        target = root / index
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(documents.render_index(root, index))
    path = root / documents.RESEARCH_PAGE
    original = "\r\n".join(["# Research", *(markers[name] for name in marker_order), "Keep this.\n"]).encode()
    path.write_bytes(original)
    error = "docs/research.md: missing or malformed generated research-table markers"
    assert documents.check_indexes(root) == [error]
    monkeypatch.setattr(documents, "ROOT", root)
    assert documents.main(["--write"]) == 1
    assert error in capsys.readouterr().err
    assert path.read_bytes() == original


def test_research_tables_staleness_and_write_preserve_surrounding_prose(tmp_path, monkeypatch):
    root = metadata_root(tmp_path)
    for name, status, stamp in (
        ("research-b", "active", "2026-12-03"), ("research-a", "proposed", "2026-12-03"),
        ("research-old-open", "active", "2026-12-02"), ("research-retired", "superseded", "2026-12-05"),
        ("research-history", "historical", "2026-12-04"),
    ):
        note(root, f"docs/{name}.md", status, stamp, replacement="docs/research-a.md" if name == "research-retired" else "")
    for index in documents.INDEXES:
        target = root / index
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(documents.render_index(root, index))
    assert documents.check_indexes(root) == []
    before = f"# Research\r\n\r\nKeep this.\r\n{documents.RESEARCH_TABLES_START}"
    after = f"{documents.RESEARCH_TABLES_END}\r\n\r\nKeep this too.\n"
    path = root / "docs/research.md"
    original = (before + "\r\n\r\nOld tables.\r\n\r\n" + after).encode()
    path.write_bytes(original)
    assert documents.check_indexes(root) == ["docs/research.md: stale; run .venv/bin/python -m tools.documents --write"]
    assert path.read_bytes() == original
    rendered = documents.render_research_tables(root)
    assert rendered.splitlines() == [
        "### Current: the question is open", "",
        "| Cutoff | Page | Status | Scope |", "| --- | --- | --- | --- |",
        r"| 2026-12-03 | [research-a](research-a.md) | proposed | A \| scope |",
        r"| 2026-12-03 | [research-b](research-b.md) | active | A \| scope |",
        r"| 2026-12-02 | [research-old-open](research-old-open.md) | active | A \| scope |",
        "", "### Historical: the question is settled", "",
        "| Cutoff | Page | Status | Scope | Replaced by |", "| --- | --- | --- | --- | --- |",
        r"| 2026-12-05 | [research-retired](research-retired.md) | superseded | A \| scope | [research-a](research-a.md) |",
        r"| 2026-12-04 | [research-history](research-history.md) | historical | A \| scope |  |",
    ]
    monkeypatch.setattr(documents, "ROOT", root)
    monkeypatch.setattr(documents, "check_all", documents.check_indexes)
    assert documents.main(["--write"]) == 0
    assert path.read_bytes() == (before + ("\n\n" + rendered + "\n").replace("\n", "\r\n") + after).encode()
    assert documents.check_indexes(root) == []
