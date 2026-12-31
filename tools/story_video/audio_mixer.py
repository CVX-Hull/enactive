"""Sample-aligned six-bus mixing from resolved_timeline.json and local assets.

Active buses are NARRATOR, GAME_VO, EFFECT, ZONE, and AFFECT (kept absent for
music-free episodes). INTERFACE is allocated silently until timed native game
audio exists.
"""

from collections.abc import Mapping
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np

from .schema import BUSES, SAMPLE_RATE, load_timeline, local_path, nonempty, number, require, sha256

RATE = SAMPLE_RATE
MASTER_FILTER = "loudnorm=I=-16:TP=-1.8:LRA=11"
EDGE_SAMPLES = round(.020 * RATE)
ZONE_FADE_SAMPLES = RATE
MAX_SPEECH_GAIN_DB = 6.0
PCM = ["-ac", "2", "-ar", str(RATE), "-f", "f32le"]
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-filter_threads", "1"]


def validate_speech_gains(speech_gains_db: Mapping[str, float] | None, turn_ids) -> dict[str, float]:
    """Validate explicit turn-ID-keyed gain adjustments in dB."""
    if speech_gains_db is None:
        return {}
    require(isinstance(speech_gains_db, Mapping), "speech_gains_db must be a mapping")
    known = set(turn_ids)
    validated = {}
    for turn_id, gain in speech_gains_db.items():
        require(nonempty(turn_id), "speech gain turn ID must be a non-empty string")
        require(turn_id in known, f"unknown speech turn ID in speech_gains_db: {turn_id}")
        value = number(gain, f"speech_gains_db[{turn_id}]", -MAX_SPEECH_GAIN_DB, MAX_SPEECH_GAIN_DB)
        validated[turn_id] = float(value)
    return validated


def _ffmpeg(args, samples=None):
    return subprocess.run(
        [*FFMPEG, *args],
        input=None if samples is None else samples.tobytes(),
        capture_output=True,
        check=True,
    )


def _input(path):
    return ["-protocol_whitelist", "file,pipe", "-i", local_path(str(path), ".")]


def decode_audio(path, filters=None, rate=RATE):
    options = ["-af", filters] if filters else []
    result = _ffmpeg(["-loglevel", "error", *_input(path), *options, "-vn", "-ac", "2",
                      "-ar", str(rate), "-f", "f32le", "-"])
    return np.frombuffer(result.stdout, dtype="<f4").reshape(-1, 2).copy()


def _pcm_filter(samples, filters, *, output=False):
    target = [*PCM, "-"] if output else ["-f", "null", "-"]
    return _ffmpeg([*PCM, "-i", "pipe:0", "-af", filters, *target],
                   np.ascontiguousarray(samples, dtype="<f4"))


def _loudnorm(samples):
    report = _pcm_filter(samples, MASTER_FILTER + ":print_format=json").stderr.decode()
    return json.loads(report[report.rindex("{"):report.rindex("}") + 1])


def _gain(db):
    return 10 ** (db / 20)


def _level(samples, target):
    metrics = _loudnorm(samples)
    loudness = float(metrics["input_i"])
    require(math.isfinite(loudness), "cannot normalize gated silence")
    return samples * _gain(target - loudness)


def _rms(samples):
    level = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    return 20 * math.log10(level) if level else None


def _db_peak(samples):
    peak = float(np.max(np.abs(samples), initial=0))
    return 20 * math.log10(peak) if peak else None


def _true_peak(samples):
    oversampled = _ffmpeg(["-loglevel", "error", *PCM, "-i", "pipe:0",
                           "-af", "aresample=192000:filter_size=64", "-ar", "192000",
                           "-f", "f32le", "-"], np.ascontiguousarray(samples, dtype="<f4"))
    return _db_peak(np.frombuffer(oversampled.stdout, dtype="<f4"))


def measure_audio(path):
    """Measure decoded audio and 4x oversampled peak without dB rounding."""
    samples = decode_audio(path)
    report = _loudnorm(samples)
    peak = _true_peak(samples)
    integrated = float(report["input_i"])
    return {
        "integrated_lufs": integrated if math.isfinite(integrated) else None,
        "true_peak_dbtp": peak,
        "decoded_samples": len(samples),
        "clipped_samples": int(np.count_nonzero(np.max(np.abs(samples), axis=1) >= 1)),
    }


def _short_term(samples):
    trace = _pcm_filter(
        samples, "ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.S:file=-",
    ).stdout.decode()
    values = [float(value) for seconds, value in re.findall(
        r"pts_time:([\d.]+)\s+lavfi\.r128\.S=(-?[\d.]+)", trace)
        if float(seconds) >= 3 and float(value) > -70]
    if values:
        return float(np.median(values)), "short_term_3s"
    return float(_loudnorm(samples)["input_i"]), "integrated_short_turn"


def _fade_edges(samples, length=EDGE_SAMPLES):
    require(len(samples) >= 2 * length, "audio is shorter than its mandatory fades")
    ramp = np.linspace(0, 1, length, dtype=np.float32)[:, None]
    samples[:length] *= ramp
    samples[-length:] *= ramp[::-1]


def _loop_zone(source, length):
    overlap = min(round(.05 * RATE), len(source) // 4)
    require(overlap > 0, "ambience source is empty or too short to loop")
    if len(source) >= length:
        return source[:length].copy()
    # Blend the end into the next iteration before tiling the steady-state loop.
    angle = np.linspace(0, np.pi / 2, overlap, dtype=np.float32)[:, None]
    loop = np.concatenate((source[overlap:-overlap],
                           source[-overlap:] * np.cos(angle) + source[:overlap] * np.sin(angle)))
    return np.tile(loop, (math.ceil(length / len(loop)), 1))[:length]


def _zone(locations, bus):
    measurements = []
    for left, right in zip(locations, locations[1:]):
        require(left["end_sample"] == right["start_sample"], "location beds must meet without gaps or overlaps")
        require(left["loc_id"] != right["loc_id"], "merge consecutive spans of the same location")
    half = ZONE_FADE_SAMPLES // 2
    for index, location in enumerate(locations):
        start, end = location["start_sample"], location["end_sample"]
        require(end - start >= ZONE_FADE_SAMPLES or len(locations) == 1, "location too short for its J/L cut")
        left = start - half if index else start
        right = end + half if index < len(locations) - 1 else end
        require(0 <= left < right <= len(bus), "location transition exceeds master bounds")
        stem = _level(_loop_zone(decode_audio(location["ambience_path"]), right - left), -50)
        measurements.append({"loc_id": location["loc_id"], "start_sample": start, "end_sample": end,
                             "integrated_lufs": float(_loudnorm(stem)["input_i"])})
        angle = np.linspace(0, np.pi / 2, ZONE_FADE_SAMPLES, dtype=np.float32)[:, None]
        if index:
            stem[:ZONE_FADE_SAMPLES] *= np.sin(angle)
        else:
            stem[:EDGE_SAMPLES] *= np.linspace(0, 1, EDGE_SAMPLES)[:, None]
        if index < len(locations) - 1:
            stem[-ZONE_FADE_SAMPLES:] *= np.cos(angle)
        else:
            stem[-EDGE_SAMPLES:] *= np.linspace(1, 0, EDGE_SAMPLES)[:, None]
        bus[left:right] += stem
    return measurements


def _boundary_metrics(samples, boundaries, zone):
    result = []
    for sample, labels in sorted(boundaries.items()):
        before = samples[max(0, sample - EDGE_SAMPLES):sample]
        after = samples[sample:sample + EDGE_SAMPLES]
        neighborhood = samples[max(0, sample - EDGE_SAMPLES):sample + EDGE_SAMPLES]
        result.append({
            "sample": sample, "time_s": sample / RATE, "events": sorted(labels),
            "before_rms_dbfs": _rms(before) if len(before) else None,
            "after_rms_dbfs": _rms(after) if len(after) else None,
            "zone_rms_dbfs": _rms(zone[max(0, sample - EDGE_SAMPLES):sample + EDGE_SAMPLES]),
            "maximum_adjacent_delta": float(np.max(np.abs(np.diff(neighborhood, axis=0)), initial=0)),
        })
    return result


def mix_audio(timeline_path, output_wav, *, speech_gains_db: Mapping[str, float] | None = None):
    """Mix a 48 kHz stereo WAV and return measured telemetry for the render manifest.

    Optional ``speech_gains_db`` maps speech turn IDs to bounded dB offsets
    applied to each turn's nominal -16 LUFS normalization target.
    """
    timeline = load_timeline(timeline_path)
    gains = validate_speech_gains(speech_gains_db, [turn["id"] for turn in timeline["speech_turns"]])
    timeline_hash = sha256(timeline_path)
    total = timeline["total_samples"]
    buses = {name: np.zeros((total, 2), dtype=np.float32) for name in BUSES}
    turns = []
    boundaries = {}

    def mark(index, name):
        boundaries.setdefault(index, set()).add(name)

    def place(bus, stem, start, label):
        end = start + len(stem)
        require(0 <= start < end <= total, f"{label} exceeds the master extent")
        buses[bus][start:end] += stem
        mark(start, label + ":in")
        mark(end, label + ":out")

    mark(0, "master:in")
    mark(total, "master:out")
    previous = None
    handoffs = []
    handoff_loudness = []
    for turn in timeline["speech_turns"]:
        stem = decode_audio(turn["audio_path"], "highpass=f=80")
        length = turn["end_sample"] - turn["start_sample"]
        require(len(stem) == length, f"{turn['id']}: decoded audio differs from compiled duration")
        _fade_edges(stem)
        gain_db = gains.get(turn["id"], 0.0)
        stem = _level(stem, -16 + gain_db)
        loudness = float(_loudnorm(stem)["input_i"])
        short_term, basis = _short_term(stem)
        role = timeline["speakers"][turn["speaker"]]["role"]
        start = turn["start_sample"]
        place("NARRATOR" if role == "narrator" else "GAME_VO", stem, start, turn["id"])
        mark(start + EDGE_SAMPLES, turn["id"] + ":fade_in_end")
        mark(turn["end_sample"] - EDGE_SAMPLES, turn["id"] + ":fade_out_start")
        turns.append({
            "id": turn["id"], "speaker": turn["speaker"], "integrated_lufs": loudness,
            "representative_lufs": short_term, "measurement": basis,
            "fade_samples": EDGE_SAMPLES, "speech_gain_db": gain_db,
        })
        if previous and previous["speaker"] != turn["speaker"]:
            handoffs.append((previous["end_sample"], start))
            handoff_loudness.append({
                "from_turn": previous["id"], "to_turn": turn["id"],
                "delta_lu": abs(turns[-2]["representative_lufs"] - short_term),
            })
            mark(previous["end_sample"], "handoff:out")
            mark(start, "handoff:in")
        previous = turn
    zones = _zone(timeline["locations"], buses["ZONE"])
    for zone in zones:
        mark(zone["start_sample"], "zone:start")
        mark(zone["end_sample"], "zone:end")
    for incoming in zones[1:]:
        cut = incoming["start_sample"]
        mark(cut - ZONE_FADE_SAMPLES // 2, "zone:crossfade_start")
        mark(cut + ZONE_FADE_SAMPLES // 2, "zone:crossfade_end")
    for index, cue in enumerate(timeline["foley_cues"]):
        stem = decode_audio(cue["audio_path"])
        peak = _db_peak(stem)
        if peak is not None:
            stem *= _gain(min(-peak - 28, 18))
        _fade_edges(stem, min(EDGE_SAMPLES, len(stem) // 2))
        place("EFFECT", stem, cue["start_sample"], f"effect:{index}")
    for index, cue in enumerate(timeline["affect"]["cues"]):
        stem = decode_audio(cue["audio_path"])
        require(len(stem) == cue["end_sample"] - cue["start_sample"], "AFFECT phrase would be truncated or padded")
        place("AFFECT", _level(stem, -38), cue["start_sample"], f"affect:{index}")

    for shot in timeline["shots"]:
        mark(round(shot["start_s"] * RATE), "shot:" + shot["shot_id"])
    premix = sum(buses.values())
    first = _loudnorm(premix)
    parameters = dict(measured_I="input_i", measured_TP="input_tp", measured_LRA="input_lra",
                      measured_thresh="input_thresh", offset="target_offset")
    measured = ":".join(f"{key}={first[value]}" for key, value in parameters.items())
    processed = _pcm_filter(premix, MASTER_FILTER + ":linear=true:" + measured, output=True)
    master = np.frombuffer(processed.stdout, dtype="<f4").reshape(-1, 2)
    require(len(master) == total, "master length differs from timeline")
    master_peak = _true_peak(master)
    if master_peak is not None and master_peak > -1.8:
        master = master * _gain(-1.8 - master_peak)
    output_wav = Path(output_wav)
    _ffmpeg(["-loglevel", "error", *PCM, "-i", "pipe:0", "-c:a", "pcm_s24le",
             "-n", str(output_wav)], master)
    by_speaker = {
        speaker: float(np.median([t["representative_lufs"] for t in turns if t["speaker"] == speaker]))
        for speaker in {t["speaker"] for t in turns}
    }
    return {
        "timeline_sha256": timeline_hash, "wav_sha256": sha256(output_wav), "wav": measure_audio(output_wav),
        "turns": turns, "zones": zones, "buses": {key: _db_peak(value) for key, value in buses.items()},
        "AFFECT": "PRESENT" if timeline["affect"]["cues"] else "ABSENT",
        "affect_owner": timeline["affect"]["owner"],
        "speaker_representative_lufs": by_speaker,
        "speaker_handoff_loudness": handoff_loudness,
        "speaker_short_term_delta_lu": max([
            max(by_speaker.values()) - min(by_speaker.values()),
            *(handoff["delta_lu"] for handoff in handoff_loudness),
        ]),
        "uncovered_handoffs": [[start, end] for start, end in handoffs if not zones
                               or start < zones[0]["start_sample"] or end > zones[-1]["end_sample"]
                               or _db_peak(buses["ZONE"][start:end]) is None],
        "boundaries": _boundary_metrics(master, boundaries, buses["ZONE"]),
        "truncated_streams": [],
        "speech_gains_db": gains,
    }
