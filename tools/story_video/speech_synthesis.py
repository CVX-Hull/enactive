"""Optional speech-synthesis adapter using lazy tools.credentials resolution."""

from __future__ import annotations

import base64
from collections.abc import Callable, Mapping, Sequence
import json
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

from .schema import ContractError, nonempty, require, sha256, write_json

DEFAULT_CREDENTIAL_NAME = "ELEVENLABS_API_KEY"
DEFAULT_API_BASE = "https://api.elevenlabs.io"
APPROVED_API_ORIGIN = ("https", "api.elevenlabs.io", None)
FREEZE_SCHEMA = "audio-turns-freeze/2"
DEFAULT_MODEL_ID = "eleven_v4"
DEFAULT_VOICE_SETTINGS = {"stability": 0.58, "similarity_boost": 0.75}
DEFAULT_POLISH_FILTER = (
    "highpass=f=80,"
    "equalizer=f=300:t=q:w=1.4:g=-1.0,"
    "deesser=i=0.35:m=0.5:f=0.58:s=o,"
    "aresample=48000"
)
_SAFE_TURN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
_SAFE_VOICE_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}\Z")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ContractError(f"TTS HTTP redirect ({code}) is forbidden")


def _validate_api_base(api_base: str) -> str:
    parsed = urllib.parse.urlsplit(api_base)
    require(
        parsed.scheme == APPROVED_API_ORIGIN[0]
        and parsed.hostname == APPROVED_API_ORIGIN[1]
        and parsed.port == APPROVED_API_ORIGIN[2]
        and parsed.username is None
        and parsed.password is None
        and parsed.path in ("", "/")
        and not parsed.query
        and not parsed.fragment,
        f"unapproved TTS API origin: {api_base!r}",
    )
    return f"{parsed.scheme}://{parsed.hostname}"


def _validate_turn_ids(turns: Sequence[Mapping[str, object]]) -> list[str]:
    seen_folded: set[str] = set()
    ids: list[str] = []
    for turn in turns:
        raw = turn.get("turn_id") or turn.get("id")
        require(isinstance(raw, str) and bool(_SAFE_TURN_ID.fullmatch(raw)) and ".." not in raw,
                f"invalid speech turn ID {raw!r}")
        folded = raw.casefold()
        require(folded not in seen_folded, f"duplicate speech turn ID (case-insensitive) {raw!r}")
        seen_folded.add(folded)
        ids.append(raw)
    return ids


def check_synthesis_credential(
    name: str = DEFAULT_CREDENTIAL_NAME,
    *,
    environ=None,
    mapping: Path | None = None,
    run=None,
) -> dict:
    """Inspect credential metadata lazily through ``tools.credentials``."""
    from tools import credentials

    kwargs = {}
    if environ is not None:
        kwargs["environ"] = environ
    if mapping is not None:
        kwargs["mapping"] = mapping
    if run is not None:
        kwargs["run"] = run
    return credentials.credential_status(name, **kwargs)


def resolve_synthesis_key(
    name: str = DEFAULT_CREDENTIAL_NAME,
    *,
    environ=None,
    mapping: Path | None = None,
    run=None,
) -> str:
    """Resolve the synthesis API key lazily through ``tools.credentials``."""
    from tools import credentials

    kwargs = {}
    if environ is not None:
        kwargs["environ"] = environ
    if mapping is not None:
        kwargs["mapping"] = mapping
    if run is not None:
        kwargs["run"] = run
    return credentials.require_credential(name, **kwargs)


def build_tts_payload(
    text: str,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    voice_settings: Mapping[str, object] | None = None,
    previous_request_ids: Sequence[str] | None = None,
    previous_text: str | None = None,
) -> dict:
    """Build a speech synthesis request payload with optional stitching context."""
    require(nonempty(text), "speech synthesis text must be non-empty")
    require(nonempty(model_id), "speech synthesis model_id must be non-empty")
    payload: dict[str, object] = {
        "text": text,
        "model_id": model_id,
        "voice_settings": dict(voice_settings or DEFAULT_VOICE_SETTINGS),
    }
    if previous_request_ids:
        payload["previous_request_ids"] = list(previous_request_ids)[-3:]
    elif previous_text:
        payload["previous_text"] = previous_text[-240:]
    return payload


def chars_to_words(alignment: Mapping[str, Sequence], trim_s: float, duration_s: float) -> list[dict]:
    """Convert character alignment arrays into monotonic clamped word timings."""
    chars = alignment["characters"]
    starts = alignment["character_start_times_seconds"]
    ends = alignment["character_end_times_seconds"]
    require(len(chars) == len(starts) == len(ends), "alignment arrays must have equal length")
    words: list[dict] = []
    buf: list[str] = []
    w_start = None
    w_end = None
    for ch, start, end in zip(chars, starts, ends):
        if ch.isspace():
            if buf:
                words.append({
                    "word": "".join(buf),
                    "start_s": float(w_start) - trim_s,
                    "end_s": float(w_end) - trim_s,
                })
                buf = []
                w_start = w_end = None
        else:
            if not buf:
                w_start = float(start)
            buf.append(ch)
            w_end = float(end)
    if buf:
        words.append({
            "word": "".join(buf),
            "start_s": float(w_start) - trim_s,
            "end_s": float(w_end) - trim_s,
        })
    prev_end = 0.0
    for entry in words:
        s = max(prev_end, min(entry["start_s"], max(0.0, duration_s - 0.02)))
        e = max(s + 0.02, min(entry["end_s"], duration_s))
        entry["start_s"] = round(s, 4)
        entry["end_s"] = round(e, 4)
        prev_end = entry["end_s"]
    return words


def detect_leading_silence(path: str | Path) -> float:
    """Measure initial leading silence up to the first audible speech onset."""
    proc = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-hide_banner", "-i", str(path),
            "-af", "silencedetect=noise=-40dB:d=0.04", "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    start_m = re.search(r"silence_start:\s*([0-9.]+)", proc.stderr)
    end_m = re.search(r"silence_end:\s*([0-9.]+)", proc.stderr)
    if start_m and end_m and float(start_m.group(1)) <= 0.03:
        return float(end_m.group(1))
    return 0.0


def _probe_audio_duration(path: str | Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=duration", "-of", "json", str(path),
    ])
    return float(json.loads(out)["streams"][0]["duration"])


def _response_origin(url: str) -> None:
    parsed = urllib.parse.urlsplit(url)
    require(
        parsed.scheme == APPROVED_API_ORIGIN[0]
        and parsed.hostname == APPROVED_API_ORIGIN[1]
        and parsed.port == APPROVED_API_ORIGIN[2]
        and parsed.username is None
        and parsed.password is None,
        "TTS HTTP redirect is forbidden",
    )


def _api_json(
    key: str,
    method: str,
    path: str,
    payload: Mapping[str, object] | None = None,
    *,
    api_base: str = DEFAULT_API_BASE,
    transport: Callable[[str, str, dict[str, str], bytes | None, int], tuple[int, Mapping[str, str], bytes]] | None = None,
) -> tuple[dict, dict[str, str]]:
    origin = _validate_api_base(api_base)
    require(path.startswith("/") and not path.startswith("//"), f"invalid TTS API path: {path!r}")
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"xi-api-key": key, "Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    url = f"{origin}{path}"
    if transport is not None:
        # Test seam receives credential-free headers and sits below origin/redirect checks:
        # real API keys stay exclusively on the protected _NoRedirectHandler opener path.
        test_headers = {k: v for k, v in headers.items() if k.lower() != "xi-api-key"}
        status, raw_hdrs, raw_bytes = transport(method, url, test_headers, data, 90)
        hdrs = {k.lower(): str(v) for k, v in raw_hdrs.items()}
        if 300 <= int(status) < 400:
            raise ContractError(f"TTS HTTP redirect ({status}) is forbidden")
        if int(status) >= 400:
            req_id = hdrs.get("request-id")
            suffix = f" (request-id={req_id})" if req_id else ""
            raise ContractError(f"TTS HTTP {status} on {method} {path}{suffix}")
    else:
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        opener = urllib.request.build_opener(_NoRedirectHandler)
        try:
            with opener.open(req, timeout=90) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                status = getattr(resp, "status", None)
                if status is None and hasattr(resp, "getcode"):
                    status = resp.getcode()
                if status is not None and 300 <= int(status) < 400:
                    raise ContractError(f"TTS HTTP redirect ({status}) is forbidden")
                if hasattr(resp, "geturl"):
                    final_url = resp.geturl()
                    if isinstance(final_url, str) and final_url:
                        _response_origin(final_url)
                raw_bytes = resp.read()
        except urllib.error.HTTPError as err:
            if 300 <= err.code < 400:
                raise ContractError(f"TTS HTTP redirect ({err.code}) is forbidden") from None
            req_id = err.headers.get("request-id") if err.headers is not None else None
            suffix = f" (request-id={req_id})" if req_id else ""
            raise ContractError(f"TTS HTTP {err.code} on {method} {path}{suffix}") from None
    try:
        decoded = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise ContractError("Invalid TTS JSON response") from None
    require(isinstance(decoded, dict), "Invalid TTS JSON response")
    return decoded, hdrs


def synthesize_turns(
    turns: Sequence[Mapping[str, object]],
    speakers: Mapping[str, Mapping[str, object]],
    output_dir: str | Path,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    voice_settings: Mapping[str, object] | None = None,
    polish_filter: str = DEFAULT_POLISH_FILTER,
    credential_name: str = DEFAULT_CREDENTIAL_NAME,
    api_base: str = DEFAULT_API_BASE,
    key_resolver: Callable[[str], str] | None = None,
    transport: Callable[[str, str, dict[str, str], bytes | None, int], tuple[int, Mapping[str, str], bytes]] | None = None,
    dry_run: bool = False,
) -> dict:
    """Synthesize speech turns into raw MP3, polished WAV, word timings, and FREEZE.json.

    Credential resolution happens lazily only when ``dry_run`` is False.
    Output paths inside ``FREEZE.json`` are relative to ``output_dir``.
    """
    require(bool(turns), "speech synthesis requires at least one turn")
    _validate_api_base(api_base)
    turn_ids = _validate_turn_ids(turns)
    for turn in turns:
        speaker = turn.get("speaker")
        require(speaker in speakers, f"unknown speaker {speaker!r}")
        require(nonempty(turn.get("text")), "speech turn requires text")
        voice_id = speakers[speaker].get("voice_id")
        require(isinstance(voice_id, str) and bool(_SAFE_VOICE_ID.fullmatch(voice_id)),
                f"speaker {speaker} missing or invalid voice_id")
    if dry_run:
        return {
            "schema": FREEZE_SCHEMA,
            "dry_run": True,
            "model_id": model_id,
            "turn_count": len(turns),
        }

    out = Path(output_dir).resolve()
    require(not out.exists() or (out.is_dir() and not any(out.iterdir())),
            f"synthesis output directory must be fresh and empty: {out}")
    key = (key_resolver or resolve_synthesis_key)(credential_name)
    raw_dir = out / "raw"
    turns_dir = out / "turns"
    raw_dir.mkdir(parents=True, exist_ok=True)
    turns_dir.mkdir(parents=True, exist_ok=True)
    settings = dict(voice_settings or DEFAULT_VOICE_SETTINGS)

    narrator_req_ids: list[str] = []
    prev_text = ""
    records_out = []
    for tid, turn in zip(turn_ids, turns, strict=True):
        speaker = str(turn["speaker"])
        role = speakers[speaker].get("role", "narrator" if speaker == "narrator" else "contestant")
        vid = str(speakers[speaker]["voice_id"])
        text = str(turn["text"])
        payload = build_tts_payload(
            text,
            model_id=model_id,
            voice_settings=settings,
            previous_request_ids=narrator_req_ids if role == "narrator" else None,
            previous_text=prev_text if role != "narrator" else None,
        )
        resp, hdrs = _api_json(
            key,
            "POST",
            f"/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_192",
            payload,
            api_base=api_base,
            transport=transport,
        )
        req_id = hdrs.get("request-id")
        if role == "narrator" and req_id:
            narrator_req_ids.append(req_id)

        raw_mp3 = (raw_dir / f"{tid}.mp3").resolve()
        require(raw_mp3.is_relative_to(raw_dir.resolve()), f"turn output escapes raw directory: {tid}")
        with raw_mp3.open("xb") as stream:
            stream.write(base64.b64decode(resp["audio_base64"]))
        lead_sil = detect_leading_silence(raw_mp3)
        trim_s = round(max(0.0, lead_sil - 0.06), 4)
        wav_path = (turns_dir / f"{tid}.wav").resolve()
        require(wav_path.is_relative_to(turns_dir.resolve()), f"turn output escapes turns directory: {tid}")
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-n"]
        if trim_s > 0.0:
            cmd += ["-ss", f"{trim_s:.4f}"]
        cmd += ["-i", str(raw_mp3), "-af", polish_filter, "-ac", "2", "-c:a", "pcm_s16le", str(wav_path)]
        subprocess.run(cmd, check=True)
        dur_s = round(_probe_audio_duration(wav_path), 4)
        words = chars_to_words(resp["alignment"], trim_s, dur_s)
        words_path = (turns_dir / f"{tid}_words.json").resolve()
        require(words_path.is_relative_to(turns_dir.resolve()), f"turn output escapes turns directory: {tid}")
        write_json(words_path, {
            "turn_id": tid, "speaker": speaker, "voice_id": vid, "model_id": model_id,
            "text": text, "duration_s": dur_s, "leading_silence_s": round(lead_sil, 4),
            "trimmed_s": trim_s, "words": words,
        }, exclusive=True)
        records_out.append({
            "turn_id": tid, "speaker": speaker, "voice_id": vid, "model_id": model_id,
            "request_id": req_id, "wav_path": str(wav_path.relative_to(out)),
            "words_path": str(words_path.relative_to(out)), "duration_s": dur_s,
            "leading_silence_s": round(lead_sil, 4), "trimmed_s": trim_s,
            "word_count": len(words), "wav_sha256": sha256(wav_path),
        })
        prev_text = text

    freeze = {
        "schema": FREEZE_SCHEMA,
        "model_id": model_id,
        "voice_settings": settings,
        "studio_polish_filter": polish_filter,
        "turns": records_out,
    }
    write_json(out / "FREEZE.json", freeze, exclusive=True)
    return freeze
