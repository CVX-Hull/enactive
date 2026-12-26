#!/usr/bin/env python3
"""Document and record checks (C-DOCUMENTS): stewardship metadata, active-page structure, the data rule and
its schema ids, risk IDs, and dated-record indexes."""
from __future__ import annotations

from datetime import date, datetime
import json
from os.path import relpath
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Iterator
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

try:
    import frontmatter
    from jsonschema import Draft202012Validator, FormatChecker
    from markdown_it import MarkdownIt
    from yaml import YAMLError
except ImportError as error:
    raise SystemExit("Development dependencies are missing; use .venv/bin/python after installing requirements-dev.lock (see docs/setup.md).") from error

ROOT_DOCUMENTS = ("README.md", "AGENTS.md", "NOTICE.md", "CONTRIBUTING.md", "SECURITY.md")
# Current documents outside the root and docs/ trees; checked wherever they exist.
COMPONENT_DOCUMENTS = ("tools/player_host/README.md",)
MAX_ACTIVE_TABLE_CELL_WORDS = 150
MAX_ACTIVE_TABLE_CELL_CHARS = 1000
MAX_DECISION_SETTLES_CHARS = 2000
DECISION_SETTLES_FROM = date(2026, 12, 26)
OWNER_DECISIONS = "docs/decisions/owner-decisions.md"
RESEARCH_PAGE = "docs/research.md"
RESEARCH_TABLES_START = "<!-- BEGIN GENERATED RESEARCH TABLES -->"
RESEARCH_TABLES_END = "<!-- END GENERATED RESEARCH TABLES -->"
DESIGN_INDEX = "docs/design/index.md"
NOTE_STATUSES = ("active", "proposed", "historical", "superseded")


def _document_paths(root: Path) -> Iterator[Path]:
    yield from (root / name for name in ROOT_DOCUMENTS)
    yield from (root / name for name in COMPONENT_DOCUMENTS if (root / name).exists())
    yield from sorted((root / "docs").rglob("*.md"))


def local_reference(root: Path, reference: object) -> bool:
    """An existing file named by a repository-relative POSIX path; resolve symlinks before containment."""
    if not isinstance(reference, str) or not reference or "\\" in reference:
        return False
    path_text = reference.split("#", 1)[0]
    path = PurePosixPath(path_text)
    if not path_text or path.is_absolute() or any(p in (".", "..") for p in path_text.split("/")):
        return False
    if ":" in path_text or "?" in path_text:
        return False
    target = (root / path).resolve()
    return target.is_relative_to(root.resolve()) and target.is_file()


def schema_errors(root: Path, name: str, data: object, label: str) -> list[str]:
    schema = json.loads((root / "schemas" / f"{name}.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    return [f"{label}: schema violation at {error.json_path}: {error.message}"
            for error in sorted(validator.iter_errors(data), key=lambda e: str(e.json_path))]


# Where a schema id counts as defined: a schema file, a contract, or code. Where a data file counts as read: code
# or a test. Dated record assets (docs/acceptance/assets, docs/assets) are defined by their record and not checked.
DEFINING = ("schemas/*.schema.json", "docs/contracts/*.md", "harness/**/*.py", "tools/**/*.py", "tools/**/*.mjs")
READERS = ("harness/**/*.py", "tools/**/*.py", "tools/**/*.mjs", "tests/**/*.py", "tests/**/*.mjs", "tests/**/*.cjs",
           "web/**/*.js")


def _text(root: Path, patterns: tuple[str, ...]) -> str:
    return "\n".join(path.read_text(errors="ignore") for pattern in patterns for path in root.glob(pattern)
                     if "node_modules" not in path.parts)


def check_data(root: Path) -> list[str]:
    """S-EVIDENCE's data rule. Every file under data/ is read by code or a test: its name appears in a reader, or
    the whole path of a directory holding it below data/ is a string literal there (`'data/x'`, or the joined
    segments `'data' / 'x'`), as when code lists that directory. Every
    versioned `schema` a data/ JSON declares is named as a whole token by a schema file, a contract or code."""
    data = root / "data"
    if not data.is_dir():
        return []
    readers = joined = _text(root, READERS)
    segment = re.compile(r"""(['"])([^'"\n]*)\1\s*/\s*(['"])([^'"\n]*)\3""")
    while (step := segment.sub(r"'\2/\4'", joined)) != joined:  # 'data' / 'x' -> 'data/x'
        joined = step
    literals = {a or b for a, b in re.findall(r"""'([^'\n]*)'|"([^"\n]*)\"""", joined)}
    literals |= {value.rstrip("/") for value in literals}
    defining = _text(root, DEFINING)
    errors = []
    for path in sorted(p for p in data.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        parts = path.relative_to(root).parts
        if not (parts[-1] in readers or any("/".join(parts[:i]) in literals for i in range(len(parts) - 1, 1, -1))):
            errors.append(f"{'/'.join(parts)}: no code or test reads it or its directory; a file only a record "
                          "uses is that record's asset under docs/acceptance/assets/")
        if path.suffix != ".json":
            continue
        try:
            schema = json.loads(path.read_text()).get("schema")
        except (ValueError, AttributeError):
            continue
        if (isinstance(schema, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*/[0-9]+", schema)
                and not re.search(rf"(?<![A-Za-z0-9_/-]){re.escape(schema)}(?![0-9])", defining)):
            errors.append(f"{'/'.join(parts)}: schema {schema!r} is defined by no schema file, contract or code")
    return errors


def check_metadata(root: Path) -> list[str]:
    errors = []
    yaml_handler = frontmatter.YAMLHandler()
    for path in _document_paths(root):
        label = str(path.relative_to(root))
        try:
            if not path.resolve().is_relative_to(root.resolve()):
                errors.append(f"{label}: document escapes repository")
                continue
            text = path.read_text()
            if not yaml_handler.detect(text):
                errors.append(f"{label}: missing YAML front matter")
                continue
            # An unquoted " #" starts a YAML comment and silently truncates the value.
            if any(re.match(r"^[a-z_]+: [^'\"].* #", line) for line in text.split("\n---", 1)[0].splitlines()):
                errors.append(f"{label}: quote a front-matter value containing ' #'; YAML reads the rest as a comment")
            metadata = frontmatter.loads(text, handler=yaml_handler).metadata
            # YAML's safe loader recognizes unquoted calendar dates. JSON Schema
            # expects ISO strings; preserve other types so it can reject them.
            if type(metadata.get("date")) is date:
                metadata["date"] = metadata["date"].isoformat()
            invalid = schema_errors(root, "document", metadata, label)
            errors.extend(invalid)
            research = path.parent == root / "docs" and path.name.startswith("research-")
            if research:
                for field in ("date", "scope"):
                    if field not in metadata:
                        errors.append(f"{label}: research front matter needs {field}")
            if invalid:
                if metadata.get("status") in ("historical", "superseded") and "review_trigger" in metadata:
                    errors.append(f"{label}: remove review_trigger from historical or superseded pages "
                                  "(docs/standards/documentation.md#s-docs-useful-maintained-documentation)")
                continue
            if (path.is_relative_to(root / "docs/acceptance") and metadata["status"] != "historical"
                    and label not in INDEXES):
                errors.append(f"{label}: acceptance records must be historical evidence")
            # S-DOCS, "Current pages, records and decisions" and "Writing for a reviewer".
            if path.is_relative_to(root / "docs/acceptance") and label not in INDEXES:
                if metadata.get("kind") not in RECORD_KINDS:
                    errors.append(f"{label}: front matter needs kind: {' | '.join(RECORD_KINDS)} ({RECORD_RULE})")
                if str(metadata.get("date", "")) >= AT_A_GLANCE_FROM and not opens_at_a_glance(text):
                    errors.append(f"{label}: the first section after the title must be '{AT_A_GLANCE}' ({REVIEWER_RULE})")
            elif "kind" in metadata:
                errors.append(f"{label}: kind belongs to dated records under docs/acceptance only")
            design = path.parent == root / "docs/design" and label != DESIGN_INDEX
            if ((research or design) and metadata["status"] in NOTE_STATUSES[:2]
                    and not opens_at_a_glance(text)):
                errors.append(f"{label}: the first section after the title must be '{AT_A_GLANCE}' ({REVIEWER_RULE})")
            if "replacement" in metadata:
                reference = metadata["replacement"]
                if (not local_reference(root, reference)
                        or (root / reference.split("#", 1)[0]).resolve() == path.resolve()):
                    errors.append(f"{label}: invalid or missing local replacement {reference!r}; cannot replace self")
        except (OSError, ValueError, TypeError, YAMLError) as error:
            errors.append(f"{label}: invalid document metadata: {error}")
    return errors


RISK_ID = re.compile(r"\bR-[A-Z]+(?:-[A-Z]+)*\b")


def check_risks(root: Path) -> list[str]:
    """The risk register defines each risk once, every control row names a risk, and a current page names
    only risks the register defines. Whether a risk is real or a control works is review's judgment."""
    defined = re.findall(r"^\| (R-[A-Z-]+) \|", (root / "docs/risks.md").read_text(), re.M)
    rows = re.findall(r"^\| (C-[A-Z-]+) \|(.*)$", (root / "docs/controls.md").read_text(), re.M)
    controls = [name for name, _ in rows]
    errors = [f"docs/risks.md: {name} is defined more than once" for name in sorted(set(defined)) if defined.count(name) > 1]
    errors += [f"docs/controls.md: {name} is listed more than once" for name in sorted(set(controls)) if controls.count(name) > 1]
    errors += [f"docs/controls.md: {name} names no risk" for name, rest in rows if not RISK_ID.search(rest)]
    for path in [*(root / name for name in ROOT_DOCUMENTS), *sorted((root / "docs").rglob("*.md"))]:
        if not path.is_file() or path.name.startswith("research-"):  # literature pages cite outside terms such as R-CNN
            continue
        try:
            text = path.read_text()
            metadata = frontmatter.loads(text, handler=frontmatter.YAMLHandler()).metadata
        except (OSError, ValueError, YAMLError):
            continue  # check_metadata reports an unreadable page
        if metadata.get("status") in ("active", "proposed"):
            if path == root / RESEARCH_PAGE:
                text = without_research_tables(text)
            errors += [f"{path.relative_to(root)}: {name} is not in the risk register"
                       for name in sorted(set(RISK_ID.findall(text)) - set(defined))]
    return errors


#: The opening section a design note and a dated record carry. Dated records opened before
#: this date are not edited: a merged historical body is immutable (owner-decisions.md:95).
AT_A_GLANCE = "## At a glance"
AT_A_GLANCE_FROM = "2026-11-14"
#: A record holds evidence; a decision is a log row and a change is a pull request.
RECORD_KINDS = ("run", "study", "measurement", "review")
RECORD_RULE = "docs/standards/documentation.md#current-pages-records-and-decisions"
REVIEWER_RULE = "docs/standards/documentation.md#writing-for-a-reviewer"


def opens_at_a_glance(text: str) -> bool:
    """True when the first second-level heading outside a code fence is the At a glance section."""
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            return line.rstrip() == AT_A_GLANCE
    return False

#: Generated indexes: path -> (title, directory, what the directory holds).
INDEXES = {
    "docs/acceptance/index.md": ("Acceptance and audit records", "docs/acceptance",
                                 "dated acceptance, audit and run records"),
    "docs/changes/index.md": ("Change briefs", "docs/changes", "dated change briefs"),
    "docs/decisions/index.md": ("Decision records", "docs/decisions", "numbered decision records (ADRs)"),
    "docs/design/index.md": ("Design notes", "docs/design",
                             "design proposals, active designs, living domain syntheses, and retired design notes"),
}

TABLE_CELL_EXEMPTIONS = {"docs/decisions/owner-decisions-archive.md", *INDEXES}


def _decision_settles_errors(tokens, first_line: int) -> list[str]:
    errors = []
    columns = None
    tokens = iter(tokens)
    for token in tokens:
        if token.type == "table_open":
            columns = None
        if token.type != "tr_open":
            continue
        cells = []
        for row_token in tokens:
            if row_token.type == "tr_close":
                break
            if row_token.type == "inline":
                cells.append(row_token.content.strip())
        if columns is None:
            columns = {cell.casefold(): index for index, cell in enumerate(cells)}
            continue
        if not {"date", "what it settles"} <= columns.keys():
            continue
        stamp = re.sub(r"^(?:<a\s+[^>]*>\s*</a>\s*)+", "", cells[columns["date"]])
        settles = cells[columns["what it settles"]]
        try:
            row_date = (date.fromisoformat(stamp) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp)
                        else datetime.strptime(stamp, "%d %B %Y").date())
        except ValueError:
            continue
        if row_date >= DECISION_SETTLES_FROM and len(settles) > MAX_DECISION_SETTLES_CHARS:
            errors.append(f"{OWNER_DECISIONS}:{first_line + token.map[0]}: What it settles exceeds "
                          f"{MAX_DECISION_SETTLES_CHARS:,} characters ({len(settles):,}). "
                          "Move detailed specifications into the owning current page and link it.")
    return errors


def check_structure(root: Path) -> list[str]:
    """Check table-cell size on active pages using the pinned Markdown parser."""
    errors = []
    resolved_root = root.resolve()
    yaml_handler = frontmatter.YAMLHandler()
    parser = MarkdownIt("commonmark").enable("table").disable("inline")
    for path in _document_paths(root):
        label = path.relative_to(root).as_posix()
        try:
            if not path.resolve().is_relative_to(resolved_root):
                continue
            text = path.read_text()
            if not yaml_handler.detect(text):
                continue
            header, body = yaml_handler.split(text)
            metadata = yaml_handler.load(header)
        except (OSError, ValueError, YAMLError):
            continue  # check_metadata reports unreadable or invalid front matter.
        if not isinstance(metadata, dict) or metadata.get("status") != "active" or label in TABLE_CELL_EXEMPTIONS:
            continue
        first_line = text.count("\n", 0, len(text) - len(body)) + 1
        tokens = parser.parse(body)
        if label == OWNER_DECISIONS:
            errors.extend(_decision_settles_errors(tokens, first_line))
            continue
        for index, token in enumerate(tokens):
            if token.type not in ("th_open", "td_open") or index + 1 >= len(tokens) or tokens[index + 1].type != "inline":
                continue
            inline = tokens[index + 1]
            offset = inline.map[0] if inline.map else (token.map[0] if token.map else 0)
            location = f"{label}:{first_line + offset}"
            cell = inline.content.strip()
            words = len(cell.split())
            chars = len(cell)
            if words > MAX_ACTIVE_TABLE_CELL_WORDS or chars > MAX_ACTIVE_TABLE_CELL_CHARS:
                errors.append(f"{location}: table cell exceeds the size cap. "
                              f"Word count {words:,}, cap {MAX_ACTIVE_TABLE_CELL_WORDS}. "
                              f"Character count {chars:,}, cap {MAX_ACTIVE_TABLE_CELL_CHARS:,}. "
                              f"Move dense detail into a subsection ({REVIEWER_RULE})")
    return errors


def _cell(text: object) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _heading(content: str, fallback: str) -> str:
    return next((line[2:] for line in content.splitlines() if line.startswith("# ")), fallback)


def _replacement_link(root: Path, directory: Path, reference: object) -> str:
    if not isinstance(reference, str) or not local_reference(root, reference):
        return ""  # Metadata validation reports an invalid replacement.
    target = root / reference.split("#", 1)[0]
    content = ""
    if target.suffix == ".md":  # only a Markdown page has a title heading
        try:
            _, content = frontmatter.parse(target.read_text())
        except (OSError, ValueError, YAMLError):
            pass
    heading = _cell(_heading(content, target.name))
    fragment = f"#{reference.split('#', 1)[1]}" if "#" in reference else ""
    return f"[{heading}]({quote(relpath(target, directory))}{fragment})"


def _index_rows(folder: Path, pattern: str) -> list[tuple]:
    rows = []
    for path in sorted(folder.glob(pattern)):
        if path.name == "index.md" or not path.is_file():
            continue
        post = frontmatter.load(path)
        stamp = post.metadata.get("date")
        stamp = stamp.isoformat() if type(stamp) is date else str(stamp or "undated")
        heading = _heading(post.content, path.stem)
        rows.append((stamp, path.name, heading, post.metadata.get("kind", ""),
                     post.metadata.get("scope", ""), post.metadata.get("status", ""),
                     post.metadata.get("replacement")))
    return rows


def _newest_first(row: tuple) -> tuple:
    return row[0] != "undated", row[0]


def render_index(root: Path, index: str) -> str:
    """One row per indexed page, from its front matter and title."""
    title, directory, holds = INDEXES[index]
    decisions = directory == "docs/decisions"
    folder = root / directory
    rows = _index_rows(folder, "[0-9][0-9][0-9]-*.md" if decisions else "*.md")
    if index == DESIGN_INDEX:
        rows.sort(key=_newest_first, reverse=True)
        status_order = {status: position for position, status in enumerate(NOTE_STATUSES)}
        rows.sort(key=lambda row: status_order.get(row[5], len(status_order)))
        lines = ["---", "owner: lead", "status: active",
                 "review_trigger: Generated; a design note is added or its front matter changes", "---", "",
                 f"# {title}", "", "<!-- Generated by python -m tools.documents --write; edit the design notes' front matter. -->",
                 "", f"All {holds}, grouped by status and ordered newest first within each status.", "",
                 "| Status | Design | Date | Scope | Replaced by |", "| --- | --- | --- | --- | --- |"]
        for stamp, name, heading, _, scope, status, replacement in rows:
            link = _replacement_link(root, folder, replacement)
            lines.append(f"| {status} | [{_cell(heading)}]({quote(name)}) | {stamp} | {_cell(scope)} | {link} |")
        return "\n".join(lines) + "\n"
    if directory == "docs/changes":
        rows.sort(key=lambda row: row[2])
    else:
        rows.sort(key=lambda row: row[1], reverse=True)
    rows.sort(key=_newest_first, reverse=True)
    lines = ["---", "owner: lead", "status: active",
             "review_trigger: Generated; a record is added or its front matter changes", "---", "",
             f"# {title}", "", "<!-- Generated by python -m tools.documents --write; edit the records' front matter. -->", "",
             f"All {holds} in this directory, newest first, with the scope their front matter"]
    if decisions:
        lines += ["states. Records preserve the dated rationale for decisions. The",
                  "[owner decision log](owner-decisions.md) lists the owner's decisions and the",
                  "[documentation map](../documentation.md) routes to current owners.", "",
                  "| Date | Record | Status | Scope | Replaced by |", "| --- | --- | --- | --- | --- |"]
        for stamp, name, heading, _, scope, status, replacement in rows:
            link = _replacement_link(root, folder, replacement)
            lines.append(f"| {stamp} | [{_cell(heading)}]({quote(name)}) | {status} | {_cell(scope)} | {link} |")
        return "\n".join(lines) + "\n"
    lines += ["states. Records are dated evidence, not current instructions; the",
              "[documentation map](../documentation.md) routes to current owners.", ""]
    if directory == "docs/acceptance":  # only acceptance records carry a kind
        lines += ["| Date | Record | Kind | Scope | Status |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {stamp} | [{_cell(heading)}]({name}) | {kind} | {_cell(scope)} | {status} |"
                  for stamp, name, heading, kind, scope, status, _ in rows]
    else:
        lines += ["| Date | Record | Scope | Status |", "| --- | --- | --- | --- |"]
        lines += [f"| {stamp} | [{_cell(heading)}]({name}) | {_cell(scope)} | {status} |"
                  for stamp, name, heading, _, scope, status, _ in rows]
    return "\n".join(lines) + "\n"


def render_research_tables(root: Path) -> str:
    folder = root / "docs"
    rows = sorted(_index_rows(folder, "research-*.md"), key=_newest_first, reverse=True)
    sections = []
    for heading, statuses in (("Current: the question is open", NOTE_STATUSES[:2]),
                              ("Historical: the question is settled", NOTE_STATUSES[2:])):
        historical = statuses == NOTE_STATUSES[2:]
        lines = [f"### {heading}", "",
                 "| Cutoff | Page | Status | Scope |" + (" Replaced by |" if historical else ""),
                 "| --- | --- | --- | --- |" + (" --- |" if historical else "")]
        for stamp, name, title, _, scope, status, replacement in rows:
            if status in statuses:
                line = f"| {stamp} | [{_cell(title)}]({quote(name)}) | {status} | {_cell(scope)} |"
                if historical:
                    line += f" {_replacement_link(root, folder, replacement)} |"
                lines.append(line)
        sections.append("\n".join(lines))
    return "\n\n".join(sections) + "\n"


def _split_research_tables(text: str) -> tuple[str, str, str]:
    before, start, rest = text.partition(RESEARCH_TABLES_START)
    block, end, after = rest.partition(RESEARCH_TABLES_END)
    if (not (start and end) or text.count(RESEARCH_TABLES_START) != 1
            or text.count(RESEARCH_TABLES_END) != 1):
        raise ValueError(f"{RESEARCH_PAGE}: missing or malformed generated research-table markers")
    return before + start, block, end + after


def without_research_tables(text: str) -> str:
    """Blank the generated region, retaining line numbers for checks of authored prose."""
    try:
        before, block, after = _split_research_tables(text)
    except ValueError:
        return text  # check_indexes reports invalid markers.
    return before + re.sub(r"[^\r\n]+", "", block) + after


def _research_update(root: Path) -> str | None:
    path = root / RESEARCH_PAGE
    if not path.is_file():
        return None
    with path.open(newline="") as page:
        text = page.read()
    before, block, after = _split_research_tables(text)
    newline = "\r\n" if block.startswith("\r\n") else "\n"
    generated = ("\n\n" + render_research_tables(root) + "\n").replace("\n", newline)
    if block != generated:
        return before + generated + after
    return None


def check_indexes(root: Path) -> list[str]:
    stale = [index for index in INDEXES
             if not (root / index).is_file() or (root / index).read_text() != render_index(root, index)]
    errors = [f"{index}: stale; run .venv/bin/python -m tools.documents --write" for index in stale]
    try:
        if _research_update(root) is not None:
            errors.append(f"{RESEARCH_PAGE}: stale; run .venv/bin/python -m tools.documents --write")
    except ValueError as error:
        errors.append(str(error))
    return errors


def check_all(root: Path) -> list[str]:
    return check_metadata(root) + check_structure(root) + check_data(root) + check_risks(root) + check_indexes(root)


def main(argv: list[str] | None = None) -> int:
    write = (argv if argv is not None else sys.argv[1:]) == ["--write"]
    if write:
        try:
            research = _research_update(ROOT)
        except ValueError as error:
            print(f"Document index generation failed: {error}", file=sys.stderr)
            return 1
        for index in INDEXES:
            (ROOT / index).write_text(render_index(ROOT, index))
        if research is not None:
            (ROOT / RESEARCH_PAGE).write_text(research, newline="")
        print("Generated the document indexes and research tables.")
    errors = check_all(ROOT)
    if errors:
        print("Document checks failed:\n" + "\n".join(errors), file=sys.stderr)
        return 1
    print("Document metadata, active-page structure, the data rule, risk IDs and record indexes: passed; content truth was not verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
