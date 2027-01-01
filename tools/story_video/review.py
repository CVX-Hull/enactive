"""Extract matched picture and sound windows from a rendered episode for manual review."""

import argparse
from bisect import bisect_left
from pathlib import Path
import subprocess
import wave

from PIL import Image, ImageDraw

from .gameplay_view import FFMPEG
from .media_probe import load_font, probe_media
from .schema import GAMEPLAY_KINDS, load_timeline, local_path, read_document, require, sha256, write_json

WINDOW_SECONDS = 16
REVIEW_AUDIO_RATE = 48_000
CHANNELS = 2
SAMPLE_BYTES = CHANNELS * 2
THUMBNAIL_WIDTH = 240
COLUMNS = 5


def _settled_span(start, end, settled):
    """Prefer full opacity, otherwise inspect the last (strongest) transition frame."""
    return min(max(start, settled), end - 1), end


def _midpoint(start, end):
    return (start + end - 1) // 2


def _visual_samples(timeline):
    fps = timeline["fps"]
    periodic = range(0, timeline["total_frames"], fps)
    samples, shots = set(periodic), []
    for shot in timeline["shots"]:
        start, end = shot["start_frame"], shot["end_frame"]
        transition = shot["transition_frames"]
        # The compositor's final transition frame is already at full opacity.
        settled = start + max(0, transition - 1)
        # A dip shows only the outgoing picture and darkness in its first half.
        first = start
        if transition:
            first += (transition + 1) // 2 if shot["transition_in"] == "dip_to_dark" else 1
        payload = shot["payload"]
        record = {
            "hidden_by_transition": first >= end,
            "shot_id": shot["shot_id"], "kind": shot["kind"],
            "start_frame": start, "end_frame": end, "duration_s": (end - start) / fps,
            "transition_in": shot["transition_in"], "transition_frames": transition,
            "transition_s": transition / fps,
            "media_paths": [payload[key] for key in ("image_path", "video_path", "clip_path", "portrait_path")
                            if key in payload],
        }
        if shot.get("backdrop_ref"):
            backdrop = timeline["backdrops"][shot["backdrop_ref"]]
            record["backdrop_ref"] = shot["backdrop_ref"]
            if "image_path" in backdrop:
                record["media_paths"].append(backdrop["image_path"])
        if shot["kind"] == "full_bleed_panel":
            for layer in payload.get("layers") or ():
                record["media_paths"].append(layer if isinstance(layer, str) else layer["image_path"])
        record["base_exposures"] = []
        if shot["kind"] in GAMEPLAY_KINDS:
            entries = payload.get("frames") or [{**payload, "onset_frame": start}]
            for index, entry in enumerate(entries):
                onset = entry["onset_frame"]
                stop = entries[index + 1]["onset_frame"] if index + 1 < len(entries) else end
                frame = _midpoint(*_settled_span(onset, stop, settled))
                samples.add(frame)
                record["base_exposures"].append({
                    "hidden_by_transition": first >= stop,
                    "start_frame": onset, "end_frame": stop, "sampled_frame": frame,
                    "path": entry.get("image_path") or entry.get("clip_path"),
                })
        visible, _ = _settled_span(start, end, settled)
        shot_samples = {frame for frame in samples if visible <= frame < end}
        if not shot_samples:
            frame = _midpoint(visible, end)
            samples.add(frame)
            shot_samples.add(frame)
        record["sampled_frame"] = min(shot_samples)
        record["proof_chips"] = []
        for chip in sorted(payload.get("proof_chips", ()), key=lambda chip: chip["onset_frame"], reverse=True):
            onset = chip["onset_frame"]
            # Both proof layouts reach full opacity on the sixth frame.
            visible, _ = _settled_span(onset, end, max(settled, onset + 5))
            covered = [frame for frame in shot_samples if frame >= visible]
            frame = min(covered) if covered else _midpoint(visible, end)
            samples.add(frame)
            shot_samples.add(frame)
            record["proof_chips"].append({
                "hidden_by_transition": first >= end,
                "start_frame": onset, "end_frame": end, "sampled_frame": frame,
                "source_path": chip["source_path"], "callout": chip.get("callout"),
            })
        record["proof_chips"].reverse()
        shots.append(record)
    return sorted(samples), shots


def _speech_gaps(timeline):
    sample_rate = timeline["sample_rate"]
    cursor, gaps = 0, []
    turns = sorted(timeline["speech_turns"], key=lambda turn: turn["start_sample"])
    # A terminal boundary also accounts for any quiet tail.
    for turn in [*turns, {"start_sample": timeline["total_samples"], "end_sample": timeline["total_samples"]}]:
        start = turn["start_sample"]
        if start > cursor:
            gaps.append({"start_s": cursor / sample_rate, "end_s": start / sample_rate,
                         "duration_s": (start - cursor) / sample_rate})
        cursor = max(cursor, turn["end_sample"])
    return gaps


def _audio_sample(frame, fps):
    return round(frame * REVIEW_AUDIO_RATE / fps)


def _write_window(directory, window, raw_video, audio, fps, height):
    frames = window["sampled_frames"]
    gap, label_height = 8, 24
    cell_width, cell_height = THUMBNAIL_WIDTH + gap, height + label_height + gap
    rows = (len(frames) + COLUMNS - 1) // COLUMNS
    sheet = Image.new("RGB", (COLUMNS * cell_width + gap, rows * cell_height + gap), "#151515")
    labels = ImageDraw.Draw(sheet)
    frame_bytes = THUMBNAIL_WIDTH * height * 3
    # Stream all thumbnails so the filter size stays constant even for dense sequences.
    selected = {frame: i for i, frame in enumerate(frames)}
    for frame in range(window["start_frame"], window["end_frame"]):
        pixels = raw_video.read(frame_bytes)
        require(len(pixels) == frame_bytes, f"picture decode stopped before sampled frame {frame}")
        if frame not in selected:
            continue
        index = selected[frame]
        thumb = Image.frombytes("RGB", (THUMBNAIL_WIDTH, height), pixels)
        x, y = gap + index % COLUMNS * cell_width, gap + index // COLUMNS * cell_height
        sheet.paste(thumb, (x, y))
        minutes, seconds = divmod(frame / fps, 60)
        labels.text((x + 4, y + height + 3), f"{int(minutes):02d}:{seconds:06.3f}  ·  Frame {frame}",
                    fill="white", font=load_font(14))
    sheet.save(directory / window["sheet"], quality=90)

    start_sample = _audio_sample(window["start_frame"], fps)
    end_sample = _audio_sample(window["end_frame"], fps)
    with wave.open(str(directory / window["audio"]), "wb") as wav:
        wav.setparams((CHANNELS, 2, REVIEW_AUDIO_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(memoryview(audio)[SAMPLE_BYTES * start_sample:SAMPLE_BYTES * end_sample])


def review_source(timeline_path, manifest_path, episode_path):
    """Bind a review to the rendered movie, its timing, and its resolved timeline."""
    manifest = read_document(manifest_path)
    require(manifest.get("schema") == "render_manifest/2", "unsupported render manifest")
    timeline_digest, movie_digest = sha256(timeline_path), sha256(episode_path)
    require(manifest.get("timeline_sha256") == timeline_digest, "timeline digest mismatch")
    require(manifest.get("mp4_sha256") == movie_digest, "MP4 digest mismatch")
    timeline = load_timeline(timeline_path)
    fps, total = timeline["fps"], timeline["total_frames"]
    require(total > 0 and (manifest["fps"], manifest["frame_count"]) == (fps, total),
            "timeline and manifest picture lengths disagree")
    episode = local_path(str(episode_path), ".")
    streams = probe_media(episode)["streams"]
    video = next((row for row in streams if row["codec_type"] == "video"), {})
    require(video.get("avg_frame_rate") == f"{fps}/1" and int(video.get("nb_frames", 0)) == total,
            "encoded picture timing disagrees with the resolved timeline")

    ffmpeg_input = [*FFMPEG, "-xerror", "-protocol_whitelist", "file,pipe", "-i", episode]
    return timeline, manifest, video, ffmpeg_input


def prepare_review(timeline_path, manifest_path, episode_path, output_directory):
    """Return an index of the extracted windows. End frames are exclusive."""
    timeline, manifest, video, ffmpeg_input = review_source(timeline_path, manifest_path, episode_path)
    timeline_digest, movie_digest = manifest["timeline_sha256"], manifest["mp4_sha256"]
    fps, total = timeline["fps"], timeline["total_frames"]
    # Decode once so adjacent WAVs meet at the same PCM sample.
    audio = subprocess.check_output([
        *ffmpeg_input, "-map", "0:a:0", "-ac", str(CHANNELS),
        "-af", f"aresample={REVIEW_AUDIO_RATE}:async=1:first_pts=0", "-f", "s16le", "pipe:1",
    ])
    require(len(audio) >= SAMPLE_BYTES * _audio_sample(total, fps), "encoded audio ends before the picture")

    frames, shots = _visual_samples(timeline)
    windows = []
    for number, start in enumerate(range(0, total, WINDOW_SECONDS * fps), 1):
        end = min(start + WINDOW_SECONDS * fps, total)
        stem = f"window-{number:03d}"
        windows.append({
            "number": number, "start_frame": start, "end_frame": end,
            "start_s": start / fps, "end_s": end / fps,
            "sheet": f"{stem}.jpg", "audio": f"{stem}.wav",
            "sampled_frames": frames[bisect_left(frames, start):bisect_left(frames, end)],
            "shot_ids": [shot["shot_id"] for shot in shots
                         if shot["start_frame"] < end and shot["end_frame"] > start],
        })

    output = Path(output_directory)
    output.mkdir()
    height = 2 * round(THUMBNAIL_WIDTH * video["height"] / (2 * video["width"]))
    command = [
        *ffmpeg_input, "-map", "0:v:0", "-vf", f"scale={THUMBNAIL_WIDTH}:{height}",
        "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "pipe:1",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as picture:
        try:
            for window in windows:
                _write_window(output, window, picture.stdout, audio, fps, height)
            require(not picture.stdout.read(1), "picture decoder returned unexpected thumbnails")
            require(picture.wait() == 0, "picture decode failed")
        finally:
            if picture.poll() is None:
                picture.terminate()
    index = {
        "fps": fps, "audio_sample_rate": REVIEW_AUDIO_RATE, "audio_channels": CHANNELS,
        "timeline_sha256": timeline_digest, "mp4_sha256": movie_digest,
        "windows": windows, "shots": shots, "speech_gaps": _speech_gaps(timeline),
    }
    write_json(output / "index.json", index, exclusive=True)
    return index


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline")
    parser.add_argument("manifest")
    parser.add_argument("episode")
    parser.add_argument("output_directory")
    args = parser.parse_args(argv)
    try:
        prepare_review(args.timeline, args.manifest, args.episode, args.output_directory)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
