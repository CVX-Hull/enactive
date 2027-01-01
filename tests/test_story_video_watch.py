"""Media delivery checks. Only a real audiovisual run can establish inference."""

import shutil
import subprocess
import sys

import numpy as np
import pytest

from tools.story_video.gameplay_view import FFMPEG
from tools.story_video.schema import ContractError
from tools.story_video.watch import FRAME_BYTES, RATE, decode, packets, watch


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg unavailable")
def test_picture_and_pcm_reach_the_same_partial_second(tmp_path):
    # Silent blue followed by a red flash and a tone only in the last 7 frames.
    clip = tmp_path / "cue.mp4"
    subprocess.run([
        *FFMPEG, "-f", "lavfi", "-i", "color=blue:s=320x180:r=30,trim=end_frame=487",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={487 / 30}",
        "-vf", "drawbox=color=red:t=fill:enable='gte(n,480)'",
        "-af", "volume=0:enable=lt(t\\,16)", "-c:v", "libx264", "-threads", "1", "-c:a", "aac", clip,
    ], check=True)
    source = [*FFMPEG, "-xerror", "-i", clip]
    picture, pcm = decode(source, 487, 30)
    rows = list(packets(487, 30, picture, pcm))
    assert [r[1] for r in rows] == [*range(15, 480, 30), 483]
    assert [r[0] for r in rows if r[3]] == [4, 8, 12, 16, 487 / 30]
    assert len(rows) == 17 and rows[-1][5].startswith("end ")
    bodies = [r[4].split(b"\n", 1)[1] for r in rows]
    assert bodies[0][2] > 220 and bodies[-1][0] > 220
    assert b"".join(b[FRAME_BYTES:] for b in bodies) == pcm
    assert rows[-1][2] == round(487 * RATE / 30)
    samples = np.frombuffer(pcm, dtype="<f4")
    assert not np.any(samples[:15 * RATE]) and np.max(samples[16 * RATE:]) > .05
    with pytest.raises(ContractError, match="incomplete video"):
        decode(source, 540, 30)


def test_intermediate_notes_do_not_split_audio():
    rows = list(packets(1155, 30, b"", b""))
    assert [r[0] for r in rows if r[5]] == [16, 32, 38.5]
    assert all(r[3] for r in rows if r[5])
    assert rows[-1][2] == 38.5 * RATE


def test_missing_sound_cannot_be_reported_as_joint_review(tmp_path):
    # Deliberately faulty protocol peer. This does not simulate a viewer verdict.
    with subprocess.Popen([sys.executable, "-c",
                           "input(); print('2 0 0', flush=True); input(); print('3 4 0', flush=True)"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as peer:
        event = (0, 0, 1, True, b"bad\n", None)
        with (tmp_path / "events").open("w") as log, pytest.raises(ContractError, match="receipt"):
            watch(peer, [event], log)
    assert not (tmp_path / "events").read_bytes()
