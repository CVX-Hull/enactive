"""Build spike bundles from explicit in-memory sources and PNG assets."""
import hashlib

from .envelope import CAPABILITIES, CAPABILITY_VERSION, artifact_digest, canonical


def write_bundle(root, entrypoint, payload, templates=None, *, slug="offline-policy", game="visual-replay"):
    root.mkdir()
    files = []
    for name, data in sorted(payload.items()):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    submitted = {
        "schema": "curator-program/1", "slug": slug, "parent_revision": None,
        "summary": "Offline visual replay", "scope": {"game": game}, "entrypoint": entrypoint,
        "files": files, "tests": [], "declared_slots": [],
        "declared_budgets": {"steps": 1, "wall_ms": 2000}, "declared_risk_class": "high",
        "evidence_facts": [], "host_capabilities": {
            "host_capability_version": CAPABILITY_VERSION, "functions": list(CAPABILITIES),
            "templates": templates or {},
        },
    }
    (root / "manifest.json").write_text(canonical({
        **submitted, "artifact_sha256": artifact_digest(submitted),
    }), encoding="utf-8")
    return root


def step_input(manifest, source_id, width=960, height=640, *, step_index=0, objective="Replay", state=None):
    slug = manifest["slug"]
    return {
        "schema": "program-step-input/1",
        "program_pin": {"slug": slug, "revision": f"{slug}@v1",
                        "artifact_sha256": manifest["artifact_sha256"]},
        "step_index": step_index, "frame": {"source_id": source_id, "width": width, "height": height},
        "objective": objective,
        "delivered_knowledge": {"version": None, "commit": None, "repository_id": None,
                                "articles": {}, "facts": {}, "history": {}},
        "last_result": None, "budget_remaining": manifest["declared_budgets"], "state": state,
    }
