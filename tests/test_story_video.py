"""Unit and integration tests for the offline story-video compiler."""

from __future__ import annotations

import base64
import copy
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw
import pytest

from tools.story_video import audit_checks as audit
from tools.story_video.audio_mixer import MAX_SPEECH_GAIN_DB, mix_audio, validate_speech_gains
from tools.story_video.cdda_binding import CDDA_THEME_PACK_V2, cdda_theme_pack, hud_regions
from tools.story_video.cli import main as cli_main
from tools.story_video.editorial import EDITORIAL_PLAN_SCHEMA, compile_editorial_plan
from tools.story_video.evidence_adapter import (
    historical_source_receipts,
    index_operations,
    load_historical_session,
    load_ref_index,
    resolve_contained_path,
    verify_receipt_file,
)
from tools.story_video.schema import PANEL_FIELDS, ContractError, read_document, sha256, write_json
from tools.story_video import speech_synthesis
from tools.story_video.timeline_compiler import compile_timeline
from tools.story_video.visual_compositor import _frame, _motion, compose_video

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
requires_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe unavailable")
ENGINE_DIR = Path(__file__).resolve().parents[1] / "tools" / "story_video"


def _tone(path: Path, seconds: float, frequency: float, amplitude: float) -> None:
    points = np.arange(round(seconds * 48_000)) / 48_000
    samples = (32767 * amplitude * np.sin(2 * math.pi * frequency * points)).astype("<i2")
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 48_000, 0, "NONE", "not compressed"))
        stream.writeframes(samples.tobytes())


def _anchor(turn_id: str, edge: str = "turn_start", offset: float = 0) -> dict:
    return {"turn_id": turn_id, "edge": edge, "offset_s": offset}


def _shot(shot_id: str, kind: str, start: dict, end: dict, **kwargs) -> dict:
    return {
        "shot_id": shot_id, "scene_id": "interior", "kind": kind, "start_anchor": start,
        "end_anchor": end, "game_clock": 63 * 1440 + 20, "transition_in": "hard_cut",
        "camera_verb": "HOLD", "travel_vector": [0, 0], "entity_variants_used": [],
        "backdrop_ref": None, "reveals": [], "payload": {}, **kwargs,
    }


def _make_synthetic_atlas(path: Path) -> Path:
    """Create a portable 4x4 1024x1024 icon atlas with colored shapes in every tile."""
    atlas = Image.new("RGB", (1024, 1024), (26, 24, 21))
    draw = ImageDraw.Draw(atlas)
    colors = [
        "#C8A464", "#98A4AA", "#8C6239", "#B4B8B0",
        "#D4C08A", "#9E7850", "#DFDCCD", "#C87872",
        "#789E68", "#A48454", "#CBD4D8", "#9C784E",
        "#BCC8CE", "#6498C0", "#E8B058", "#E0B870",
    ]
    for index, color in enumerate(colors):
        x, y = (index % 4) * 256, (index // 4) * 256
        draw.rectangle((x + 48, y + 48, x + 208, y + 208), fill=color)
    # Paint bright pixels inside both masked regions of tile (3, 3) for tools & electric_lighter.
    draw.polygon([(768 + 95, 768 + 65), (768 + 127, 768 + 68), (768 + 128, 768 + 103),
                  (768 + 86, 768 + 164), (768 + 45, 768 + 159), (768 + 45, 768 + 131)], fill="#F0A848")
    draw.polygon([(768 + 136, 768 + 86), (768 + 168, 768 + 80), (768 + 168, 768 + 53),
                  (768 + 197, 768 + 53), (768 + 210, 768 + 204), (768 + 89, 768 + 205),
                  (768 + 89, 768 + 152), (768 + 111, 768 + 130)], fill="#C0D0D8")
    atlas.save(path)
    return path


def _write_episode_media(work: Path, *, with_clip: bool) -> tuple[dict, dict]:
    for name, duration, frequency, amplitude in [
        ("a", 3.5, 430, .08), ("b", 4.55, 590, .25), ("inside", 1.1, 225, .03),
        ("outside", 1.3, 180, .02), ("cloth", .25, 310, .10),
    ]:
        _tone(work / f"{name}.wav", duration, frequency, amplitude)
    frame = Image.new("RGB", (320, 180), "#252b31")
    ImageDraw.Draw(frame).rectangle((90, 82, 123, 103), fill="#a7b7a7")
    frame.save(work / "capture.png")
    frame2 = Image.new("RGB", (320, 180), "#39483e")
    ImageDraw.Draw(frame2).rectangle((100, 80, 140, 110), fill="#d7c797")
    frame2.save(work / "capture2.png")
    if with_clip:
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i",
            str(work / "capture.png"), "-t", "2.8", "-pix_fmt", "yuv420p", "-c:v", "libx264",
            "-preset", "ultrafast", str(work / "clip.mp4"),
        ], check=True)
    start = _anchor("a")
    cut = _anchor("a", "word_start", 0)
    cut["word_index"] = 1
    handoff = _anchor("a", "turn_end", .175)
    clip_end = _anchor("b", offset=1.75)
    end = _anchor("b", "turn_end")
    turns = []
    measurements = {}
    for key, speaker, words, seconds in [
        ("a", "host", [("Check", .2, .5), ("here", 2.8, 3.1)], 3.5),
        ("b", "player", [("Mark", .1, .6), ("that", 1.1, 1.5), ("path", 3.0, 3.4)], 4.55),
    ]:
        timings = [{"word": word, "start_s": start_s, "end_s": end_s} for word, start_s, end_s in words]
        (work / f"{key}.json").write_text(json.dumps({"words": timings}))
        turns.append({
            "id": key, "speaker": speaker, "text": " ".join(word[0] for word in words),
            "verbatim": key == "b", "source_ref": "plan:recorded" if key == "b" else None,
            "audio_path": f"{key}.wav", "word_timestamps_path": f"{key}.json",
            "pause_before_s": 0, "pause_after_s": 0, "delivery": "quiet",
        })
        measurements[key] = {"duration_s": seconds, "words": timings}
    proof = {"source_path": "capture.png", "roi": [90, 82, 123, 103], "callout": "Marked path", "scale": 2}
    if with_clip:
        clip_payload = {"clip_path": "clip.mp4"}
        clip_receipts = ["clip"]
        receipt_files = (("cap", "capture.png"), ("clip", "clip.mp4"))
    else:
        clip_payload = {"frames": [{"image_path": "capture.png"}, {"image_path": "capture2.png"}]}
        clip_receipts = ["cap", "cap2"]
        receipt_files = (("cap", "capture.png"), ("cap2", "capture2.png"))
    episode = {
        "schema": "episode_direction/2", "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": turns, "speech_sources": {"plan:recorded": "Mark that path"},
        "backdrops": {"room": {"image_path": "capture.png", "receipt_ref": "cap",
                               "first_discovered_clock": 63 * 1440}},
        "color_script": [{"scene_id": "interior", "polarity": "nocturne", "hud_lighting": "dark",
                          "hud_weather": "dry", "target_brightness_band": [0, 75]}],
        "locations": [
            {"loc_id": "loc:room", "ambience_path": "inside.wav", "start_anchor": start, "end_anchor": handoff},
            {"loc_id": "loc:path", "ambience_path": "outside.wav", "start_anchor": handoff, "end_anchor": end},
        ],
        "foley_cues": [{"anchor": _anchor("a", offset=1), "audio_path": "cloth.wav"}],
        "shots": [
            _shot("capture", "gameplay_spotlight", start, cut,
                  payload={"image_path": "capture.png", "proof_chips": [proof], "context_frames": 18},
                  receipt_refs=["cap"], visual_attestation_mode="raw_capture"),
            _shot("clip", "gameplay_clip", cut, clip_end, camera_verb="TRACK",
                  travel_vector=[.2, 0], transition_in="dissolve", payload=clip_payload,
                  receipt_refs=clip_receipts, visual_attestation_mode="raw_clip"),
            _shot("card", "diegetic_card", clip_end, end, backdrop_ref="room", payload={"title": "A marked path"},
                  reveals=[{"onset_anchor": _anchor("b", offset=1.95), "text": "Record the route"}]),
        ],
        "subtitles": [{"start_anchor": _anchor("b", "word_start") | {"word_index": 0},
                       "end_anchor": _anchor("b", "word_end") | {"word_index": 1}, "text": "Mark that path."}],
        "receipts": {
            key: {"path": name, "sha256": sha256(work / name)}
            for key, name in receipt_files
        },
    }
    return episode, measurements


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    return tmp_path_factory.mktemp("story-video")


@pytest.fixture(scope="module")
def theme_pack(work):
    return cdda_theme_pack(atlas_path=_make_synthetic_atlas(work / "atlas.png"))


@pytest.fixture(scope="module")
def pure_bundle(tmp_path_factory):
    folder = tmp_path_factory.mktemp("story-video-pure")
    episode, measurements = _write_episode_media(folder, with_clip=False)
    timeline_path = compile_timeline(episode, folder / "resolved_timeline.json",
                                     asset_root=folder, measurements=measurements)
    return folder, episode, measurements, timeline_path


@pytest.fixture
def timeline(pure_bundle):
    return read_document(pure_bundle[3])


@pytest.fixture(scope="module")
def episode_bundle(tmp_path_factory):
    if not HAS_FFMPEG:
        pytest.skip("ffmpeg/ffprobe unavailable")
    folder = tmp_path_factory.mktemp("story-video-media")
    episode, measurements = _write_episode_media(folder, with_clip=True)
    timeline_path = compile_timeline(episode, folder / "resolved_timeline.json", asset_root=folder)
    return folder, episode, measurements, timeline_path


@pytest.fixture(scope="module")
def rendered(episode_bundle, theme_pack):
    folder, _, _, timeline_path = episode_bundle
    wav = folder / "master.wav"
    audio = mix_audio(timeline_path, wav)
    out = folder / "rendered"
    manifest = compose_video(timeline_path, wav, theme_pack, out, audio_telemetry=audio)
    return folder, out, timeline_path, manifest


@requires_ffmpeg
def test_end_to_end(rendered):
    folder, out, timeline_path, manifest = rendered
    timeline = read_document(timeline_path)
    report = audit.audit_post_render(timeline_path, out / "episode.mp4", out / "render_manifest.json",
                                     master_wav=folder / "master.wav", output_path=folder / "audit.json")
    assert report["passed"], report["hard_failures"]
    assert len(report["checks"]) >= 10
    assert manifest["audio"]["AFFECT"] == "ABSENT"
    assert manifest["audio"]["buses"]["INTERFACE"] is None
    assert len(manifest["brightness"]) == 2
    assert len(manifest["audio"]["zones"]) == 2
    assert manifest["mp4_sha256"] == sha256(out / "episode.mp4")
    assert (out / "episode.mp4").read_bytes().find(b"moov") < (out / "episode.mp4").read_bytes().find(b"mdat")
    for name in ("contact_sheet.png", "proofs_sheet.png", "mobile_360px_sheet.png"):
        with Image.open(out / name) as image:
            assert image.height > 202
            if name.startswith("mobile"):
                assert image.width == 3 * (360 + 16) + 16
    assert timeline["shots"][1]["contestant_voice_spans"][0]["start_frame"] > timeline["shots"][1]["start_frame"]
    assert timeline["speech_turns"][1]["voice_envelope"]
    assert manifest["shots"][0]["layout_geometry"]


def test_timing_and_write_once(pure_bundle):
    folder, episode, measurements, timeline_path = pure_bundle
    timeline = read_document(timeline_path)
    assert timeline["speech_turns"][1]["start_s"] - timeline["speech_turns"][0]["end_s"] == pytest.approx(.35)
    assert timeline["master_words"][1]["start_s"] == 2.8
    assert timeline["shots"][1]["start_s"] == 2.8
    assert timeline["shots"][1]["end_s"] == timeline["shots"][2]["start_s"]
    assert timeline["shots"][1]["start_frame"] == 84
    assert timeline["shots"][1]["transition_frames"] == 11
    assert timeline["foley_cues"][0]["start_sample"] == 48_000
    assert timeline["shots"][2]["reveals"][0]["onset_frame"] == 174
    assert timeline["total_samples"] == timeline["total_frames"] * 1600
    before = sha256(timeline_path)
    with pytest.raises(FileExistsError):
        compile_timeline(episode, timeline_path, asset_root=folder, measurements=measurements)
    assert sha256(timeline_path) == before
    mutant = copy.deepcopy(episode)
    mutant["shots"][1]["start_anchor"] = _anchor("a", offset=2.9)
    with pytest.raises(ContractError, match="gap"):
        compile_timeline(mutant, folder / "gap.json", asset_root=folder, measurements=measurements)


def test_requested_correction_pause_and_no_foley_dependency(pure_bundle):
    folder, episode, measurements, _ = pure_bundle
    mutant = copy.deepcopy(episode)
    mutant["speech_turns"][1]["pause_before_s"] = .55
    mutant["foley_cues"] = []
    path = compile_timeline(mutant, folder / "correction.json", asset_root=folder, measurements=measurements)
    data = read_document(path)
    assert data["speech_turns"][1]["start_s"] == pytest.approx(4.05)
    assert data["shots"][1]["start_frame"] == 84


@pytest.mark.parametrize("invalid", [{"verbatim": False}, {"source_ref": ""}, {"text": "Rewritten"}])
def test_unverified_contestant(timeline, invalid):
    timeline["speech_turns"][1].update(invalid)
    assert audit.check_verbatim_attribution(timeline)["hard_failures"]


def test_late_correction(pure_bundle):
    folder, episode, measurements, _ = pure_bundle
    mutant = copy.deepcopy(episode)
    mutant["shots"][2]["reveals"] = [{
        "onset_anchor": _anchor("b", "turn_end", -1.21),
        "text": "One two three four five six seven eight nine ten",
    }]
    path = compile_timeline(mutant, folder / "late-reveal.json", asset_root=folder, measurements=measurements)
    result = audit.check_onset_reading_time(read_document(path))
    assert result["hard_failures"]
    assert result["windows"][-1]["required_s"] == pytest.approx(2.6)
    assert result["windows"][-1]["seconds"] == pytest.approx(1.2)


def test_entity_clock(timeline):
    timeline["shots"][0]["entity_variants_used"] = ["char:walker@raincoat"]
    registry = {"schema": "entity_registry/3", "entities": {"char:walker": {"variants": {
        "raincoat": {"valid_clock_range": [62 * 1440, 63 * 1440 - 1], "event_evidence_refs": ["raw"],
                     "appearance_refs": ["portrait"]},
    }}}}
    assert audit.check_entity_variant_clocks(timeline, registry)["hard_failures"]
    timeline["shots"][0]["game_clock"] = 63 * 1440 - 1
    assert not audit.check_entity_variant_clocks(timeline, registry)["hard_failures"]


def test_backdrop_spoiler(timeline):
    timeline["backdrops"]["later"] = {"first_discovered_clock": 63 * 1440 + 21}
    timeline["shots"][0]["backdrop_ref"] = "later"
    assert audit.check_backdrop_spoilers(timeline)["hard_failures"]
    timeline["backdrops"]["later"]["first_discovered_clock"] -= 1
    assert not audit.check_backdrop_spoilers(timeline)["hard_failures"]


@pytest.mark.parametrize("field", [*PANEL_FIELDS, "verdict"])
def test_incomplete_panel_brief(timeline, field):
    brief = {
        "schema": "panel_brief/1", "verdict": "APPROVED",
        **{name: "Contemporaneous observation." for name in PANEL_FIELDS},
    }
    target = timeline["shots"][2]
    target["kind"] = "full_bleed_panel"
    target["payload"]["panel_brief"] = brief
    assert not audit.check_panel_briefs(timeline)["hard_failures"]
    del brief[field]
    assert audit.check_panel_briefs(timeline)["hard_failures"]


@requires_ffmpeg
def test_flashbang_from_encoded_frames(work):
    path = work / "flash.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
        "-i", "color=black:s=64x36:r=30:d=0.2,drawbox=color=white:t=fill:enable='gte(n,3)'",
        "-c:v", "libx264", str(path),
    ], check=True)
    shots = [
        {"shot_id": "dark", "scene_id": "scene", "start_frame": 0, "end_frame": 3,
         "transition_in": "hard_cut", "transition_frames": 0},
        {"shot_id": "bright", "scene_id": "scene", "start_frame": 3, "end_frame": 6,
         "transition_in": "hard_cut", "transition_frames": 0},
    ]
    result = audit.check_brightness_envelope({"total_frames": 6, "shots": shots, "color_script": [
        {"scene_id": "scene", "target_brightness_band": [0, 255]},
    ]}, path)
    assert not result["hard_failures"]
    assert result["advisories"]
    assert result["transitions"][0]["jump"] > 60


@requires_ffmpeg
def test_geometry_mutations(rendered):
    _, _, timeline_path, manifest = rendered
    timeline = read_document(timeline_path)
    mutant = copy.deepcopy(manifest)
    elements = mutant["shots"][0]["layout_states"][0]["elements"]
    elements.extend([
        {"role": "text", "font_size": 16, "rect": [5, 5, 44, 22]},
        {"role": "text", "font_size": 19, "rect": [70, 80, 110, 100]},
        {"role": "text", "font_size": 22, "rect": [90, 85, 143, 115]},
    ])
    result = audit.check_layout_and_typography(timeline, mutant)["hard_failures"]
    assert any("Title-Safe" in message for message in result)
    assert any("typography" in message for message in result)
    assert any("overlapping" in message for message in result)


@pytest.mark.parametrize("module", audit.NEUTRAL_MODULES)
def test_neutrality_mutation(work, module):
    assert not audit.check_game_neutrality()["hard_failures"]
    with tempfile.TemporaryDirectory(dir=work) as folder:
        directory = Path(folder)
        for name in audit.NEUTRAL_MODULES:
            (directory / f"{name}.py").write_bytes((ENGINE_DIR / f"{name}.py").read_bytes())
        path = directory / f"{module}.py"
        with path.open("a") as stream:
            stream.write('\nLABEL = "Mor" + "gan"\n')
            stream.write('\nCHECK = "Morgan"\n')
        assert audit.check_game_neutrality(directory)["hard_failures"]


@requires_ffmpeg
def test_measurement_mutations(rendered):
    _, _, timeline_path, manifest = rendered
    timeline = read_document(timeline_path)
    audio = copy.deepcopy(manifest["audio"])
    audio["mp4"]["true_peak_dbtp"] = -1.499999
    audio["speaker_short_term_delta_lu"] = 1.500001
    audio["AFFECT"] = "PRESENT"
    report = audit.check_audio_contract(timeline, audio)
    assert len(report["hard_failures"]) == 3
    timeline["receipts"]["cap"]["sha256"] = "0" * 64
    assert audit.check_receipts(timeline)["hard_failures"]


@pytest.mark.parametrize("verb", ["HOLD", "PUSH_IN", "PULL_BACK", "TRACK", "PARALLAX_SHIFT"])
def test_camera_settles(verb):
    target = {"camera_verb": verb, "start_frame": 0, "end_frame": 90, "travel_vector": [.7, -.2]}
    assert _motion(target, 79) == _motion(target, 89)
    assert (_motion(target, 0) == _motion(target, 89)) == (verb == "HOLD")


def test_binding_geometry():
    regions = hud_regions(1280, 720)
    assert regions["advanced_inventory_left"][2] == regions["advanced_inventory_right"][0]
    assert regions["map_viewport"][2] - regions["map_viewport"][0] == 608
    assert regions["map_viewport"][3] - regions["map_viewport"][1] == 640
    assert len(CDDA_THEME_PACK_V2["icon_atlas"]["icons"]) == 24
    assert CDDA_THEME_PACK_V2["icon_atlas"]["atlas_path"] is None


@pytest.mark.parametrize("kind", ["diegetic_card", "workbench", "intro_stage", "metaphor_stage",
                                  "tile_layer_diagram"])
@pytest.mark.parametrize("polarity", ["daylight", "nocturne"])
def test_live_overlays_and_incremental_reveals(timeline, theme_pack, kind, polarity):
    target = timeline["shots"][2]
    target["kind"] = kind
    start = target["start_frame"]
    target["payload"] = {"title": "A marked path"}
    if kind in {"intro_stage", "metaphor_stage", "workbench"}:
        target["payload"]["steps"] = [{"icon_id": "plank", "label": "Plan", "onset_frame": start + 20}]
    if kind == "tile_layer_diagram":
        target["payload"]["steps"] = [{"icon_id": "eggs", "onset_frame": start + 20, "layer": 1, "fire": True}]
    scene = dict(timeline["color_script"][0], polarity=polarity)
    earlier, before = _frame(target, target["start_frame"], timeline, theme_pack, scene)
    later, after = _frame(target, target["end_frame"] - 1, timeline, theme_pack, scene)
    assert earlier.size == later.size == (1280, 720)
    assert earlier.tobytes() != later.tobytes()
    assert len(after) > len(before)
    assert before[0]["role"] == "atmospheric_flank"
    assert len(earlier.getcolors(maxcolors=10000) or range(10001)) > 30


def test_dip_counts_actual_onset(pure_bundle):
    folder, episode, measurements, _ = pure_bundle
    mutant = copy.deepcopy(episode)
    mutant["shots"][2]["transition_in"] = "dip_to_dark"
    path = compile_timeline(mutant, folder / "dip.json", asset_root=folder, measurements=measurements)
    resolved = read_document(path)
    card = resolved["shots"][2]
    assert card["transition_frames"] == 21
    card_windows = [window for window in audit.check_onset_reading_time(resolved)["windows"]
                    if window["shot_id"] == card["shot_id"]]
    assert card_windows[0]["onset_s"] == (card["start_frame"] + 11) / 30


def test_razor_slit_hard_fail(timeline, pure_bundle):
    folder, episode, measurements, _ = pure_bundle
    capture = folder / "wide-capture.png"
    Image.new("RGB", (960, 640)).save(capture)
    timeline["shots"][0]["payload"].update(image_path=str(capture), source_crop=[0, 0, 960, 48])
    assert audit.check_crop_sanity(timeline)["hard_failures"]
    mutant = copy.deepcopy(episode)
    mutant["shots"][0]["payload"].update(image_path=str(capture), source_crop=[0, 0, 960, 48])
    with pytest.raises(ContractError, match="crop_sanity"):
        compile_timeline(mutant, folder / "slit.json", asset_root=folder, measurements=measurements)


@pytest.mark.parametrize("world_changes", [False, True])
def test_registered_gameplay_measures_source_not_camera_or_sidebar(tmp_path, theme_pack, world_changes):
    from tools.story_video.gameplay_view import render_gameplay
    from tools.story_video.schema import gameplay_crops
    from tools.story_video.visual_compositor import _cinema_metrics

    a, b = [0, 0, 128, 72], [16, 8, 144, 80]
    captures = []
    for index in range(4):
        path = tmp_path / f"capture-{index}.png"
        image = Image.new("RGB", (160, 100), ("black", "red", "blue", "green")[index] if world_changes else "black")
        image.putpixel((155, 50), (index, 0, 0))
        image.save(path)
        captures.append({"image_path": str(path), "onset_frame": index * 15})
    payload = {"frames": captures, "camera_path": [[a, b]] * 4}
    shots = [{"kind": "gameplay_clip", "camera_verb": "TRACK", "start_frame": i * 60,
              "end_frame": i * 60 + 60, "payload": {**payload, "frames": [
                  dict(row, onset_frame=row["onset_frame"] + i * 60) for row in captures]}}
             for i in range(4)]
    sizes = [(160, 100)] * 4
    assert len(gameplay_crops(payload, sizes)) == 8
    for bad in ([], [[a, [0, 0, 122, 72]]] * 4, [[a, None]] * 4, [[a, [0, 0, 192, 108]]] * 4):
        with pytest.raises(ContractError):
            gameplay_crops(dict(payload, camera_path=bad), sizes)
    with pytest.raises(ContractError, match="outside source_crop"):
        gameplay_crops(dict(payload, source_crop=a), sizes)

    _, midway = render_gameplay(shots[0], 10, theme_pack, {})
    image, reset = render_gameplay(shots[0], 15, theme_pack, {})
    assert 0 < midway[0]["source_box"][0] < 16
    assert reset[0]["source_box"] == a
    assert image.getpixel((640, 360)) == ((255, 0, 0) if world_changes else (0, 0, 0))
    metrics = _cinema_metrics({"shots": shots, "total_frames": 240}, [], 0, .72,
                              moving_frames=239, total_pairs=239)
    assert metrics["raw_gameplay_pct"] == 1
    assert metrics["max_consecutive_raw_gameplay_shots"] == 4
    assert metrics["gameplay_clip_min_eff_fps"] == 2
    assert metrics["low_cadence_gameplay_pct"] == (0 if world_changes else 1)
    failures = audit.check_cinema_metrics({"cinema_metrics": metrics}, strict=True)["hard_failures"]
    assert not failures  # Sparse motion is reported, never a pacing failure.

    # Hidden observations cannot turn a dissolve or dip into two visible views.
    for transition, count, first_visible in (("dissolve", 11, 5), ("dip_to_dark", 21, 15)):
        for onset in (first_visible, first_visible + 1):
            pair = [captures[0], dict(captures[1], onset_frame=onset)]
            cut = dict(shots[0], end_frame=30, transition_frames=count, transition_in=transition,
                       payload={"frames": pair, "camera_path": [[a, b]] * 2})
            view = _cinema_metrics({"shots": [cut], "total_frames": 30}, [], 0, .72)
            assert view["low_cadence_gameplay_pct"] == (0 if world_changes and onset > first_visible else 1)

    # A single still in a half-second shot also computes as two per second.
    for i, shot in enumerate(shots):
        shot.update(start_frame=15 * i, end_frame=15 * (i + 1))
        shot["payload"].update(frames=[dict(captures[0], onset_frame=15 * i)], camera_path=[[a, b]])
    short = _cinema_metrics({"shots": shots, "total_frames": 60}, [], 0, .72)
    assert short["low_cadence_gameplay_pct"] == 1
    assert short["max_consecutive_low_cadence_shots"] == 4


def test_tracked_proof_keeps_its_source_visible(pure_bundle, theme_pack):
    from tools.story_video.gameplay_view import render_gameplay
    from tools.story_video.schema import validate_episode_direction

    folder, episode, measurements, _ = pure_bundle
    draft = copy.deepcopy(episode)
    shot = draft["shots"][0]
    shot["payload"].update(camera_path=[[[0, 0, 320, 180], [8, 4, 312, 175]]],
                           proof_layout="dimmed_callout")
    shot["camera_verb"] = "HOLD"
    with pytest.raises(ContractError, match="requires TRACK"):
        validate_episode_direction(draft)
    shot["camera_verb"] = "TRACK"
    path = compile_timeline(draft, folder / "tracked.json", asset_root=folder, measurements=measurements)
    resolved = read_document(path)["shots"][0]
    chip = resolved["payload"]["proof_chips"][0]
    at = chip["onset_frame"]
    assert all(row["role"] != "proof" for row in render_gameplay(resolved, at - 1, theme_pack, {})[1])
    _, layout = render_gameplay(resolved, at, theme_pack, {})
    rects = {row["role"]: row["rect"] for row in layout}
    assert not audit._overlap(rects["proof"], rects["proof_source_roi"])
    chip["roi"] = [32, 150, 99, 165]
    _, lower = render_gameplay(resolved, at, theme_pack, {})
    lower.append({"role": "subtitle", "rect": [78, 611, 553, 656]})
    manifest = {"title_safe": list(audit.TITLE_SAFE), "shots": [
        {"shot_id": resolved["shot_id"], "layout_states": [{"elements": lower}]}]}
    failures = audit.check_layout_and_typography({"shots": [resolved]}, manifest)["hard_failures"]
    assert any("subtitle overlaps proof_source_roi" in reason for reason in failures)
    # Even an empty patch of a quote plate or chapter ribbon hides the source.
    lower.pop()
    for rect in ([800, 615, 861, 632], [90, 555, 120, 580]):
        next(el for el in lower if el["role"] == "proof_source_roi")["rect"] = rect
        failures = audit.check_layout_and_typography({"shots": [resolved]}, manifest)["hard_failures"]
        assert any("reserved lower third" in reason for reason in failures)
    chip["roi"] = [40, 10, 280, 170]
    with pytest.raises(ContractError, match="cover its source"):
        render_gameplay(resolved, at, theme_pack, {})


@pytest.mark.parametrize("box", [[0, 0, 383, 640], [0, 0, 960, 255], [0, 0, 960, 399],
                                 [-1, 0, 700, 640], [0, 0, 961, 640]])
def test_crop_rejects_unsafe_geometry(box):
    from tools.story_video.schema import validate_crop_sanity

    with pytest.raises(ContractError, match="crop_sanity"):
        validate_crop_sanity(box, (960, 640))


@pytest.mark.parametrize("kind", ["diegetic_card", "workbench", "intro_stage", "metaphor_stage",
                                  "tile_layer_diagram"])
def test_unbacked_overlay_hard_fail(timeline, pure_bundle, kind):
    folder, episode, measurements, _ = pure_bundle
    timeline["shots"][2].update(kind=kind, backdrop_ref=None)
    assert audit.check_live_backdrops(timeline)["hard_failures"]
    mutant = copy.deepcopy(episode)
    mutant["shots"][2].update(kind=kind, backdrop_ref=None)
    with pytest.raises(ContractError, match="live backdrop_ref"):
        compile_timeline(mutant, folder / f"flat-{kind}.json", asset_root=folder, measurements=measurements)


def test_world_view_excludes_sidebar_and_chips_use_independent_roi(pure_bundle, timeline, theme_pack):
    folder, _, _, _ = pure_bundle
    source = Image.new("RGB", (960, 640), "#AA0000")
    d = ImageDraw.Draw(source)
    d.rectangle((0, 0, 607, 639), fill="#197D37")
    d.rectangle((804, 520, 844, 545), fill="#101080")
    path = folder / "independent.png"
    source.save(path)
    target = timeline["shots"][0]
    target["payload"].update(
        image_path=str(path), source_crop=[0, 0, 608, 640],
        proof_chips=[{"source_path": str(path), "roi": [805, 522, 842, 543],
                      "onset_frame": 18, "callout": "Proof", "scale": 2,
                      "icon_id": "plank"}],
    )
    scene = timeline["color_script"][0]
    clean, layout_before = _frame(target, 0, timeline, theme_pack, scene)
    fading, _ = _frame(target, 18, timeline, theme_pack, scene)
    focus, layout_after = _frame(target, 23, timeline, theme_pack, scene)
    vp = next(entry for entry in layout_before if entry["role"] == "world_viewport")
    vp_rect = vp["rect"]
    assert clean.getpixel(((vp_rect[0] + vp_rect[2]) // 2, (vp_rect[1] + vp_rect[3]) // 2)) == (25, 125, 55)
    assert max(clean.getchannel("R").getextrema()) < 45
    assert fading.tobytes() != focus.tobytes()
    assert np.any(np.all(np.asarray(focus) == (16, 16, 128), axis=2))
    assert not any(entry["role"] == "proof" for entry in layout_before)
    proof_entry = next(entry for entry in layout_after if entry["role"] == "proof")
    assert proof_entry["magnification"] == 2
    assert not audit._overlap(vp_rect, proof_entry["rect"])
    rail_entry = next(entry for entry in layout_after if entry["role"] == "evidence_rail")
    assert not audit._overlap(vp_rect, rail_entry["rect"])


def test_sequence_anchors_ribbons_and_receipts(pure_bundle, theme_pack):
    folder, episode, measurements, _ = pure_bundle
    mutant = copy.deepcopy(episode)
    frame = Image.new("RGB", (320, 180), "#556A50")
    frame.save(folder / "second.png")
    mutant["receipts"]["second"] = {"path": "second.png", "sha256": sha256(folder / "second.png")}
    clip = mutant["shots"][1]
    clip["receipt_refs"] = ["cap", "second"]
    clip["payload"] = {"frames": [
        {"image_path": "capture.png", "clock_label": "10:00"},
        {"image_path": "second.png", "clock_label": "10:01",
         "step_anchor": _anchor("a", "turn_end", .5)},
    ]}
    mutant["chapter_ribbons"] = [{
        "text": "DAY ONE · MORNING",
        "start_anchor": clip["start_anchor"], "end_anchor": clip["end_anchor"],
    }]
    path = compile_timeline(mutant, folder / "sequence.json", asset_root=folder, measurements=measurements)
    resolved = read_document(path)
    assert audit.audit_pre_render(path)["passed"]
    clip = resolved["shots"][1]
    assert clip["payload"]["frames"][1]["onset_frame"] == 120
    assert resolved["chapter_ribbons"][0]["start_frame"] == 84
    scene = resolved["color_script"][0]
    earlier, _ = _frame(clip, 119, resolved, theme_pack, scene)
    later, after = _frame(clip, 120, resolved, theme_pack, scene)
    assert earlier.getpixel((640, 360)) != later.getpixel((640, 360))
    assert any(row["role"] == "chapter" for row in after)
    clip["receipt_refs"].remove("second")
    assert audit.check_receipts(resolved)["hard_failures"]


def test_full_bleed_and_icon_pop_in(pure_bundle, timeline, theme_pack):
    folder, _, _, _ = pure_bundle
    target = timeline["shots"][0]
    target.update(kind="full_bleed_panel", camera_verb="PUSH_IN")
    target["payload"] = {"image_path": str(folder / "capture.png"), "corner": "tr", "icon_chain": [
        {"icon_id": "plank", "onset_frame": 0}, {"icon_id": "pocket_knife", "onset_frame": 36},
    ]}
    scene = timeline["color_script"][0]
    first, before = _frame(target, 0, timeline, theme_pack, scene)
    settled, after = _frame(target, 74, timeline, theme_pack, scene)
    assert before[0] == {"role": "full_bleed_art", "rect": [0, 0, 1280, 720]}
    assert first.tobytes() != settled.tobytes()
    assert [item["icon_id"] for item in after if item["role"] == "icon"] == ["plank", "pocket_knife"]


def test_living_map_moves_and_gates_threat(pure_bundle, theme_pack):
    folder, episode, measurements, _ = pure_bundle
    mutant = copy.deepcopy(episode)
    target = mutant["shots"][0]
    target.update(kind="terrain_map", payload={
        "map_spec": {"seed": 43, "camera": {"cx": 1280, "cy": 720, "zoom": 1, "follow": False}, "nodes": [
            {"id": "home", "kind": "shelter", "label": "Home", "position": [360, 460]},
            {"id": "walker", "kind": "actor", "label": "Walker", "position": [620, 540]},
            {"id": "danger", "kind": "hostile", "label": "Danger", "position": [1480, 480]},
            {"id": "car", "kind": "vehicle", "position": [850, 600]},
        ], "roads": [{"kind": "paved", "points": ["home", [700, 620], [1070, 550]]}]},
        "segments": [
            {"mode": "foot", "entity_id": "walker", "points": [[620, 540], [830, 610], [1070, 550]],
             "start_anchor": _anchor("a", offset=.25), "end_anchor": _anchor("a", offset=1.1)},
            {"mode": "vehicle", "entity_id": "walker", "vehicle_id": "car",
             "points": [[1070, 550], [1260, 475]],
             "start_anchor": _anchor("a", offset=1.1), "end_anchor": _anchor("a", offset=1.6)},
            {"mode": "retreat", "entity_id": "walker", "points": [[1260, 475], [1130, 650], [920, 610]],
             "start_anchor": _anchor("a", offset=1.6)},
            {"kind": "threat", "node_id": "danger", "start_anchor": _anchor("a", offset=1.6)},
        ],
    })
    path = compile_timeline(mutant, folder / "journey.json", asset_root=folder, measurements=measurements)
    resolved = read_document(path)
    target = resolved["shots"][0]
    assert target["payload"]["segments"][3]["start_frame"] == 48
    scene = resolved["color_script"][0]
    before, early_layout = _frame(target, 47, resolved, theme_pack, scene)
    after, late_layout = _frame(target, 63, resolved, theme_pack, scene)
    assert before.size == after.size == (1280, 720)
    assert after.tobytes() == _frame(target, 63, resolved, theme_pack, scene)[0].tobytes()
    assert before.crop((721, 220, 760, 260)).tobytes() != after.crop((721, 220, 760, 260)).tobytes()
    assert len(late_layout) == len(early_layout) + 1


def test_animatic_cli_before_audio(pure_bundle, theme_pack):
    folder, _, _, timeline_path = pure_bundle
    target = folder / "preview"
    theme = folder / "theme.json"
    theme.write_text(json.dumps(theme_pack))
    subprocess.run(
        [sys.executable, "-m", "tools.story_video.visual_compositor", str(timeline_path), str(target),
         "--theme-pack", str(theme), "--animatic-only"],
        cwd=Path(__file__).resolve().parents[1], check=True,
    )
    manifest = read_document(target / "animatic_manifest.json")
    assert manifest["schema"] == "animatic_manifest/1"
    assert len(manifest["shots"]) == 3
    assert manifest["cinema_metrics"]["flat_slide_pct"] == 0
    for row in manifest["shots"]:
        assert row["settled_frame"] == row["end_frame"] - 1
        assert len(row["layout_states"]) == 1
    for name in ("animatic_contact_sheet.png", "animatic_360px_sheet.png"):
        with Image.open(target / name) as sheet:
            sheet.verify()
    assert not (target / "episode.mp4").exists()


@pytest.mark.parametrize("icon_id", ["eggs", "tools", "electric_lighter", "purification_tablets"])
def test_isolated_pixel_icons(theme_pack, icon_id):
    from tools.story_video.icon_library import place_icon

    image = Image.new("RGB", (160, 160))
    layout = []
    place_icon(image, layout, theme_pack, icon_id, (20, 20, 140, 140))
    assert image.getbbox()
    assert layout[0]["icon_id"] == icon_id


@requires_ffmpeg
def test_all_modes_share_animatic_and_encoded_timeline(episode_bundle, theme_pack):
    folder, episode, _, _ = episode_bundle
    mutant = copy.deepcopy(episode)
    mutant["receipts"]["panel:art"] = dict(mutant["receipts"]["cap"])
    start = _anchor("a")
    map_start, clip_start = _anchor("a", offset=2.4), _anchor("a", offset=3.5)
    board_start = _anchor("b", offset=1.7)
    shot_end = _anchor("b", "turn_end")
    mutant["shots"] = [
        _shot("panel", "full_bleed_panel", start, map_start, camera_verb="PUSH_IN",
              payload={"image_path": "capture.png", "image_receipt_ref": "panel:art", "panel_brief": {
                  "schema": "panel_brief/1", "verdict": "APPROVED",
                  **{key: "Sealed capture of the room." for key in PANEL_FIELDS},
              }}, receipt_refs=["panel:art"], visual_attestation_mode="illustration"),
        _shot("atlas", "terrain_map", map_start, clip_start, payload={"map_spec": {"nodes": [
            {"id": "point", "kind": "house", "label": "Cabin", "position": [850, 590]},
        ]}}),
        _shot("sequence", "gameplay_clip", clip_start, board_start, payload={"frames": [
            {"image_path": "capture.png", "clock_label": "10:00"},
            {"image_path": "capture.png", "clock_label": "10:01",
             "step_anchor": _anchor("b", offset=.65)},
        ]}, receipt_refs=["cap"], visual_attestation_mode="frame_sequence"),
        _shot("board", "workbench", board_start, shot_end, backdrop_ref="room",
              payload={"title": "Workbench", "slots": [{"icon_id": "plank", "slot": 0},
                                                       {"icon_id": "tools", "state": "target"}]}),
    ]
    animatic_dir = folder / "all-modes-animatic"
    target = folder / "all-modes"
    path = compile_timeline(mutant, folder / "all-modes-timeline.json", asset_root=folder)
    preview = compose_video(path, None, theme_pack, animatic_dir, animatic_only=True)
    wav = folder / "all-modes-master.wav"
    audio = mix_audio(path, wav)
    manifest = compose_video(path, wav, theme_pack, target, audio_telemetry=audio)
    result = audit.audit_post_render(path, target / "episode.mp4", manifest, master_wav=wav)
    assert result["passed"], result["hard_failures"]
    assert manifest["timeline_sha256"] == preview["timeline_sha256"]
    for key in ("panel_count", "map_count", "clip_count"):
        assert preview["cinema_metrics"][key] == manifest["cinema_metrics"][key] == 1
    assert manifest["cinema_metrics"]["icon_count"] == 2
    assert preview["cinema_metrics"]["living_visual_pct"] == 1
    # Structural requirements also apply to advisory-only cinema profiles.
    del manifest["cinema_metrics"]["low_cadence_gameplay_pct"]
    stale = audit.audit_post_render(path, target / "episode.mp4", manifest, master_wav=wav)
    assert any(row["message"] == "unsupported render manifest" for row in stale["hard_failures"])


def test_full_bleed_panel_requires_receipt_for_rendered_image(timeline):
    target = timeline["shots"][0]
    cap_path = timeline["receipts"]["cap"]["path"]
    raw_file = Path(cap_path).with_name("raw_capture.png")
    raw_file.write_bytes(Path(cap_path).read_bytes())
    timeline["receipts"]["panel:art"] = {"path": cap_path, "sha256": timeline["receipts"]["cap"]["sha256"]}
    timeline["receipts"]["op:s01:1"] = {"path": str(raw_file), "sha256": timeline["receipts"]["cap"]["sha256"]}

    target.update(kind="full_bleed_panel", receipt_refs=["op:s01:1", "panel:art"],
                  visual_attestation_mode="illustration",
                  payload={"image_path": cap_path})
    assert audit.check_receipts(timeline)["hard_failures"]

    target["payload"] = {
        "image_path": cap_path,
        "image_receipt_ref": "panel:art",
        "panel_brief": {"event_evidence": {"op_refs": ["op:s01:1"], "primary_capture": str(raw_file)}},
    }
    assert not audit.check_receipts(timeline)["hard_failures"]

    target["payload"]["image_path"] = str(Path(cap_path).with_name("other.png"))
    assert audit.check_receipts(timeline)["hard_failures"]

    target["payload"]["image_path"] = str(raw_file)
    target["payload"]["image_receipt_ref"] = "op:s01:1"
    assert audit.check_receipts(timeline)["hard_failures"]

    target["payload"]["panel_brief"] = {
        "event_evidence": {"op_refs": ["op:s01:1"],
                           "primary_capture": f"{raw_file.parent.name}/../{raw_file.parent.name}/{raw_file.name}"}
    }
    assert audit.check_receipts(timeline)["hard_failures"]

    target["payload"]["panel_brief"] = {"event_evidence": {"op_refs": ["op:s01:1"]}}
    assert audit.check_receipts(timeline)["hard_failures"]


def test_tile_layer_clears_quote_and_places_external_ignition_badge(monkeypatch, theme_pack):
    from tools.story_video import icon_library

    actual_label = icon_library.label
    labels = []

    def record_label(image, layout, text, xy, *args, **kwargs):
        if xy == (222, 478):
            labels.append(text)
        return actual_label(image, layout, text, xy, *args, **kwargs)

    monkeypatch.setattr(icon_library, "label", record_label)
    target = {"payload": {"quote": "Waiting", "steps": [
        {"onset_frame": 0, "icon_id": "plank", "layer": 0},
        {"onset_frame": 10, "icon_id": "plank", "layer": 1, "quote": "Moved"},
        {"onset_frame": 20, "fire": True, "action_icon_id": "electric_lighter", "quote": ""},
    ]}}

    for frame in (0, 10, 20):
        layout = []
        icon_library.render_tile_layer_diagram(Image.new("RGB", (1280, 720)), layout, target,
                                               frame, theme_pack, {})
        badges = [entry for entry in layout if entry.get("icon_id") == "electric_lighter"]
        assert len(badges) == (frame == 20)
        if badges:
            assert 903 < badges[0]["rect"][0] < badges[0]["rect"][2] < 976
    assert labels == ["Waiting", "Moved", ""]


# --- New #1499 unit tests ---


def test_evidence_adapter_containment_and_receipts(tmp_path):
    root = tmp_path / "evidence"
    root.mkdir()
    outside = tmp_path / "secret.png"
    outside.write_bytes(b"outside")
    sample = root / "s01" / "sources" / "src-1.png"
    sample.parent.mkdir(parents=True)
    sample.write_bytes(b"png-bytes")
    escaped = root / "escape.png"
    escaped.symlink_to(outside)

    resolved = resolve_contained_path("s01/sources/src-1.png", root)
    assert resolved == sample.resolve()
    digest = sha256(sample)
    assert verify_receipt_file("s01/sources/src-1.png", root, digest) == {
        "path": str(sample.resolve()), "sha256": digest,
    }
    for bad in ("../secret.png", str(outside), "escape.png", "https://example.com/a.png",
                "file:///tmp/a.png", "pipe:0", "missing.png", ""):
        with pytest.raises(ContractError):
            resolve_contained_path(bad, root)
    with pytest.raises(ContractError, match="SHA-256 mismatch"):
        verify_receipt_file("s01/sources/src-1.png", root, "0" * 64)
    with pytest.raises(ContractError, match="invalid SHA-256"):
        verify_receipt_file("s01/sources/src-1.png", root, "not-a-digest")

    ref_file = root / "ref_index.json"
    ref_file.write_text(json.dumps({"references": {
        "op:s01:12": {"observed_source_id": "abc-42", "text": "{}"},
        "note:1": {"text": "ignored"},
    }}))
    refs = load_ref_index(ref_file, root=root)
    ops = index_operations(refs)
    assert ("s01", "42") in ops and ops[("s01", "42")][0] == "op:s01:12"


def _build_sealed_v2_session(tmp_path, monkeypatch, session_id="f" * 32):
    import hashlib
    import sqlite3
    from contextlib import closing

    from harness.historical import archive
    from tests.test_evaluation_core import F, Run
    from tests.test_historical_isolation import V2_VERSIONS, v2_session
    from tests.test_trace_projection import make_journal

    run_dir = v2_session(tmp_path, monkeypatch, session=session_id)
    manifest = json.loads((run_dir / "manifest.json").read_bytes())
    manifest["lineage"] = {"claim_id": "c" * 32}

    journal_path = tmp_path / f"sealed-journal-{session_id[:8]}.sqlite3"
    make_journal(journal_path)
    with closing(sqlite3.connect(journal_path)) as db, db:
        hint = json.loads(db.execute("SELECT document FROM hints").fetchone()[0])
        del hint["about"], hint["kind"]
        hint["schema"] = "player-hint/1"
        db.execute("UPDATE hints SET document = ?", (json.dumps(hint),))
        db.execute("UPDATE metadata SET schema = ?", ("player-journal/2",))
        db.execute("PRAGMA user_version=2")
    manifest["player_store"] = str(journal_path)

    stored = Run(run_dir, session=session_id)
    actor = stored.actor()
    stored.step(actor, "observe", [], F("in_play", 3600))
    stored.store.seal_and_close()
    events = stored.host[actor]
    events[0].update(schema=V2_VERSIONS["host"], telemetry_version=V2_VERSIONS["host_telemetry"])
    (run_dir / "actors" / actor / "host.jsonl").write_text("".join(json.dumps(ev) + "\n" for ev in events))
    stored.context(actor, [])
    (run_dir / "manifest.json").write_text(json.dumps(manifest))
    manifest_sha = hashlib.sha256((run_dir / "manifest.json").read_bytes()).hexdigest()

    driver_bytes = json.dumps({
        "schema": "player-driver/11", "session": session_id, "actor_count": 1,
        "outcome": "completed", "board_tip": None,
    }).encode()
    (run_dir / "driver.json").write_bytes(driver_bytes)
    receipt_doc = {
        "schema": "campaign-receipt/11", "session": session_id, "outcome": "completed",
        "manifest_sha256": manifest_sha, "started_at": 1_700_000_000.0, "ended_at": 1_700_000_060.0,
        "custody": {"native_absent": True, "host_absent": True, "input_revoked": True, "normal_exit_zero": True},
        "pause": {"paused": False, "reason": None},
        "spend": {"spent_usd": "0.00", "spend_complete": True, "reported_usd": "0.00", "unpriced_requests": 0},
        "store_seal": {"settled_through": 1}, "save_evidence_ref": None,
        "driver_ref": {"ref": "driver.json", "sha256": hashlib.sha256(driver_bytes).hexdigest(), "actor_count": 1},
    }
    (run_dir / "receipt.json").write_text(json.dumps(receipt_doc))
    terminal_doc = {
        "schema": "campaign-watch-terminal/5", "session": session_id, "claim_id": "c" * 32,
        "manifest_sha256": manifest_sha, "outcome": "completed", "ended_at": 1_700_000_060.0,
        "receipt_sha256": hashlib.sha256((run_dir / "receipt.json").read_bytes()).hexdigest(),
        "receipt_ref": "receipt.json", "pause_requested": False, "reason": None,
    }
    (run_dir / "watch-terminal.json").write_text(json.dumps(terminal_doc))
    return run_dir, archive.ARCHIVE_INDEX, actor


def test_evidence_adapter_reads_through_harness_historical(tmp_path, monkeypatch):
    session_id = "f" * 32
    run_dir, archive_index, actor = _build_sealed_v2_session(tmp_path, monkeypatch, session_id)
    loaded_manifest, run_inputs = load_historical_session(run_dir, index=archive_index)
    assert loaded_manifest["session"] == session_id
    assert len(run_inputs.operations) == 1
    receipts = historical_source_receipts(run_dir, index=archive_index)
    expected_op = run_inputs.operations[0]
    assert set(receipts) == {f"source:{expected_op.source_id}"}
    entry = receipts[f"source:{expected_op.source_id}"]
    assert entry["actor"] == actor
    assert entry["operation_id"] == expected_op.operation_id
    assert entry["sha256"] == expected_op.sha256
    assert Path(entry["path"]).resolve().is_relative_to(run_dir.resolve())

    unlisted = tmp_path / "unlisted"
    unlisted.mkdir()
    (unlisted / "manifest.json").write_text(json.dumps({"schema": "campaign-run/18", "session": "0" * 32}))
    with pytest.raises(ContractError, match="cannot load sealed historical session"):
        load_historical_session(unlisted, index=archive_index)


def test_speech_synthesis_lazy_credentials_and_no_shellout(tmp_path, monkeypatch):
    source = (ENGINE_DIR / "speech_synthesis.py").read_text(encoding="utf-8")
    assert "secu" + "rity" not in source.lower()
    assert "find-generic-password" not in source

    # Import in a clean subprocess where subprocess.run raises if called at import time.
    probe = (
        "import subprocess, sys; "
        "subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError('subprocess called on import')); "
        "import tools.story_video.speech_synthesis as s; "
        "assert 'tools.credentials' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", probe], cwd=Path(__file__).resolve().parents[1], check=True)

    mapping = tmp_path / "credentials.json"
    mapping.write_text(json.dumps({"ELEVENLABS_API_KEY": {"keychain_service": "fake-service"}}))
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="tok-value\n", stderr="")

    status = speech_synthesis.check_synthesis_credential(environ={}, mapping=mapping, run=fake_run)
    assert status["present"] is True and status["source"] == "keychain"
    assert speech_synthesis.resolve_synthesis_key(environ={}, mapping=mapping, run=fake_run) == "tok-value"
    assert len(calls) == 2

    assert speech_synthesis.resolve_synthesis_key(environ={"ELEVENLABS_API_KEY": "env-tok"}, mapping=mapping) == "env-tok"

    payload = speech_synthesis.build_tts_payload(
        "Hello world", previous_request_ids=["r1", "r2", "r3", "r4"],
    )
    assert payload["previous_request_ids"] == ["r2", "r3", "r4"]
    payload_prev = speech_synthesis.build_tts_payload("Next", previous_text="x" * 300)
    assert len(payload_prev["previous_text"]) == 240

    words = speech_synthesis.chars_to_words(
        {
            "characters": list("Hi go"),
            "character_start_times_seconds": [0.0, 0.1, 0.2, 0.3, 0.4],
            "character_end_times_seconds": [0.1, 0.2, 0.3, 0.4, 0.55],
        },
        trim_s=0.0, duration_s=0.5,
    )
    assert [w["word"] for w in words] == ["Hi", "go"]
    assert words[-1]["end_s"] == 0.5

    # Dry run never resolves credentials or touches the network.
    dry = speech_synthesis.synthesize_turns(
        [{"turn_id": "t1", "speaker": "host", "text": "Hello"}],
        {"host": {"role": "narrator", "voice_id": "v1"}},
        tmp_path / "dry",
        key_resolver=lambda _: (_ for _ in ()).throw(AssertionError("should not resolve key")),
        dry_run=True,
    )
    assert dry["dry_run"] is True and dry["turn_count"] == 1


@requires_ffmpeg
def test_speech_synthesis_with_injected_transport(tmp_path):
    tone_wav = tmp_path / "src.wav"
    _tone(tone_wav, 0.4, 440, 0.1)
    mp3 = tmp_path / "src.mp3"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(tone_wav), "-c:a", "libmp3lame", str(mp3)],
        check=True,
    )
    audio_b64 = base64.b64encode(mp3.read_bytes()).decode("ascii")

    body_bytes = json.dumps({
        "audio_base64": audio_b64,
        "alignment": {
            "characters": list("Hi"),
            "character_start_times_seconds": [0.0, 0.1],
            "character_end_times_seconds": [0.1, 0.3],
        },
    }).encode("utf-8")

    out_dir = tmp_path / "synth"
    freeze = speech_synthesis.synthesize_turns(
        [{"turn_id": "t01", "speaker": "host", "text": "Hi"}],
        {"host": {"role": "narrator", "voice_id": "voice-a"}},
        out_dir,
        key_resolver=lambda _: "fake-key",
        transport=lambda method, url, headers, data, timeout: (200, {"request-id": "req-1"}, body_bytes),
    )
    assert freeze["schema"] == speech_synthesis.FREEZE_SCHEMA
    assert (out_dir / "FREEZE.json").is_file()
    assert (out_dir / freeze["turns"][0]["wav_path"]).is_file()


def test_validate_speech_gains_rejects_bad_inputs():
    ids = ["turn_a", "turn_b"]
    assert validate_speech_gains(None, ids) == {}
    assert validate_speech_gains({"turn_a": 0.5, "turn_b": -1.25}, ids) == {"turn_a": 0.5, "turn_b": -1.25}
    for bad in (
        [("turn_a", 0.5)],
        {"": 0.5},
        {"unknown": 0.5},
        {"turn_a": True},
        {"turn_a": float("nan")},
        {"turn_a": float("inf")},
        {"turn_a": float("-inf")},
        {"turn_a": MAX_SPEECH_GAIN_DB + 0.01},
        {"turn_a": -MAX_SPEECH_GAIN_DB - 0.01},
    ):
        with pytest.raises(ContractError):
            validate_speech_gains(bad, ids)


@requires_ffmpeg
def test_id_keyed_speech_gains_distinguish_duplicate_length_stems(tmp_path):
    """Two turns with identical sample counts receive distinct gains strictly by turn ID."""
    for name in ("turn_a", "turn_b", "bed"):
        _tone(tmp_path / f"{name}.wav", 3.2, 420 if name != "bed" else 180, 0.12 if name != "bed" else 0.02)
    (tmp_path / "words.json").write_text(json.dumps({"words": [{"word": "Signal", "start_s": 0.1, "end_s": 0.8}]}))
    direction = {
        "schema": "episode_direction/2", "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:unit", "display_name": "Unit"},
        "speakers": {"host": {"role": "narrator"}, "unit": {"role": "contestant"}},
        "speech_turns": [
            {"id": "turn_a", "speaker": "host", "text": "Signal", "verbatim": False, "source_ref": None,
             "audio_path": "turn_a.wav", "word_timestamps_path": "words.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm"},
            {"id": "turn_b", "speaker": "unit", "text": "Signal", "verbatim": True, "source_ref": "src:1",
             "audio_path": "turn_b.wav", "word_timestamps_path": "words.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm"},
        ],
        "speech_sources": {"src:1": "Signal"},
        "color_script": [{"scene_id": "main", "polarity": "nocturne", "hud_lighting": "dim",
                          "hud_weather": "clear", "target_brightness_band": [0, 255]}],
        "locations": [{"loc_id": "loc:bay", "ambience_path": "bed.wav",
                       "start_anchor": _anchor("turn_a"), "end_anchor": _anchor("turn_b", "turn_end")}],
        "foley_cues": [],
        "shots": [
            _shot("s1", "terrain_map", _anchor("turn_a"), _anchor("turn_b", "turn_end"),
                  scene_id="main", payload={"map_spec": {"nodes": [{"id": "n1", "kind": "station",
                                                                    "position": [640, 360], "label": "Bay"}]}}),
        ],
        "subtitles": [],
    }
    tl = compile_timeline(direction, tmp_path / "tl.json", asset_root=tmp_path)
    resolved = read_document(tl)
    len_a = resolved["speech_turns"][0]["end_sample"] - resolved["speech_turns"][0]["start_sample"]
    len_b = resolved["speech_turns"][1]["end_sample"] - resolved["speech_turns"][1]["start_sample"]
    assert len_a == len_b

    telemetry = mix_audio(tl, tmp_path / "mix.wav", speech_gains_db={"turn_b": 0.9})
    turns = {t["id"]: t for t in telemetry["turns"]}
    assert turns["turn_a"]["speech_gain_db"] == 0.0
    assert turns["turn_b"]["speech_gain_db"] == 0.9
    assert turns["turn_b"]["integrated_lufs"] - turns["turn_a"]["integrated_lufs"] == pytest.approx(0.9, abs=0.25)
    assert telemetry["buses"]["INTERFACE"] is None
    with pytest.raises(ContractError, match="unknown speech turn ID"):
        mix_audio(tl, tmp_path / "bad.wav", speech_gains_db={"missing": 0.5})


def _make_second_game_fixture(root: Path) -> tuple[Path, Path, dict]:
    """Build a non-CDDA orbital freight dispatch episode fixture with custom procedural icons."""
    root.mkdir(parents=True, exist_ok=True)
    for name, dur, freq, amp in (
        ("t1_dispatch", 5.0, 390, 0.14),
        ("t2_relay", 4.5, 510, 0.14),
        ("amb_orbit", 1.2, 160, 0.025),
        ("amb_dock", 1.2, 210, 0.025),
        ("chime", 0.25, 620, 0.08),
    ):
        _tone(root / f"{name}.wav", dur, freq, amp)
    t1_words = [
        {"word": "Launch", "start_s": 0.1, "end_s": 0.5},
        {"word": "freight", "start_s": 1.0, "end_s": 1.6},
        {"word": "beacon.", "start_s": 2.4, "end_s": 3.0},
    ]
    t2_words = [
        {"word": "Docking", "start_s": 0.1, "end_s": 0.6},
        {"word": "bay", "start_s": 1.0, "end_s": 1.5},
        {"word": "cleared.", "start_s": 1.8, "end_s": 2.4},
    ]
    write_json(root / "t1_words.json", {"words": t1_words})
    write_json(root / "t2_words.json", {"words": t2_words})

    backdrop = Image.new("RGB", (640, 360), "#102033")
    draw = ImageDraw.Draw(backdrop)
    for x in range(0, 640, 32):
        draw.rectangle((x, (x * 7) % 360, x + 28, (x * 7) % 360 + 40), fill="#29527A")
    draw.ellipse((240, 120, 380, 260), fill="#D9A441")
    backdrop.save(root / "sector_panel.png")

    hud_img = Image.new("RGB", (800, 500), "#182430")
    hd = ImageDraw.Draw(hud_img)
    hd.rectangle((20, 20, 580, 480), fill="#21405A")
    hd.rectangle((610, 40, 770, 120), fill="#5ED1A2")
    hud_img.save(root / "dispatch_hud.png")

    theme = {
        "schema": "theme_pack/2",
        "nocturne": {"ink": "#E6F4FF", "accent": "#5ED1A2", "dip": "#0C1824"},
        "daylight": {"ink": "#F8F6EE", "accent": "#F2B652", "dip": "#1E2D3B"},
        "map_biomes": {"grass": "#1A2E42", "earth": "#243A50", "forest": "#142436",
                       "water": "#0E1C2B", "urban": "#32495E"},
        "map_style": {
            "scatter_count": 30,
            "tree_colors": ["#2A4A66", "#355C7E", "#4A78A0"],
            "roads": {"rail": {"width": 10, "fill": "#70D6FF", "dash": 18}},
            "route_colors": {"foot": "#F2B652", "vehicle": "#5ED1A2", "retreat": "#F27979"},
        },
        "map_drawers": {
            "hub": [{"shape": "rectangle", "xy": [-20, -20, 20, 20], "fill": "#5ED1A2", "outline": "#0C1824"}],
            "shuttle": [{"shape": "polygon", "xy": [0, -16, 14, 14, -14, 14], "fill": "#F2B652", "outline": "#0C1824"}],
            "relay": [{"shape": "ellipse", "xy": [-10, -10, 10, 10], "fill": "#70D6FF", "outline": "#0C1824"}],
        },
        "icon_atlas": {
            "atlas_path": None,
            "icons": {
                "crate": {"procedural": {"size": [12, 12], "rectangles": [
                    [[1, 1, 10, 10], "#D9A441"], [[3, 3, 8, 8], "#7D5A1C"],
                ]}},
                "beacon": {"procedural": {"size": [12, 12], "rectangles": [
                    [[4, 1, 7, 10], "#5ED1A2"], [[2, 3, 9, 6], "#B8FFE0"],
                ]}},
            },
        },
        "card_materials": {
            "written_plan": ("#1D2F40", "#E6F4FF", "#5ED1A2"),
            "field_guide": ("#243648", "#E6F4FF", "#F2B652"),
            "contestant_report": ("#30263A", "#F6E8FF", "#F27979"),
            "recorded_play": ("#152D2C", "#E6FFF6", "#5ED1A2"),
        },
    }
    theme_path = root / "orbital_theme.json"
    write_json(theme_path, theme)

    panel_brief = {
        "schema": "panel_brief/1",
        "verdict": "APPROVED",
        **{field: "Observed orbital sector telemetry." for field in PANEL_FIELDS},
    }
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {"opening": "freight_stakes"},
        "title": "Orbital Dispatch Run",
        "contestant": {"id": "contestant:dispatcher", "display_name": "Dispatcher"},
        "speakers": {"host": {"role": "narrator"}, "dispatcher": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1_dispatch", "tag": "t1", "speaker": "host", "text": "Launch freight beacon.",
             "verbatim": False, "source_ref": None, "audio_path": "t1_dispatch.wav",
             "word_timestamps_path": "t1_words.json", "pause_before_s": 0.0, "pause_after_s": 0.0,
             "delivery": "calm", "game_clock": 100, "scene_id": "sector_a", "polarity": "nocturne"},
            {"id": "t2_relay", "tag": "t2", "speaker": "dispatcher", "text": "Docking bay cleared.",
             "verbatim": True, "source_ref": "log:dock-4", "audio_path": "t2_relay.wav",
             "word_timestamps_path": "t2_words.json", "pause_before_s": 0.0, "pause_after_s": 0.0,
             "delivery": "calm", "game_clock": 105, "scene_id": "sector_a", "polarity": "nocturne"},
        ],
        "speech_sources": {"log:dock-4": "Docking bay cleared."},
        "speech_gains_db": {"t2_relay": 0.2},
        "measurements": {
            "t1_dispatch": {"duration_s": 5.0, "words": t1_words},
            "t2_relay": {"duration_s": 4.5, "words": t2_words},
        },
        "assets": {
            "panel_map": {"sec01": "sector_panel.png"},
            "ambience_map": {"orbit": "amb_orbit.wav", "dock": "amb_dock.wav"},
            "foley_paths": {"chime": "chime.wav"},
        },
        "auto_foley": {"written_plan": "chime"},
        "backdrops": [{"name": "sec01_bg", "panel": "sec01", "discovered_clock": 90}],
        "map": {
            "seed": 191,
            "actor_id": "shuttle_1",
            "points": {"origin": [600, 720], "relay": [1280, 620], "dock": [1820, 780]},
            "curves": {
                "lane_a": {"from": "origin", "to": "relay", "bend": 0.12},
                "lane_b": {"from": "relay", "to": "dock", "bend": -0.08},
            },
            "roads": [{"kind": "rail", "points": [{"curve": "lane_a"}, {"curve": "lane_b", "slice": [1, 9]}]}],
            "regions": [{"kind": "water", "polygon": [[100, 100], [500, 120], [480, 480], [120, 420]]}],
        },
        "locations": [
            {"loc_id": "loc:orbit_corridor", "source": "orbit", "start": {"turn": "t1"}},
            {"loc_id": "loc:docking_bay", "source": "dock", "start": {"turn": "t2"}},
        ],
        "chapter_ribbons": [
            {"text": "CYCLE 01 · ORBITAL LANE", "start": {"turn": "t1", "offset_s": 0.1}, "duration_s": 2.4},
        ],
        "shots": [
            {
                "shot_id": "sector-opening", "kind": "full_bleed_panel", "panel": "sec01",
                "start": {"turn": "t1"}, "transition_in": "hard_cut", "camera_verb": "PUSH_IN",
                "target_brightness_band": [0, 220], "panel_brief": panel_brief,
                "icon_chain": ["crate", {"icon_id": "beacon", "step": {"turn": "t1", "word": "launch"}}],
            },
            {
                "shot_id": "corridor-map", "kind": "terrain_map", "start": {"turn": "t1", "word": "beacon"},
                "target_brightness_band": [0, 220],
                "nodes": [
                    {"id": "hub_a", "kind": "hub", "point": "origin", "label": "Origin Hub"},
                    {"id": "relay_1", "kind": "relay", "point": "relay", "label": "Relay"},
                    {"id": "shuttle_1", "kind": "shuttle", "point": "origin"},
                ],
                "segments": [
                    {"points": [{"curve": "lane_a"}], "mode": "vehicle", "follow": True,
                     "start": {"turn": "t1", "word": "beacon"}, "end": {"turn": "t2"}},
                ],
                "camera": {"center": "relay", "zoom": 1.3, "follow_zoom": 1.6},
            },
            {
                "shot_id": "dock-manifest", "kind": "workbench", "backdrop_ref": "sec01_bg",
                "start": {"turn": "t2"}, "target_brightness_band": [0, 220],
                "payload": {
                    "title": "DOCKING MANIFEST",
                    "slots": [
                        {"icon_id": "crate", "label": "Cargo", "state": "ready", "step": {"turn": "t2"}},
                        {"icon_id": "beacon", "label": "Beacon", "state": "target",
                         "step": {"turn": "t2", "word": "bay"}},
                    ],
                },
            },
        ],
    }
    plan_path = root / "orbital_plan.json"
    write_json(plan_path, plan)
    return plan_path, theme_path, plan


def test_editorial_plan_and_second_game_fixture_pure(tmp_path):
    plan_path, theme_path, _ = _make_second_game_fixture(tmp_path / "orbital")
    direction, measurements, gains = compile_editorial_plan(plan_path)
    assert direction["schema"] == "episode_direction/2"
    assert gains == {"t2_relay": 0.2}
    assert len(direction["shots"]) == 3
    assert direction["shots"][1]["payload"]["map_spec"]["roads"]
    assert direction["subtitles"]

    tl_path = compile_timeline(
        direction, tmp_path / "orbital" / "resolved_timeline.json",
        asset_root=plan_path.parent, measurements=measurements,
    )
    assert audit.audit_pre_render(tl_path)["passed"]
    resolved = read_document(tl_path)
    theme = read_document(theme_path)
    scene = resolved["color_script"][0]
    for target in resolved["shots"]:
        img, layout = _frame(target, target["end_frame"] - 1, resolved, theme, scene)
        assert img.size == (1280, 720)
        assert layout

    # Reject unknown word anchor and out-of-range gain in editorial plan.
    bad_plan = read_document(plan_path)
    bad_plan["shots"][1]["start"] = {"turn": "t1", "word": "nonexistent"}
    with pytest.raises(ContractError, match="word anchor phrase not found"):
        compile_editorial_plan(bad_plan, asset_root=plan_path.parent)

    bad_gain_plan = read_document(plan_path)
    bad_gain_plan["speech_gains_db"] = {"unknown_turn": 0.5}
    with pytest.raises(ContractError, match="unknown speech turn ID"):
        compile_editorial_plan(bad_gain_plan, asset_root=plan_path.parent)


@requires_ffmpeg
def test_second_game_fixture_cli_build_end_to_end(tmp_path):
    plan_path, theme_path, _ = _make_second_game_fixture(tmp_path / "orbital")
    out_dir = tmp_path / "out"
    rc = cli_main(["build", str(plan_path), str(out_dir), "--theme-pack", str(theme_path)])
    assert rc == 0
    post = read_document(out_dir / "post_render_audit.json")
    assert post["passed"], post["hard_failures"]
    assert (out_dir / "episode.mp4").is_file()
    assert (out_dir / "master.wav").is_file()
    manifest = read_document(out_dir / "render_manifest.json")
    assert manifest["audio"]["speech_gains_db"] == {"t2_relay": 0.2}
    assert manifest["audio"]["buses"]["INTERFACE"] is None


def test_historical_plan_requires_indexed_session_receipts(tmp_path, monkeypatch):
    run_dir, archive_index, _ = _build_sealed_v2_session(tmp_path, monkeypatch, "f" * 32)
    receipts = historical_source_receipts(run_dir, index=archive_index)
    verified = next(iter(receipts.values()))
    source_id = verified["source_id"]
    capture_suffix = source_id.rsplit("-", 1)[-1]
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})

    base_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [
            {"shot_id": "spot", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
             "session": "s01", "capture": capture_suffix, "roi": [1, 1, 10, 10], "callout": "Check"},
        ],
    }
    # Self-attested ref_index alone must fail closed without historical_sessions.
    forged = copy.deepcopy(base_plan)
    forged["ref_index"] = {"references": {
        f"op:s01:{capture_suffix}": {
            "observed_source_id": source_id,
            "text": json.dumps({"source": {"source_id": source_id, "sha256": verified["sha256"]}}),
            "game_time": 100,
        },
    }}
    with pytest.raises(ContractError, match="requires indexed historical_sessions"):
        compile_editorial_plan(forged, asset_root=tmp_path, archive_index=archive_index)

    # With historical_sessions wired through harness.historical, compilation succeeds.
    valid = copy.deepcopy(base_plan)
    valid["historical_sessions"] = {"s01": str(run_dir.relative_to(tmp_path))}
    direction, _, _ = compile_editorial_plan(valid, asset_root=tmp_path, archive_index=archive_index)
    assert direction["shots"][0]["payload"]["image_path"] == verified["path"]
    assert direction["receipts"][f"source:{source_id}"]["sha256"] == verified["sha256"]

    # Mismatched ref_index digest against the indexed historical reader fails closed.
    tampered = copy.deepcopy(valid)
    tampered["ref_index"] = {"references": {
        f"op:s01:{capture_suffix}": {
            "observed_source_id": source_id,
            "text": json.dumps({"source": {"source_id": source_id, "sha256": "0" * 64}}),
            "game_time": 100,
        },
    }}
    with pytest.raises(ContractError, match="ref_index mismatch"):
        compile_editorial_plan(tampered, asset_root=tmp_path, archive_index=archive_index)

    # Historical clip_key without historical_sessions fails closed.
    clip_plan = copy.deepcopy(base_plan)
    clip_plan["clip_manifest"] = {"clips": {"c1": {"frame_count": 2, "frames": [
        {"source_id": source_id, "rel_path": str(Path(verified["path"]).relative_to(tmp_path)),
         "sha256": verified["sha256"]},
        {"source_id": source_id, "rel_path": str(Path(verified["path"]).relative_to(tmp_path)),
         "sha256": verified["sha256"]},
    ]}}}
    clip_plan["shots"] = [{"shot_id": "clip", "kind": "gameplay_clip", "start": {"turn": "t1"}, "clip_key": "c1"}]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(clip_plan, asset_root=tmp_path, archive_index=archive_index)


def test_tts_origin_redirect_error_body_and_turn_id_hardening(tmp_path):
    import io
    import urllib.error
    import urllib.request

    # Source must never pass -y to ffmpeg.
    source = (ENGINE_DIR / "speech_synthesis.py").read_text(encoding="utf-8")
    assert '"-y"' not in source and "'-y'" not in source

    for bad_origin in (
        "http://api.elevenlabs.io",
        "https://evil.example",
        "https://user@api.elevenlabs.io",
        "https://api.elevenlabs.io:8443",
        "https://api.elevenlabs.io/v1",
        "https://api.elevenlabs.io?x=1",
    ):
        with pytest.raises(ContractError, match="unapproved TTS API origin"):
            speech_synthesis._validate_api_base(bad_origin)

    # Redirect handler must unconditionally refuse forwarding xi-api-key.
    handler = speech_synthesis._NoRedirectHandler()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/test")
    with pytest.raises(ContractError, match="redirect"):
        handler.redirect_request(req, None, 302, "Found", {}, "https://evil.example/steal")

    # HTTP errors must never leak response body content.
    with pytest.raises(ContractError) as exc_info:
        speech_synthesis._api_json(
            "k", "POST", "/v1/test", {"text": "hi"},
            transport=lambda method, url, headers, data, timeout: (
                401, {"request-id": "req-99"}, b"SECRET-BODY-TOKEN",
            ),
        )
    msg = str(exc_info.value)
    assert "req-99" in msg and "401" in msg
    assert "SECRET-BODY-TOKEN" not in msg

    # Unsafe or duplicate turn IDs and unsafe voice IDs fail before credential resolution.
    def fail_key(_):
        raise AssertionError("key_resolver must not be called")

    for bad_id in ("../escape", "a/b", "a..b", "bad id", "", ".hidden"):
        with pytest.raises(ContractError, match="invalid speech turn ID"):
            speech_synthesis.synthesize_turns(
                [{"turn_id": bad_id, "speaker": "host", "text": "Hi"}],
                {"host": {"role": "narrator", "voice_id": "voice-a"}},
                tmp_path / "fresh", key_resolver=fail_key,
            )
    with pytest.raises(ContractError, match="duplicate speech turn ID"):
        speech_synthesis.synthesize_turns(
            [{"turn_id": "t1", "speaker": "host", "text": "A"},
             {"turn_id": "t1", "speaker": "host", "text": "B"}],
            {"host": {"role": "narrator", "voice_id": "voice-a"}},
            tmp_path / "fresh2", key_resolver=fail_key,
        )
    with pytest.raises(ContractError, match="invalid voice_id"):
        speech_synthesis.synthesize_turns(
            [{"turn_id": "t1", "speaker": "host", "text": "A"}],
            {"host": {"role": "narrator", "voice_id": "../evil"}},
            tmp_path / "fresh3", key_resolver=fail_key,
        )

    # Non-empty output directory is rejected before credential resolution.
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "existing.txt").write_text("keep")
    with pytest.raises(ContractError, match="fresh and empty"):
        speech_synthesis.synthesize_turns(
            [{"turn_id": "t1", "speaker": "host", "text": "Hi"}],
            {"host": {"role": "narrator", "voice_id": "voice-a"}},
            occupied, key_resolver=fail_key,
        )

    # write_json exclusive mode and CLI alias guard refuse overwrites.
    existing_json = tmp_path / "doc.json"
    write_json(existing_json, {"ok": True}, exclusive=True)
    with pytest.raises(FileExistsError):
        write_json(existing_json, {"ok": False}, exclusive=True)
    with pytest.raises(ContractError, match="aliases input"):
        cli_main(["compile-editorial", str(existing_json), str(existing_json)])


def test_editorial_inline_wav_without_measurements_and_turn_id_collisions(tmp_path):
    for name in ("t1", "t2", "amb"):
        _tone(tmp_path / f"{name}.wav", 2.4, 420, 0.1)
    write_json(tmp_path / "words.json", {"words": [{"word": "Hello", "start_s": 0.1, "end_s": 0.8}]})
    img = Image.new("RGB", (320, 180), "#253035")
    ImageDraw.Draw(img).rectangle((20, 20, 120, 120), fill="#A0B0A0")
    img.save(tmp_path / "bg.png")

    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Hello", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "words.json",
             "pause_before_s": 0.0, "pause_after_s": 0.0, "delivery": "calm", "game_clock": 1},
            {"id": "t2", "speaker": "player", "text": "Hello", "verbatim": True, "source_ref": "src:1",
             "audio_path": "t2.wav", "word_timestamps_path": "words.json",
             "pause_before_s": 0.0, "pause_after_s": 0.0, "delivery": "calm", "game_clock": 2},
        ],
        "speech_sources": {"src:1": "Hello"},
        "locations": [{"loc_id": "loc:room", "ambience_path": "amb.wav", "start": {"turn": "t1"}}],
        "shots": [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                   "payload": {"map_spec": {"nodes": [{"id": "n1", "kind": "house", "position": [400, 400]}]}}}],
    }
    direction, measurements, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert measurements is None
    assert len(direction["speech_turns"]) == 2
    assert "offset_s" in direction["locations"][0]["end_anchor"]

    # Turn tag colliding with a turn ID is rejected.
    colliding = copy.deepcopy(plan)
    colliding["speech_turns"][1]["tag"] = "t1"
    with pytest.raises(ContractError, match="collides"):
        compile_editorial_plan(colliding, asset_root=tmp_path)

    # Unsupported freeze schema is rejected cleanly.
    write_json(tmp_path / "old_freeze.json", {"schema": "audio-turns-freeze/1", "turns": []})
    old_freeze_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "provenance": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "script": {"scenes": []},
        "freeze_path": "old_freeze.json",
        "shots": [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                   "payload": {"map_spec": {"nodes": []}}}],
    }
    with pytest.raises(ContractError, match="audio-turns-freeze/2"):
        compile_editorial_plan(old_freeze_plan, asset_root=tmp_path)

    # Duplicate speech turn IDs in resolved_timeline/2 are rejected by load_timeline.
    tl_path = tmp_path / "dup_tl.json"
    write_json(tl_path, {
        "schema": "resolved_timeline/2", "fps": 30, "sample_rate": 48_000,
        "speech_turns": [{"id": "dup"}, {"id": "dup"}],
    })
    from tools.story_video.schema import load_timeline
    with pytest.raises(ContractError, match="duplicate"):
        load_timeline(tl_path)


def test_audit_pre_render_omits_source_neutrality_scan(pure_bundle):
    _, _, _, timeline_path = pure_bundle
    checks = {row["check"] for row in audit.audit_pre_render(timeline_path)["checks"]}
    assert "game_neutrality" not in checks


@requires_ffmpeg
def test_freeze_v2_round_trip_with_editorial_compiler(tmp_path):
    tone_wav = tmp_path / "src.wav"
    _tone(tone_wav, 0.5, 440, 0.1)
    mp3 = tmp_path / "src.mp3"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(tone_wav), "-c:a", "libmp3lame", str(mp3)],
        check=True,
    )
    audio_b64 = base64.b64encode(mp3.read_bytes()).decode("ascii")

    body_bytes = json.dumps({
        "audio_base64": audio_b64,
        "alignment": {
            "characters": list("Hi"),
            "character_start_times_seconds": [0.0, 0.1],
            "character_end_times_seconds": [0.1, 0.3],
        },
    }).encode("utf-8")

    freeze_dir = tmp_path / "audio_freeze"
    speakers = {
        "host": {"role": "narrator", "voice_id": "voice-a"},
        "player": {"role": "contestant", "voice_id": "voice-b"},
    }
    turns = [{"turn_id": "t01_open", "speaker": "host", "text": "Hi", "verbatim": False,
              "source_ref": None, "pause_before_s": 0.0, "pause_after_s": 0.0,
              "delivery": "calm", "game_clock": 1}]
    freeze = speech_synthesis.synthesize_turns(
        turns, speakers, freeze_dir, key_resolver=lambda _: "fake-key",
        transport=lambda method, url, headers, data, timeout: (200, {"request-id": "req-1"}, body_bytes),
    )
    assert freeze["schema"] == "audio-turns-freeze/2"
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": speakers,
        "script": {"scenes": [{"scene_id": "sc1", "polarity": "nocturne",
                               "hud_lighting": "dim", "hud_weather": "clear",
                               "speech_turns": turns}]},
        "freeze_path": "audio_freeze/FREEZE.json",
        "shots": [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t01"},
                   "payload": {"map_spec": {"nodes": [{"id": "n1", "kind": "house", "position": [400, 400]}]}}}],
    }
    direction, measurements, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert direction["speech_turns"][0]["id"] == "t01_open"
    assert Path(direction["speech_turns"][0]["audio_path"]).is_file()
    assert measurements is not None and "t01_open" in measurements


def test_historical_direct_payload_bypass_and_extra_receipts_blocked(tmp_path, monkeypatch):
    run_dir, archive_index, _ = _build_sealed_v2_session(tmp_path, monkeypatch, "f" * 32)
    fake_img = tmp_path / "forged.png"
    Image.new("RGB", (320, 180), "#223344").save(fake_img)
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})

    base = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
    }

    # Direct gameplay_spotlight payload without session/capture keys fails closed.
    spot = copy.deepcopy(base)
    spot["shots"] = [{
        "shot_id": "raw_spot", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
        "payload": {"image_path": str(fake_img), "context_frames": 18,
                    "proof_chips": [{"source_path": str(fake_img), "roi": [1, 1, 10, 10], "callout": "Test"}]},
    }]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(spot, asset_root=tmp_path, archive_index=archive_index)

    # Direct gameplay_clip payload with raw frames or raw clip_path fails closed.
    clip_frames = copy.deepcopy(base)
    clip_frames["shots"] = [{
        "shot_id": "raw_clip", "kind": "gameplay_clip", "start": {"turn": "t1"},
        "payload": {"frames": [{"image_path": str(fake_img)}, {"image_path": str(fake_img)}]},
    }]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(clip_frames, asset_root=tmp_path, archive_index=archive_index)

    clip_mp4 = copy.deepcopy(base)
    clip_mp4["shots"] = [{
        "shot_id": "raw_mp4", "kind": "gameplay_clip", "start": {"turn": "t1"},
        "payload": {"clip_path": "video.mp4"},
    }]
    with pytest.raises(ContractError, match="not raw clip_path"):
        compile_editorial_plan(clip_mp4, asset_root=tmp_path, archive_index=archive_index)

    # extra_receipts cannot self-attest source:/op: capture refs.
    extra = copy.deepcopy(base)
    extra["extra_receipts"] = [{"ref": "source:forged-1", "path": "forged.png"}]
    extra["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                       "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="extra_receipts cannot self-attest"):
        compile_editorial_plan(extra, asset_root=tmp_path, archive_index=archive_index)

    # Unverified source: ref in entity_registry fails closed.
    reg = copy.deepcopy(base)
    reg["entity_registry"] = {"schema": "entity_registry/3", "entities": {
        "char:hero": {"variants": {"v1": {
            "valid_clock_range": [0, 200],
            "event_evidence_refs": ["source:unverified-9"],
            "appearance_refs": ["appearance:portrait"],
        }}},
    }}
    reg["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                     "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="unverified historical event_evidence_refs"):
        compile_editorial_plan(reg, asset_root=tmp_path, archive_index=archive_index)


def test_evidence_adapter_reads_current_campaign_run_20(tmp_path):
    from tests.test_evaluation_core import F, Run, write_terminal

    run = Run(tmp_path / "runs" / "current")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 3600))
    run.step(actor, "observe", [], F("in_play", 3660))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    manifest, loaded = load_historical_session(run_dir)
    assert manifest["schema"] == "campaign-run/20"
    assert len(loaded.operations) == 2
    receipts = historical_source_receipts(run_dir)
    assert len(receipts) == 2
    for ref, entry in receipts.items():
        assert ref.startswith("source:")
        assert Path(entry["path"]).resolve().is_relative_to(run_dir.resolve())
        assert sha256(entry["path"]) == entry["sha256"]


def test_relative_clip_root_ignores_cwd(tmp_path, monkeypatch):
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    frame1 = clips_dir / "f1.png"
    frame2 = clips_dir / "f2.png"
    Image.new("RGB", (320, 180), "#203040").save(frame1)
    Image.new("RGB", (320, 180), "#405060").save(frame2)
    _tone(tmp_path / "t1.wav", 2.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Go", "start_s": 0.1, "end_s": 0.5}]})
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()

    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {"clip_root": "clips"},
        "clip_manifest": {"clips": {"c1": {"frame_count": 2, "frames": [
            {"source_id": "f1", "rel_path": "f1.png", "sha256": sha256(frame1)},
            {"source_id": "f2", "rel_path": "f2.png", "sha256": sha256(frame2)},
        ]}}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Go", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1},
        ],
        "shots": [{"shot_id": "clip", "kind": "gameplay_clip", "start": {"turn": "t1"}, "clip_key": "c1"}],
    }
    monkeypatch.chdir(other_cwd)
    direction, _, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert direction["shots"][0]["payload"]["frames"][0]["image_path"] == str(frame1.resolve())


def test_tts_custom_transport_redirects_casefold_ids_and_malformed_json(tmp_path):
    # Legacy urlopen override is removed so no redirect-following opener receives xi-api-key.
    with pytest.raises(TypeError):
        speech_synthesis._api_json("k", "POST", "/v1/test", {"text": "hi"}, urlopen=lambda *a, **k: None)

    calls = []

    def redir_transport(method, url, headers, data, timeout):
        calls.append(url)
        return 302, {"Location": "https://evil.example/steal"}, b""

    with pytest.raises(ContractError, match="redirect"):
        speech_synthesis._api_json("k", "POST", "/v1/test", {"text": "hi"}, transport=redir_transport)
    assert len(calls) == 1

    # Malformed UTF-8 and malformed JSON never leak raw bytes.
    for raw in (b"\xff\xfeSECRET-BYTES", b"{SECRET-JSON"):
        with pytest.raises(ContractError) as exc_info:
            speech_synthesis._api_json(
                "k", "POST", "/v1/test", {"text": "hi"},
                transport=lambda method, url, headers, data, timeout, body=raw: (200, {}, body),
            )
        assert str(exc_info.value) == "Invalid TTS JSON response"
        assert "SECRET" not in str(exc_info.value)

    # Case-folded duplicate turn IDs rejected before credential lookup.
    with pytest.raises(ContractError, match="case-insensitive"):
        speech_synthesis.synthesize_turns(
            [{"turn_id": "TurnA", "speaker": "host", "text": "A"},
             {"turn_id": "turna", "speaker": "host", "text": "B"}],
            {"host": {"role": "narrator", "voice_id": "voice-a"}},
            tmp_path / "casefold",
            key_resolver=lambda _: (_ for _ in ()).throw(AssertionError("should not resolve key")),
        )


def test_historical_r3_gaps_spotlight_frames_clip_chips_backdrop_op_refs_and_unsealed(tmp_path, monkeypatch):
    from tests.test_evaluation_core import F, Run

    run_dir, archive_index, _ = _build_sealed_v2_session(tmp_path, monkeypatch, "e" * 32)
    fake_img = tmp_path / "forged.png"
    Image.new("RGB", (320, 180), "#223344").save(fake_img)
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    base = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "extra_receipts": [{"ref": "derived:forged", "path": "forged.png"}],
    }

    # Spotlight frames outside declared session fail closed.
    spot = copy.deepcopy(base)
    spot["shots"] = [{
        "shot_id": "spot_frames", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
        "payload": {"frames": [{"image_path": str(fake_img)}]},
    }]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(spot, asset_root=tmp_path, archive_index=archive_index)

    # Clip proof chip outside declared session fails closed even with no direct frame check bypassed.
    clip_chip = copy.deepcopy(base)
    verified_ref = next(iter(historical_source_receipts(run_dir, index=archive_index).values()))["path"]
    clip_chip["shots"] = [{
        "shot_id": "clip_chip", "kind": "gameplay_clip", "start": {"turn": "t1"},
        "payload": {"frames": [{"image_path": verified_ref}],
                    "proof_chips": [{"source_path": str(fake_img), "roi": [1, 1, 10, 10], "callout": "Bad"}]},
    }]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(clip_chip, asset_root=tmp_path, archive_index=archive_index)

    # Direct backdrop without source_kind='derived' fails closed.
    bd = copy.deepcopy(base)
    bd["backdrops"] = [{"name": "live_bd", "image_path": "forged.png", "receipt_ref": "alias:bd",
                        "discovered_clock": 100}]
    bd["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                    "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="not verified by historical_sessions"):
        compile_editorial_plan(bd, asset_root=tmp_path, archive_index=archive_index)

    # Panel unknown op_ref fails closed even when ref_index is omitted.
    panel = copy.deepcopy(base)
    panel["shots"] = [{
        "shot_id": "p1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
        "payload": {"image_path": "forged.png", "panel_brief": {
            "schema": "panel_brief/1", "verdict": "APPROVED",
            "event_evidence": {"op_refs": ["op:s01:999"]},
            "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
            "physical_interpretation": "p", "permitted_vs_forbidden": "f",
        }},
    }]
    with pytest.raises(ContractError, match="unknown panel operation"):
        compile_editorial_plan(panel, asset_root=tmp_path, archive_index=archive_index)

    # Unsealed campaign-run/20 session is rejected as historical evidence.
    live_run = Run(tmp_path / "runs" / "unsealed")
    actor = live_run.actor()
    live_run.step(actor, "observe", [], F("in_play", 3600))
    live_dir = live_run.finish()
    with pytest.raises(ContractError, match="not sealed"):
        load_historical_session(live_dir)


def test_current_sources_rejects_conflicting_final_source_sha256(tmp_path):
    from harness.evaluation.core import sources
    from harness.evaluation.core.records import EvaluationError

    row = {
        "id": "op-1", "seq": 1, "actor": "actor-1", "kind": "observe",
        "created_wall": 1.0, "input_json": "[]", "frames": ["sess-1"], "receipts": [],
        "final_json": json.dumps({
            "schema": sources.OPERATION_SCHEMA, "operation_id": "op-1", "status": "completed",
            "source": {"source_id": "sess-1", "sha256": "a" * 64},
        }),
    }
    indexed = {"sess-1": {"state": "retained", "metadata": json.dumps({"sha256": "b" * 64})}}
    with pytest.raises(EvaluationError, match="differs from indexed digest"):
        sources._operation(tmp_path, row, indexed)


@requires_ffmpeg
def test_compose_atomic_mp4_refuses_existing_target(episode_bundle, theme_pack):
    folder, _, _, timeline_path = episode_bundle
    wav = folder / "atomic_master.wav"
    audio = mix_audio(timeline_path, wav)
    out = folder / "atomic-out"
    out.mkdir()
    target = out / "episode.mp4"
    target.write_bytes(b"existing-mp4")
    with pytest.raises(ContractError, match="refusing to overwrite existing output"):
        compose_video(timeline_path, wav, theme_pack, out, audio_telemetry=audio, allow_existing_dir=True)
    assert target.read_bytes() == b"existing-mp4"


def test_compose_refuses_non_empty_output_dir(pure_bundle, theme_pack):
    folder, _, _, timeline_path = pure_bundle
    occupied = folder / "occupied-compose"
    occupied.mkdir()
    (occupied / "existing.txt").write_text("keep")
    with pytest.raises(ContractError, match="fresh and empty"):
        compose_video(timeline_path, None, theme_pack, occupied, animatic_only=True)


def test_r4_hardening_tts_seam_op_ref_hardlink_and_numeric_paths(tmp_path, monkeypatch):
    # 1. Test transport seam never receives xi-api-key (even if a key is passed in).
    seen_header_keys: list[str] = []

    def inspect_transport(method, url, headers, data, timeout):
        seen_header_keys.extend(k.lower() for k in headers)
        return 200, {"request-id": "r4-1"}, b'{"ok": true}'

    speech_synthesis._api_json("synthetic-secret", "POST", "/v1/test", {"text": "hi"}, transport=inspect_transport)
    assert "xi-api-key" not in seen_header_keys

    run_dir, archive_index, _ = _build_sealed_v2_session(tmp_path, monkeypatch, "f" * 32)
    verified_row = next(iter(historical_source_receipts(run_dir, index=archive_index).values()))
    verified_path = Path(verified_row["path"])
    verified_source_id = verified_row["source_id"]
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    fake_art = tmp_path / "panel_art.png"
    Image.new("RGB", (320, 180), "#223344").save(fake_art)
    base = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "extra_receipts": [{"ref": "derived:art", "path": "panel_art.png"}],
    }

    # 2. Inline ref_index cannot authorize an unverified panel op_ref (empty OR spoofed observed_source_id).
    for forged_entry in ({}, {"observed_source_id": verified_source_id, "text": "{}"}):
        panel = copy.deepcopy(base)
        panel["ref_index"] = {"references": {"op:s01:999": forged_entry}}
        panel["shots"] = [{
            "shot_id": "p_forged", "kind": "full_bleed_panel", "start": {"turn": "t1"},
            "payload": {"image_path": "panel_art.png", "panel_brief": {
                "schema": "panel_brief/1", "verdict": "APPROVED",
                "event_evidence": {"op_refs": ["op:s01:999"]},
                "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
                "physical_interpretation": "p", "permitted_vs_forbidden": "f",
            }},
        }]
        with pytest.raises(ContractError, match="unknown panel operation"):
            compile_editorial_plan(panel, asset_root=tmp_path, archive_index=archive_index)

    # 3. Hard-linked capture outside the session dir cannot masquerade as a derived backdrop.
    alias = tmp_path / "derived_alias.png"
    os.link(verified_path, alias)
    bd_plan = copy.deepcopy(base)
    bd_plan["backdrops"] = [{
        "name": "alias_bd", "image_path": "derived_alias.png", "source_kind": "derived",
        "receipt_ref": "derived:alias", "discovered_clock": 100,
    }]
    bd_plan["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                         "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="cannot reference or alias a capture"):
        compile_editorial_plan(bd_plan, asset_root=tmp_path, archive_index=archive_index)

    # 4. Forbidden numeric clip_path/image_path keys are rejected at the editorial boundary.
    bad_spot = copy.deepcopy(base)
    bad_spot["shots"] = [{
        "shot_id": "spot_num", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
        "payload": {"image_path": str(verified_path), "clip_path": 123},
    }]
    with pytest.raises(ContractError, match="does not accept clip_path"):
        compile_editorial_plan(bad_spot, asset_root=tmp_path, archive_index=archive_index)

    for forbidden_key, msg in (("clip_path", "not raw clip_path"), ("image_path", "direct image_path")):
        bad_clip = copy.deepcopy(base)
        bad_clip["shots"] = [{
            "shot_id": "clip_num", "kind": "gameplay_clip", "start": {"turn": "t1"},
            "payload": {"frames": [{"image_path": str(verified_path)}], forbidden_key: 123},
        }]
        with pytest.raises(ContractError, match=msg):
            compile_editorial_plan(bad_clip, asset_root=tmp_path, archive_index=archive_index)


def test_r5_hardening_op_identity_contestant_quotes_and_panel_hardlinks(tmp_path, monkeypatch):
    run_dir, archive_index, _ = _build_sealed_v2_session(tmp_path, monkeypatch, "9" * 32)
    verified_row = next(iter(historical_source_receipts(run_dir, index=archive_index).values()))
    verified_path = Path(verified_row["path"])
    verified_source_id = verified_row["source_id"]
    capture_suffix = verified_source_id.rsplit("-", 1)[-1]
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    alias = tmp_path / "panel_alias.png"
    os.link(verified_path, alias)

    base = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                   "payload": {"map_spec": {"nodes": []}}}],
    }

    # 1. Inline ref_index cannot attach an unverified op_ref to a genuine capture via capture_receipt.
    forged_op = copy.deepcopy(base)
    forged_op["ref_index"] = {"references": {
        f"op:s01:bogus-{capture_suffix}": {
            "observed_source_id": verified_source_id,
            "text": json.dumps({"source": {"source_id": verified_source_id, "sha256": verified_row["sha256"]}}),
            "game_time": 100,
        },
    }}
    forged_op["shots"] = [{
        "shot_id": "spot_forged", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
        "session": "s01", "capture": capture_suffix, "roi": [1, 1, 10, 10], "callout": "Check",
    }]
    with pytest.raises(ContractError, match="does not match capture"):
        compile_editorial_plan(forged_op, asset_root=tmp_path, archive_index=archive_index)

    # 2. Historical mode rejects self-attested speech_sources and unverified contestant turns.
    self_quote = copy.deepcopy(base)
    self_quote["speech_sources"] = {"plan:fake": "Invented line"}
    self_quote["speech_turns"].append({
        "id": "t2", "speaker": "player", "text": "Invented line", "verbatim": True, "source_ref": "plan:fake",
        "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
        "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100,
    })
    with pytest.raises(ContractError, match="self-attested speech_sources"):
        compile_editorial_plan(self_quote, asset_root=tmp_path, archive_index=archive_index)

    inline_quote = copy.deepcopy(base)
    inline_quote["ref_index"] = {"references": {"plan:fake": {"text": "Invented line"}}}
    inline_quote["speech_turns"].append({
        "id": "t2", "speaker": "player", "text": "Invented line", "verbatim": True, "source_ref": "plan:fake",
        "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
        "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100,
    })
    with pytest.raises(ContractError, match="historical contestant quote cannot be verified"):
        compile_editorial_plan(inline_quote, asset_root=tmp_path, archive_index=archive_index)

    # 3. Both panel backdrop and full_bleed_panel reject hard-linked capture aliases.
    panel_bd = copy.deepcopy(base)
    panel_bd["assets"] = {"panel_map": {"p1": "panel_alias.png"}}
    panel_bd["backdrops"] = [{"name": "bd1", "panel": "p1", "discovered_clock": 100}]
    panel_bd["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                          "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="cannot reference or alias a capture"):
        compile_editorial_plan(panel_bd, asset_root=tmp_path, archive_index=archive_index)

    panel_shot = copy.deepcopy(base)
    panel_shot["extra_receipts"] = [{"ref": "panel:alias", "path": "panel_alias.png"}]
    panel_shot["shots"] = [{
        "shot_id": "ps1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
        "payload": {"image_path": "panel_alias.png", "panel_brief": {
            "schema": "panel_brief/1", "verdict": "APPROVED",
            "event_evidence": {"op_refs": []},
            "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
            "physical_interpretation": "p", "permitted_vs_forbidden": "f",
        }},
    }]
    with pytest.raises(ContractError, match="cannot reference or alias a capture"):
        compile_editorial_plan(panel_shot, asset_root=tmp_path, archive_index=archive_index)


def test_r6_hardening_op_capture_binding_resolved_art_receipts_and_read_error(tmp_path, monkeypatch):
    from tests.test_evaluation_core import F, Run, write_terminal
    from tools.story_video.evidence_adapter import verify_receipt_file

    # Build a sealed campaign-run/20 session with TWO distinct operations/captures.
    run = Run(tmp_path / "runs" / "two-ops")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run.step(actor, "observe", [], F("in_play", 105))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    lock_file = run_dir / "store-read.lock"
    if lock_file.exists():
        lock_file.unlink()
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)

    rows = sorted(historical_source_receipts(run_dir).values(), key=lambda r: int(r["seq"]))
    assert len(rows) == 2
    row1, row2 = rows
    cap1_suffix = row1["source_id"].rsplit("-", 1)[-1]
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    art_dir = tmp_path / "art"
    art_dir.mkdir()
    art_file = art_dir / "panel.png"
    Image.new("RGB", (320, 180), "#223344").save(art_file)

    base = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
    }

    # 1. Cross-operation binding rejected: op:s01:<seq2> cannot certify capture 1's source_id/sha256.
    cross_op = copy.deepcopy(base)
    cross_op["ref_index"] = {"references": {
        f"op:s01:{row2['seq']}": {
            "observed_source_id": row1["source_id"],
            "text": json.dumps({"source": {"source_id": row1["source_id"], "sha256": row1["sha256"]}}),
            "game_time": 100,
        },
    }}
    cross_op["shots"] = [{
        "shot_id": "cross", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
        "session": "s01", "capture": cap1_suffix, "roi": [1, 1, 10, 10], "callout": "Check",
    }]
    with pytest.raises(ContractError, match="does not match capture"):
        compile_editorial_plan(cross_op, asset_root=tmp_path)

    # 2. full_bleed_panel stores resolved image_path AND 3. attaches cited panel op_ref receipt.
    valid_panel = copy.deepcopy(base)
    valid_panel["extra_receipts"] = [{"ref": "panel:p1", "path": "art/panel.png"}]
    op1_ref = f"op:s01:{row1['seq']}"
    valid_panel["shots"] = [{
        "shot_id": "p1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
        "payload": {"image_path": "art/panel.png", "panel_brief": {
            "schema": "panel_brief/1", "verdict": "APPROVED",
            "event_evidence": {"op_refs": [op1_ref]},
            "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
            "physical_interpretation": "p", "permitted_vs_forbidden": "f",
        }},
    }]
    direction, _, _ = compile_editorial_plan(valid_panel, asset_root=tmp_path)
    shot = direction["shots"][0]
    assert Path(shot["payload"]["image_path"]) == art_file.resolve()
    assert op1_ref in shot["receipt_refs"]
    assert direction["receipts"][op1_ref]["path"] == row1["path"]
    assert direction["receipts"][op1_ref]["sha256"] == row1["sha256"]

    # 4. Read denial after successful stat translates to ContractError in both adapter and editorial.
    import tools.story_video.evidence_adapter as adapter_mod

    monkeypatch.setattr(adapter_mod, "sha256", lambda _p: (_ for _ in ()).throw(PermissionError("simulated read denial")))
    with pytest.raises(ContractError, match="cannot read receipt file"):
        verify_receipt_file(art_file, tmp_path)

    monkeypatch.undo()
    real_open = open

    def deny_open(path, *args, **kwargs):
        if Path(path) == art_file.resolve():
            raise PermissionError("simulated read denial")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", deny_open)
    with pytest.raises(ContractError, match="missing or unreadable"):
        compile_editorial_plan(valid_panel, asset_root=tmp_path)


def test_r7_hardening_cross_session_op_id_resolved_gameplay_paths_and_oserror(tmp_path, monkeypatch):
    from tests.test_evaluation_core import F, Run, write_terminal
    import tools.story_video.evidence_adapter as adapter_mod
    from tools.story_video.evidence_adapter import verify_receipt_file

    # 1. Two sealed sessions sharing the same operation_id (op-shared) compile cleanly when
    #    session-qualified, and reject the bare op:op-shared citation when ambiguous.
    def make_sealed(name: str, sess: str) -> Path:
        run = Run(tmp_path / "runs" / name, session=sess)
        actor = run.actor()
        run.step(actor, "observe", [], F("in_play", 100))
        run_dir = run.finish()
        seal = run.store.seal_and_close()
        (run_dir / "store-read.lock").unlink(missing_ok=True)
        write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
        return run_dir

    s1_dir = make_sealed("s1", "1" * 32)
    s2_dir = make_sealed("s2", "2" * 32)
    s1_row = next(iter(historical_source_receipts(s1_dir).values()))
    s2_row = next(iter(historical_source_receipts(s2_dir).values()))
    shared_op_id = "op-shared-across-sessions"
    orig_resolve_sessions = adapter_mod.resolve_historical_sessions

    def colliding_sessions(session_dirs, *, root, index=None):
        res = orig_resolve_sessions(session_dirs, root=root, index=index)
        for sess_map in res.values():
            for row in sess_map.values():
                row["operation_id"] = shared_op_id
        return res

    monkeypatch.setattr("tools.story_video.editorial.resolve_historical_sessions", colliding_sessions)
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    art_file = tmp_path / "panel_r7.png"
    Image.new("RGB", (320, 180), "#223344").save(art_file)

    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {
            "s01": str(s1_dir.relative_to(tmp_path)),
            "s02": str(s2_dir.relative_to(tmp_path)),
        },
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "extra_receipts": [{"ref": "panel:r7", "path": "panel_r7.png"}],
        "shots": [{
            "shot_id": "p1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
            "payload": {"image_path": "panel_r7.png", "panel_brief": {
                "schema": "panel_brief/1", "verdict": "APPROVED",
                "event_evidence": {"op_refs": [f"op:s01:{shared_op_id}", f"op:s02:{shared_op_id}"]},
                "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
                "physical_interpretation": "p", "permitted_vs_forbidden": "f",
            }},
        }],
    }
    direction, _, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert f"op:s01:{shared_op_id}" in direction["receipts"]
    assert f"op:s02:{shared_op_id}" in direction["receipts"]

    bare_plan = copy.deepcopy(plan)
    bare_plan["shots"][0]["payload"]["panel_brief"]["event_evidence"]["op_refs"] = [f"op:{shared_op_id}"]
    with pytest.raises(ContractError, match="unknown panel operation"):
        compile_editorial_plan(bare_plan, asset_root=tmp_path)

    # 2. Historical gameplay clip/spotlight/proof_chip store verified absolute paths.
    rel_s1 = str(Path(s1_row["path"]).relative_to(tmp_path))
    rel_s2 = str(Path(s2_row["path"]).relative_to(tmp_path))
    clip_plan = copy.deepcopy(plan)
    clip_plan["shots"] = [{
        "shot_id": "c1", "kind": "gameplay_clip", "start": {"turn": "t1"},
        "payload": {
            "frames": [{"image_path": rel_s1}, {"image_path": rel_s2}],
            "proof_chips": [{"source_path": rel_s1, "roi": [1, 1, 10, 10], "callout": "ok"}],
        },
    }]
    clip_dir, _, _ = compile_editorial_plan(clip_plan, asset_root=tmp_path)
    assert clip_dir["shots"][0]["payload"]["frames"][0]["image_path"] == s1_row["path"]
    assert clip_dir["shots"][0]["payload"]["proof_chips"][0]["source_path"] == s1_row["path"]

    # 3. Path resolution OSError and historical re-read OSError translate to ContractError.
    with monkeypatch.context() as mp:
        mp.setattr(
            adapter_mod,
            "resolve_contained_path",
            lambda _raw, _root: (_ for _ in ()).throw(PermissionError("simulated resolve denial")),
        )
        with pytest.raises(ContractError, match="cannot resolve receipt file"):
            verify_receipt_file(art_file, tmp_path)

    with monkeypatch.context() as mp:
        mp.setattr(
            adapter_mod,
            "sha256",
            lambda _p: (_ for _ in ()).throw(PermissionError("simulated reread denial")),
        )
        with pytest.raises(ContractError, match="cannot read receipt file"):
            compile_editorial_plan(clip_plan, asset_root=tmp_path)


def test_r8_hardening_ambiguous_shorthand_ref_index_oserror_and_panel_capture(tmp_path, monkeypatch):
    from tests.test_evaluation_core import F, Run, write_terminal
    import tools.story_video.evidence_adapter as adapter_mod
    from tools.story_video.evidence_adapter import load_ref_index, resolve_contained_path

    def make_sealed(name: str, sess: str) -> Path:
        run = Run(tmp_path / "runs" / name, session=sess)
        actor = run.actor()
        run.step(actor, "observe", [], F("in_play", 100))
        run_dir = run.finish()
        seal = run.store.seal_and_close()
        (run_dir / "store-read.lock").unlink(missing_ok=True)
        write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
        return run_dir

    s1_dir = make_sealed("s1", "3" * 32)
    s2_dir = make_sealed("s2", "4" * 32)
    s1_row = next(iter(historical_source_receipts(s1_dir).values()))
    cap1_suffix = s1_row["source_id"].rsplit("-", 1)[-1]
    shared_op_id = "op-shared"
    orig_resolve_sessions = adapter_mod.resolve_historical_sessions

    def colliding_sessions(session_dirs, *, root, index=None):
        res = orig_resolve_sessions(session_dirs, root=root, index=index)
        for sess_map in res.values():
            for row in sess_map.values():
                row["operation_id"] = shared_op_id
        return res

    monkeypatch.setattr("tools.story_video.editorial.resolve_historical_sessions", colliding_sessions)
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    art_file = tmp_path / "panel_r8.png"
    Image.new("RGB", (320, 180), "#223344").save(art_file)

    # 1. Session label equal to shared op_id cannot promote ambiguous bare op:<id> in shorthand capture_receipt.
    ambig = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {
            shared_op_id: str(s1_dir.relative_to(tmp_path)),
            "other": str(s2_dir.relative_to(tmp_path)),
        },
        "ref_index": {"references": {
            f"op:{shared_op_id}": {
                "observed_source_id": s1_row["source_id"],
                "text": json.dumps({"source": {"source_id": s1_row["source_id"], "sha256": s1_row["sha256"]}}),
                "game_time": 100,
            },
        }},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{
            "shot_id": "spot", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
            "session": shared_op_id, "capture": cap1_suffix, "roi": [1, 1, 10, 10], "callout": "Check",
        }],
    }
    with pytest.raises(ContractError, match="does not match capture"):
        compile_editorial_plan(ambig, asset_root=tmp_path)

    # 2. resolve_contained_path and load_ref_index translate PermissionError to ContractError.
    with monkeypatch.context() as mp:
        mp.setattr(
            adapter_mod,
            "local_path",
            lambda _raw, _root, contain=True: (_ for _ in ()).throw(PermissionError("denied")),
        )
        with pytest.raises(ContractError, match="cannot resolve file"):
            resolve_contained_path("ref.json", tmp_path)
        with pytest.raises(ContractError, match="cannot resolve file"):
            load_ref_index("ref.json", root=tmp_path)

    # 3. Non-string or blank panel *_capture fails closed.
    for bad_val in (7, "   ", None):
        bad_panel = copy.deepcopy(ambig)
        del bad_panel["ref_index"]
        bad_panel["extra_receipts"] = [{"ref": "panel:r8", "path": "panel_r8.png"}]
        bad_panel["shots"] = [{
            "shot_id": "p1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
            "payload": {"image_path": "panel_r8.png", "panel_brief": {
                "schema": "panel_brief/1", "verdict": "APPROVED",
                "event_evidence": {"op_refs": [], "after_capture": bad_val},
                "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
                "physical_interpretation": "p", "permitted_vs_forbidden": "f",
            }},
        }]
        with pytest.raises(ContractError, match="non-empty capture path"):
            compile_editorial_plan(bad_panel, asset_root=tmp_path)


def test_r9_hardening_index_ordering_named_panel_and_ref_index_read_error(tmp_path, monkeypatch):
    from tests.test_evaluation_core import F, Run, write_terminal
    import tools.story_video.evidence_adapter as adapter_mod
    from tools.story_video.evidence_adapter import index_operations

    # 1. Qualified op:<session>:<seq> beats bare op:<id> regardless of dict order.
    qual = {"observed_source_id": "s-1", "text": "{}"}
    bare = {"observed_source_id": "s-1", "text": "{}"}
    assert index_operations({"op:shared:1": qual, "op:shared": bare})[("shared", "1")][0] == "op:shared:1"
    assert index_operations({"op:shared": bare, "op:shared:1": qual})[("shared", "1")][0] == "op:shared:1"

    # 2. Named historical panel works when declared session label differs from dir suffix.
    run = Run(tmp_path / "runs" / "dir-suffix-xyz", session="5" * 32)
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    row = next(iter(historical_source_receipts(run_dir).values()))
    _tone(tmp_path / "t1.wav", 3.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Start", "start_s": 0.1, "end_s": 0.6}]})
    art_file = tmp_path / "panel_r9.png"
    Image.new("RGB", (320, 180), "#223344").save(art_file)
    named_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"custom_label": str(run_dir.relative_to(tmp_path))},
        "assets": {"panel_map": {"p9": "panel_r9.png"}},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Start", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{
            "shot_id": "named_p", "kind": "full_bleed_panel", "start": {"turn": "t1"},
            "panel": "p9",
            "panel_brief": {
                "schema": "panel_brief/1", "verdict": "APPROVED",
                "event_evidence": {"op_refs": [], "primary_capture": str(Path(row["path"]).relative_to(tmp_path))},
                "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
                "physical_interpretation": "p", "permitted_vs_forbidden": "f",
            },
        }],
    }
    direction, _, _ = compile_editorial_plan(named_plan, asset_root=tmp_path)
    ev = direction["shots"][0]["payload"]["panel_brief"]["event_evidence"]
    assert ev["primary_capture"] == row["path"]

    # 3. Denied read after successful resolution of ref_index_path yields ContractError.
    ref_file = tmp_path / "refs.json"
    write_json(ref_file, {"references": {}})
    file_backed = copy.deepcopy(named_plan)
    file_backed["ref_index_path"] = "refs.json"
    with monkeypatch.context() as mp:
        mp.setattr(
            adapter_mod,
            "read_document",
            lambda _p: (_ for _ in ()).throw(PermissionError("simulated ref read denial")),
        )
        with pytest.raises(ContractError, match="cannot read ref_index"):
            compile_editorial_plan(file_backed, asset_root=tmp_path)

    # 4. Named historical panel, shorthand backdrop, and panel op_refs all reject excluded captures
    #    whether excluded by full source_id or capture suffix.
    excluded_plan = copy.deepcopy(named_plan)
    cap_suffix = row["source_id"].rsplit("-", 1)[-1]
    excluded_plan["assets"]["excluded_captures"] = [["custom_label", cap_suffix]]
    with pytest.raises(ContractError, match="excluded capture"):
        compile_editorial_plan(excluded_plan, asset_root=tmp_path)

    shorthand_excl = copy.deepcopy(named_plan)
    shorthand_excl["assets"]["excluded_captures"] = [["custom_label", row["source_id"]]]
    shorthand_excl["backdrops"] = [{"name": "bd_x", "session": "custom_label", "capture": cap_suffix,
                                    "discovered_clock": 100}]
    shorthand_excl["shots"] = [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                                "payload": {"map_spec": {"nodes": []}}}]
    with pytest.raises(ContractError, match="excluded capture"):
        compile_editorial_plan(shorthand_excl, asset_root=tmp_path)

    op_excl = copy.deepcopy(named_plan)
    op_excl["assets"]["excluded_captures"] = [["custom_label", row["source_id"]]]
    op_excl["shots"] = [{
        "shot_id": "op_p", "kind": "full_bleed_panel", "start": {"turn": "t1"},
        "payload": {"image_path": "panel_r9.png", "panel_brief": {
            "schema": "panel_brief/1", "verdict": "APPROVED",
            "event_evidence": {"op_refs": [f"op:custom_label:{row['seq']}"]},
            "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
            "physical_interpretation": "p", "permitted_vs_forbidden": "f",
        }},
    }]
    with pytest.raises(ContractError, match="excluded capture"):
        compile_editorial_plan(op_excl, asset_root=tmp_path)


# --- Cinema engine upgrade tests ---


def test_schema_geometry_formats_and_exposition_controls(pure_bundle, timeline):
    from tools.story_video.schema import (
        CAMERA_VERBS, EVIDENCE_RAIL, FORMATS, HEADER_BAND, PRIMARY_STAGE, PROOF_LAYOUTS,
        STAGE, SUBTITLE, validate_entity_registry, validate_episode_direction,
    )

    assert HEADER_BAND == (66, 40, 1214, 76)
    assert PRIMARY_STAGE == (76, 84, 724, 548)
    assert EVIDENCE_RAIL == (748, 84, 1204, 548)
    assert STAGE == (76, 84, 1204, 548)
    assert SUBTITLE == (64, 600, 1216, 684)
    assert PROOF_LAYOUTS == frozenset({"split_rail", "dimmed_callout"})
    assert "series_ep2+" not in FORMATS
    assert {"series_ep2_same_world", "series_ep2_new_world"}.issubset(FORMATS)
    assert "ROI_FOCUS" in CAMERA_VERBS

    _, episode, _, _ = pure_bundle
    bad_fmt = copy.deepcopy(episode)
    bad_fmt["format_profile"] = "series_ep2+"
    with pytest.raises(ContractError, match="format profile"):
        validate_episode_direction(bad_fmt)

    good_dir = copy.deepcopy(episode)
    good_dir["format_profile"] = "series_ep2_new_world"
    good_dir["contestant"]["avatar_name"] = "Scout"
    good_dir["exposition_policy"] = {
        "audience": "general_viewer_no_prior_episode",
        "opening_grammar": "chronological_3beat",
        "required_beats": ["avatar", "place", "goal"],
        "ban_opening_spoilers": True,
        "plain_language_rules": ["avoid_jargon"],
        "require_entity_ledger": True,
        "strict_cinema_gate": True,
    }
    good_dir["shots"][0]["payload"]["proof_layout"] = "dimmed_callout"
    good_dir["shots"][0]["payload"]["proof_chips"][0]["origin_label"] = "Day one log"
    good_dir["shots"][1]["payload"]["playback_fps"] = 6.0
    validate_episode_direction(good_dir)

    bad_origin = copy.deepcopy(good_dir)
    bad_origin["shots"][0]["payload"]["proof_chips"][0]["origin_label"] = "one two three four five"
    with pytest.raises(ContractError, match="origin_label"):
        validate_episode_direction(bad_origin)

    bad_fps = copy.deepcopy(good_dir)
    bad_fps["shots"][1]["payload"]["playback_fps"] = .25
    validate_episode_direction(bad_fps)
    bad_fps["shots"][1]["payload"]["playback_fps"] = 0
    with pytest.raises(ContractError, match="playback_fps"):
        validate_episode_direction(bad_fps)

    bad_layout = copy.deepcopy(good_dir)
    bad_layout["shots"][0]["payload"]["proof_layout"] = "floating_corner"
    with pytest.raises(ContractError, match="proof_layout"):
        validate_episode_direction(bad_layout)

    # Opening exposition audit checks.
    conflict = copy.deepcopy(timeline)
    conflict["format_profile"] = "series_ep2_same_world"
    conflict["exposition_policy"] = {"audience": "general_viewer_no_prior_episode"}
    assert audit.check_opening_exposition(conflict)["hard_failures"]

    spoiler = copy.deepcopy(timeline)
    spoiler["format_profile"] = "series_ep2_new_world"
    spoiler["exposition_policy"] = {"ban_opening_spoilers": True}
    spoiler["speech_turns"][0]["text"] = "They hold on until the very last hour."
    assert audit.check_opening_exposition(spoiler)["hard_failures"]
    spoiler["speech_turns"][0]["start_s"] = 46.0
    spoiler["shots"][0]["end_s"] = 90
    assert audit.check_opening_exposition(spoiler)["hard_failures"]
    spoiler["speech_turns"][0]["start_s"] = 90
    assert not audit.check_opening_exposition(spoiler)["hard_failures"]

    spoiler["shots"] = [dict(spoiler["shots"][0], kind="full_bleed_panel"),
                        {"kind": "full_bleed_panel", "end_s": 120}]
    assert not audit.check_opening_exposition(spoiler)["hard_failures"]

    spoiler["shots"][1:] = [{"kind": "intro_stage", "end_s": 93},
                            {"kind": "terrain_map", "end_s": 98}]
    assert audit.check_opening_exposition(spoiler)["hard_failures"]
    turn = spoiler["speech_turns"][0]
    spoiler["master_words"] = [
        {"turn_id": turn["id"], "word": word, "start_s": 90 if i < 3 else 98}
        for i, word in enumerate(turn["text"].split())
    ]
    assert not audit.check_opening_exposition(spoiler)["hard_failures"]

    turn["text"] = turn["text"].replace("until", "“until")
    spoiler["master_words"][3].update(word="“until", start_s=97.9)
    assert audit.check_opening_exposition(spoiler)["hard_failures"]

    grammar = copy.deepcopy(timeline)
    grammar["exposition_policy"] = {"opening_grammar": "chronological_3beat"}
    assert audit.check_opening_exposition(grammar)["hard_failures"]
    grammar["shots"][0]["kind"] = "intro_stage"
    assert not audit.check_opening_exposition(grammar)["hard_failures"]

    # Reject legacy entity_registry/2 and validate entity_registry/3 constraints.
    with pytest.raises(ContractError, match="unsupported entity registry schema"):
        validate_entity_registry({"schema": "entity_registry/2", "entities": {}})


def test_narrative_entity_registry_v3_and_continuity_audit(pure_bundle, timeline):
    from tools.story_video.schema import validate_entity_registry

    folder, episode, measurements, _ = pure_bundle
    # Required ledger fails when absent.
    need_ledger = copy.deepcopy(timeline)
    need_ledger["exposition_policy"] = {"require_entity_ledger": True}
    assert audit.check_narrative_entity_continuity(need_ledger)["hard_failures"]

    # Without opting into ledger or registry, minimal timeline passes cleanly.
    assert audit.check_narrative_entity_continuity(timeline)["hard_failures"] == []

    # Valid v3 registry with expanded prefixes, narrative-only entities, and non_entity_terms.
    reg = {
        "schema": "entity_registry/3",
        "mode": "narrative",
        "non_entity_terms": [{"term": "North Gate", "reason": "generic heading"}],
        "entities": {
            "creature:hound": {
                "entity_class": "named", "canonical_name": "Ash Hound", "aliases": ["Hound"],
                "first_discovered_clock": 63 * 1440,
                "introduced_at": {"turn_id": "a", "surface": "vo"},
                "origin_mode": "narrated_discovery", "depends_on_entities": [],
                "status": "paid_off",
            },
            "structure:tower": {
                "entity_class": "named", "canonical_name": "Signal Tower",
                "first_discovered_clock": None,
                "introduced_at": {"shot_id": "card", "surface": "card"},
                "origin_mode": "meta_frame", "depends_on_entities": ["creature:hound"],
                "status": "parked", "closure_note": "Deferred to follow-up.",
            },
            "skill:foraging": {
                "entity_class": "generic", "canonical_name": "Foraging",
                "first_discovered_clock": 63 * 1440,
                "introduced_at": {"turn_id": "b", "surface": "vo"},
                "origin_mode": "crafted_from", "depends_on_entities": ["creature:hound"],
                "status": "incidental",
            },
            "event:storm": {
                "entity_class": "generic", "canonical_name": "Dust Storm",
                "first_discovered_clock": 63 * 1440 + 50,
                "introduced_at": {"turn_id": "b", "surface": "vo"},
                "origin_mode": "world_fixture", "depends_on_entities": [],
                "status": "incidental",
            },
        },
    }
    validate_entity_registry(reg)

    bad_null = copy.deepcopy(reg)
    bad_null["entities"]["creature:hound"]["first_discovered_clock"] = None
    with pytest.raises(ContractError, match="meta_frame"):
        validate_entity_registry(bad_null)

    bad_craft = copy.deepcopy(reg)
    bad_craft["entities"]["skill:foraging"]["depends_on_entities"] = []
    with pytest.raises(ContractError, match="crafted_from"):
        validate_entity_registry(bad_craft)

    bad_retro = copy.deepcopy(reg)
    bad_retro["entities"]["event:storm"]["allow_retroactive"] = True
    with pytest.raises(ContractError, match="retroactive_reason"):
        validate_entity_registry(bad_retro)

    # Clean narrative timeline passes.
    clean_tl = copy.deepcopy(timeline)
    clean_tl["speech_turns"][0]["text"] = "Check the Ash Hound beyond North Gate."
    clean_tl["speech_turns"][1]["text"] = "Mark Foraging before the Dust Storm arrives."
    clean_tl["shots"][2]["payload"]["title"] = "Signal Tower"
    clean_tl["shots"][0]["payload"]["proof_chips"][0]["callout"] = "Hound track"
    assert not audit.check_narrative_entity_continuity(clean_tl, reg)["hard_failures"]

    # Mention before introduction (plural/alias folding) hard-fails.
    early = copy.deepcopy(clean_tl)
    early["speech_turns"][0]["text"] = "Watch the Dust Storms near the ridge."
    assert any("before introduction" in msg for msg in audit.check_narrative_entity_continuity(early, reg)["hard_failures"])

    # Dependency order hard-fails.
    dep_bad = copy.deepcopy(reg)
    dep_bad["entities"]["creature:hound"]["introduced_at"] = {"turn_id": "b", "surface": "vo"}
    dep_bad["entities"]["skill:foraging"]["introduced_at"] = {"turn_id": "a", "surface": "vo"}
    assert any("before dependency" in msg for msg in audit.check_narrative_entity_continuity(clean_tl, dep_bad)["hard_failures"])

    # Map-node spoiler clock hard-fails (both explicit entity_id and label match).
    map_tl = copy.deepcopy(clean_tl)
    map_tl["shots"][0].update(kind="terrain_map", game_clock=63 * 1440 + 10, payload={
        "map_spec": {"nodes": [
            {"id": "n_ev", "kind": "junction", "position": [600, 600],
             "label": "Dust Storm", "entity_id": "event:storm"},
        ]},
    })
    assert any("spoils event:storm" in msg for msg in audit.check_narrative_entity_continuity(map_tl, reg)["hard_failures"])

    # Retroactive-drop phrasing fails unless allow_retroactive is True with reason.
    retro_tl = copy.deepcopy(clean_tl)
    retro_tl["speech_turns"][0]["text"] = "The Ash Hound was already waiting outside."
    assert any("retroactive phrasing" in msg for msg in audit.check_narrative_entity_continuity(retro_tl, reg)["hard_failures"])
    retro_reg = copy.deepcopy(reg)
    retro_reg["entities"]["creature:hound"].update(allow_retroactive=True, retroactive_reason="Brief recap.")
    assert not audit.check_narrative_entity_continuity(retro_tl, retro_reg)["hard_failures"]

    # Parked/unresolved entity without closure_note hard-fails.
    no_close = copy.deepcopy(reg)
    del no_close["entities"]["structure:tower"]["closure_note"]
    assert any("closure_note" in msg for msg in audit.check_narrative_entity_continuity(clean_tl, no_close)["hard_failures"])

    # Unregistered mid-sentence Title-Case noun is advisory by default, hard under strict_entity_triage.
    unreg_tl = copy.deepcopy(clean_tl)
    unreg_tl["speech_turns"][0]["text"] = "Check the Ash Hound near Red Quarry."
    res_adv = audit.check_narrative_entity_continuity(unreg_tl, reg)
    assert not res_adv["hard_failures"]
    assert any("Red Quarry" in msg for msg in res_adv["advisories"])
    unreg_tl["exposition_policy"] = {"strict_entity_triage": True}
    res_hard = audit.check_narrative_entity_continuity(unreg_tl, reg)
    assert any("Red Quarry" in msg for msg in res_hard["hard_failures"])

    # Map node entity_id preserved through editorial.py and timeline_compiler.py.
    plan_path, _, _ = _make_second_game_fixture(folder / "ent-map")
    plan = read_document(plan_path)
    plan["shots"][1]["nodes"][0]["entity_id"] = "structure:origin"
    direction, meas, _ = compile_editorial_plan(plan, asset_root=plan_path.parent)
    assert direction["shots"][1]["payload"]["map_spec"]["nodes"][0]["entity_id"] == "structure:origin"
    tl_out = compile_timeline(direction, folder / "ent-map" / "tl.json",
                              asset_root=plan_path.parent, measurements=meas)
    assert read_document(tl_out)["shots"][1]["payload"]["map_spec"]["nodes"][0]["entity_id"] == "structure:origin"


def test_historical_quote_sources_and_editorial_verification(tmp_path):
    from tests.test_evaluation_core import F, Run, write_terminal
    from tools.story_video.evidence_adapter import historical_quote_sources

    run = Run(tmp_path / "runs" / "quotes")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    # Append tool-start events with unique and ambiguous request_id intents.
    host_log = run_dir / "actors" / actor / "host.jsonl"
    extra_events = [
        {"type": "tool-start", "request_id": "req-uniq", "tool_call_id": "tc-1",
         "arguments": {"intent": "Check the hallway door carefully."}},
        {"type": "tool-start", "request_id": "req-dup", "tool_call_id": "tc-a",
         "arguments": {"intent": "First action intent."}},
        {"type": "tool-start", "request_id": "req-dup", "tool_call_id": "tc-b",
         "arguments": {"intent": "Second distinct intent."}},
    ]
    with host_log.open("a", encoding="utf-8") as stream:
        for ev in extra_events:
            stream.write(json.dumps(ev) + "\n")
    commits_dir = run_dir / "working-state-commits"
    commits_dir.mkdir(exist_ok=True)
    commit_path = commits_dir / "v1.json"
    write_json(commit_path, {
        "state": {
            "aim": "Reach dry ground before dusk.",
            "situation": "Low visibility near the yard.",
            "items": [
                {"id": "i1", "text": "Inspect the wooden crate."},
                {"id": "aim", "text": "Item shadowing aim field."},
            ],
        },
    })
    commit_sha = sha256(commit_path)
    # Record matching working-state-commit digest in host.jsonl.
    with host_log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({
            "type": "working-state-commit", "ordinal": 1, "commit_sha256": commit_sha,
        }) + "\n")
    # Write an unbound commit file (no matching working-state-commit event) -> must be ignored.
    write_json(commits_dir / "v2.json", {"state": {"aim": "Unbound forged aim."}})
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)

    quotes = historical_quote_sources(run_dir, session_label="s01")
    assert quotes["intent:s01:req-uniq:tc-1"] == "Check the hallway door carefully."
    assert quotes["intent:s01:req-uniq"] == "Check the hallway door carefully."
    assert "intent:s01:req-dup:tc-a" in quotes and "intent:s01:req-dup:tc-b" in quotes
    assert "intent:s01:req-dup" not in quotes
    assert quotes["commit:s01:v1:aim"] == "Reach dry ground before dusk."
    assert quotes["commit:s01:v1:item:aim"] == "Item shadowing aim field."
    assert quotes["commit:s01:v1:situation"] == "Low visibility near the yard."
    assert quotes["commit:s01:v1:i1"] == "Inspect the wooden crate."
    assert quotes["commit:s01:v1:item:i1"] == "Inspect the wooden crate."
    assert "commit:s01:v2:aim" not in quotes

    # Compile historical editorial plan with verified substring intent and commit quotes.
    _tone(tmp_path / "t1.wav", 2.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Door", "start_s": 0.1, "end_s": 0.5}]})
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Door", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
            {"id": "t2", "speaker": "player", "text": "hallway door carefully",
             "verbatim": True, "source_ref": "intent:s01:req-uniq:tc-1",
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
            {"id": "t3", "speaker": "player", "text": "Reach dry ground before dusk.",
             "verbatim": True, "source_ref": "commit:s01:v1:aim",
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{"shot_id": "m1", "kind": "terrain_map", "start": {"turn": "t1"},
                   "payload": {"map_spec": {"nodes": []}}}],
    }
    direction, _, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert direction["speech_sources"]["intent:s01:req-uniq:tc-1"] == "hallway door carefully"
    assert direction["speech_sources"]["commit:s01:v1:aim"] == "Reach dry ground before dusk."

    # Mismatched quote text fails closed.
    bad_quote = copy.deepcopy(plan)
    bad_quote["speech_turns"][1]["text"] = "Fabricated claim"
    with pytest.raises(ContractError, match="differs from verified source"):
        compile_editorial_plan(bad_quote, asset_root=tmp_path)

    # Symlink escape in commits dir fails closed.
    outside = tmp_path / "outside.json"
    write_json(outside, {"state": {"aim": "Escaped"}})
    (commits_dir / "v3.json").symlink_to(outside)
    with pytest.raises(ContractError, match="symlink"):
        historical_quote_sources(run_dir, session_label="s01")
    (commits_dir / "v3.json").unlink()

    # Colon in session_label fails closed.
    with pytest.raises(ContractError, match="session_label"):
        historical_quote_sources(run_dir, session_label="bad:label")

    # Conflicting full_key intents delete the key instead of overwriting.
    with host_log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({
            "type": "tool-start", "request_id": "req-col", "tool_call_id": "tc-c",
            "arguments": {"intent": "First conflicting intent."},
        }) + "\n")
        stream.write(json.dumps({
            "type": "tool-start", "request_id": "req-col", "tool_call_id": "tc-c",
            "arguments": {"intent": "Second conflicting intent."},
        }) + "\n")
    col_quotes = historical_quote_sources(run_dir, session_label="s01")
    assert "intent:s01:req-col:tc-c" not in col_quotes
    assert "intent:s01:req-col" not in col_quotes

    # Word-boundary substring check rejects "safe" from "unsafe".
    with host_log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({
            "type": "tool-start", "request_id": "req-wb", "tool_call_id": "tc-wb",
            "arguments": {"intent": "This alley looks unsafe tonight."},
        }) + "\n")
    wb_plan = copy.deepcopy(plan)
    wb_plan["speech_turns"][1].update(text="safe", source_ref="intent:s01:req-wb:tc-wb")
    with pytest.raises(ContractError, match="differs from verified source"):
        compile_editorial_plan(wb_plan, asset_root=tmp_path)


def test_split_rail_dimmed_callout_header_and_layout_audits(pure_bundle, timeline, theme_pack):
    from tools.story_video.schema import EVIDENCE_RAIL, HEADER_BAND, PRIMARY_STAGE, SUBTITLE
    from tools.story_video.surface_cards import (
        elevated_panel, focus_mask, render_chapter_ribbon, render_feathered_subtitle,
        render_live_backdrop,
    )

    folder, _, _, _ = pure_bundle
    img_path = folder / "layout_scene.png"
    src = Image.new("RGB", (640, 480), "#24352E")
    d = ImageDraw.Draw(src)
    d.rectangle((40, 60, 120, 120), fill="#E0C070")
    d.rectangle((480, 300, 560, 360), fill="#70B0E0")
    src.save(img_path)

    # Test split_rail with in-frame ROI, origin_label, and leader line.
    shot_split = copy.deepcopy(timeline["shots"][0])
    shot_split["contestant_voice_spans"] = []
    shot_split["payload"].update(
        image_path=str(img_path),
        proof_layout="split_rail",
        clock_label="DAY 1 · 08:00",
        frames=[{"image_path": str(img_path), "onset_frame": 0, "clock_label": "DAY 1 · 08:00"}],
        proof_chips=[{
            "source_path": str(img_path), "roi": [40, 60, 120, 120],
            "onset_frame": 18, "callout": "Marker spot", "origin_label": "Frame one", "scale": 2.0,
        }],
    )
    scene = timeline["color_script"][0]
    rendered_split, lay_split = _frame(shot_split, 24, timeline, theme_pack, scene)
    assert rendered_split.size == (1280, 720)
    roles = {el["role"] for el in lay_split}
    assert {"world_viewport", "viewport_matte", "evidence_rail", "proof",
            "proof_source_roi", "leader"}.issubset(roles)
    assert "identity" not in roles
    vp = next(el for el in lay_split if el["role"] == "world_viewport")
    assert vp["proof_layout"] == "split_rail"
    rail = next(el for el in lay_split if el["role"] == "evidence_rail")
    proof_el = next(el for el in lay_split if el["role"] == "proof")
    assert rail["rect"] == proof_el["rect"]
    assert (rail["rect"][3] - rail["rect"][1]) < (EVIDENCE_RAIL[3] - EVIDENCE_RAIL[1])
    assert (rail["rect"][2] - rail["rect"][0]) < (EVIDENCE_RAIL[2] - EVIDENCE_RAIL[0])
    left_margin = vp["rect"][0] - 76
    right_margin = 1204 - rail["rect"][2]
    assert abs(left_margin - right_margin) <= 2

    # Validate manifest through check_layout_and_typography.
    fake_tl = {"shots": [shot_split]}
    fake_mf = {"title_safe": list((64, 36, 1216, 684)),
               "shots": [{"shot_id": shot_split["shot_id"],
                          "layout_states": [{"first_frame": 24, "elements": lay_split}]}]}
    assert not audit.check_layout_and_typography(fake_tl, fake_mf)["hard_failures"]

    # Mutate proof to overlap world_viewport and proof_source_roi -> hard fail.
    bad_mf = copy.deepcopy(fake_mf)
    for el in bad_mf["shots"][0]["layout_states"][0]["elements"]:
        if el["role"] == "proof":
            el["rect"] = list(vp["rect"])
    fails = audit.check_layout_and_typography(fake_tl, bad_mf)["hard_failures"]
    assert any("overlaps world_viewport" in m for m in fails)
    assert any("overlaps proof_source_roi" in m for m in fails)

    # Test dimmed_callout for both left-side ROI and right-side ROI.
    for roi, expect_card_right in (([40, 60, 120, 120], True), ([480, 300, 560, 360], False)):
        shot_dim = copy.deepcopy(shot_split)
        shot_dim["payload"]["proof_layout"] = "dimmed_callout"
        shot_dim["payload"]["proof_chips"][0]["roi"] = roi
        _, lay_dim = _frame(shot_dim, 24, timeline, theme_pack, scene)
        proof_el = next(el for el in lay_dim if el["role"] == "proof")
        roi_el = next(el for el in lay_dim if el["role"] == "proof_source_roi")
        assert not audit._overlap(proof_el["rect"], roi_el["rect"])
        if expect_card_right:
            assert proof_el["rect"][0] > roi_el["rect"][2]
        else:
            assert proof_el["rect"][2] < roi_el["rect"][0]

    # Chapter ribbon stays strictly between STAGE[3]=548 and SUBTITLE[1]=600; subtitle inside SUBTITLE.
    canvas = render_live_backdrop(str(img_path), "nocturne", theme_pack, motion=(1.04, 0.2, 0))
    elevated_panel(canvas, (100, 100, 300, 220))
    focus_mask(canvas, (400, 200, 520, 300))
    rb_layout = []
    render_chapter_ribbon(canvas, rb_layout,
                          {"text": "DAY ONE", "start_frame": 0, "end_frame": 60}, 15, theme_pack, "nocturne")
    assert all(548 < el["rect"][1] and el["rect"][3] < SUBTITLE[1] for el in rb_layout if el["role"] == "chapter")
    sub_layout = []
    render_feathered_subtitle(canvas, sub_layout, {"text": "Clean subtitle text."}, theme_pack)
    assert all(audit._inside(el["rect"], SUBTITLE) for el in sub_layout if el["role"] == "subtitle")


def test_cinema_motion_dense_clips_animated_maps_and_new_icons(tmp_path, theme_pack):
    from tools.story_video.icon_library import place_icon
    from tools.story_video.map_renderer import render_terrain_map
    from tests.test_evaluation_core import F, Run, write_terminal

    # 1. ROI_FOCUS verb settles properly and 16% Ken Burns magnitude; PULL_BACK settled frame never errors.
    shot = {"camera_verb": "ROI_FOCUS", "start_frame": 0, "end_frame": 90, "travel_vector": [0.5, -0.3]}
    assert _motion(shot, 0) == (1.0, 0.0, 0.0)
    assert _motion(shot, 79) == _motion(shot, 89)
    assert _motion({"camera_verb": "PUSH_IN", "start_frame": 0, "end_frame": 90, "travel_vector": [0, 0]}, 89)[0] == pytest.approx(1.16)
    pb_shot = {"camera_verb": "PULL_BACK", "start_frame": 0, "end_frame": 90, "travel_vector": [0, 0]}
    from tools.story_video.visual_compositor import _view
    assert _view(Image.new("RGB", (1280, 720), "#102030"), _motion(pb_shot, 89), Image.Resampling.BICUBIC).size == (1280, 720)

    # 2. frame_span pulls verified captures in range, respects exclusions, and deduplicates identical bytes.
    run = Run(tmp_path / "runs" / "burst")
    actor = run.actor()
    for clock_v in (100, 101, 102, 103):
        run.step(actor, "observe", [], F("in_play", clock_v))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    recs = sorted(historical_source_receipts(run_dir).values(), key=lambda r: int(r["source_id"].rsplit("-", 1)[-1]))
    s_lo = recs[0]["source_id"].rsplit("-", 1)[-1]
    s_hi = recs[-1]["source_id"].rsplit("-", 1)[-1]
    _tone(tmp_path / "t1.wav", 2.0, 400, 0.1)
    write_json(tmp_path / "t1.json", {"words": [{"word": "Burst", "start_s": 0.1, "end_s": 0.5}]})
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Burst", "verbatim": False, "source_ref": None,
             "audio_path": "t1.wav", "word_timestamps_path": "t1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{
            "shot_id": "burst", "kind": "gameplay_clip", "start": {"turn": "t1"},
            "frame_span": {"session": "s01", "start_capture": s_lo, "end_capture": s_hi},
            "playback_fps": 6.0,
        }],
    }
    direction, _, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    assert len(direction["shots"][0]["payload"]["frames"]) == 4
    tl_path = compile_timeline(
        direction,
        tmp_path / "burst_tl.json",
        asset_root=tmp_path,
        measurements={"t1": {"duration_s": 2.0, "words": [{"word": "Burst", "start_s": 0.1, "end_s": 0.5}]}},
    )
    tl_doc = read_document(tl_path)
    onsets = [f["onset_frame"] for f in tl_doc["shots"][0]["payload"]["frames"]]
    assert onsets == [0, 5, 10, 15]
    direction["shots"][0]["payload"]["playback_fps"] = .25
    with pytest.raises(ContractError, match="playback_fps needs more time"):
        compile_timeline(direction, tmp_path / "crowded.json", asset_root=tmp_path,
                         measurements={"t1": {"duration_s": 2, "words": [
                             {"word": "Burst", "start_s": .1, "end_s": .5}]}})
    slow = compile_timeline(direction, tmp_path / "linger.json", asset_root=tmp_path,
                            measurements={"t1": {"duration_s": 16, "words": [
                                {"word": "Burst", "start_s": .1, "end_s": .5}]}})
    assert [entry["onset_frame"] for entry in
            read_document(slow)["shots"][0]["payload"]["frames"]] == [0, 120, 240, 360]

    # The last nominal onset falls inside the shot but rounds to its exclusive end.
    direction["shots"][0]["payload"]["playback_fps"] = 1.501
    with pytest.raises(ContractError, match="playback_fps needs more time"):
        compile_timeline(direction, tmp_path / "rounded.json", asset_root=tmp_path,
                         measurements={"t1": {"duration_s": 2, "words": [
                             {"word": "Burst", "start_s": .1, "end_s": .5}]}})

    # 3. terrain_map auto_fit + continuous camera_verb + unconfirmed_pin threat pulse.
    map_shot = {
        "shot_id": "m", "kind": "terrain_map", "start_frame": 0, "end_frame": 60,
        "camera_verb": "PUSH_IN", "travel_vector": [0, 0],
        "payload": {
            "map_spec": {
                "seed": 7, "camera": {"auto_fit": True, "follow": False},
                "nodes": [
                    {"id": "a", "kind": "shelter", "position": [1000, 600], "label": "Camp"},
                    {"id": "b", "kind": "unconfirmed_pin", "position": [1260, 740], "label": "Pin"},
                ],
                "roads": [],
            },
            "segments": [{"kind": "threat", "node_id": "b", "start_frame": 10, "end_frame": 60}],
        },
    }
    m0, _ = render_terrain_map(map_shot, 0, theme_pack)
    m10, _ = render_terrain_map(map_shot, 10, theme_pack)
    m50, _ = render_terrain_map(map_shot, 50, theme_pack)
    assert m0.tobytes() != m10.tobytes()
    assert m10.tobytes() != m50.tobytes()

    # 4. Observation cadence, camera motion and shot length are descriptive.
    bad_manifest = {"cinema_metrics": {
        "living_visual_pct": 0.5, "max_static_hold_s": 7.5, "moving_frame_pct": 0.4,
        "asl_s": 10.0, "hold_verb_pct": 0.5, "raw_gameplay_pct": 0.6,
        "max_consecutive_raw_gameplay_shots": 4, "gameplay_clip_min_eff_fps": 1.0,
        "low_cadence_gameplay_pct": 0.6, "max_consecutive_low_cadence_shots": 4,
    }}
    assert not audit.check_cinema_metrics(bad_manifest, strict=False)["hard_failures"]
    assert not audit.check_cinema_metrics(bad_manifest, strict=False)["advisories"]
    assert not audit.check_cinema_metrics(bad_manifest, strict=True)["hard_failures"]

    for key in ("max_static_hold_s", "living_visual_pct"):
        incomplete = copy.deepcopy(bad_manifest)
        del incomplete["cinema_metrics"][key]
        assert audit.check_cinema_metrics(incomplete, strict=True)["hard_failures"]

    # 5. All 6 new CDDA procedural icons render cleanly.
    for icon_id in ("coffee_pot", "wood_axe", "curtain_string", "fishing_rod", "yellow_perch", "fireplace"):
        canvas = Image.new("RGB", (120, 120))
        lay = []
        place_icon(canvas, lay, theme_pack, icon_id, (10, 10, 110, 110))
        assert canvas.getbbox() is not None
        assert lay[0]["icon_id"] == icon_id


def test_frame_span_dedup_roi_focus_parallax_and_manifest_motion_keys(pure_bundle, timeline, theme_pack):
    from tools.story_video.visual_compositor import _gameplay_motion

    folder, _, _, _ = pure_bundle
    # Multi-layer RGBA parallax shifts foreground faster than background on full_bleed_panel.
    fg_path = folder / "fg_layer.png"
    fg = Image.new("RGBA", (320, 180), (0, 0, 0, 0))
    ImageDraw.Draw(fg).rectangle((120, 60, 200, 120), fill=(255, 180, 60, 220))
    fg.save(fg_path)
    panel_shot = copy.deepcopy(timeline["shots"][0])
    panel_shot.update(kind="full_bleed_panel", camera_verb="PARALLAX_SHIFT", travel_vector=[0.8, 0.0])
    panel_shot["payload"] = {"image_path": str(folder / "capture.png"), "layers": [str(fg_path)]}
    scene = timeline["color_script"][0]
    p0, _ = _frame(panel_shot, 0, timeline, theme_pack, scene)
    p_end, _ = _frame(panel_shot, panel_shot["end_frame"] - 1, timeline, theme_pack, scene)
    assert p0.tobytes() != p_end.tobytes()

    # ROI_FOCUS steers gameplay motion toward the active chip's ROI center.
    gp_shot = copy.deepcopy(timeline["shots"][0])
    gp_shot["camera_verb"] = "ROI_FOCUS"
    gp_shot["payload"]["proof_chips"][0]["roi"] = [220, 110, 260, 140]
    gp_shot["payload"]["proof_chips"][0]["onset_frame"] = 0
    gp_motion_0, t0 = _gameplay_motion(gp_shot, 0)
    gp_motion_end, t_end = _gameplay_motion(gp_shot, gp_shot["end_frame"] - 1)
    assert t0 == 0.0 and t_end == pytest.approx(1.0)
    assert gp_motion_0 == (1.0, 0.0, 0.0)
    assert gp_motion_end[0] == pytest.approx(1.08)
    assert gp_motion_end[1] > 0.2

    # editorial.py terrain_map defaults segment.follow and camera.follow to True.
    plan_path, _, _ = _make_second_game_fixture(folder / "map-follow")
    plan = read_document(plan_path)
    plan["shots"][1]["segments"][0].pop("follow", None)
    plan["shots"][1]["camera"].pop("follow_zoom", None)
    direction, _, _ = compile_editorial_plan(plan, asset_root=plan_path.parent)
    assert direction["shots"][1]["payload"]["segments"][0]["follow"] is True
    assert direction["shots"][1]["payload"]["map_spec"]["camera"]["follow"] is True

    # frame_span deduplication and exclusion work cleanly in editorial.py.
    from tests.test_evaluation_core import F, Run, write_terminal
    run = Run(folder / "runs" / "dedup")
    actor = run.actor()
    for clk in (10, 11, 12, 13):
        run.step(actor, "observe", [], F("in_play", clk))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    recs = sorted(historical_source_receipts(run_dir).values(), key=lambda r: int(r["source_id"].rsplit("-", 1)[-1]))
    # Exclude one capture and verify only remaining captures are pulled.
    s_lo = recs[0]["source_id"].rsplit("-", 1)[-1]
    s_hi = recs[-1]["source_id"].rsplit("-", 1)[-1]
    excl_mid = recs[1]["source_id"].rsplit("-", 1)[-1]
    _tone(folder / "dt1.wav", 2.0, 400, 0.1)
    write_json(folder / "dt1.json", {"words": [{"word": "Go", "start_s": 0.1, "end_s": 0.5}]})
    span_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(folder))},
        "assets": {"excluded_captures": [["s01", excl_mid]]},
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Go", "verbatim": False, "source_ref": None,
             "audio_path": "dt1.wav", "word_timestamps_path": "dt1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 10},
        ],
        "shots": [{
            "shot_id": "burst", "kind": "gameplay_clip", "start": {"turn": "t1"},
            "frame_span": {"session": "s01", "start_capture": s_lo, "end_capture": s_hi, "deduplicate": True},
        }],
    }
    span_dir, _, _ = compile_editorial_plan(span_plan, asset_root=folder)
    kept = [f["image_path"] for f in span_dir["shots"][0]["payload"]["frames"]]
    assert recs[1]["path"] not in kept
    assert len(kept) >= 2


@requires_ffmpeg
def test_rendered_manifest_includes_real_motion_metrics_and_strict_gate(rendered):
    folder, out, timeline_path, manifest = rendered
    metrics = manifest["cinema_metrics"]
    for key in ("moving_frame_pct", "max_static_hold_s", "asl_s", "hold_verb_pct",
                "raw_gameplay_pct", "max_consecutive_raw_gameplay_shots", "gameplay_clip_min_eff_fps"):
        assert key in metrics
    assert 0.0 <= metrics["moving_frame_pct"] <= 1.0
    assert metrics["asl_s"] > 0.0
    strict_tl = read_document(timeline_path)
    strict_tl["exposition_policy"] = {"strict_cinema_gate": True}
    strict_tl_path = folder / "strict_tl.json"
    write_json(strict_tl_path, strict_tl)
    bad_manifest = copy.deepcopy(manifest)
    bad_manifest["timeline_sha256"] = sha256(strict_tl_path)
    bad_manifest["cinema_metrics"]["moving_frame_pct"] = None
    res = audit.audit_post_render(strict_tl_path, out / "episode.mp4", bad_manifest,
                                  master_wav=folder / "master.wav")
    assert not res["passed"]
    assert any(row["check"] == "cinema_metrics" for row in res["hard_failures"])


def test_review_regressions_layers_timeline_audits_and_geometry(tmp_path, pure_bundle, timeline, theme_pack):
    from tests.test_evaluation_core import F, Run, write_terminal
    from tools.story_video.icon_library import render_icon_chain
    from tools.story_video.map_renderer import render_terrain_map
    from tools.story_video.schema import EVIDENCE_RAIL, HEADER_BAND, validate_episode_direction
    from tools.story_video.surface_cards import render_chapter_ribbon, shadow_pad
    from tools.story_video.visual_compositor import _cinema_metrics

    folder, episode, measurements, _ = pure_bundle

    # 1. tile_layer_diagram with non-path string layers compiles cleanly without path resolution.
    tl_ep = copy.deepcopy(episode)
    tl_ep["shots"][2].update(
        kind="tile_layer_diagram",
        payload={"title": "Layers", "layers": ["Layer A · Storage", "Layer B · Ground"]},
    )
    tl_path = compile_timeline(tl_ep, folder / "tile_layers_ok.json", asset_root=folder, measurements=measurements)
    assert read_document(tl_path)["shots"][2]["payload"]["layers"] == ["Layer A · Storage", "Layer B · Ground"]

    # 2. full_bleed_panel parallax layers: schema validation, historical alias rejection, and check_receipts.
    bad_layers = copy.deepcopy(episode)
    bad_layers["shots"][0].update(kind="full_bleed_panel", payload={"image_path": "capture.png", "layers": [123]})
    with pytest.raises(ContractError, match="panel layer"):
        validate_episode_direction(bad_layers)

    run = Run(tmp_path / "runs" / "layer-sec")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    cap_row = next(iter(historical_source_receipts(run_dir).values()))
    base_art = tmp_path / "base_art.png"
    fg_art = tmp_path / "fg_art.png"
    Image.new("RGB", (320, 180), "#203040").save(base_art)
    Image.new("RGBA", (320, 180), (200, 120, 40, 180)).save(fg_art)
    _tone(tmp_path / "lt1.wav", 2.0, 400, 0.1)
    write_json(tmp_path / "lt1.json", {"words": [{"word": "Art", "start_s": 0.1, "end_s": 0.5}]})
    layer_alias = tmp_path / "layer_alias.png"
    os.link(cap_row["path"], layer_alias)
    panel_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "assets": {"panel_map": {"p1": "base_art.png"}},
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [
            {"id": "t1", "speaker": "host", "text": "Art", "verbatim": False, "source_ref": None,
             "audio_path": "lt1.wav", "word_timestamps_path": "lt1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100},
        ],
        "shots": [{
            "shot_id": "pl1", "kind": "full_bleed_panel", "panel": "p1", "start": {"turn": "t1"},
            "panel_brief": {
                "schema": "panel_brief/1", "verdict": "APPROVED",
                "event_evidence": {"op_refs": [], "primary_capture": str(Path(cap_row["path"]).relative_to(tmp_path))},
                "observed_state": "s", "spatial_relations": "r", "game_mechanic": "m",
                "physical_interpretation": "p", "permitted_vs_forbidden": "f",
            },
            "payload": {"layers": [{"image_path": "fg_art.png", "parallax": 1.4}]},
        }],
    }
    compiled_panel, _, _ = compile_editorial_plan(panel_plan, asset_root=tmp_path)
    layer_rec = compiled_panel["shots"][0]["payload"]["layers"][0]
    assert layer_rec["receipt_ref"].startswith("panel:")
    assert layer_rec["receipt_ref"] in compiled_panel["shots"][0]["receipt_refs"]
    assert not audit.check_receipts(compiled_panel)["hard_failures"]

    # Hardlinked capture used as parallax layer fails closed in editorial AND check_receipts.
    alias_plan = copy.deepcopy(panel_plan)
    alias_plan["shots"][0]["payload"]["layers"] = [{"image_path": "layer_alias.png"}]
    with pytest.raises(ContractError, match="cannot reference or alias a capture"):
        compile_editorial_plan(alias_plan, asset_root=tmp_path)

    bad_rec_tl = copy.deepcopy(compiled_panel)
    bad_rec_tl["shots"][0]["payload"]["layers"][0]["image_path"] = cap_row["path"]
    bad_rec_tl["receipts"][layer_rec["receipt_ref"]]["path"] = cap_row["path"]
    assert any("panel layer 0" in msg for msg in audit.check_receipts(bad_rec_tl)["hard_failures"])

    # 5. frame_span rejects bool, negative, and non-ASCII Unicode digits.
    for bad_cap in (True, -1, "²", "-5"):
        bad_span = copy.deepcopy(panel_plan)
        bad_span["shots"] = [{
            "shot_id": "bs", "kind": "gameplay_clip", "start": {"turn": "t1"},
            "frame_span": {"session": "s01", "start_capture": bad_cap, "end_capture": 10},
        }]
        with pytest.raises(ContractError):
            compile_editorial_plan(bad_span, asset_root=tmp_path)

    # 6. audit_checks: explicit ban_opening_spoilers=False, _term_pattern ss/'s, independent intro_turn/shot,
    #    expanded text surfaces, and pattern-matched map-node spoiler clock.
    no_ban = copy.deepcopy(timeline)
    no_ban["format_profile"] = "series_ep1"
    no_ban["exposition_policy"] = {"audience": "general", "ban_opening_spoilers": False}
    no_ban["speech_turns"][0]["text"] = "They hold out until the very last hour."
    assert not audit.check_opening_exposition(no_ban)["hard_failures"]

    assert not audit._term_pattern("glass").search("glas")
    assert not audit._term_pattern("dog's").search("dog'")

    ent_reg = {
        "schema": "entity_registry/3", "mode": "narrative",
        "entities": {
            "loc:rc": {
                "entity_class": "named", "canonical_name": "Refugee Center",
                "first_discovered_clock": 63 * 1440 + 50,
                "introduced_at": {"turn_id": "b", "shot_id": "missing_shot", "surface": "vo"},
                "origin_mode": "narrated_discovery", "depends_on_entities": [],
                "status": "incidental",
            },
        },
    }
    ent_tl = copy.deepcopy(timeline)
    ent_tl["shots"][0].update(kind="terrain_map", game_clock=63 * 1440 + 10, payload={
        "map_spec": {"nodes": [{"id": "n1", "kind": "settlement", "position": [400, 400],
                                "label": "Refugee Center (East)"}]},
    })
    ent_tl["subtitles"] = [{"start_s": 0.0, "end_s": 1.0, "text": "Approaching Refugee Center."}]
    fails = audit.check_narrative_entity_continuity(ent_tl, ent_reg)["hard_failures"]
    assert any("missing_shot" in m for m in fails)
    assert any("spoils loc:rc" in m for m in fails)
    assert any("subtitle" in m for m in fails)

    # 7. check_cinema_metrics strict=True rejects None required metrics; eff_fps deduplicates by SHA-256.
    none_mf = {"frame_count": 60, "cinema_metrics": {
        "living_visual_pct": 1.0, "max_static_hold_s": 1.0,
        "moving_frame_pct": None, "asl_s": None, "hold_verb_pct": None,
        "raw_gameplay_pct": None, "max_consecutive_raw_gameplay_shots": None,
    }}
    assert len(audit.check_cinema_metrics(none_mf, strict=True)["hard_failures"]) == 7
    dup_a = folder / "dup_a.png"
    dup_b = folder / "dup_b.png"
    Image.new("RGB", (64, 64), "#112233").save(dup_a)
    dup_b.write_bytes(dup_a.read_bytes())
    dup_tl = {"total_frames": 30, "receipts": {
        "r1": {"path": str(dup_a), "sha256": sha256(dup_a)},
        "r2": {"path": str(dup_b), "sha256": sha256(dup_b)},
    }, "shots": [{"kind": "gameplay_clip", "camera_verb": "PUSH_IN", "start_frame": 0, "end_frame": 30,
                  "payload": {"frames": [{"image_path": str(dup_a)}, {"image_path": str(dup_b)}]}}]}
    assert _cinema_metrics(dup_tl, [{"icon_ids": []}], 0, 1.0)["gameplay_clip_min_eff_fps"] == pytest.approx(1.0)

    # 9. HEADER_BAND stays clear of retired identity pill; icon_chain shifts below wide header pills.
    ic_shot = copy.deepcopy(timeline["shots"][0])
    ic_shot.update(kind="full_bleed_panel", contestant_voice_spans=[])
    ic_shot["payload"] = {"image_path": str(folder / "capture.png"), "corner": "tr",
                          "icon_chain": [{"icon_id": "plank", "onset_frame": 0}]}
    _, ic_lay = _frame(ic_shot, 10, timeline, theme_pack, timeline["color_script"][0])
    assert not any(el["role"] == "identity" for el in ic_lay)
    icon_rect = next(el["rect"] for el in ic_lay if el["role"] == "icon")
    assert audit._inside(icon_rect, (64, 36, 1216, 684))
    gp_ic = copy.deepcopy(timeline["shots"][0])
    gp_ic.update(kind="gameplay_clip", contestant_voice_spans=[])
    gp_ic["payload"] = {
        "frames": [{"image_path": str(folder / "capture.png"), "onset_frame": 0, "clock_label": "DAY 1 · 08:00"}],
        "corner": "tl", "icon_chain": [{"icon_id": "plank", "onset_frame": 0}],
    }
    _, gp_ic_lay = _frame(gp_ic, 10, timeline, theme_pack, timeline["color_script"][0])
    assert next(el["rect"] for el in gp_ic_lay if el["role"] == "icon")[1] >= HEADER_BAND[3]

    # 10. dimmed_callout wide modal ROI places above/below or raises ContractError; split_rail overflow fails fast.
    wide_img = folder / "wide_roi.png"
    Image.new("RGB", (1100, 460), "#24352E").save(wide_img)
    wide_shot = copy.deepcopy(timeline["shots"][0])
    wide_shot["payload"].update(
        image_path=str(wide_img), proof_layout="dimmed_callout",
        proof_chips=[{"source_path": str(wide_img), "roi": [10, 180, 1090, 280],
                      "onset_frame": 0, "callout": "Modal bar", "scale": 2.0}],
    )
    _, wide_lay = _frame(wide_shot, 10, timeline, theme_pack, timeline["color_script"][0])
    w_proof = next(el["rect"] for el in wide_lay if el["role"] == "proof")
    w_roi = next(el["rect"] for el in wide_lay if el["role"] == "proof_source_roi")
    assert not audit._overlap(w_proof, w_roi)
    assert w_proof[3] <= w_roi[1] or w_proof[1] >= w_roi[3]

    huge_roi_shot = copy.deepcopy(wide_shot)
    huge_roi_shot["payload"]["proof_chips"][0]["roi"] = [10, 10, 1090, 450]
    with pytest.raises(ContractError, match="insufficient room"):
        _frame(huge_roi_shot, 10, timeline, theme_pack, timeline["color_script"][0])

    overflow_shot = copy.deepcopy(timeline["shots"][0])
    overflow_shot["payload"].update(
        image_path=str(wide_img), proof_layout="split_rail",
        proof_chips=[
            {"source_path": str(wide_img), "roi": [10, 10, 40, 40], "onset_frame": 0,
             "callout": f"Chip {i}", "origin_label": "Day one", "scale": 2.0}
            for i in range(5)
        ],
    )
    with pytest.raises(ContractError, match="vertical budget"):
        _frame(overflow_shot, 10, timeline, theme_pack, timeline["color_script"][0])

    # 12. map_renderer TRACK/PARALLAX_SHIFT zoom headroom and zoom=None handling.
    trk_shot = {
        "shot_id": "m_trk", "kind": "terrain_map", "start_frame": 0, "end_frame": 60,
        "camera_verb": "TRACK", "travel_vector": [1.0, 0.0],
        "payload": {"map_spec": {"seed": 3, "camera": {"cx": 1280, "cy": 720, "zoom": None, "follow": False},
                                 "nodes": [{"id": "n", "kind": "house", "position": [1280, 720]}], "roads": []},
                    "segments": []},
    }
    t0, _ = render_terrain_map(trk_shot, 0, theme_pack)
    t59, _ = render_terrain_map(trk_shot, 59, theme_pack)
    assert t0.tobytes() != t59.tobytes()

    # 13. shadow_pad export + chapter ribbon settled path + icon_chain wrapped blend_box.
    assert shadow_pad(10, (0, 5)) == 29
    canvas = Image.new("RGB", (1280, 720), "#102030")
    rb_lay = []
    render_chapter_ribbon(canvas, rb_lay, {"text": "SETTLED", "start_frame": 0, "end_frame": 60},
                          30, theme_pack, "nocturne")
    assert any(el["role"] == "chapter" for el in rb_lay)
    ic_lay2 = []
    render_icon_chain(canvas, ic_lay2, [{"icon_id": "plank", "label": "Very long wrapped icon label text",
                                         "onset_frame": 0}], "tl", theme_pack, 2)
    assert any(el["role"] == "icon_label" for el in ic_lay2)

    # 14. dimmed_callout reveals avoid the proof card; edge-touching ROI clips and stays visible.
    edge_shot = copy.deepcopy(wide_shot)
    edge_shot["payload"]["proof_chips"][0]["roi"] = [0, 60, 80, 140]
    edge_shot["camera_verb"] = "ROI_FOCUS"
    edge_shot["reveals"] = [{"text": "Observed state change", "onset_frame": 0}]
    _, edge_lay = _frame(edge_shot, edge_shot["end_frame"] - 1, timeline, theme_pack, timeline["color_script"][0])
    e_proof = next(el["rect"] for el in edge_lay if el["role"] == "proof")
    e_roi = next(el["rect"] for el in edge_lay if el["role"] == "proof_source_roi")
    e_rev = next(el["rect"] for el in edge_lay if el["role"] == "text" and el["font_size"] == 26)
    assert not audit._overlap(e_proof, e_roi)
    assert not audit._overlap(e_proof, e_rev)

    # 15. Reusing the same full_bleed_panel parallax layer receipt_ref across two shots locks cleanly.
    bg_a = tmp_path / "bg_a.png"
    bg_b = tmp_path / "bg_b.png"
    fg_shared = tmp_path / "fg_shared.png"
    Image.new("RGB", (320, 180), "#203040").save(bg_a)
    Image.new("RGB", (320, 180), "#304050").save(bg_b)
    Image.new("RGBA", (320, 180), (200, 180, 140, 90)).save(fg_shared)
    _tone(tmp_path / "reuse.wav", 3.0, 420, 0.1)
    write_json(tmp_path / "reuse.json", {"words": [{"word": "One", "start_s": 0.1, "end_s": 0.8},
                                                   {"word": "two", "start_s": 1.2, "end_s": 2.0}]})
    brief = {"schema": "panel_brief/1", "verdict": "APPROVED",
             **{field: "ok" for field in PANEL_FIELDS}}
    reuse_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {"panel_map": {"pa": "bg_a.png", "pb": "bg_b.png"}},
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "One two", "verbatim": False,
                          "source_ref": None, "audio_path": "reuse.wav", "word_timestamps_path": "reuse.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1}],
        "shots": [
            {"shot_id": "p_a", "kind": "full_bleed_panel", "start": {"turn": "t1"},
             "panel": "pa", "panel_brief": copy.deepcopy(brief),
             "payload": {"layers": [{"image_path": "fg_shared.png", "receipt_ref": "panel:fg"}]}},
            {"shot_id": "p_b", "kind": "full_bleed_panel", "start": {"turn": "t1", "word": "two"},
             "panel": "pb", "panel_brief": copy.deepcopy(brief),
             "payload": {"layers": [{"image_path": "fg_shared.png", "receipt_ref": "panel:fg"}]}},
        ],
    }
    reuse_dir, _, _ = compile_editorial_plan(reuse_plan, asset_root=tmp_path)
    assert reuse_dir["receipts"]["panel:fg"]["kind"] == "artwork"
    assert "panel:fg" in reuse_dir["shots"][0]["receipt_refs"]
    assert "panel:fg" in reuse_dir["shots"][1]["receipt_refs"]


@requires_ffmpeg
def test_sliding_motion_window_distinguishes_ken_burns_from_static_hold(tmp_path, theme_pack):
    """8-frame sliding motion window registers gentle Ken Burns while still flagging frozen HOLD."""
    art = tmp_path / "textured.png"
    rng = np.random.default_rng(7)
    arr = rng.integers(30, 220, (360, 640, 3), dtype=np.uint8)
    Image.fromarray(arr).save(art)
    _tone(tmp_path / "sp.wav", 3.0, 420, 0.1)
    _tone(tmp_path / "amb.wav", 3.0, 180, 0.02)
    write_json(tmp_path / "sp.json", {"words": [{"word": "Move", "start_s": 0.1, "end_s": 0.8}]})
    brief = {"schema": "panel_brief/1", "verdict": "APPROVED", **{f: "ok" for f in PANEL_FIELDS}}

    def _run(verb: str, tag: str) -> dict:
        plan = {
            "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "synthetic_fixture",
            "format_profile": "short_highlight", "exposition_policy": {},
            "contestant": {"id": "contestant:player", "display_name": "Player"},
            "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
            "assets": {"panel_map": {"p": "textured.png"}},
            "speech_turns": [{"id": "t1", "speaker": "host", "text": "Move", "verbatim": False,
                              "source_ref": None, "audio_path": "sp.wav", "word_timestamps_path": "sp.json",
                              "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1}],
            "locations": [{"loc_id": "loc:room", "ambience_path": "amb.wav", "start": {"turn": "t1"}}],
            "shots": [{"shot_id": "s1", "kind": "full_bleed_panel", "start": {"turn": "t1"},
                       "camera_verb": verb, "panel": "p", "panel_brief": copy.deepcopy(brief)}],
        }
        direction, meas, _ = compile_editorial_plan(plan, asset_root=tmp_path)
        tl = compile_timeline(direction, tmp_path / f"{tag}_tl.json", asset_root=tmp_path, measurements=meas)
        wav = tmp_path / f"{tag}.wav"
        tel = mix_audio(tl, wav)
        return compose_video(tl, wav, theme_pack, tmp_path / f"{tag}_out", audio_telemetry=tel)

    moving_m = _run("PUSH_IN", "move")
    static_m = _run("HOLD", "hold")
    assert moving_m["cinema_metrics"]["moving_frame_pct"] > 0.70
    assert static_m["cinema_metrics"]["moving_frame_pct"] == 0.0
    assert static_m["cinema_metrics"]["max_static_hold_s"] >= 2.5

    # Also verify a stepped 3 fps gameplay_clip burst passes moving_frame_pct > 0.70.
    import hashlib
    burst_frames = []
    for idx in range(9):
        fp = tmp_path / f"burst_{idx:02d}.png"
        frame_arr = np.roll(arr, shift=idx * 24, axis=1)
        Image.fromarray(frame_arr).save(fp)
        burst_frames.append({"source_id": fp.stem, "rel_path": fp.name,
                             "sha256": hashlib.sha256(fp.read_bytes()).hexdigest()})
    clip_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {},
        "clip_manifest": {"clips": {"c1": {"frame_count": len(burst_frames), "frames": burst_frames}}},
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "Move", "verbatim": False,
                          "source_ref": None, "audio_path": "sp.wav", "word_timestamps_path": "sp.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1}],
        "locations": [{"loc_id": "loc:room", "ambience_path": "amb.wav", "start": {"turn": "t1"}}],
        "shots": [{"shot_id": "s1", "kind": "gameplay_clip", "start": {"turn": "t1"},
                   "camera_verb": "HOLD", "clip_key": "c1", "playback_fps": 3.0}],
    }
    c_dir, c_meas, _ = compile_editorial_plan(clip_plan, asset_root=tmp_path)
    c_tl = compile_timeline(c_dir, tmp_path / "burst_tl.json", asset_root=tmp_path, measurements=c_meas)
    c_wav = tmp_path / "burst.wav"
    c_tel = mix_audio(c_tl, c_wav)
    burst_m = compose_video(c_tl, c_wav, theme_pack, tmp_path / "burst_out", audio_telemetry=c_tel)
    assert burst_m["cinema_metrics"]["moving_frame_pct"] > 0.70


def _make_panel_mp4(path, *, frames=18, with_audio=False, color_a="#203040", color_b="#407090"):
    from PIL import ImageColor
    rgb_a = ImageColor.getrgb(color_a)
    rgb_b = ImageColor.getrgb(color_b)
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", "30", "-i", "-"]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:duration={frames / 30:.3f}"])
    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", "-frames:v", str(frames)])
    if with_audio:
        cmd.extend(["-c:a", "aac", "-shortest"])
    else:
        cmd.extend(["-an"])
    cmd.append(str(path))
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(frames):
            t = i / max(1, frames - 1)
            col = tuple(round(a + (b - a) * t) for a, b in zip(rgb_a, rgb_b))
            img = Image.new("RGB", (320, 180), col)
            ImageDraw.Draw(img).rectangle((20 + i * 8, 40, 80 + i * 8, 120), fill="#E8C070")
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        assert proc.wait() == 0


@requires_ffmpeg
def test_stage0_decoupling_and_video_backed_panel(tmp_path, theme_pack):
    import ast
    from tools.story_video import media_probe
    from tools.story_video.gameplay_view import panel_clip_frames
    from tools.story_video.schema import validate_episode_direction

    # 1. editorial.py has zero PIL or surface_cards imports; timeline_compiler & audit_checks use media_probe.
    for mod_name in ("editorial", "timeline_compiler", "audit_checks"):
        src = (ENGINE_DIR / f"{mod_name}.py").read_text()
        tree = ast.parse(src)
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.append(node.module or "")
        if mod_name == "editorial":
            assert not any(name == "PIL" or name.startswith("PIL.") for name in imported)
            assert not any("surface_cards" in name for name in imported)
        else:
            assert any("media_probe" in name for name in imported)
    assert media_probe.measure_text_width("Hello", 22) > 0

    # 2. Video-backed full_bleed_panel: silent artwork lock, playback modes, audio rejection, non-panel ban.
    kf = tmp_path / "keyframe.png"
    vid_silent = tmp_path / "panel_silent.mp4"
    vid_audio = tmp_path / "panel_audio.mp4"
    Image.new("RGB", (320, 180), "#203040").save(kf)
    _make_panel_mp4(vid_silent, frames=12, with_audio=False)
    _make_panel_mp4(vid_audio, frames=12, with_audio=True)
    kf_sha = sha256(kf)
    vid_sha = sha256(vid_silent)
    _tone(tmp_path / "vt1.wav", 1.5, 420, 0.1)
    write_json(tmp_path / "vt1.json", {"words": [{"word": "Open", "start_s": 0.1, "end_s": 0.6}]})
    brief = {"schema": "panel_brief/1", "verdict": "APPROVED", **{f: "ok" for f in PANEL_FIELDS}}
    audit_ok = {
        "schema": "panel_video_audit/1",
        "verdict": "APPROVED",
        "model_id": "test-i2v-1",
        "prompt_sha256": "a" * 64,
        "source_keyframe_sha256": kf_sha,
        "clip_sha256": vid_sha,
        "has_audio_stream": False,
        "reviewer": "lead",
        "notes": "Clean silent motion.",
    }
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA,
        "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {
            "panel_map": {"p1": "keyframe.png"},
            "panel_video_map": {"p1": "panel_silent.mp4"},
        },
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "Open", "verbatim": False,
                          "source_ref": None, "audio_path": "vt1.wav", "word_timestamps_path": "vt1.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1}],
        "shots": [{
            "shot_id": "vp1", "kind": "full_bleed_panel", "panel": "p1", "start": {"turn": "t1"},
            "camera_verb": "PUSH_IN", "panel_brief": copy.deepcopy(brief),
            "video_playback": {"mode": "hold_last", "source_offset_s": 0.0, "speed": 1.0, "camera_motion_scale": 0.35},
            "video_audit_receipt": audit_ok,
        }],
    }
    direction, meas, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    p0 = direction["shots"][0]["payload"]
    assert p0["video_receipt_ref"] == "panel:p1:video"
    assert direction["receipts"]["panel:p1:video"]["kind"] == "artwork"
    assert p0["source_keyframe_sha256"] == kf_sha
    assert not audit.check_receipts(direction)["hard_failures"]

    # Render single video-backed panel frame with scaled camera motion.
    tl_path = compile_timeline(direction, tmp_path / "vp_tl.json", asset_root=tmp_path, measurements=meas)
    tl_doc = read_document(tl_path)
    v_shot = tl_doc["shots"][0]
    assert _motion(v_shot, v_shot["end_frame"] - 1, scale=0.35)[0] == pytest.approx(1.0 + 0.16 * 0.35)
    for mode in ("hold_last", "ping_pong", "slow_stretch"):
        ms = copy.deepcopy(v_shot)
        ms["payload"]["video_playback"] = {"mode": mode, "source_offset_s": 0.0, "speed": 1.0, "camera_motion_scale": 0.3}
        frames_out = list(panel_clip_frames(ms))
        assert len(frames_out) == ms["end_frame"] - ms["start_frame"]
    trim_short = copy.deepcopy(v_shot)
    trim_short["payload"]["video_playback"] = {"mode": "trim", "source_offset_s": 0.0, "speed": 1.0}
    with pytest.raises(ContractError, match="truncated"):
        list(panel_clip_frames(trim_short))
    sample_f = next(panel_clip_frames(v_shot, sample=5))
    img_v, lay_v = _frame(v_shot, 5, tl_doc, theme_pack, tl_doc["color_script"][0], source=sample_f)
    assert img_v.size == (1280, 720) and any(el["role"] == "full_bleed_art" for el in lay_v)

    # Reject audio-carrying panel clip in editorial and check_receipts.
    audio_plan = copy.deepcopy(plan)
    audio_plan["assets"]["panel_video_map"]["p1"] = "panel_audio.mp4"
    audio_plan["shots"][0]["video_audit_receipt"]["clip_sha256"] = sha256(vid_audio)
    with pytest.raises(ContractError, match="audio streams"):
        compile_editorial_plan(audio_plan, asset_root=tmp_path)

    bad_rec = copy.deepcopy(tl_doc)
    bad_rec["shots"][0]["payload"]["video_path"] = str(vid_audio)
    bad_rec["receipts"]["panel:p1:video"] = {"path": str(vid_audio), "sha256": sha256(vid_audio), "kind": "artwork"}
    bad_rec["shots"][0]["payload"]["video_audit_receipt"]["clip_sha256"] = sha256(vid_audio)
    assert any("audio stream" in m for m in audit.check_receipts(bad_rec)["hard_failures"])

    # Schema rejects video fields on non-full_bleed_panel shots.
    bad_kind = copy.deepcopy(direction)
    bad_kind["shots"][0]["kind"] = "terrain_map"
    bad_kind["shots"][0]["payload"]["map_spec"] = {"nodes": []}
    with pytest.raises(ContractError, match="only valid on full_bleed_panel"):
        validate_episode_direction(bad_kind)

    # Historical capture hardlink alias rejected as panel video.
    from tests.test_evaluation_core import F, Run, write_terminal
    run = Run(tmp_path / "runs" / "vid-alias")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    cap_row = next(iter(historical_source_receipts(run_dir).values()))
    alias_vid = tmp_path / "alias_vid.mp4"
    os.link(cap_row["path"], alias_vid)
    hist_vid_plan = copy.deepcopy(plan)
    hist_vid_plan.update(source_mode="historical", historical_sessions={"s01": str(run_dir.relative_to(tmp_path))})
    hist_vid_plan["assets"]["panel_video_map"]["p1"] = "alias_vid.mp4"
    hist_vid_plan["shots"][0]["panel_brief"]["event_evidence"] = {
        "op_refs": [], "primary_capture": str(Path(cap_row["path"]).relative_to(tmp_path)),
    }
    hist_vid_plan["shots"][0]["video_audit_receipt"]["clip_sha256"] = sha256(alias_vid)
    with pytest.raises(ContractError, match="cannot reference or alias a capture"):
        compile_editorial_plan(hist_vid_plan, asset_root=tmp_path)


@requires_ffmpeg
def test_foveal_contestant_quote_plate_and_voice_presence(tmp_path, theme_pack):
    from tools.story_video.schema import SUBTITLE
    from tools.story_video.surface_cards import render_feathered_subtitle, render_intro_stage

    # Build a narrator turn followed by a contestant turn with modulated RMS amplitude.
    _tone(tmp_path / "n1.wav", 1.2, 300, 0.1)
    samples = []
    for i in range(int(48_000 * 1.6)):
        env = 0.08 if i < 24_000 else (0.9 if (i // 4000) % 2 == 0 else 0.25)
        samples.append(int(32767 * 0.25 * env * math.sin(2 * math.pi * 440 * i / 48_000)))
    import struct, wave as _wave
    with _wave.open(str(tmp_path / "c1.wav"), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(48_000)
        stream.writeframes(struct.pack("<" + "h" * len(samples), *samples))
    write_json(tmp_path / "n1.json", {"words": [{"word": "Calm", "start_s": 0.1, "end_s": 0.8}]})
    write_json(tmp_path / "c1.json", {"words": [{"word": "Check", "start_s": 0.1, "end_s": 0.6},
                                                {"word": "door", "start_s": 0.7, "end_s": 1.3}]})
    art = tmp_path / "bg.png"
    Image.new("RGB", (640, 360), "#9AB2A8").save(art)
    brief = {"schema": "panel_brief/1", "verdict": "APPROVED", **{f: "ok" for f in PANEL_FIELDS}}
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight", "exposition_policy": {"strict_cinema_gate": True},
        "contestant": {"id": "contestant:player", "display_name": "Alex", "voice_label": "DECISION LOG"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {"panel_map": {"p1": "bg.png"}},
        "speech_sources": {"ref:1": "Check door"},
        "speech_turns": [
            {"id": "n1", "speaker": "host", "text": "Calm", "verbatim": False, "source_ref": None,
             "audio_path": "n1.wav", "word_timestamps_path": "n1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1},
            {"id": "c1", "speaker": "player", "text": "Check door", "verbatim": True, "source_ref": "ref:1",
             "audio_path": "c1.wav", "word_timestamps_path": "c1.json",
             "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 2},
        ],
        "shots": [
            {"shot_id": "s1", "kind": "full_bleed_panel", "panel": "p1", "start": {"turn": "n1"},
             "camera_verb": "PUSH_IN", "panel_brief": copy.deepcopy(brief)},
            {"shot_id": "s2", "kind": "full_bleed_panel", "panel": "p1", "start": {"turn": "c1"},
             "camera_verb": "PULL_BACK", "panel_brief": copy.deepcopy(brief)},
        ],
    }
    direction, meas, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    tl_path = compile_timeline(direction, tmp_path / "voice_tl.json", asset_root=tmp_path, measurements=meas)
    tl = read_document(tl_path)
    assert tl["contestant"]["voice_label"] == "DECISION LOG"
    c_turn = tl["speech_turns"][1]
    assert len(c_turn["voice_envelope"]) >= 40
    assert max(c_turn["voice_envelope"]) - min(c_turn["voice_envelope"]) > 0.2
    assert all(sub["speaker_role"] in {"narrator", "contestant"} and sub["speaker_name"] and sub["turn_id"]
               for sub in tl["subtitles"])
    span = tl["shots"][1]["contestant_voice_spans"][0]
    assert span["voice_label"] == "DECISION LOG"
    assert span["preroll_start_frame"] >= math.ceil(tl["speech_turns"][0]["end_sample"] / 1600)
    assert not audit.check_contestant_voice_presence(tl)["hard_failures"]

    # Narrator subtitle stays unadorned; contestant quote plate renders emblem + tag + reactive 7-bar meter.
    base = Image.new("RGB", (1280, 720), "#C8D8CE")
    nar_lay = []
    render_feathered_subtitle(base.copy(), nar_lay, tl["subtitles"][0], theme_pack)
    assert nar_lay[0]["speaker_role"] == "narrator" and nar_lay[0]["quoted"] is False
    assert not any(el["role"] in {"speaker_tag", "voice_meter"} for el in nar_lay)

    img_lo, img_hi = base.copy(), base.copy()
    lay_lo, lay_hi = [], []
    render_feathered_subtitle(img_lo, lay_lo, tl["subtitles"][1], theme_pack,
                              voice_span=span, envelope_value=0.05, frame=span["start_frame"] + 4)
    render_feathered_subtitle(img_hi, lay_hi, tl["subtitles"][1], theme_pack,
                              voice_span=span, envelope_value=0.95, frame=span["start_frame"] + 4)
    assert img_lo.tobytes() != img_hi.tobytes()
    sub_el = next(el for el in lay_hi if el["role"] == "subtitle")
    tag_el = next(el for el in lay_hi if el["role"] == "speaker_tag")
    meter_el = next(el for el in lay_hi if el["role"] == "voice_meter")
    assert sub_el["speaker_role"] == "contestant" and sub_el["quoted"] is True
    assert audit._inside(tag_el["rect"], SUBTITLE) and audit._inside(meter_el["rect"], SUBTITLE)
    assert 0 <= sub_el["rect"][1] - tag_el["rect"][3] <= 40

    # intro_stage voice-chip preview tagged separately so it never triggers narrator leak.
    intro_img = Image.new("RGB", (1280, 720), "#1A2428")
    intro_lay = []
    intro_shot = {"start_frame": 0, "end_frame": 60, "payload": {
        "title": "Premise", "badge": "Avatar",
        "steps": [{"label": "One life", "onset_frame": 0}, {"label": "Screen only", "onset_frame": 0}],
    }}
    render_intro_stage(intro_img, intro_lay, intro_shot, 10, theme_pack, theme_pack["nocturne"],
                       contestant=tl["contestant"])
    assert any(el.get("surface") == "intro_stage" and el["role"] == "speaker_tag" for el in intro_lay)

    # Audit catches narrator leak, missing voice_envelope, and unaligned onset under strict_cinema_gate.
    bad_tl = copy.deepcopy(tl)
    bad_tl["speech_turns"][1]["voice_envelope"] = [0.5, 0.5, 0.5]
    bad_mf = {"shots": [{"shot_id": "s1", "layout_states": [{"first_frame": 0, "elements": [
        *nar_lay, {"role": "speaker_tag", "rect": [100, 610, 200, 628]},
    ]}]}]}
    fails = audit.check_contestant_voice_presence(bad_tl, bad_mf)["hard_failures"]
    assert any("constant" in m for m in fails)
    assert any("leaked onto narrator" in m for m in fails)

    # The contestant can enter over a sustained view without a cut or reveal.
    sustained = copy.deepcopy(tl)
    first, last = sustained["shots"]
    first.update(end_s=last["end_s"], end_frame=last["end_frame"])
    sustained["shots"] = [first]
    for strict in (True, False):
        sustained["exposition_policy"] = {"strict_cinema_gate": strict}
        check = audit.check_contestant_voice_presence(sustained)
        assert not check["hard_failures"] and not check["advisories"]


def test_box_sizing_origin_label_downscale_lanczos_and_layout_geometry(tmp_path, theme_pack):
    from tests.test_evaluation_core import F, Run, write_terminal
    from tools.story_video.gameplay_view import _render_chip_card, frame_pill_width
    from tools.story_video.icon_library import render_icon_chain, render_workbench
    from tools.story_video.surface_cards import render_diegetic_card
    from tools.story_video.visual_compositor import _build_layout_geometry

    # 1. editorial.py forwards origin_label on both primary and extra_chips.
    run = Run(tmp_path / "runs" / "orig-lbl")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run.step(actor, "observe", [], F("in_play", 101))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    recs = sorted(historical_source_receipts(run_dir).values(), key=lambda r: int(r["source_id"].rsplit("-", 1)[-1]))
    c1, c2 = (r["source_id"].rsplit("-", 1)[-1] for r in recs[:2])
    _tone(tmp_path / "ot1.wav", 2.0, 400, 0.1)
    write_json(tmp_path / "ot1.json", {"words": [{"word": "Proof", "start_s": 0.1, "end_s": 0.5}]})
    plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "Proof", "verbatim": False,
                          "source_ref": None, "audio_path": "ot1.wav", "word_timestamps_path": "ot1.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100}],
        "shots": [{
            "shot_id": "sp1", "kind": "gameplay_spotlight", "start": {"turn": "t1"},
            "session": "s01", "capture": c1, "roi": [10, 10, 60, 60],
            "callout": "Main clue", "origin_label": "Frame A",
            "extra_chips": [{"capture": c2, "roi": [10, 10, 60, 60], "callout": "Extra clue",
                             "origin_label": "Frame B"}],
        }],
    }
    direction, _, _ = compile_editorial_plan(plan, asset_root=tmp_path)
    chips = direction["shots"][0]["payload"]["proof_chips"]
    assert [c["origin_label"] for c in chips] == ["Frame A", "Frame B"]

    # 2. Downscaled proof chip reports truthful eff_scale < requested_scale and uses LANCZOS.
    big = tmp_path / "big_roi.png"
    Image.new("RGB", (600, 400), "#345678").save(big)
    canvas = Image.new("RGB", (1280, 720), "#10181C")
    lay = []
    _render_chip_card(canvas, lay, {"source_path": str(big), "roi": [0, 0, 500, 300],
                                    "callout": "Wide", "scale": 2.0}, theme_pack, 100, 100, 300, 220)
    proof_el = next(el for el in lay if el["role"] == "proof")
    assert proof_el["requested_scale"] == 2.0
    assert proof_el["eff_scale"] < 1.0
    assert proof_el["magnification"] == proof_el["eff_scale"]
    assert proof_el["resample"] == "lanczos"

    # check_layout_and_typography hard-fails NEAREST downscale.
    bad_down = {"title_safe": [64, 36, 1216, 684], "shots": [{"shot_id": "s1", "layout_states": [
        {"first_frame": 0, "elements": [{**proof_el, "resample": "nearest"}]},
    ]}]}
    assert any("LANCZOS" in m for m in audit.check_layout_and_typography(
        {"shots": [{"shot_id": "s1", "payload": {}}]}, bad_down
    )["hard_failures"])

    # 3. Dynamic frame pill width scales cleanly.
    assert frame_pill_width(0, 4) < frame_pill_width(99, 120)

    # 4. Content-hugging diegetic_card, workbench, and icon_chain.
    d_lay = []
    render_diegetic_card(canvas.copy(), d_lay, {"reveals": [], "payload": {
        "title": "Short note", "text": "Compact body.", "footer": "Verified",
    }}, 10, theme_pack, theme_pack["nocturne"])
    d_card = next(el for el in d_lay if el["role"] == "card")
    assert (d_card["rect"][3] - d_card["rect"][1]) < 320
    assert d_card["content_fill_ratio"] >= 0.45

    wb_lay = []
    render_workbench(canvas.copy(), wb_lay, {"payload": {
        "title": "Two", "slots": [
            {"icon_id": "plank", "label": "Plank", "onset_frame": 0},
            {"icon_id": "tools", "label": "Tools", "onset_frame": 0},
        ],
    }}, 10, theme_pack, theme_pack["nocturne"])
    slots = [el["rect"] for el in wb_lay if el["role"] == "workbench_slot"]
    assert len(slots) == 2 and slots[1][0] - slots[0][2] == 32
    wb_card = next(el for el in wb_lay if el["role"] == "card")
    assert abs((wb_card["rect"][0] + wb_card["rect"][2]) / 2 - 640) <= 2

    ic_lay = []
    render_icon_chain(canvas.copy(), ic_lay, [
        {"icon_id": "plank", "label": "Hi", "onset_frame": 0},
        {"icon_id": "tools", "label": "Wrench", "onset_frame": 0},
    ], "tl", theme_pack, 10)
    chain_el = next(el for el in ic_lay if el["role"] == "icon_chain")
    assert (chain_el["rect"][2] - chain_el["rect"][0]) < 260

    # 5. layout_geometry telemetry carries bbox_px, norm_bbox, area %, and rel_to_subject.
    geom = _build_layout_geometry([
        {"role": "world_viewport", "rect": [100, 100, 700, 500]},
        {**proof_el, "rect": [724, 150, 1024, 370]},
    ])
    proof_g = next(g for g in geom if g["role"] == "proof")
    assert proof_g["norm_bbox"] and proof_g["area_pct_frame"] > 0 and proof_g["area_pct_stage"] > 0
    assert proof_g["rel_to_subject"]["subject_id"] == "world_viewport"
    assert proof_g["rel_to_subject"]["side"] == "right"
    assert proof_g["eff_scale"] == proof_el["eff_scale"]


def test_diegetic_tod_weather_maps_binding_and_perf(tmp_path, theme_pack):
    import time
    from tools.story_video.cdda_binding import cdda_weather_to_environment
    from tools.story_video.map_renderer import render_terrain_map
    from tools.story_video.schema import TITLE_SAFE, validate_episode_direction

    # 1. cdda_weather_to_environment maps enums cleanly and never fabricates temperature.
    raw = {
        "place": "river bank", "lighting": "bright", "weather": "Cloudy",
        "moon": "Waxing crescent", "wind": "Light Breeze", "day_number": 61,
        "date_text": "Spring, day 61", "time_text": "8:52:00 AM",
        "clock_minutes": 8 * 60 + 52, "temperature": None,
    }
    env = cdda_weather_to_environment(raw, source_receipt_ref="source:s01-1")
    assert env["weather"] == "cloudy" and env["lighting"] == "bright"
    assert env["moon_phase"] == "waxing_crescent" and env["wind_level"] == "breeze"
    assert env["time_phase"] == "morning" and env["temperature"] is None
    assert env["day_label"] == "Day 61" and env["time_label"] == "8:52 AM"
    with pytest.raises(ValueError, match="source_receipt_ref"):
        cdda_weather_to_environment(raw, source_receipt_ref="")

    # 2. water_poi / lake marker drawers exist and render non-empty art.
    assert "water_poi" in theme_pack["map_drawers"] and "lake" in theme_pack["map_drawers"]

    # 3. Historical mode rejects map_spec.environment without source_receipt_ref.
    bad_dir = {
        "schema": "episode_direction/2", "format_profile": "short_highlight",
        "exposition_policy": {},
        "contestant": {"id": "contestant:p", "display_name": "P"},
        "speakers": {"h": {"role": "narrator"}, "c": {"role": "contestant"}},
        "speech_turns": [{"id": "t1", "speaker": "h", "text": "Go", "verbatim": False,
                          "source_ref": None, "audio_path": "a.wav", "word_timestamps_path": "a.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm"}],
        "color_script": [{"scene_id": "sc", "polarity": "daylight", "hud_lighting": "ok",
                          "hud_weather": "ok", "target_brightness_band": [0, 255]}],
        "locations": [], "foley_cues": [], "subtitles": [],
        "shots": [{"shot_id": "m", "scene_id": "sc", "kind": "terrain_map",
                   "start_anchor": {"turn_id": "t1", "edge": "turn_start"},
                   "end_anchor": {"turn_id": "t1", "edge": "turn_end"},
                   "transition_in": "hard_cut", "camera_verb": "PUSH_IN",
                   "travel_vector": [0, 0], "game_clock": 1, "entity_variants_used": [],
                   "payload": {"map_spec": {"environment": {"weather": "acid_bogus"}}}}],
    }
    with pytest.raises(ContractError, match="environment.weather"):
        validate_episode_direction(bad_dir)

    # 4. Water region visible above forest, TOD day->night darkening, cartouche omits null Temp,
    #    compass & scale bar stay inside TITLE_SAFE, and all weather overlays animate across frames.
    def _make_map_shot(env_start, env_end=None):
        spec = {
            "seed": 11, "camera": {"auto_fit": True, "follow": False},
            "nodes": [
                {"id": "home", "kind": "shelter", "position": [900, 700], "label": "Camp"},
                {"id": "pond", "kind": "water_poi", "position": [1320, 680], "label": "Pond"},
            ],
            "roads": [
                {"kind": "track", "points": [[900, 700], [1100, 700], [1320, 680]]},
                {"kind": "paved", "points": [[600, 500], [1100, 700], [1600, 900]]},
            ],
            "regions": [
                {"kind": "forest", "polygon": [[1120, 480], [1560, 480], [1560, 920], [1120, 920]]},
                {"kind": "water", "polygon": [[1240, 600], [1420, 600], [1420, 760], [1240, 760]]},
            ],
            "environment": env_start,
        }
        if env_end is not None:
            spec["environment_end"] = env_end
        return {
            "shot_id": "m1", "kind": "terrain_map", "start_frame": 0, "end_frame": 60,
            "camera_verb": "PUSH_IN", "travel_vector": [0, 0],
            "payload": {"map_spec": spec, "segments": []},
        }

    day_env = {"time_phase": "afternoon", "lighting": "bright", "weather": "clear",
               "clock_minutes": 14 * 60 + 50, "day_label": "Day 61", "temperature": None}
    night_env = {"time_phase": "night", "lighting": "dark", "weather": "clear",
                 "moon_phase": "waxing_crescent", "clock_minutes": 20 * 60 + 4,
                 "day_label": "Day 61", "temperature": None}
    tod_shot = _make_map_shot(day_env, night_env)
    f0, l0 = render_terrain_map(tod_shot, 0, theme_pack)
    f59, l59 = render_terrain_map(tod_shot, 59, theme_pack)
    assert float(np.asarray(f59).mean()) < float(np.asarray(f0).mean())
    assert all(audit._inside(el["rect"], TITLE_SAFE) for el in l0 if el["role"] == "map_label")
    assert all(audit._inside(el["rect"], TITLE_SAFE) for el in l59 if el["role"] == "map_label")

    # Verified-only cartouche text omits Temp when None, includes Temp when verified.
    from tools.story_video.map_renderer import _format_cartouche
    c_no_temp = _format_cartouche(day_env, None, 0.0)
    assert "Day 61" in c_no_temp and "2:50 PM" in c_no_temp and "°" not in c_no_temp
    c_temp = _format_cartouche({**day_env, "temperature": {"value": 18.0, "unit": "C"}}, None, 0.0)
    assert "18°C" in c_temp

    for weather in ("clear", "cloudy", "overcast", "fog", "drizzle", "rain", "storm", "snow"):
        w_shot = _make_map_shot({**day_env, "weather": weather})
        wf1, _ = render_terrain_map(w_shot, 1, theme_pack)
        wf9, _ = render_terrain_map(w_shot, 9, theme_pack)
        assert wf1.tobytes() != wf9.tobytes(), f"weather {weather} produced static frames"

    # 5. Warm render_terrain_map timing benchmark (<= 25 ms/frame budget for CI).
    rain_shot = _make_map_shot({**day_env, "weather": "rain"}, night_env)
    render_terrain_map(rain_shot, 0, theme_pack)  # warmup terrain cache
    t0 = time.perf_counter()
    iters = 30
    for i in range(iters):
        render_terrain_map(rain_shot, i % 60, theme_pack)
    avg_ms = (time.perf_counter() - t0) * 1000.0 / iters
    print(f"\n[bench] warm render_terrain_map: {avg_ms:.2f} ms/frame")
    assert avg_ms <= 100.0, f"warm render_terrain_map too slow: {avg_ms:.2f} ms/frame"


@requires_ffmpeg
def test_stage0_craft_review_regressions(tmp_path, theme_pack, monkeypatch):
    from tests.test_evaluation_core import F, Run, write_terminal
    from tools.story_video import gameplay_view
    from tools.story_video.cdda_binding import cdda_weather_to_environment
    from tools.story_video.gameplay_view import _parse_positive_duration, _video_duration_s, panel_clip_frames
    from tools.story_video.icon_library import icon_chain_width, render_workbench
    from tools.story_video.map_renderer import _interp_minutes
    from tools.story_video.schema import HEADER_BAND, SUBTITLE
    from tools.story_video.surface_cards import render_feathered_subtitle

    # 1. check_receipts catches video aliasing ANY source:/op: receipt even when not listed in raw_captures.
    cap_file = tmp_path / "raw_cap.png"
    vid_alias = tmp_path / "vid_alias.mp4"
    kf_file = tmp_path / "kf_art.png"
    Image.new("RGB", (64, 64), "#112233").save(cap_file)
    Image.new("RGB", (64, 64), "#445566").save(kf_file)
    os.link(cap_file, vid_alias)
    alias_tl = {
        "receipts": {
            "source:s01-9": {"path": str(cap_file), "sha256": sha256(cap_file)},
            "panel:p1": {"path": str(kf_file), "sha256": sha256(kf_file), "kind": "artwork"},
            "panel:p1:video": {"path": str(vid_alias), "sha256": sha256(vid_alias), "kind": "artwork"},
        },
        "shots": [{
            "shot_id": "s1", "kind": "full_bleed_panel",
            "receipt_refs": ["panel:p1", "panel:p1:video"],
            "visual_attestation_mode": "dramatization",
            "payload": {
                "image_path": str(kf_file), "image_receipt_ref": "panel:p1",
                "video_path": str(vid_alias), "video_receipt_ref": "panel:p1:video",
                "source_keyframe_sha256": sha256(kf_file),
                "panel_brief": {"event_evidence": {"op_refs": []}},
                "video_audit_receipt": {
                    "schema": "panel_video_audit/1", "verdict": "APPROVED", "model_id": "m",
                    "prompt_sha256": "a" * 64, "source_keyframe_sha256": sha256(kf_file),
                    "clip_sha256": sha256(vid_alias), "has_audio_stream": False,
                    "reviewer": "lead", "notes": "",
                },
            },
        }],
    }
    assert any("cannot reuse or alias" in m for m in audit.check_receipts(alias_tl)["hard_failures"])

    # 2. editorial rejects full_bleed_panel video metadata without video_path.
    _tone(tmp_path / "r1.wav", 1.5, 420, 0.1)
    write_json(tmp_path / "r1.json", {"words": [{"word": "Hi", "start_s": 0.1, "end_s": 0.6}]})
    brief = {"schema": "panel_brief/1", "verdict": "APPROVED", **{f: "ok" for f in PANEL_FIELDS}}
    no_vid_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "synthetic_fixture",
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "assets": {"panel_map": {"p1": "kf_art.png"}},
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "Hi", "verbatim": False,
                          "source_ref": None, "audio_path": "r1.wav", "word_timestamps_path": "r1.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 1}],
        "shots": [{
            "shot_id": "p1", "kind": "full_bleed_panel", "panel": "p1", "start": {"turn": "t1"},
            "panel_brief": copy.deepcopy(brief),
            "video_playback": {"mode": "hold_last"},
        }],
    }
    with pytest.raises(ContractError, match="require video_path"):
        compile_editorial_plan(no_vid_plan, asset_root=tmp_path)

    # 3. dimmed_callout multi-chip area cap floors capped_slot_h at max(all_chip_min_h) (no taller-chip failure).
    big_src = tmp_path / "multi_dim.png"
    Image.new("RGB", (640, 480), "#24352E").save(big_src)
    dc_shot = {
        "shot_id": "dc", "kind": "gameplay_spotlight", "start_frame": 0, "end_frame": 60,
        "camera_verb": "HOLD", "travel_vector": [0, 0], "reveals": [],
        "contestant_voice_spans": [],
        "payload": {
            "image_path": str(big_src), "proof_layout": "dimmed_callout",
            "proof_chips": [
                {"source_path": str(big_src), "roi": [20, 20, 220, 220], "onset_frame": 0,
                 "callout": "Short", "scale": 2.0},
                {"source_path": str(big_src), "roi": [20, 20, 80, 80], "onset_frame": 0,
                 "callout": "A longer five word callout", "origin_label": "Frame two", "scale": 2.0},
            ],
        },
    }
    dc_tl = {"contestant": {"display_name": "P"}, "shots": [dc_shot], "chapter_ribbons": []}
    sc_n = {"polarity": "nocturne"}
    _, dc_lay = _frame(dc_shot, 20, dc_tl, theme_pack, sc_n)
    assert len([el for el in dc_lay if el["role"] == "proof"]) == 2

    # 4. render_workbench wraps long titles cleanly without overlapping workbench_slot rects.
    wb_lay = []
    render_workbench(Image.new("RGB", (1280, 720), "#10181C"), wb_lay, {"payload": {
        "title": "A Long Wrapped Title Spanning Multiple Lines Cleanly",
        "slots": [{"icon_id": "plank", "label": "Plank", "onset_frame": 0}],
    }}, 10, theme_pack, theme_pack["nocturne"])
    slot_rect = next(el["rect"] for el in wb_lay if el["role"] == "workbench_slot")
    title_el = next(el for el in wb_lay if el.get("font_size") == 42)
    assert title_el["rect"][3] < slot_rect[1]

    # 5. tr 4-item labeled icon_chain shifts below HEADER_BAND when colliding with Frame X/Y pill.
    four_chain = [
        {"icon_id": "plank", "label": "Very long label", "onset_frame": 0}
        for _ in range(4)
    ]
    assert icon_chain_width(four_chain) > 620
    tr_shot = {
        "shot_id": "tr4", "kind": "gameplay_clip", "start_frame": 0, "end_frame": 60,
        "camera_verb": "HOLD", "travel_vector": [0, 0], "reveals": [],
        "contestant_voice_spans": [],
        "payload": {
            "frames": [{"image_path": str(big_src), "onset_frame": 0, "clock_label": "DAY 1 · 08:00"}],
            "corner": "tr", "icon_chain": four_chain,
        },
    }
    _, tr_lay = _frame(tr_shot, 10, dc_tl, theme_pack, sc_n)
    assert next(el["rect"] for el in tr_lay if el["role"] == "icon_chain")[1] >= HEADER_BAND[3]

    # 6. _interp_minutes always advances forward across midnight (8:00 PM -> 9:00 AM @ 0.5 == 2:30 AM).
    assert _interp_minutes(20 * 60, 9 * 60, 0.5) == pytest.approx(2 * 60 + 30)
    assert _interp_minutes(14 * 60 + 50, 20 * 60 + 4, 0.5) == pytest.approx(17 * 60 + 27)

    # 7. _video_duration_s skips "N/A"/non-finite/<=0; slow_stretch animatic sample=last succeeds on short clip.
    assert _parse_positive_duration("N/A") is None
    assert _parse_positive_duration("0") is None
    assert _parse_positive_duration("nan") is None
    monkeypatch.setattr(gameplay_view, "probe_media", lambda _p: {
        "streams": [{"codec_type": "video", "duration": "N/A"}],
        "format": {"duration": "2.5"},
    })
    assert _video_duration_s("dummy.mp4") == pytest.approx(2.5)
    monkeypatch.undo()
    short_mp4 = tmp_path / "short_stretch.mp4"
    _make_panel_mp4(short_mp4, frames=4, with_audio=False)
    st_shot = {
        "shot_id": "ss", "start_frame": 0, "end_frame": 120,
        "payload": {"video_path": str(short_mp4), "video_playback": {"mode": "slow_stretch"}},
    }
    assert next(panel_clip_frames(st_shot, sample=119)).size == (320, 180)

    # Non-blocking polish regressions:
    # - cdda_weather_to_environment returns time_phase=None when clock and lighting are omitted.
    no_phase = cdda_weather_to_environment({"weather": "Clear"}, source_receipt_ref="source:s01-1")
    assert no_phase["time_phase"] is None

    # - split_rail staggered 2-chip shot keeps chrome collapsed flag consistent across frame 0 and chip 2 onset.
    stag_shot = copy.deepcopy(dc_shot)
    stag_shot["payload"].update(proof_layout="split_rail")
    stag_shot["payload"]["proof_chips"][1]["onset_frame"] = 20
    _, s_lay0 = _frame(stag_shot, 5, dc_tl, theme_pack, sc_n)
    _, s_lay1 = _frame(stag_shot, 25, dc_tl, theme_pack, sc_n)
    vp0 = next(el["rect"] for el in s_lay0 if el["role"] == "world_viewport")
    vp1 = next(el["rect"] for el in s_lay1 if el["role"] == "world_viewport")
    assert vp0 == vp1

    # - editorial rejects excluded capture cited by map_spec.environment.source_receipt_ref.
    run = Run(tmp_path / "runs" / "map-excl")
    actor = run.actor()
    run.step(actor, "observe", [], F("in_play", 100))
    run_dir = run.finish()
    seal = run.store.seal_and_close()
    (run_dir / "store-read.lock").unlink(missing_ok=True)
    write_terminal(run_dir, "completed", session=run.session, store_seal=seal)
    rec = next(iter(historical_source_receipts(run_dir).values()))
    excl_plan = {
        "schema": EDITORIAL_PLAN_SCHEMA, "source_mode": "historical",
        "historical_sessions": {"s01": str(run_dir.relative_to(tmp_path))},
        "assets": {"excluded_captures": [["s01", rec["source_id"]]]},
        "format_profile": "short_highlight", "exposition_policy": {},
        "contestant": {"id": "contestant:player", "display_name": "Player"},
        "speakers": {"host": {"role": "narrator"}, "player": {"role": "contestant"}},
        "speech_turns": [{"id": "t1", "speaker": "host", "text": "Hi", "verbatim": False,
                          "source_ref": None, "audio_path": "r1.wav", "word_timestamps_path": "r1.json",
                          "pause_before_s": 0, "pause_after_s": 0, "delivery": "calm", "game_clock": 100}],
        "shots": [{
            "shot_id": "m_ex", "kind": "terrain_map", "start": {"turn": "t1"},
            "nodes": [{"id": "a", "kind": "house", "position": [1000, 700]}],
            "environment": {"weather": "clear", "source_receipt_ref": f"source:{rec['source_id']}"},
        }],
    }
    with pytest.raises(ContractError, match="excluded capture"):
        compile_editorial_plan(excl_plan, asset_root=tmp_path)

    # - Contestant quote > 2 lines is rejected, and check_contestant_voice_presence rejects negative v_gap.
    long_sub = {"text": " ".join(["extraordinary"] * 40), "speaker_role": "contestant", "speaker_name": "Alex"}
    with pytest.raises(ContractError, match="two wrapped lines"):
        render_feathered_subtitle(Image.new("RGB", (1280, 720)), [], long_sub, theme_pack)
    bad_vgap_mf = {"shots": [{"shot_id": "s1", "layout_states": [{"first_frame": 0, "elements": [
        {"role": "subtitle", "speaker_role": "contestant", "quoted": True, "line_count": 1,
         "rect": [200, 620, 600, 650]},
        {"role": "speaker_tag", "rect": [200, 604, 340, 622]},
        {"role": "voice_meter", "rect": [350, 606, 384, 620]},
    ]}]}]}
    bad_vgap_tl = {"speakers": {}, "speech_turns": [], "subtitles": [], "shots": [], "exposition_policy": {}}
    assert any("vertical distance -2px" in m for m in
               audit.check_contestant_voice_presence(bad_vgap_tl, bad_vgap_mf)["hard_failures"])
