"""Immutable local replay of the three sealed #1060 admissions."""
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from .abi import decode_png
from .bundle import step_input
from .envelope import canonical, require
from .fixtures import CLEAN, ROUTE, TEMPLATES, Case


# Disclosure frames are used only for template extraction. They are counted
# separately in targeted comparisons and in the all-decisions denominator.
TARGETS = {
    (1, 2974): ("wait-menu-reference", "wait-menu", None, "precondition_failed"),
    (1, 3086): ("freezing-interrupt-reference", "monitored-wait", None, "precondition_failed"),
    (2, 3221): ("travel-confirm-reference", "overmap", ROUTE, None),
    (2, 4147): ("travel-confirm-repeat", "overmap", ROUTE, None),
    (2, 5847): ("miner-interrupt-reference", "overmap", None, "precondition_failed"),
    (2, 11466): ("miner-interrupt-repeat", "overmap", None, "precondition_failed"),
    (2, 8169): ("wait-menu-repeat", "wait-menu", None, "precondition_failed"),
    (2, 8279): ("after-wait-inventory", "wait-menu", None, "unrecognized_screen"),
    (2, 8486): ("clean-water-reference", "water", CLEAN, None),
    (2, 18049): ("premature-decant", "water", None, "precondition_failed"),
    (3, 1135): ("still-purifying", "water", None, "precondition_failed"),
    (3, 1200): ("wait-for-purification", "wait-menu", None, "precondition_failed"),
    (3, 1369): ("ready-water", "water", CLEAN, None),
    (3, 4795): ("hurt-interrupt", "overmap", None, "precondition_failed"),
    (3, 20363): ("wait-before-warming-batch", "monitored-wait", None, "precondition_failed"),
    (3, 20444): ("memorial", "monitored-wait", None, "unrecognized_screen"),
}
DISCLOSED = frozenset(t.disclosure for t in TEMPLATES.values())


@dataclass(frozen=True)
class Frame:
    path: Path
    sha256: str

    def read(self):
        png = self.path.read_bytes()
        require(hashlib.sha256(png).hexdigest() == self.sha256, "Sealed PNG digest mismatch")
        return png


@dataclass(frozen=True)
class Decision:
    admission: int
    capture: int | None
    actions: list


@dataclass(frozen=True)
class Trace:
    frames: dict
    decisions: list

    def suites(self):
        references = {key: self.frames[key].read() for key in DISCLOSED}
        cases = {}
        for key, (name, family, actions, reason) in TARGETS.items():
            cases[key] = Case(name, family, self.frames[key].read(), actions, reason)
        return references, cases


def immutable(path):
    require(path.is_file(), f"Missing sealed {path.name}")
    return path.resolve().as_uri() + "?mode=ro&immutable=1"


def read_trace(evidence):
    frames, decisions = {}, []
    counts = []
    for admission in (1, 2, 3):
        run = evidence / f"continuous-memory-1060-lineage2-admission-{admission:02}" / "run"
        start = len(decisions)
        with closing(sqlite3.connect(immutable(run / "session.sqlite3"), uri=True)) as db:
            db.execute("ATTACH DATABASE ? AS journal", (immutable(run / "player-journal.sqlite3"),))
            rows = db.execute("SELECT id, metadata FROM main.sources").fetchall()
            for source_id, metadata in rows:
                source = json.loads(metadata)
                require(source_id == source["source_id"] and source_id.isascii()
                        and all(c in "0123456789abcdef-" for c in source_id), "Invalid sealed source")
                frame = Frame(run / "sources" / f"{source_id}.png", source["sha256"])
                frame.read()  # Verify even captures with no input decision.
                key = (admission, source["capture_id"])
                require(key not in frames, "Duplicate sealed capture")
                frames[key] = frame
            latest = None
            calls = db.execute("""
                SELECT c.tool, c.args, o.final_json
                FROM journal.calls c LEFT JOIN main.operations o ON o.id = c.id
                WHERE c.tool IN ('computer_input', 'computer_observe', 'computer_result')
                ORDER BY c.rowid
            """)
            for tool, args, final in calls:
                request = json.loads(args)
                if tool == "computer_input":
                    require(final is not None, "Computer input has no sealed operation")
                    # An explicit source has priority for click decisions.
                    capture = latest
                    if "source_id" in request and request["source_id"] is not None:
                        capture = int(request["source_id"].rsplit("-", 1)[-1])
                    decisions.append(Decision(admission, capture, request["actions"]))
                if final:
                    for receipt in json.loads(final)["receipts"]:
                        if receipt.get("frame") is not None:
                            latest = receipt["frame"]["capture_id"]
                            require((admission, latest) in frames, "Receipt names unavailable frame")
        counts.append((len(rows), len(decisions) - start))
    require(counts == [(176, 171), (427, 428), (392, 393)], "Unexpected #1060 census")
    return Trace(frames, decisions)


def score_target(case, output):
    if case.actions is None:
        # A fail-closed yield is a correct disposition. The replay report
        # separately checks the reason to distinguish detection from fallback.
        return output["kind"] == "yield"
    return output["kind"] == "actions" and output["actions"] == case.actions


def score_trace(trace, cases, *, driver=None, baseline=None):
    """Score each recorded decision from its own observed pre-action frame."""
    all_rows = Counter()
    held_out = Counter()
    transcript = hashlib.sha256()
    first_divergence = None
    for ordinal, decision in enumerate(trace.decisions, 1):
        key = (decision.admission, decision.capture)
        case = cases.get(key)
        disclosed = key in DISCLOSED
        counts = [all_rows] if disclosed else [all_rows, held_out]
        for count in counts:
            count["decisions"] += 1
            count["disclosure_decisions"] += int(disclosed)
        if key not in trace.frames:
            for count in counts:
                count["unscorable_missing_frame"] += 1
            continue
        png = trace.frames[key].read()
        proposal = (driver.run_step(step_input(driver.manifest, f"{decision.admission}-{decision.capture}"), png)
                    if driver is not None else baseline(decode_png(png)))
        transcript.update(canonical(proposal).encode() + b"\n")
        action = proposal["kind"] == "actions"
        exact = action and proposal["actions"] == decision.actions
        target_action = action and case is not None and score_target(case, proposal)
        label = case is not None
        if action and not exact and first_divergence is None:
            first_divergence = {"decision": ordinal, "admission": decision.admission, "capture": decision.capture}
        for count in counts:
            count["scored"] += 1
            count["actions"] += int(action)
            count["exact_recorded_batch"] += int(exact)
            count["useful_action_proxy"] += int(exact or target_action)
            count["consequential_batch_divergences"] += int(action and not exact)
            count["known_false_actions"] += int(action and label and not target_action)
            count["unlabeled_divergent_actions"] += int(action and not label and not exact)
            count["targeted_correct_yields"] += int(label and case.actions is None and not action)
            count["targeted_missed_actions"] += int(label and case.actions is not None and not action)
            count["unlabeled_yields"] += int(not label and not action)
            count["no_slot_calls"] += 1  # Passive runner never services a model slot.

    def summarize(count):
        return {**count, "useful_action_coverage": count["useful_action_proxy"] / count["decisions"],
                "no_slot_call_rate": count["no_slot_calls"] / count["scored"]}

    return {"full": summarize(all_rows), "excluding_disclosed_frames": summarize(held_out),
            "first_consequential_batch_divergence": first_divergence,
            "canonical_transcript_sha256": transcript.hexdigest()}
