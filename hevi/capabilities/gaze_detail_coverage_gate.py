"""Gaze and small-detail coverage gate (``qa.gaze_detail_coverage_gate``).

A generated presenter reads as alive through small, planned
imperfections: the gaze leaves the lens for a reason and
comes back, the eyes move before the head follows, a reaction
lands half a beat late, the mouth relaxes between sentences,
the hands have somewhere to rest, and every segment carries
at least one small human detail. Left unwritten, a model
either stares without blinking or fidgets at random. This
gate judges a declared plan against a closed hevi vocabulary
of gaze targets and small details, checks gaze-away timing
and coverage per segment, and requires the camera to hold
the majority of segments. Blink timing itself is already
governed more strictly at frame level elsewhere in hevi and
is deliberately not repeated here.

Clean-room restatement of the liveliness-detail discipline
measured in the upstream read-only checkout (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``). The vocabulary codes
are hevi's own. This gate judges a declared plan; it
generates no video and calls no model.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

# Closed hevi vocabulary; upstream prose is not copied.
GAZE_TARGETS = (
    "camera",
    "danmaku",
    "product",
    "script",
    "thinking_away",
    "interlocutor",
    "down_rest",
)
SMALL_DETAILS = (
    "hum_before_speaking",
    "tuck_hair",
    "lip_press",
    "throat_clear",
    "swallow",
    "sip_water",
    "adjust_collar",
    "small_laugh",
    "reach_to_end",
)
GAZE_AWAY_MIN_SEC = 0.5
GAZE_AWAY_MAX_SEC = 1.5
REACTION_DELAY_MIN_SEC = 0.2
REACTION_DELAY_MAX_SEC = 1.0
CAMERA_SHARE_MIN = 0.5
_SECRET_KEYS = ("api_key", "apikey", "token", "secret", "password", "cookie")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _secret_key_present(node: Any) -> bool:
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in _SECRET_KEYS:
                return True
            if _secret_key_present(value):
                return True
    elif isinstance(node, list):
        return any(_secret_key_present(item) for item in node)
    return False


def check_gaze_detail_coverage(plan: Any) -> dict[str, Any]:
    """Validate a gaze/detail plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "gaze plan must be an object")
    if _secret_key_present(plan):
        return fail("secret_in_plan", "credentials never belong in a plan")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "the plan needs segments")

    camera_segments = 0
    detail_segments = 0
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            return fail(
                "segment_not_object", f"segment {index} must be an object"
            )
        gaze = segment.get("gaze_target")
        if gaze not in GAZE_TARGETS:
            return fail(
                "gaze_target_unknown",
                f"segment {index} gaze_target must be one of "
                f"{', '.join(GAZE_TARGETS)}",
            )
        away = segment.get("gaze_away_sec", 0.0)
        if not _is_number(away):
            return fail(
                "gaze_away_invalid",
                f"segment {index} gaze_away_sec must be numeric",
            )
        if gaze == "camera":
            camera_segments += 1
            if float(away) != 0.0:
                return fail(
                    "gaze_away_on_camera",
                    f"segment {index} looks at the camera but "
                    "declares gaze-away time",
                )
        elif not GAZE_AWAY_MIN_SEC <= float(away) <= GAZE_AWAY_MAX_SEC:
            return fail(
                "gaze_away_out_of_range",
                f"segment {index} gaze leaves for {float(away):.2f}s; "
                f"away glances run {GAZE_AWAY_MIN_SEC}-{GAZE_AWAY_MAX_SEC}s",
            )
        if segment.get("eyes_lead_head") is not True:
            return fail(
                "eyes_lead_head_undeclared",
                f"segment {index} must declare eyes move before "
                "the head follows",
            )
        delay = segment.get("reaction_delay_sec")
        if not _is_number(delay) or not (
            REACTION_DELAY_MIN_SEC <= float(delay) <= REACTION_DELAY_MAX_SEC
        ):
            return fail(
                "reaction_delay_out_of_range",
                f"segment {index} reaction delay must run "
                f"{REACTION_DELAY_MIN_SEC}-{REACTION_DELAY_MAX_SEC}s",
            )
        if segment.get("mouth_relax_between_sentences") is not True:
            return fail(
                "mouth_relax_undeclared",
                f"segment {index} must declare the mouth relaxes "
                "between sentences",
            )
        if not _non_empty(segment.get("hand_rest_position")):
            return fail(
                "hand_rest_missing",
                f"segment {index} must name where the hands rest",
            )
        details = segment.get("small_details")
        if not isinstance(details, list) or not details:
            return fail(
                "small_detail_missing",
                f"segment {index} carries at least one small detail",
            )
        unknown = [d for d in details if d not in SMALL_DETAILS]
        if unknown:
            return fail(
                "small_detail_unknown",
                f"segment {index} small details must come from "
                f"the closed vocabulary; unknown: {unknown}",
            )
        detail_segments += 1

    camera_share = camera_segments / len(segments)
    if camera_share < CAMERA_SHARE_MIN:
        return fail(
            "camera_share_too_low",
            f"only {camera_segments}/{len(segments)} segments "
            "look at the camera; the lens holds the majority",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "segment_count": len(segments),
        "camera_share": round(camera_share, 3),
        "detail_coverage": round(detail_segments / len(segments), 3),
        "blink_note": (
            "blink timing is governed at frame level elsewhere "
            "in hevi and is not re-judged here"
        ),
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_gaze_detail_coverage(params.get("plan"))
    report_path = out_dir / "gaze_detail_coverage_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_gaze_detail_coverage_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.gaze_detail_coverage_gate",
            kind="line",
            aspects=["9:16", "16:9"],
            params_schema={
                "type": "object",
                "properties": {"plan": {"type": "object"}},
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "gaze and small-detail coverage gate: closed "
                "gaze-target and small-detail vocabularies, "
                "0.5-1.5s away glances, eyes lead the head, "
                "reaction delay, mouth relaxation, hand rest "
                "position, one small detail per segment, "
                "camera holds the majority."
            ),
        )
    )
    return ["qa.gaze_detail_coverage_gate"]


__all__ = [
    "GAZE_TARGETS",
    "SMALL_DETAILS",
    "check_gaze_detail_coverage",
    "register_gaze_detail_coverage_gate_capabilities_once",
]
