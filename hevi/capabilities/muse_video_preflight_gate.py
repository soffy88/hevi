"""Muse Video preflight gate (``qa.muse_video_preflight_gate``).

Clean-room method graft; see ``BENCHMARK_TEARDOWN_ATTRIBUTION.md``.
Half of generation failures are engineering-boundary misses, not
prompt wording: a reference image whose filename carries non-ASCII
characters is rejected upstream, a single generation caps at ten
seconds, an unwritten sound layer gets random music, native output
tops out at 720p/24fps, and small props or mirror walls break under
violent motion. This gate checks a pre-generation record against
that checklist, including the two first-frame traps (watermark or
sticker baked into the reference frame, blink/motion-blur frame).
It judges a record only and never blocks generation; enforcement
is the owner's call.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

MAX_SEGMENT_SECONDS = 10.0
NATIVE_MAX_HEIGHT = 720
NATIVE_MAX_FPS = 24
_SAFE_FILENAME = re.compile(r"^[A-Za-z0-9_]+\.[A-Za-z0-9]+$")

# Motion-risk props/sets that deform or duplicate under fast movement.
RISKY_ELEMENTS: frozenset[str] = frozenset(
    {"small_handbag", "mirror_wall", "corner_mirror", "loose_jewellery"}
)


def check_muse_video_preflight(record: Any) -> dict[str, Any]:
    """Validate one pre-generation record against the checklist.

    Record fields: reference_images (filenames, upload order),
    segment_seconds (list of planned segment durations), sound_layer
    (explicit description, required even for quiet pieces),
    expected_height / expected_fps, motion_level
    (calm|moderate|violent), scene_elements (list), and
    first_frame_checked {watermark_free, eyes_open, motion_sharp}
    as human confirmations.
    """
    issues: list[dict[str, Any]] = []

    def add(code: str, detail: str) -> None:
        issues.append({"code": code, "detail": detail})

    if not isinstance(record, dict):
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [{"code": "record_not_object",
                        "detail": "preflight record must be an object"}],
            "blocks_generation": False,
            "executed_here": False,
        }

    images = record.get("reference_images")
    if not isinstance(images, list) or not images:
        add("reference_images_missing",
            "at least one reference image filename is required")
    else:
        for name in images:
            if not isinstance(name, str) or not _SAFE_FILENAME.match(name):
                add(
                    "reference_filename_unsafe",
                    f"{name!r}: reference filenames must be ASCII "
                    "letters/digits/underscore only; non-ASCII names "
                    "are rejected upstream before queueing",
                )
    if record.get("upload_order") not in (None, "image_then_text"):
        add("upload_order_wrong",
            "upload order must be image first, text after")

    segments = record.get("segment_seconds")
    if not isinstance(segments, list) or not segments:
        add("segment_plan_missing",
            "planned segment durations are required")
    else:
        for index, seconds in enumerate(segments):
            if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) \
                    or seconds <= 0:
                add("segment_seconds_invalid",
                    f"segment {index} duration must be a positive number")
            elif seconds > MAX_SEGMENT_SECONDS:
                add(
                    "segment_over_cap",
                    f"segment {index} is {seconds}s; single generation "
                    f"caps at {MAX_SEGMENT_SECONDS:.0f}s -- split at a "
                    "cut point or evenly, continue from the previous "
                    "segment's last frame, keep the subject paragraph "
                    "unchanged across segments",
                )

    sound = record.get("sound_layer")
    if not isinstance(sound, str) or not sound.strip():
        add(
            "sound_layer_missing",
            "sound layer must be written explicitly (room tone, "
            "breath, no-music included); an unwritten layer gets "
            "random music, and a copyrighted song name will not "
            "reproduce the song -- use a same-BPM beat and lay the "
            "original track in edit",
        )

    height = record.get("expected_height")
    if isinstance(height, (int, float)) and height > NATIVE_MAX_HEIGHT:
        add(
            "expectation_over_native",
            f"expected {height}p exceeds the native "
            f"{NATIVE_MAX_HEIGHT}p/{NATIVE_MAX_FPS}fps ceiling; judge "
            "the take at native spec and upscale afterwards",
        )
    fps = record.get("expected_fps")
    if isinstance(fps, (int, float)) and fps > NATIVE_MAX_FPS:
        add(
            "expectation_over_native_fps",
            f"expected {fps}fps exceeds the native {NATIVE_MAX_FPS}fps "
            "ceiling; do not spend prompt weight on frame-rate words",
        )

    elements = record.get("scene_elements") or []
    if record.get("motion_level") == "violent" and isinstance(elements, list):
        risky = sorted(set(elements) & RISKY_ELEMENTS)
        if risky:
            add(
                "violent_motion_prop_risk",
                f"violent motion with {risky}: small props teleport "
                "and deform, mirror walls spawn an unsynced double; "
                "remove them or calm the motion",
            )

    checked = record.get("first_frame_checked")
    if not isinstance(checked, dict):
        add(
            "first_frame_unchecked",
            "a human must eyeball each uploaded first frame: no "
            "watermark/sticker, eyes open, no motion blur",
        )
    else:
        for field, detail in (
            ("watermark_free",
             "watermark/sticker in the reference frame gets painted "
             "into the whole take; regenerate a clean first frame"),
            ("eyes_open",
             "a blink frame poisons the segment; shift the grab a "
             "few hundredths of a second and re-check"),
            ("motion_sharp",
             "motion-blurred first frame degrades identity lock"),
        ):
            if checked.get(field) is not True:
                add(f"first_frame_{field}_unconfirmed", detail)

    return {
        "verdict": "pass" if not issues else "fail",
        "ok": not issues,
        "issues": issues,
        "checks_run": [
            "reference_filename_ascii",
            "upload_order",
            "segment_cap_10s",
            "sound_layer_explicit",
            "native_720p24_expectation",
            "violent_motion_props",
            "first_frame_human_check",
        ],
        "blocks_generation": False,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_muse_video_preflight(params.get("record"))
    report_path = out_dir / "muse_video_preflight_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_muse_video_preflight_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.muse_video_preflight_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"record": {"type": "object"}},
                "required": ["record"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Muse Video preflight gate: ASCII reference filenames, "
                "image-then-text upload, 10s segment cap with split "
                "plan, explicit sound layer, native 720p/24fps "
                "expectation, violent-motion prop/mirror risk, "
                "first-frame watermark/blink human check; judges a "
                "record, never blocks generation."
            ),
        )
    )
    return ["qa.muse_video_preflight_gate"]


__all__ = [
    "MAX_SEGMENT_SECONDS",
    "RISKY_ELEMENTS",
    "check_muse_video_preflight",
    "register_muse_video_preflight_gate_capabilities_once",
]
