"""Deterministic authored-evidence and rendered-output audits."""

import math
import re
import subprocess
from pathlib import Path

import numpy as np

from .schema import (
    FPS, FONT_SIZES, GAMEPLAY_KINDS, OVERLAY_KINDS, SAMPLE_RATE, SIZE, TITLE_SAFE,
    ContractError, clock_le, load_timeline, nonempty, read_document, require, sha256,
    validate_box, validate_crop_sanity, validate_entity_registry, validate_panel_brief, write_json,
)

NEUTRAL_MODULES = (
    "schema", "timeline_compiler", "audio_mixer", "map_renderer",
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
                lo, hi = entities[entity_id]["variants"][variant_id]["valid_clock_range"]
                valid = clock_le(lo, shot["game_clock"]) and clock_le(shot["game_clock"], hi)
                require(valid, f"{ref} excludes clock {shot['game_clock']}")
            except (KeyError, ValueError) as exc:
                failures.append(f"{shot['shot_id']}: invalid variant {ref}: {exc}")
            else:
                checks.append({"shot_id": shot["shot_id"], "variant": ref, "variant_clock_valid": True})
    return _result("entity_variant_clocks", failures, variants=checks)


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
                if isinstance(evidence, dict) and image_norm is not None:
                    op_refs = set(evidence.get("op_refs", [])) if isinstance(evidence.get("op_refs"), list) else set()
                    if nonempty(art_ref) and art_ref in op_refs:
                        failures.append(f"{shot_id}: panel image cannot reuse a raw evidence capture")
                    else:
                        raw_captures = [value for key, value in evidence.items()
                                        if key.endswith("_capture") and nonempty(value)]
                        for raw in raw_captures:
                            raw_path = Path(raw)
                            norm_rel = os.path.normpath(raw).lstrip("/")
                            same = (raw_path.resolve() == image_norm if raw_path.is_absolute()
                                    else image_norm.as_posix().endswith("/" + norm_rel))
                            if same:
                                failures.append(f"{shot_id}: panel image cannot reuse a raw evidence capture")
                                break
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
    from .gameplay_view import capture_dimensions, image_source

    failures, ratios = [], []
    for shot in timeline["shots"]:
        if shot["kind"] not in GAMEPLAY_KINDS:
            continue
        payload = shot["payload"]
        try:
            for size in capture_dimensions(shot):
                x, y, r, b = validate_crop_sanity(payload.get("source_crop"), size)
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


def check_layout_and_typography(timeline, manifest=None):
    failures = set()
    for shot in timeline["shots"]:
        for key in ("title_font_px", "body_font_px"):
            if key in shot["payload"] and shot["payload"][key] not in FONT_SIZES:
                failures.add(f"{shot['shot_id']}: {key} outside typography ladder")
    if manifest is None:
        return _result("layout_and_typography", sorted(failures))
    if manifest.get("title_safe") != list(TITLE_SAFE):
        failures.add("noncanonical Title-Safe geometry")
    if [shot["shot_id"] for shot in manifest["shots"]] != [shot["shot_id"] for shot in timeline["shots"]]:
        failures.add("manifest shot sequence differs from the compiled timeline")
    background = {"full_bleed_art", "terrain_map", "atmospheric_flank", "world_viewport"}
    for shot in manifest["shots"]:
        shot_id = shot["shot_id"]
        if not shot["layout_states"]:
            failures.add(f"{shot_id}: missing layout measurements")
        for state in shot["layout_states"]:
            placed_text = []
            for element in state["elements"]:
                rect = element["rect"]
                role = element["role"]
                if role in background:
                    if not _inside(rect, (0, 0, *SIZE)):
                        failures.add(f"{shot_id}: visual layer extends beyond canvas")
                    continue
                if not _inside(rect, TITLE_SAFE):
                    failures.add(f"{shot_id}: Title-Safe violation {rect}")
                if "font_size" in element:
                    if element["font_size"] not in FONT_SIZES:
                        failures.add(f"{shot_id}: font outside typography ladder")
                    if any(_overlap(rect, other) for other in placed_text):
                        failures.add(f"{shot_id}: overlapping foreground text")
                    placed_text.append(rect)
                if role == "subtitle" and not _inside(rect, (64, 588, 1216, 684)):
                    failures.add(f"{shot_id}: subtitle exceeds band")
    return _result("layout_and_typography", sorted(failures))


def check_cinema_metrics(manifest):
    metrics = manifest["cinema_metrics"]
    advisories = []
    if metrics["living_visual_pct"] < 0.70:
        advisories.append("living visuals cover less than 70% of runtime")
    if metrics["max_static_hold_s"] > 8.0:
        advisories.append("static hold exceeds 8.0 seconds")
    return _result("cinema_metrics", advisories=advisories)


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
        check_entity_variant_clocks(timeline), check_backdrop_spoilers(timeline),
        check_panel_briefs(timeline), check_receipts(timeline),
        check_crop_sanity(timeline), check_live_backdrops(timeline),
        check_layout_and_typography(timeline), check_game_neutrality(),
    ])
    if output_path is not None:
        write_json(output_path, result)
    return result


def audit_post_render(timeline_path, mp4_path, manifest, *, master_wav=None, output_path=None):
    from .audio_mixer import measure_audio
    from .visual_compositor import probe_media

    timeline = load_timeline(timeline_path)
    manifest = read_document(manifest)
    media = probe_media(mp4_path)["streams"]
    video = [row for row in media if row["codec_type"] == "video"]
    audio = [row for row in media if row["codec_type"] == "audio"]
    failures = []
    if manifest.get("schema") != "render_manifest/2":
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
    result = _report([
        *audit_pre_render(timeline_path)["checks"],
        check_layout_and_typography(timeline, manifest), check_cinema_metrics(manifest),
        check_brightness_envelope(timeline, mp4_path),
        check_audio_contract(timeline, audio_metrics), _result("encoded_media", failures),
    ])
    if output_path is not None:
        write_json(output_path, result)
    return result
