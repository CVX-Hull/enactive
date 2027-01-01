"""Deterministic authored-evidence and rendered-output audits."""

import math
import os
import re
import subprocess
from pathlib import Path

import numpy as np

from .media_probe import capture_dimensions, image_source, probe_media, video_has_audio
from .schema import (
    FPS, FONT_SIZES, GAMEPLAY_KINDS, OVERLAY_KINDS, PANEL_VIDEO_FIELDS, SAMPLE_RATE, SIZE,
    STAGE, SUBTITLE, TITLE_SAFE, ContractError, clock_le, load_timeline, nonempty, read_document,
    require, sha256, validate_box, gameplay_crops, validate_entity_registry,
    validate_panel_brief, validate_video_audit_receipt, write_json,
)

NEUTRAL_MODULES = (
    "schema", "media_probe", "timeline_compiler", "audio_mixer", "map_renderer",
    "icon_library", "surface_cards", "gameplay_view", "visual_compositor",
    "audit_checks", "evidence_adapter", "editorial", "speech_synthesis", "cli",
)


def _result(code, failures=(), advisories=(), **telemetry):
    return {"check": code, "hard_failures": list(failures), "advisories": list(advisories), **telemetry}


def _report(checks):
    hard = [{"check": check["check"], "message": msg} for check in checks for msg in check["hard_failures"]]
    advisory = [{"check": check["check"], "message": msg} for check in checks for msg in check["advisories"]]
    return {"passed": not hard, "hard_failures": hard, "advisories": advisory, "checks": checks}


def check_verbatim_attribution(timeline):
    sources = timeline.get("speech_sources", {})
    failures = []
    for turn in timeline["speech_turns"]:
        if timeline["speakers"][turn["speaker"]]["role"] == "narrator":
            continue
        ref = turn["source_ref"]
        if (turn["verbatim"] is not True or not nonempty(ref)
                or turn["text"] != sources.get(ref)):
            failures.append(f"{turn['id']}: contestant speech must match its verbatim source")
    return _result("verbatim_attribution", failures)


def _word_count(text):
    return len(re.findall(r"\b[\w]+(?:[’'-][\w]+)*\b", text))


def check_onset_reading_time(timeline):
    failures, windows = [], []
    for shot in timeline["shots"]:
        payload = shot["payload"]
        transition = shot["transition_frames"]
        first_visible = shot["start_frame"]
        if shot["transition_in"] == "dissolve":
            first_visible += 1
        elif shot["transition_in"] == "dip_to_dark":
            first_visible += transition // 2 + (transition % 2)
        base = []
        if shot["kind"] in OVERLAY_KINDS:
            base.append(payload.get("title"))
        if shot["kind"] == "diegetic_card":
            base.extend((
                payload.get("text"), *payload.get("rows", []),
                payload.get("footer") or ("Reported · unconfirmed terrain" if payload.get("unconfirmed") else ""),
            ))
        if shot["kind"] == "intro_stage":
            base.append(payload.get("badge"))
        if shot["kind"] == "tile_layer_diagram":
            base.extend((*payload.get("layers", ("Layer A · Storage", "Layer B · Ground")), payload.get("quote")))
        onsets = [(first_visible, " ".join(filter(None, base)), shot["end_frame"])]
        onsets.extend(
            (max(first_visible, entry["onset_frame"]), entry.get("text") or
             entry.get("callout") or entry.get("label") or entry.get("quote"),
             shot["end_frame"])
            for entries in (shot["reveals"], *(payload.get(key, []) for key in
                            ("proof_chips", "steps", "slots", "icon_chain")))
            for entry in entries
        )
        frames = payload.get("frames", [])
        for index, entry in enumerate(frames):
            end = frames[index+1]["onset_frame"] if index+1 < len(frames) else shot["end_frame"]
            onsets.append((max(first_visible, entry["onset_frame"]), entry.get("caption"), end))
        by_frame = {}
        for frame, text, end in onsets:
            if text:
                by_frame[frame, end] = by_frame.get((frame, end), 0) + _word_count(text)
        for (frame, end), words in sorted(by_frame.items()):
            seconds = (end - frame) / FPS
            minimum = max(2.2, 1.2 + .14 * words)
            windows.append({"shot_id": shot["shot_id"], "onset_s": frame / FPS, "seconds": seconds,
                            "new_words": words, "required_s": minimum})
            if seconds + 1e-9 < minimum:
                failures.append(f"{shot['shot_id']}: {seconds:.3f}s from onset for {words} words, needs {minimum:.3f}s")
    for ribbon in timeline.get("chapter_ribbons", []):
        seconds = (ribbon["end_frame"]-ribbon["start_frame"]) / FPS
        if seconds < max(2.2, 1.2 + .14 * _word_count(ribbon["text"])):
            failures.append(f"chapter ribbon has only {seconds:.3f}s from onset")
    return _result("onset_reading_time", failures, windows=windows)


def check_entity_variant_clocks(timeline, registry=None):
    checks, failures = [], []
    registry = registry if registry is not None else timeline.get("entity_registry")
    if registry is not None:
        try:
            validate_entity_registry(registry)
        except ContractError as exc:
            return _result("entity_variant_clocks", [str(exc)])
    entities = registry["entities"] if registry else {}
    for shot in timeline["shots"]:
        for ref in shot["entity_variants_used"]:
            try:
                entity_id, variant_id = ref.rsplit("@", 1)
                lo, hi = entities[entity_id].get("variants", {})[variant_id]["valid_clock_range"]
                valid = clock_le(lo, shot["game_clock"]) and clock_le(shot["game_clock"], hi)
                require(valid, f"{ref} excludes clock {shot['game_clock']}")
            except (KeyError, ValueError) as exc:
                failures.append(f"{shot['shot_id']}: invalid variant {ref}: {exc}")
            else:
                checks.append({"shot_id": shot["shot_id"], "variant": ref, "variant_clock_valid": True})
    return _result("entity_variant_clocks", failures, variants=checks)


_OPENING_SPOILER_RE = re.compile(
    r"\b(?:until the (?:very )?last (?:hour|minute|day)|across (?:six|seven|five|four|\d+) (?:and a half )?days|survives? to day \d+)\b",
    re.IGNORECASE,
)
_RETROACTIVE_RE = re.compile(
    r"\b(?:already|worked earlier|revisits? .+ from day \d+|turned up .+ earlier|from day \d+|after \w+ing .+ on day \d+)\b",
    re.IGNORECASE,
)
_MID_TITLE_SPAN_RE = re.compile(r"[A-Z][a-z]+(?:\s+[A-Z][a-z0-9'-]+)+")


def _term_pattern(term):
    cleaned = term.strip()
    lower = cleaned.lower()
    if (re.search(r"[A-Za-z]$", cleaned)
            and not lower.endswith(("ss", "'s", "\u2019s"))):
        if lower.endswith("s") and len(cleaned) > 3:
            body = re.escape(cleaned[:-1]) + r"s?"
        else:
            body = re.escape(cleaned) + r"s?"
    else:
        body = re.escape(cleaned)
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def check_opening_exposition(timeline):
    failures = []
    raw_profile = timeline.get("format_profile")
    profile = raw_profile.get("kind") if isinstance(raw_profile, dict) else raw_profile
    policy = timeline.get("exposition_policy")
    policy = policy if isinstance(policy, dict) else {}
    if profile == "series_ep2_same_world" and policy.get("audience") == "general_viewer_no_prior_episode":
        failures.append("series_ep2_same_world conflicts with general_viewer_no_prior_episode audience")
    ban_flag = policy.get("ban_opening_spoilers")
    if ban_flag is False:
        check_spoilers = False
    elif ban_flag is True:
        check_spoilers = True
    else:
        check_spoilers = (
            profile in {"series_ep1", "series_ep2_new_world", "standalone_episode"} and bool(policy)
        )
    if check_spoilers:
        for turn in timeline.get("speech_turns", []):
            if turn["start_s"] < 25.0:
                hit = _OPENING_SPOILER_RE.search(turn["text"])
                if hit:
                    failures.append(f"{turn['id']}: opening spoiler phrase {hit.group(0)!r} in first 25s")
    if policy.get("opening_grammar") == "chronological_3beat":
        opening_shots = [shot for shot in timeline.get("shots", []) if shot["start_s"] < 25.0]
        if not any(shot["kind"] in {"intro_stage", "full_bleed_panel"} for shot in opening_shots):
            failures.append(
                "chronological_3beat requires at least one intro_stage or full_bleed_panel in first 25s"
            )
    return _result("opening_exposition", failures)


def check_narrative_entity_continuity(timeline, registry=None):
    failures, advisories = [], []
    policy = timeline.get("exposition_policy")
    policy = policy if isinstance(policy, dict) else {}
    require_ledger = bool(policy.get("require_entity_ledger"))
    registry = registry if registry is not None else timeline.get("entity_registry")
    if registry is None:
        if require_ledger:
            return _result("narrative_entity_continuity", ["exposition_policy requires entity_registry"])
        return _result("narrative_entity_continuity", advisories=[])
    try:
        validate_entity_registry(registry)
    except ContractError as exc:
        return _result("narrative_entity_continuity", [str(exc)])
    entities = registry["entities"]
    if not entities:
        if require_ledger:
            return _result("narrative_entity_continuity", ["exposition_policy requires non-empty entity_registry"])
        return _result("narrative_entity_continuity", advisories=[])
    narrative = {eid: ent for eid, ent in entities.items() if "canonical_name" in ent}
    if not narrative:
        if require_ledger:
            return _result("narrative_entity_continuity", ["entity_registry has no narrative entries"])
        return _result("narrative_entity_continuity", advisories=[])

    turns_by_id = {turn["id"]: turn for turn in timeline.get("speech_turns", [])}
    shots_by_id = {shot["shot_id"]: shot for shot in timeline.get("shots", [])}
    intro_info = {}
    patterns = {}
    for eid, ent in narrative.items():
        terms = [ent["canonical_name"], *ent.get("aliases", ())]
        patterns[eid] = [_term_pattern(term) for term in terms if nonempty(term)]
        intro = ent["introduced_at"]
        intro_turn = intro.get("turn_id")
        intro_shot = intro.get("shot_id")
        turn_ok = intro_turn is None or intro_turn in turns_by_id
        shot_ok = intro_shot is None or intro_shot in shots_by_id
        if not turn_ok:
            failures.append(f"{eid}: introduced_at turn_id {intro_turn!r} not found in timeline")
        if not shot_ok:
            failures.append(f"{eid}: introduced_at shot_id {intro_shot!r} not found in timeline")
        if intro_turn and turn_ok:
            intro_info[eid] = (turns_by_id[intro_turn]["start_s"], intro_turn, intro_shot)
        elif intro_shot and shot_ok:
            intro_info[eid] = (shots_by_id[intro_shot]["start_s"], intro_turn, intro_shot)

    events = []
    for turn in timeline.get("speech_turns", []):
        events.append((turn["start_s"], "vo", turn["id"], turn["text"]))
    for shot in timeline.get("shots", []):
        shot_id = shot["shot_id"]
        payload = shot["payload"]
        for chip in payload.get("proof_chips", ()):
            onset_t = chip.get("onset_s", shot["start_s"])
            if nonempty(chip.get("callout")):
                events.append((onset_t, "callout", shot_id, chip["callout"]))
            if nonempty(chip.get("origin_label")):
                events.append((onset_t, "callout", shot_id, chip["origin_label"]))
        for frame_entry in payload.get("frames", ()):
            if nonempty(frame_entry.get("caption")):
                events.append((frame_entry.get("onset_s", shot["start_s"]), "card", shot_id, frame_entry["caption"]))
        if nonempty(payload.get("title_overlay")):
            events.append((shot["start_s"], "card", shot_id, payload["title_overlay"]))
        if shot["kind"] in OVERLAY_KINDS:
            overlay_parts = [payload.get("title"), payload.get("badge"), payload.get("quote")]
            if shot["kind"] == "tile_layer_diagram" and isinstance(payload.get("layers"), list):
                overlay_parts.extend(part for part in payload["layers"] if nonempty(part))
            combined_ov = " ".join(part for part in overlay_parts if nonempty(part))
            if combined_ov:
                events.append((shot["start_s"], "card", shot_id, combined_ov))
        for key in ("steps", "slots", "icon_chain"):
            for entry in payload.get(key, ()):
                if nonempty(entry.get("label")):
                    events.append((entry.get("onset_s", shot["start_s"]), "card", shot_id, entry["label"]))
        if shot["kind"] == "terrain_map":
            for node in payload.get("map_spec", {}).get("nodes", ()):
                if nonempty(node.get("label")):
                    node_t = (node["discovery_frame"] / FPS
                              if "discovery_frame" in node else shot["start_s"])
                    events.append((node_t, "map_node", shot_id, node["label"]))
        if shot["kind"] == "diegetic_card":
            card_parts = [payload.get("title"), payload.get("text"), *payload.get("rows", ()),
                          payload.get("footer")]
            combined = " ".join(part for part in card_parts if nonempty(part))
            if combined:
                events.append((shot["start_s"], "card", shot_id, combined))
        for reveal in shot.get("reveals", ()):
            if nonempty(reveal.get("text")):
                events.append((reveal.get("onset_s", shot["start_s"]), "card", shot_id, reveal["text"]))
    for ribbon in timeline.get("chapter_ribbons", ()):
        if nonempty(ribbon.get("text")):
            r_t = ribbon.get("start_s", ribbon.get("start_frame", 0) / FPS)
            events.append((r_t, "ribbon", ribbon["text"], ribbon["text"]))
    for subtitle in timeline.get("subtitles", ()):
        if nonempty(subtitle.get("text")):
            s_t = subtitle.get("start_s", 0)
            events.append((s_t, "subtitle", subtitle["text"], subtitle["text"]))
    events.sort(key=lambda row: row[0])

    # 1. Chronological mention-before-introduction.
    for eid, (intro_t, intro_turn, intro_shot) in intro_info.items():
        for t_s, surface, ref_id, text in events:
            if surface == "vo" and ref_id == intro_turn:
                continue
            if surface != "vo" and ref_id == intro_shot:
                continue
            if t_s + 1e-6 < intro_t and any(pat.search(text) for pat in patterns[eid]):
                failures.append(
                    f"{eid}: mentioned on {surface} ({ref_id} at {t_s:.2f}s) before introduction at {intro_t:.2f}s"
                )

    # 2. Dependency order.
    for eid, ent in narrative.items():
        if eid not in intro_info:
            continue
        ent_t = intro_info[eid][0]
        for dep_id in ent.get("depends_on_entities", ()):
            if dep_id in intro_info and intro_info[dep_id][0] > ent_t + 1e-6:
                failures.append(
                    f"{eid}: introduced at {ent_t:.2f}s before dependency {dep_id} at {intro_info[dep_id][0]:.2f}s"
                )

    # 3. Map-node & shot spoiler clock.
    for shot in timeline.get("shots", []):
        if shot["kind"] != "terrain_map":
            continue
        for node in shot["payload"].get("map_spec", {}).get("nodes", ()):
            matched = set()
            node_eid = node.get("entity_id")
            if node_eid in narrative:
                matched.add(node_eid)
            label_text = node.get("label")
            if nonempty(label_text):
                for eid in narrative:
                    if any(pat.search(label_text) for pat in patterns[eid]):
                        matched.add(eid)
            for eid in sorted(matched):
                known = narrative[eid].get("first_discovered_clock")
                if known is not None and not clock_le(known, shot["game_clock"]):
                    failures.append(
                        f"{shot['shot_id']}: map node {node.get('id')} spoils {eid} "
                        f"(discovered {known}, shot clock {shot['game_clock']})"
                    )

    # 4. Retroactive-drop detector.
    for eid, ent in narrative.items():
        if ent.get("allow_retroactive"):
            continue
        intro = ent["introduced_at"]
        intro_turn = intro.get("turn_id")
        if intro_turn and intro_turn in turns_by_id:
            turn_text = turns_by_id[intro_turn]["text"]
            for sentence in re.split(r"(?<=[.!?])\s+", turn_text):
                if any(pat.search(sentence) for pat in patterns[eid]):
                    hit = _RETROACTIVE_RE.search(sentence)
                    if hit:
                        failures.append(
                            f"{eid}: retroactive phrasing {hit.group(0)!r} at introduction in {intro_turn}"
                        )

    # 5. Payoff closure check.
    for eid, ent in narrative.items():
        if ent.get("status") in {"parked", "unresolved"} and not nonempty(ent.get("closure_note")):
            failures.append(f"{eid}: status {ent['status']} requires a closure_note")

    # 6. Unregistered-noun scanner.
    known_terms = set()
    for ent in entities.values():
        if nonempty(ent.get("canonical_name")):
            known_terms.add(ent["canonical_name"].strip().casefold())
        for alias in ent.get("aliases", ()):
            if nonempty(alias):
                known_terms.add(alias.strip().casefold())
    for item in registry.get("non_entity_terms", ()):
        known_terms.add(item["term"].strip().casefold())
    strict_triage = bool(policy.get("strict_entity_triage"))
    for turn in timeline.get("speech_turns", []):
        for sentence in re.split(r"(?<=[.!?])\s+", turn["text"]):
            for match in _MID_TITLE_SPAN_RE.finditer(sentence):
                if match.start() == 0:
                    continue
                span = match.group(0)
                if span.casefold() not in known_terms:
                    msg = f"{turn['id']}: unregistered title-case span {span!r}"
                    if strict_triage:
                        failures.append(msg)
                    else:
                        advisories.append(msg)
    return _result("narrative_entity_continuity", failures, advisories)


def check_backdrop_spoilers(timeline):
    failures = []
    for shot in timeline["shots"]:
        ref = shot.get("backdrop_ref")
        if ref is None:
            continue
        try:
            known = timeline["backdrops"][ref]["first_discovered_clock"]
            require(clock_le(known, shot["game_clock"]), f"{ref} first discovered at {known}")
        except (KeyError, ContractError) as exc:
            failures.append(f"{shot['shot_id']}: invalid backdrop: {exc}")
    return _result("backdrop_spoilers", failures)


def check_panel_briefs(timeline):
    failures = []
    for shot in timeline["shots"]:
        if shot["kind"] == "full_bleed_panel":
            try:
                validate_panel_brief(shot["payload"].get("panel_brief"))
            except ContractError as exc:
                failures.append(f"{shot['shot_id']}: {exc}")
    return _result("panel_briefs", failures)


def check_receipts(timeline):
    failures = []
    receipts = timeline.get("receipts", {})
    verified = set()
    for ref, receipt in receipts.items():
        try:
            require(sha256(receipt["path"]) == receipt["sha256"], "SHA-256 mismatch")
        except (OSError, KeyError, ContractError) as exc:
            failures.append(f"{ref}: {exc}")
        else:
            verified.add(ref)
    for shot in timeline["shots"]:
        refs = shot.get("receipt_refs", [])
        shot_id = shot["shot_id"]
        if shot["kind"] in GAMEPLAY_KINDS | {"full_bleed_panel"}:
            if not refs or not nonempty(shot.get("visual_attestation_mode")):
                failures.append(f"{shot_id}: missing receipt or visual attestation")
        if any(ref not in verified for ref in refs):
            failures.append(f"{shot_id}: unverified receipt reference")
        if shot["kind"] in GAMEPLAY_KINDS | {"full_bleed_panel"}:
            payload = shot["payload"]
            if shot["kind"] == "full_bleed_panel":
                import os

                image_path = payload.get("image_path")
                art_ref = payload.get("image_receipt_ref")
                image_norm = Path(image_path).resolve() if nonempty(image_path) else None
                art_meta = receipts.get(art_ref, {}) if nonempty(art_ref) else {}
                is_designated_artwork = (
                    nonempty(art_ref)
                    and (art_meta.get("kind") == "artwork" or art_ref.startswith("panel:"))
                )
                if (not is_designated_artwork or art_ref not in verified or art_ref not in refs
                        or image_norm is None or Path(art_meta["path"]).resolve() != image_norm):
                    failures.append(f"{shot_id}: panel image does not match its designated artwork receipt")
                evidence = payload.get("panel_brief", {}).get("event_evidence", {})
                raw_captures = (
                    [value for key, value in evidence.items()
                     if key.endswith("_capture") and nonempty(value)]
                    if isinstance(evidence, dict) else []
                )
                op_refs = (
                    set(evidence.get("op_refs", []))
                    if isinstance(evidence, dict) and isinstance(evidence.get("op_refs"), list)
                    else set()
                )
                if isinstance(evidence, dict) and image_norm is not None:
                    if nonempty(art_ref) and art_ref in op_refs:
                        failures.append(f"{shot_id}: panel image cannot reuse a raw evidence capture")
                    else:
                        for raw in raw_captures:
                            raw_path = Path(raw)
                            norm_rel = os.path.normpath(raw).lstrip("/")
                            same = (raw_path.resolve() == image_norm if raw_path.is_absolute()
                                    else image_norm.as_posix().endswith("/" + norm_rel))
                            if same:
                                failures.append(f"{shot_id}: panel image cannot reuse a raw evidence capture")
                                break
                for idx, layer_entry in enumerate(payload.get("layers", ())):
                    layer_path = layer_entry if isinstance(layer_entry, str) else layer_entry.get("image_path")
                    layer_ref = None if isinstance(layer_entry, str) else layer_entry.get("receipt_ref")
                    layer_norm = Path(layer_path).resolve() if nonempty(layer_path) else None
                    layer_meta = receipts.get(layer_ref, {}) if nonempty(layer_ref) else {}
                    layer_is_art = (
                        nonempty(layer_ref)
                        and (layer_meta.get("kind") == "artwork" or layer_ref.startswith("panel:"))
                    )
                    if (not layer_is_art or layer_ref not in verified or layer_ref not in refs
                            or layer_norm is None or Path(layer_meta["path"]).resolve() != layer_norm):
                        failures.append(
                            f"{shot_id}: panel layer {idx} does not match its designated artwork receipt"
                        )
                    if layer_ref in op_refs:
                        failures.append(f"{shot_id}: panel layer {idx} cannot reuse a raw evidence capture")
                    elif layer_norm is not None:
                        for raw in raw_captures:
                            raw_path = Path(raw)
                            norm_rel = os.path.normpath(raw).lstrip("/")
                            same = (raw_path.resolve() == layer_norm if raw_path.is_absolute()
                                    else layer_norm.as_posix().endswith("/" + norm_rel))
                            if same:
                                failures.append(
                                    f"{shot_id}: panel layer {idx} cannot reuse a raw evidence capture"
                                )
                                break
                if any(payload.get(k) is not None for k in PANEL_VIDEO_FIELDS):
                    video_path = payload.get("video_path")
                    video_ref = payload.get("video_receipt_ref")
                    video_norm = Path(video_path).resolve() if nonempty(video_path) else None
                    video_meta = receipts.get(video_ref, {}) if nonempty(video_ref) else {}
                    video_is_art = (
                        nonempty(video_ref)
                        and (video_meta.get("kind") == "artwork" or video_ref.startswith("panel:"))
                    )
                    if (not video_is_art or video_ref not in verified or video_ref not in refs
                            or video_norm is None or Path(video_meta["path"]).resolve() != video_norm):
                        failures.append(
                            f"{shot_id}: panel video does not match its designated artwork receipt"
                        )
                    if video_ref in op_refs:
                        failures.append(f"{shot_id}: panel video cannot reuse a raw evidence capture")
                    elif video_norm is not None:
                        video_stat = None
                        try:
                            video_stat = os.stat(video_norm)
                        except OSError:
                            pass
                        capture_candidates = [
                            (raw, Path(raw)) for raw in raw_captures
                        ]
                        for r_ref, r_meta in receipts.items():
                            if r_ref.startswith(("source:", "op:")) and nonempty(r_meta.get("path")):
                                capture_candidates.append((r_meta["path"], Path(r_meta["path"])))
                        for raw, raw_path in capture_candidates:
                            norm_rel = os.path.normpath(raw).lstrip("/")
                            resolved_candidates = [raw_path.resolve()] if raw_path.is_absolute() else [
                                raw_path.resolve(),
                                (video_norm.parent / raw_path).resolve(),
                            ]
                            same = (
                                any(cand == video_norm for cand in resolved_candidates)
                                or (not raw_path.is_absolute()
                                    and video_norm.as_posix().endswith("/" + norm_rel))
                            )
                            if not same and video_stat is not None:
                                for cand in resolved_candidates:
                                    if cand.is_file():
                                        try:
                                            r_stat = os.stat(cand)
                                            if (r_stat.st_dev, r_stat.st_ino) == (video_stat.st_dev, video_stat.st_ino):
                                                same = True
                                                break
                                        except OSError:
                                            pass
                            if same:
                                failures.append(
                                    f"{shot_id}: panel video cannot reuse or alias a raw evidence capture"
                                )
                                break
                    art_sha = art_meta.get("sha256")
                    video_sha = video_meta.get("sha256")
                    if payload.get("source_keyframe_sha256") is not None and payload["source_keyframe_sha256"] != art_sha:
                        failures.append(f"{shot_id}: panel source_keyframe_sha256 mismatches keyframe receipt")
                    audit_rec = payload.get("video_audit_receipt")
                    if audit_rec is None:
                        failures.append(f"{shot_id}: video-backed panel missing video_audit_receipt")
                    else:
                        try:
                            validate_video_audit_receipt(audit_rec, f"{shot_id}.video_audit_receipt")
                            if audit_rec["source_keyframe_sha256"] != art_sha:
                                failures.append(f"{shot_id}: video_audit_receipt keyframe SHA-256 mismatch")
                            if audit_rec["clip_sha256"] != video_sha:
                                failures.append(f"{shot_id}: video_audit_receipt clip SHA-256 mismatch")
                        except ContractError as exc:
                            failures.append(str(exc))
                    if video_norm is not None and video_norm.is_file():
                        try:
                            if video_has_audio(video_norm):
                                failures.append(f"{shot_id}: panel video must not carry an audio stream")
                        except (OSError, subprocess.SubprocessError) as exc:
                            failures.append(f"{shot_id}: unable to probe panel video audio streams: {exc}")
            else:
                paths = filter(None, [
                    payload.get("image_path"), payload.get("clip_path"),
                    *(entry["image_path"] for entry in payload.get("frames", [])),
                    *(entry["source_path"] for entry in payload.get("proof_chips", [])),
                ])
                locked = {receipts[ref]["path"] for ref in refs if ref in verified}
                for path in paths:
                    if path not in locked:
                        failures.append(f"{shot_id}: media is not locked by a receipt: {path}")
        if shot["kind"] == "terrain_map":
            map_spec = shot["payload"].get("map_spec") or {}
            for env_key in ("environment", "environment_end"):
                env_obj = map_spec.get(env_key)
                if isinstance(env_obj, dict) and nonempty(env_obj.get("source_receipt_ref")):
                    if env_obj["source_receipt_ref"] not in verified:
                        failures.append(
                            f"{shot_id}: map_spec.{env_key} source_receipt_ref is not verified"
                        )
        backdrop = timeline.get("backdrops", {}).get(shot.get("backdrop_ref"), {})
        if backdrop.get("image_path") and (
            backdrop.get("receipt_ref") not in verified
            or receipts[backdrop["receipt_ref"]]["path"] != backdrop["image_path"]
        ):
            failures.append(f"{shot_id}: backdrop media is not locked by a receipt")
    return _result("receipts", failures)


def _inside(rect, bound):
    x, y, right, bottom = rect
    a, b, c, d = bound
    return a <= x < right <= c and b <= y < bottom <= d


def _overlap(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def check_crop_sanity(timeline):
    failures, ratios = [], []
    for shot in timeline["shots"]:
        if shot["kind"] not in GAMEPLAY_KINDS:
            continue
        payload = shot["payload"]
        try:
            for (x, y, r, b), size in gameplay_crops(payload, capture_dimensions(shot)):
                ratios.extend(((r-x)/size[0], (b-y)/size[1]))
            for chip in payload.get("proof_chips", []):
                validate_box(chip["roi"], "proof ROI", image_source(chip["source_path"]).size)
        except (ContractError, OSError, KeyError, subprocess.SubprocessError) as exc:
            failures.append(f"{shot['shot_id']}: {exc}")
    return _result("crop_sanity", failures, min_crop_ratio=min(ratios, default=1))


def check_live_backdrops(timeline):
    from PIL import Image

    failures = []
    for shot in timeline["shots"]:
        if shot["kind"] not in OVERLAY_KINDS:
            continue
        try:
            backdrop = timeline.get("backdrops", {})[shot.get("backdrop_ref")]
            with Image.open(backdrop["image_path"]) as image:
                require(any(low != high for low, high in image.convert("RGB").getextrema()),
                        "backdrop is a single solid color")
        except (KeyError, OSError, TypeError, ContractError) as exc:
            failures.append(f"{shot['shot_id']}: missing live backdrop media ({exc})")
    return _result("live_backdrops", failures)


def check_contestant_voice_presence(timeline, manifest=None):
    failures, advisories = [], []
    speakers = timeline.get("speakers", {})
    turns_by_id = {turn["id"]: turn for turn in timeline.get("speech_turns", ())}
    policy = timeline.get("exposition_policy")
    strict_cinema = bool(policy.get("strict_cinema_gate")) if isinstance(policy, dict) else False

    for idx, sub in enumerate(timeline.get("subtitles", ())):
        role = sub.get("speaker_role")
        name = sub.get("speaker_name")
        turn_id = sub.get("turn_id")
        if role not in {"narrator", "contestant"} or not nonempty(name) or turn_id not in turns_by_id:
            failures.append(f"subtitle[{idx}]: missing speaker attribution (speaker_role/speaker_name/turn_id)")
            continue
        actual_role = speakers.get(turns_by_id[turn_id]["speaker"], {}).get("role")
        if actual_role != role:
            failures.append(f"subtitle[{idx}]: speaker_role {role!r} disagrees with turn {turn_id!r} ({actual_role!r})")

    shots = timeline.get("shots", ())
    shot_starts = [shot["start_s"] for shot in shots]
    beat_onsets = []
    for shot in shots:
        payload = shot.get("payload", {})
        for key in ("reveals",):
            beat_onsets.extend(entry["onset_s"] for entry in shot.get(key, ()) if "onset_s" in entry)
        for key in ("proof_chips", "steps", "slots", "icon_chain", "frames"):
            beat_onsets.extend(entry["onset_s"] for entry in payload.get(key, ()) if "onset_s" in entry)
        for seg in payload.get("segments", ()):
            if "start_frame" in seg:
                beat_onsets.append(seg["start_frame"] / FPS)
        if shot["kind"] == "terrain_map":
            for node in payload.get("map_spec", {}).get("nodes", ()):
                if "discovery_frame" in node:
                    beat_onsets.append(node["discovery_frame"] / FPS)

    spf = SAMPLE_RATE // FPS
    for turn in timeline.get("speech_turns", ()):
        if speakers.get(turn["speaker"], {}).get("role") != "contestant":
            continue
        turn_id = turn["id"]
        env = turn.get("voice_envelope")
        if not isinstance(env, list) or not env:
            failures.append(f"{turn_id}: missing contestant voice_envelope")
        else:
            expected_len = max(1, math.ceil(turn["end_sample"] / spf) - math.ceil(turn["start_sample"] / spf))
            if abs(len(env) - expected_len) > 2:
                failures.append(f"{turn_id}: voice_envelope length {len(env)} mismatches turn frames ({expected_len})")
            if any(type(v) not in (int, float) or not math.isfinite(v) or not 0.0 <= v <= 1.0 for v in env):
                failures.append(f"{turn_id}: voice_envelope values must be finite floats in [0.0, 1.0]")
            elif len(env) >= 2 and (max(env) - min(env)) <= 0.01:
                failures.append(f"{turn_id}: voice_envelope must not be constant")
        start_s = turn["start_s"]
        nearest_shot = min((abs(start_s - st) for st in shot_starts), default=float("inf"))
        nearest_beat = min((abs(start_s - bt) for bt in beat_onsets), default=float("inf"))
        if nearest_shot > 0.35 and nearest_beat > 0.50:
            msg = (f"{turn_id}: contestant voice onset at {start_s:.2f}s unaligned "
                   f"(nearest shot {nearest_shot:.2f}s > 0.35s, beat {nearest_beat:.2f}s > 0.50s)")
            if strict_cinema:
                failures.append(msg)
            else:
                advisories.append(msg)

    if manifest is not None:
        for shot in manifest.get("shots", ()):
            shot_id = shot["shot_id"]
            for state in shot.get("layout_states", ()):
                elements = state.get("elements", ())
                subs = [el for el in elements if el["role"] == "subtitle"]
                tags = [el for el in elements if el["role"] == "speaker_tag" and el.get("surface") != "intro_stage"]
                meters = [el for el in elements if el["role"] == "voice_meter" and el.get("surface") != "intro_stage"]
                for sub_el in subs:
                    s_role = sub_el.get("speaker_role")
                    if s_role == "narrator":
                        if tags or meters:
                            failures.append(f"{shot_id}: contestant speaker_tag/voice_meter leaked onto narrator frame")
                    elif s_role == "contestant":
                        if sub_el.get("quoted") is not True:
                            failures.append(f"{shot_id}: contestant subtitle must be curly-quoted")
                        if sub_el.get("line_count", 1) > 2:
                            failures.append(f"{shot_id}: contestant subtitle exceeds 2 wrapped lines")
                        if not tags or not meters:
                            failures.append(f"{shot_id}: contestant subtitle missing speaker_tag or voice_meter")
                        s_rect = sub_el["rect"]
                        for role_name, group in (("speaker_tag", tags), ("voice_meter", meters)):
                            for el in group:
                                r = el["rect"]
                                if not _inside(r, SUBTITLE):
                                    failures.append(f"{shot_id}: {role_name} {r} outside SUBTITLE")
                                v_gap = s_rect[1] - r[3]
                                if v_gap < 0 or v_gap > 40:
                                    failures.append(f"{shot_id}: {role_name} vertical distance {v_gap}px outside [0, 40]")
    return _result("contestant_voice_presence", failures, advisories)


def check_layout_and_typography(timeline, manifest=None):
    failures = set()
    advisories = set()
    for shot in timeline["shots"]:
        for key in ("title_font_px", "body_font_px"):
            if key in shot["payload"] and shot["payload"][key] not in FONT_SIZES:
                failures.add(f"{shot['shot_id']}: {key} outside typography ladder")
    if manifest is None:
        return _result("layout_and_typography", sorted(failures), sorted(advisories))
    if manifest.get("title_safe") != list(TITLE_SAFE):
        failures.add("noncanonical Title-Safe geometry")
    if [shot["shot_id"] for shot in manifest["shots"]] != [shot["shot_id"] for shot in timeline["shots"]]:
        failures.add("manifest shot sequence differs from the compiled timeline")
    background = {"full_bleed_art", "terrain_map", "atmospheric_flank", "world_viewport"}
    guides = {"proof_source_roi", "leader", "viewport_matte"}
    tracked = {s["shot_id"] for s in timeline["shots"] if "camera_path" in s["payload"]}
    for shot in manifest["shots"]:
        shot_id = shot["shot_id"]
        if not shot["layout_states"]:
            failures.add(f"{shot_id}: missing layout measurements")
        for state in shot["layout_states"]:
            placed_text = []
            world_vps = []
            proof_els = []
            proof_rects = []
            roi_rects = []
            rail_els = []
            rail_rects = []
            card_els = []
            for element in state["elements"]:
                rect = element["rect"]
                role = element["role"]
                if role in background:
                    if not _inside(rect, (0, 0, *SIZE)):
                        failures.add(f"{shot_id}: visual layer extends beyond canvas")
                    if role == "world_viewport":
                        world_vps.append(element)
                    continue
                if role in guides:
                    if not _inside(rect, (0, 0, *SIZE)):
                        failures.add(f"{shot_id}: visual guide {role} extends beyond canvas")
                    if role == "proof_source_roi":
                        roi_rects.append(rect)
                        # Quote plates and chapter ribbons extend past their text bounds.
                        if shot_id in tracked and rect[3] > STAGE[3]:
                            failures.add(f"{shot_id}: tracked source enters the reserved lower third")
                    continue
                if not _inside(rect, TITLE_SAFE):
                    failures.add(f"{shot_id}: Title-Safe violation {rect}")
                if role == "proof":
                    proof_els.append(element)
                    proof_rects.append(rect)
                    eff_s = element.get("eff_scale")
                    if eff_s is not None and eff_s < 1.0 and element.get("resample") != "lanczos":
                        failures.add(f"{shot_id}: proof downscale ({eff_s:.2f}) must use LANCZOS, not NEAREST")
                elif role == "evidence_rail":
                    rail_els.append(element)
                    rail_rects.append(rect)
                elif role == "card":
                    card_els.append(element)
                if "font_size" in element:
                    if element["font_size"] not in FONT_SIZES:
                        failures.add(f"{shot_id}: font outside typography ladder")
                    if any(_overlap(rect, other) for other in placed_text):
                        failures.add(f"{shot_id}: overlapping foreground text")
                    placed_text.append(rect)
                if role == "subtitle" and not _inside(rect, SUBTITLE):
                    failures.add(f"{shot_id}: subtitle exceeds band")
            for vp in world_vps:
                vp_rect = vp["rect"]
                vp_w = max(1, vp_rect[2] - vp_rect[0])
                vp_h = max(1, vp_rect[3] - vp_rect[1])
                vp_area = vp_w * vp_h
                if vp.get("proof_layout") == "split_rail" or rail_rects:
                    for other in (*proof_rects, *rail_rects):
                        if _overlap(vp_rect, other):
                            failures.add(f"{shot_id}: proof or evidence_rail overlaps world_viewport")
                    for rail in rail_els:
                        r_w = rail["rect"][2] - rail["rect"][0]
                        if r_w / vp_w > 1.25:
                            advisories.add(f"{shot_id}: split_rail width ratio {r_w / vp_w:.2f} (> 1.25)")
                        fill = rail.get("content_fill_ratio")
                        if fill is not None and fill < 0.45:
                            advisories.add(f"{shot_id}: split_rail content fill {fill:.2f} (< 0.45)")
                elif vp.get("proof_layout") == "dimmed_callout":
                    for pr in proof_rects:
                        p_w = max(1, pr[2] - pr[0])
                        p_h = max(1, pr[3] - pr[1])
                        if (p_w * p_h) / vp_area > 0.45:
                            advisories.add(
                                f"{shot_id}: dimmed_callout proof/viewport ratio {(p_w * p_h) / vp_area:.2f} (> 0.45)"
                            )
                        overhang = max(0, vp_rect[0] - pr[0], pr[2] - vp_rect[2])
                        if overhang > 0.35 * p_w:
                            advisories.add(
                                f"{shot_id}: dimmed_callout horizontal overhang {overhang}px (> 35% of card)"
                            )
            for card in card_els:
                cb = card.get("content_bbox")
                if cb is not None:
                    cr = card["rect"]
                    left_p, top_p = cb[0] - cr[0], cb[1] - cr[1]
                    right_p, bot_p = cr[2] - cb[2], cr[3] - cb[3]
                    if abs(top_p - bot_p) > 24 or abs(left_p - right_p) > 24:
                        advisories.add(
                            f"{shot_id}: card padding asymmetry (L={left_p},R={right_p},T={top_p},B={bot_p})"
                        )
                fill = card.get("content_fill_ratio")
                if fill is not None and fill < 0.35:
                    advisories.add(f"{shot_id}: card content fill {fill:.2f} (< 0.35)")
            for element in state["elements"] if roi_rects else ():
                role = element["role"]
                if role in background or role in guides:
                    continue
                if (role == "proof" or shot_id in tracked) and any(
                        _overlap(element["rect"], roi_rect) for roi_rect in roi_rects):
                    failures.add(f"{shot_id}: {role} overlaps proof_source_roi")
            for i, left in enumerate(proof_rects):
                for right in proof_rects[i + 1:]:
                    if _overlap(left, right):
                        failures.add(f"{shot_id}: overlapping proof chips")
    return _result("layout_and_typography", sorted(failures), sorted(advisories))


def check_cinema_metrics(manifest, *, strict=False):
    metrics = manifest["cinema_metrics"]
    issues = []
    if strict and manifest.get("frame_count", 0) != 1:
        for required_key in (
            "moving_frame_pct", "asl_s", "hold_verb_pct",
            "raw_gameplay_pct", "max_consecutive_raw_gameplay_shots",
            "low_cadence_gameplay_pct", "max_consecutive_low_cadence_shots",
        ):
            if metrics.get(required_key) is None:
                issues.append(f"missing required cinema metric {required_key}")
    if metrics.get("moving_frame_pct") is not None and metrics["moving_frame_pct"] < 0.70:
        issues.append(f"moving frames cover {metrics['moving_frame_pct']:.1%} (< 70%)")
    if metrics["living_visual_pct"] < 0.70:
        issues.append("living visuals cover less than 70% of runtime")
    if metrics["max_static_hold_s"] > 6.0:
        issues.append(f"static hold {metrics['max_static_hold_s']:.2f}s exceeds 6.0 seconds")
    if metrics.get("asl_s") is not None and metrics["asl_s"] > 8.5:
        issues.append(f"average shot length {metrics['asl_s']:.2f}s exceeds 8.5 seconds")
    if metrics.get("hold_verb_pct") is not None and metrics["hold_verb_pct"] > 0.35:
        issues.append(f"HOLD camera verb covers {metrics['hold_verb_pct']:.1%} (> 35%)")
    if metrics.get("low_cadence_gameplay_pct") is not None and metrics["low_cadence_gameplay_pct"] > 0.45:
        issues.append(f"low-cadence gameplay covers {metrics['low_cadence_gameplay_pct']:.1%} (> 45%)")
    if (metrics.get("max_consecutive_low_cadence_shots") is not None
            and metrics["max_consecutive_low_cadence_shots"] > 3):
        issues.append(
            f"consecutive low-cadence gameplay run {metrics['max_consecutive_low_cadence_shots']} exceeds 3 shots"
        )
    if (metrics.get("gameplay_clip_min_eff_fps") is not None
            and metrics["gameplay_clip_min_eff_fps"] < 2.0):
        issues.append(
            f"gameplay clip effective fps {metrics['gameplay_clip_min_eff_fps']:.2f} below 2.0"
        )
    if strict:
        return _result("cinema_metrics", failures=issues)
    return _result("cinema_metrics", advisories=issues)


def check_brightness_envelope(timeline, mp4_path):
    """Decode every frame to a small full-range luma plane and measure all cuts."""
    path = Path(mp4_path).resolve(strict=True)
    result = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-filter_threads", "1", "-protocol_whitelist", "file,pipe",
        "-i", str(path), "-map", "0:v:0", "-an", "-vf", "scale=64:36:flags=area:out_range=pc,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ], check=True, capture_output=True)
    means = np.frombuffer(result.stdout, dtype=np.uint8).reshape(-1, 64 * 36).mean(axis=1)
    failures, advisories, transitions = [], [], []
    if len(means) != timeline["total_frames"]:
        return _result("brightness_envelope", ["decoded frame count differs from timeline"], transitions=[])
    scenes = {entry["scene_id"]: entry for entry in timeline["color_script"]}
    for index, shot in enumerate(timeline["shots"]):
        cut = shot["start_frame"]
        end = shot["end_frame"]
        low, high = scenes[shot["scene_id"]]["target_brightness_band"]
        settled = float(means[end - 1])
        if not low <= settled <= high:
            advisories.append(f"{shot['shot_id']}: settled brightness {settled:.2f} outside scene band")
        if index == 0:
            continue
        after = min(cut + shot["transition_frames"], end - 1)
        jump = float(abs(means[after] - means[cut - 1]))
        step = float(np.max(np.abs(np.diff(means[cut - 1:after + 1]))))
        bridged = shot["transition_in"] != "hard_cut" and step <= 45
        transitions.append({
            "shot_id": shot["shot_id"], "frame": cut,
            "transition_in": shot["transition_in"], "before": float(means[cut - 1]),
            "after": float(means[after]), "jump": jump, "largest_frame_step": step,
            "bridged": bridged,
        })
        unbridged = step if shot["transition_in"] != "hard_cut" else jump
        if not bridged and unbridged > 45:
            advisories.append(f"{shot['shot_id']}: unbridged brightness jump {unbridged:.2f}")
    return _result("brightness_envelope", failures, advisories, transitions=transitions)


def check_audio_contract(timeline, audio):
    failures, advisories = [], []
    for format_name in ("wav", "mp4"):
        metrics = audio[format_name]
        lufs, peak = metrics["integrated_lufs"], metrics["true_peak_dbtp"]
        if lufs is None or not -16.5 <= lufs <= -15.5:
            failures.append(f"{format_name}: integrated loudness {lufs} outside target")
        if peak is None or not math.isfinite(peak) or peak > -1.50:
            failures.append(f"{format_name}: true peak {peak} exceeds contract")
        expected = timeline["total_samples"]
        have = metrics["decoded_samples"]
        if metrics["clipped_samples"] or not expected <= have <= expected + (1023 if format_name == "mp4" else 0):
            failures.append(f"{format_name}: clipped samples or unexpected decoded length")
    if audio["truncated_streams"] or audio["uncovered_handoffs"]:
        failures.append("truncated stream or uncovered location bed at a speaker handoff")
    if (timeline["affect"]["owner"] != "NONE" or timeline["affect"]["cues"] or
        audio["AFFECT"] != "ABSENT" or audio["buses"]["AFFECT"] is not None
    ):
        failures.append("music-free episode contains an AFFECT signal")
    if audio["affect_owner"] != timeline["affect"]["owner"]:
        failures.append("AFFECT owner differs from authored owner")
    delta = audio["speaker_short_term_delta_lu"]
    if not math.isfinite(delta) or delta > 1.5:
        failures.append(f"speaker representative loudness delta {delta:.2f} LU")
    elif delta > 1.0:
        advisories.append(f"speaker representative loudness delta {delta:.2f} LU exceeds target")
    if any(not -17 <= turn["integrated_lufs"] <= -15 for turn in audio["turns"]):
        failures.append("speech turn outside loudness band")
    if any(not -53 <= zone["integrated_lufs"] <= -48 for zone in audio["zones"]):
        failures.append("location ambience outside loudness band")
    measured_turns = [turn["id"] for turn in audio["turns"]]
    if measured_turns != [turn["id"] for turn in timeline["speech_turns"]]:
        failures.append("missing speech turn measurements")
    if any(turn["fade_samples"] != SAMPLE_RATE // 50 for turn in audio["turns"]):
        failures.append("speech turn fade differs from 20 ms")
    boundary_samples = {row["sample"] for row in audio["boundaries"]}
    required = {0, timeline["total_samples"], *(shot["start_frame"] * (SAMPLE_RATE // FPS)
                                                for shot in timeline["shots"])}
    for turn in timeline["speech_turns"]:
        required.update((turn["start_sample"], turn["start_sample"] + SAMPLE_RATE // 50,
                         turn["end_sample"] - SAMPLE_RATE // 50, turn["end_sample"]))
    if not required.issubset(boundary_samples):
        failures.append("missing cut, handoff, or fade boundary measurements")
    return _result("audio_contract", failures, advisories)


def check_game_neutrality(engine_dir=None):
    directory = Path(engine_dir) if engine_dir is not None else Path(__file__).parent
    # Split the signatures so this source can be scanned by the same check.
    forbidden = ("p" + "04", "Ter" + "ra", "ov" + "en", "cou" + "pe", "Beth" + "ann", "Mor" + "gan")
    # The shared terrain API includes the first five letters of one name.
    pattern = re.compile("|".join(
        signature if index != 1 else rf"{signature}(?!in)"
        for index, signature in enumerate(forbidden)
    ), re.IGNORECASE)
    failures = []
    for module in NEUTRAL_MODULES:
        path = directory / (module + ".py")
        if not path.is_file():
            failures.append(f"missing module {path.name}")
            continue
        for line, body in enumerate(path.read_text().splitlines(), 1):
            failures.extend(f"{path.name}:{line}: episode token {hit[0]}" for hit in pattern.finditer(body))
    return _result("game_neutrality", failures, modules=list(NEUTRAL_MODULES))


def audit_pre_render(timeline_path, *, output_path=None):
    timeline = load_timeline(timeline_path)
    result = _report([
        check_verbatim_attribution(timeline), check_onset_reading_time(timeline),
        check_entity_variant_clocks(timeline), check_narrative_entity_continuity(timeline),
        check_opening_exposition(timeline), check_backdrop_spoilers(timeline),
        check_panel_briefs(timeline), check_receipts(timeline),
        check_crop_sanity(timeline), check_live_backdrops(timeline),
        check_contestant_voice_presence(timeline),
        check_layout_and_typography(timeline),
    ])
    if output_path is not None:
        write_json(output_path, result)
    return result


def audit_post_render(timeline_path, mp4_path, manifest, *, master_wav=None, output_path=None):
    from .audio_mixer import measure_audio

    timeline = load_timeline(timeline_path)
    manifest = read_document(manifest)
    media = probe_media(mp4_path)["streams"]
    video = [row for row in media if row["codec_type"] == "video"]
    audio = [row for row in media if row["codec_type"] == "audio"]
    failures = []
    if manifest.get("schema") != "render_manifest/2" or any(
        manifest["cinema_metrics"].get(key) is None
        for key in ("low_cadence_gameplay_pct", "max_consecutive_low_cadence_shots")
    ):
        failures.append("unsupported render manifest")
    if manifest["timeline_sha256"] != sha256(timeline_path) or manifest["mp4_sha256"] != sha256(mp4_path):
        failures.append("render artifact digest mismatch")
    if len(video) != 1 or (video[0]["codec_name"], video[0]["pix_fmt"], video[0]["width"],
                           video[0]["height"], video[0]["avg_frame_rate"]) != (
                               "h264", "yuv420p", *SIZE, "30/1"
                           ):
        failures.append("MP4 format violates the video contract")
    if len(audio) != 1 or (audio[0]["codec_name"], audio[0]["channels"], audio[0]["sample_rate"]) != (
        "aac", 2, str(SAMPLE_RATE)
    ):
        failures.append("MP4 format violates the audio contract")
    audio_metrics = {**manifest["audio"], "mp4": measure_audio(mp4_path)}
    if master_wav is not None:
        if sha256(master_wav) != audio_metrics["wav_sha256"]:
            failures.append("WAV artifact digest mismatch")
        audio_metrics["wav"] = measure_audio(master_wav)
    policy = timeline.get("exposition_policy")
    strict_cinema = bool(policy.get("strict_cinema_gate")) if isinstance(policy, dict) else False
    result = _report([
        *audit_pre_render(timeline_path)["checks"],
        check_contestant_voice_presence(timeline, manifest),
        check_layout_and_typography(timeline, manifest),
        check_cinema_metrics(manifest, strict=strict_cinema),
        check_brightness_envelope(timeline, mp4_path),
        check_audio_contract(timeline, audio_metrics), _result("encoded_media", failures),
    ])
    if output_path is not None:
        write_json(output_path, result)
    return result
