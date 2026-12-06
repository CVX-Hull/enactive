"""Synthetic Operational Notes serialized by the publication contract."""
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from harness.curator import operational_notes as notes
from harness.jsonio import canonical


def document():
    world, lineage = "fixture-world", "fixture-lineage"
    session = "a" * 32
    value = dict(
        schema=notes.SCHEMA, world=world, lineage=lineage,
        lineage_key=hashlib.sha256(canonical([world, lineage]).encode()).hexdigest()[:32],
        revision=1, parent_sha256=None, max_tokens=notes.MAX_TOKENS, token_count=0,
        records=[dict(id="fixture-note", polarity="success", authority_tier="AGENT_HYPOTHESIS",
                      precondition="The fixture screen is visible", guidance="Inspect the current view",
                      temporal_anchor=dict(session=session, op_seq=1, source_id=f"{session}-1",
                                           source_sha256="b" * 64, clock_label=None, observed_wall=1.5),
                      provenance=dict(root_cause="Fixture", rationale="Expected overlay",
                                      predicted_vs_observed="Screen present", model_id="fixture"),
                      status="active", created_revision=1, last_verified_revision=1)],
        rejection_ledger=[],
    )
    value["token_count"] = notes.estimate_tokens(value)
    notes.validate(value)
    return value


if __name__ == "__main__":
    sys.stdout.buffer.write(notes.encoded(document()))
