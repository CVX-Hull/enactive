"""Exercise the manual review bundle against an encoded movie with sound."""

from pathlib import Path
import struct
import shutil
import subprocess
import sys
import wave

from PIL import Image
import pytest

from tools.story_video.review import prepare_review
from tools.story_video.schema import ContractError, read_document, sha256, write_json

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg/ffprobe unavailable",
)


def _shot(shot_id, kind, start, end, payload):
    return {
        "shot_id": shot_id, "kind": kind, "start_frame": start, "end_frame": end,
        "transition_in": "hard_cut", "transition_frames": 0, "payload": payload,
    }


@pytest.fixture
def episode(tmp_path):
    movie = tmp_path / "episode.mp4"
    frame_count = 487
    subprocess.run([
        "ffmpeg", "-v", "error", "-filter_threads", "1",
        "-f", "lavfi", "-i", f"color=blue:s=320x180:r=30,trim=end_frame={frame_count}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={frame_count / 30}",
        "-vf", "drawbox=color=red:t=fill:enable='between(n,7,10)+eq(n,486)'",
        "-af", "volume=0:enable=lt(t\\,16),pan=stereo|c0=c0|c1=-1*c0",
        "-c:v", "libx264", "-threads", "1", "-c:a", "aac", str(movie),
    ], check=True)
    timeline = tmp_path / "resolved_timeline.json"
    write_json(timeline, {
        "schema": "resolved_timeline/2", "fps": 30, "sample_rate": 48_000,
        "total_frames": frame_count, "total_samples": frame_count * 1600,
        "speech_turns": [{"id": "line", "start_sample": 24000, "end_sample": 48000}],
        "shots": [
            _shot("sequence", "gameplay_clip", 0, 480, {"frames": [
                {"onset_frame": 0, "image_path": "first.png"},
                {"onset_frame": 7, "image_path": "flash.png"},
                {"onset_frame": 11, "image_path": "last.png"},
                *({"onset_frame": frame, "image_path": f"capture-{frame}.png"}
                  for frame in range(13, 433, 2)),
            ]}),
            {**_shot("cutaway", "full_bleed_panel", 480, 481,
                     {"image_path": "cutaway.png", "layers": None}),
             "transition_in": "dip_to_dark", "transition_frames": 21},
            _shot("proof", "gameplay_spotlight", 481, frame_count, {
                "image_path": "base.png",
                "proof_chips": [{"onset_frame": 486, "source_path": "detail.png", "callout": "Detail"}],
            }),
        ],
    })
    manifest = tmp_path / "render_manifest.json"
    write_json(manifest, {
        "schema": "render_manifest/2", "fps": 30, "frame_count": frame_count,
        "timeline_sha256": sha256(timeline), "mp4_sha256": sha256(movie),
    })
    return timeline, manifest, movie


def test_review_windows_follow_encoded_picture_and_sound(tmp_path, episode):
    out = tmp_path / "review"
    subprocess.run([sys.executable, "-m", "tools.story_video.review", *episode, out],
                   cwd=Path(__file__).resolve().parents[1], check=True)
    result = read_document(out / "index.json")
    first, last = result["windows"]
    assert [(w["number"], w["start_frame"], w["end_frame"]) for w in result["windows"]] == [
        (1, 0, 480), (2, 480, 487),
    ]
    assert {0, 8, 450}.issubset(first["sampled_frames"])
    assert last["sampled_frames"] == [480, 483, 486]
    assert result["shots"][1]["hidden_by_transition"]
    assert not result["shots"][2]["hidden_by_transition"]
    assert result["shots"][0]["base_exposures"][1]["path"] == "flash.png"
    assert result["shots"][2]["proof_chips"][0]["sampled_frame"] == 486
    assert result["speech_gaps"][0]["duration_s"] == .5
    assert result["speech_gaps"][-1]["end_s"] == pytest.approx(487 / 30)
    with Image.open(out / last["sheet"]) as sheet:
        assert sheet.width >= 5 * 240
        r, g, b = sheet.getpixel((2 * (240 + 8) + 100, 50))
        assert r > 200 and g < 25 and b < 25

    pcm_chunks = []
    for window, count in zip((first, last), (768_000, 11200)):
        with wave.open(str(out / window["audio"])) as wav:
            assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()) == (
                48_000, 2, 2, count,
            )
            pcm_chunks.append(wav.readframes(count))
    decoded = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(episode[2]), "-map", "0:a:0", "-ac", "2",
        "-af", "aresample=48000:async=1:first_pts=0", "-f", "s16le", "pipe:1",
    ])
    assert b"".join(pcm_chunks) == decoded[:4 * (768_000 + 11200)]
    # The tone starts alongside the partial window, with opposite polarity per channel.
    assert not any(pcm_chunks[0][:-4800 * 4])
    assert any(left > 1000 and right < -1000 for left, right in struct.iter_unpack("<hh", pcm_chunks[1]))


@pytest.mark.parametrize(("slot", "label"), [(0, "timeline"), (2, "MP4")])
def test_review_rejects_mismatched_input_digest(tmp_path, episode, slot, label):
    wrong = tmp_path / "wrong"
    wrong.write_bytes(episode[slot].read_bytes() + b" ")
    inputs = list(episode)
    inputs[slot] = wrong
    out = tmp_path / "review"
    with pytest.raises(ContractError, match=f"{label} digest mismatch"):
        prepare_review(*inputs, out)
    assert not out.exists()


def test_review_selects_strongest_frame_during_dip():
    from tools.story_video.review import _visual_samples

    shot = _shot("incoming", "gameplay_clip", 0, 17, {"frames": [
        {"image_path": "hidden.png", "onset_frame": 0},
        {"image_path": "partial.png", "onset_frame": 10},
    ]})
    shot.update(transition_in="dip_to_dark", transition_frames=21)
    diagram = _shot("diagram", "tile_layer_diagram", 17, 30, {"layers": ["One", "Two"]})
    frames, records = _visual_samples({"fps": 30, "total_frames": 30, "shots": [shot, diagram]})
    first, second = records[0]["base_exposures"]
    assert first["hidden_by_transition"] and not second["hidden_by_transition"]
    assert second["sampled_frame"] == 16 and 16 in frames
    assert not records[1]["media_paths"]
