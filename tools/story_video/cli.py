"""Command-line entry point for the offline story-video compiler."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audio_mixer import mix_audio
from .audit_checks import audit_post_render, audit_pre_render
from .editorial import write_editorial_direction
from .schema import read_document, require, write_json
from .speech_synthesis import DEFAULT_CREDENTIAL_NAME, check_synthesis_credential
from .timeline_compiler import compile_timeline
from .visual_compositor import compose_video


def _refuse_alias(output: str | Path, *inputs: str | Path | None) -> None:
    out_resolved = Path(output).resolve()
    for raw in inputs:
        if raw is not None:
            require(out_resolved != Path(raw).resolve(), f"output path aliases input file: {output}")


def _cmd_compile_editorial(args) -> int:
    _refuse_alias(args.direction, args.plan)
    if args.measurements_out:
        _refuse_alias(args.measurements_out, args.plan, args.direction)
    if args.gains_out:
        _refuse_alias(args.gains_out, args.plan, args.direction, args.measurements_out)
    _, measurements, gains = write_editorial_direction(
        args.plan, args.direction, asset_root=args.asset_root, exclusive=True,
    )
    if args.measurements_out and measurements is not None:
        write_json(args.measurements_out, measurements, exclusive=True)
    if args.gains_out:
        write_json(args.gains_out, gains, exclusive=True)
    return 0


def _cmd_compile_timeline(args) -> int:
    _refuse_alias(args.timeline, args.direction, args.registry, args.measurements)
    measurements = read_document(args.measurements) if args.measurements else None
    compile_timeline(
        args.direction,
        args.timeline,
        asset_root=args.asset_root,
        measurements=measurements,
        registry=args.registry,
    )
    return 0


def _cmd_mix(args) -> int:
    _refuse_alias(args.output_wav, args.timeline, args.gains_json)
    if args.telemetry_out:
        _refuse_alias(args.telemetry_out, args.timeline, args.gains_json, args.output_wav)
    gains = read_document(args.gains_json) if args.gains_json else None
    telemetry = mix_audio(args.timeline, args.output_wav, speech_gains_db=gains)
    if args.telemetry_out:
        write_json(args.telemetry_out, telemetry, exclusive=True)
    return 0


def _cmd_compose(args) -> int:
    telemetry = read_document(args.audio_telemetry) if args.audio_telemetry else None
    if not args.animatic_only and not (args.master_wav and telemetry):
        raise SystemExit("compose without --animatic-only requires --master-wav and --audio-telemetry")
    compose_video(
        args.timeline, args.master_wav, args.theme_pack, args.output_dir,
        audio_telemetry=telemetry, animatic_only=args.animatic_only,
    )
    return 0


def _cmd_audit_pre(args) -> int:
    if args.out:
        _refuse_alias(args.out, args.timeline)
    result = audit_pre_render(args.timeline)
    if args.out:
        write_json(args.out, result, exclusive=True)
    else:
        print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


def _cmd_audit_post(args) -> int:
    if args.out:
        _refuse_alias(args.out, args.timeline, args.mp4, args.manifest, args.master_wav)
    result = audit_post_render(
        args.timeline, args.mp4, args.manifest,
        master_wav=args.master_wav,
    )
    if args.out:
        write_json(args.out, result, exclusive=True)
    else:
        print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


def _cmd_build(args) -> int:
    out = Path(args.output_dir).resolve()
    require(not out.exists() or (out.is_dir() and not any(out.iterdir())),
            f"build output directory must be fresh and empty: {out}")
    out.mkdir(parents=True, exist_ok=True)
    direction_path = out / "episode_direction.json"
    timeline_path = out / "resolved_timeline.json"
    _, measurements, gains = write_editorial_direction(
        args.plan, direction_path, asset_root=args.asset_root, exclusive=True,
    )
    compile_timeline(
        direction_path,
        timeline_path,
        asset_root=args.asset_root or Path(args.plan).resolve().parent,
        measurements=measurements,
    )
    pre = audit_pre_render(timeline_path)
    write_json(out / "pre_render_audit.json", pre, exclusive=True)
    require(pre["passed"], f"pre-render audit failed: {pre['hard_failures']}")
    if args.animatic_only:
        compose_video(timeline_path, None, args.theme_pack, out,
                      animatic_only=True, allow_existing_dir=True)
        return 0
    wav_path = out / "master.wav"
    audio = mix_audio(timeline_path, wav_path, speech_gains_db=gains)
    write_json(out / "audio_telemetry.json", audio, exclusive=True)
    manifest = compose_video(
        timeline_path, wav_path, args.theme_pack, out,
        audio_telemetry=audio, animatic_only=False, allow_existing_dir=True,
    )
    post = audit_post_render(
        timeline_path, out / "episode.mp4", manifest,
        master_wav=wav_path,
    )
    write_json(out / "post_render_audit.json", post, exclusive=True)
    require(post["passed"], f"post-render audit failed: {post['hard_failures']}")
    return 0


def _cmd_check_credentials(args) -> int:
    status = check_synthesis_credential(args.name)
    print(json.dumps(status, indent=2))
    return 0 if status["present"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_ed = sub.add_parser("compile-editorial", help="Compile editorial_plan/1 to episode_direction/2")
    p_ed.add_argument("plan")
    p_ed.add_argument("direction")
    p_ed.add_argument("--asset-root")
    p_ed.add_argument("--measurements-out")
    p_ed.add_argument("--gains-out")
    p_ed.set_defaults(func=_cmd_compile_editorial)

    p_tl = sub.add_parser("compile-timeline", help="Compile episode_direction/2 to resolved_timeline/2")
    p_tl.add_argument("direction")
    p_tl.add_argument("timeline")
    p_tl.add_argument("--asset-root")
    p_tl.add_argument("--registry")
    p_tl.add_argument("--measurements")
    p_tl.set_defaults(func=_cmd_compile_timeline)

    p_mix = sub.add_parser("mix", help="Mix resolved_timeline/2 into a 48 kHz stereo WAV")
    p_mix.add_argument("timeline")
    p_mix.add_argument("output_wav")
    p_mix.add_argument("--gains-json")
    p_mix.add_argument("--telemetry-out")
    p_mix.set_defaults(func=_cmd_mix)

    p_cmp = sub.add_parser("compose", help="Render animatic sheets or full episode.mp4")
    p_cmp.add_argument("timeline")
    p_cmp.add_argument("output_dir")
    p_cmp.add_argument("--theme-pack", required=True)
    p_cmp.add_argument("--master-wav")
    p_cmp.add_argument("--audio-telemetry")
    p_cmp.add_argument("--animatic-only", action="store_true")
    p_cmp.set_defaults(func=_cmd_compose)

    p_pre = sub.add_parser("audit-pre", help="Run pre-render truth and geometry audits")
    p_pre.add_argument("timeline")
    p_pre.add_argument("--out")
    p_pre.set_defaults(func=_cmd_audit_pre)

    p_post = sub.add_parser("audit-post", help="Run post-render audio, media, and visual audits")
    p_post.add_argument("timeline")
    p_post.add_argument("mp4")
    p_post.add_argument("manifest")
    p_post.add_argument("--master-wav")
    p_post.add_argument("--out")
    p_post.set_defaults(func=_cmd_audit_post)

    p_build = sub.add_parser("build", help="Compile, audit, mix, and render an editorial_plan/1 JSON")
    p_build.add_argument("plan")
    p_build.add_argument("output_dir")
    p_build.add_argument("--theme-pack", required=True)
    p_build.add_argument("--asset-root")
    p_build.add_argument("--animatic-only", action="store_true")
    p_build.set_defaults(func=_cmd_build)

    p_cred = sub.add_parser("check-credentials", help="Check synthesis credential availability")
    p_cred.add_argument("--name", default=DEFAULT_CREDENTIAL_NAME)
    p_cred.set_defaults(func=_cmd_check_credentials)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
