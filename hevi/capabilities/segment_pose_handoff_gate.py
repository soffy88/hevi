"""Segment pose handoff contract gate (``qa.segment_pose_handoff_gate``).

When a talking-head clip is generated segment by segment, the
person teleports whenever one segment ends in a posture the
next segment does not start from: a hand that was raised is
suddenly on the table, the gaze jumps, a held prop vanishes.
The upstream discipline states the rule in prose -- the pose
at the end of a segment is the pose at the start of the next,
and every action returns to rest -- but keeps no structured
pose state. This gate supplies the missing representation:
each segment declares a start pose and an end pose as named
fields (body facing, left hand, right hand, gaze target,
held props), the end pose of one segment must equal the
start pose of the next field by field, and any deliberate
cut that breaks the chain is marked as a teleport risk
instead of passing silently.

Clean-room restatement of the segment-joining discipline
measured in the upstream read-only checkout (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``). This gate judges a
declared plan; it generates no video and calls no model.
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

POSE_FIELDS = ("body_facing", "left_hand", "right_hand", "gaze_target")
_SECRET_KEYS = ("api_key", "apikey", "token", "secret", "password", "cookie")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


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


def _pose(segment: dict[str, Any], field: str) -> dict[str, Any] | None:
    raw = segment.get(field)
    if not isinstance(raw, dict):
        return None
    pose: dict[str, Any] = {}
    for name in POSE_FIELDS:
        value = raw.get(name)
        if not _non_empty(value):
            return None
        pose[name] = str(value).strip()
    props = raw.get("props", [])
    if not isinstance(props, list) or not all(_non_empty(p) for p in props):
        return None
    pose["props"] = sorted(str(p).strip() for p in props)
    return pose


def _pose_diff(left: dict[str, Any], right: dict[str, Any]) -> list[str]:
    return [name for name in (*POSE_FIELDS, "props") if left[name] != right[name]]


def check_segment_pose_handoff(plan: Any) -> dict[str, Any]:
    """Validate a pose handoff plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "pose handoff plan must be an object")
    if _secret_key_present(plan):
        return fail("secret_in_plan", "credentials never belong in a plan")
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "the plan needs segments")

    starts: list[dict[str, Any]] = []
    ends: list[dict[str, Any]] = []
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            return fail(
                "segment_not_object", f"segment {index} must be an object"
            )
        start_pose = _pose(segment, "start_pose")
        end_pose = _pose(segment, "end_pose")
        if start_pose is None or end_pose is None:
            return fail(
                "pose_incomplete",
                f"segment {index} must declare start_pose and "
                "end_pose with body_facing, left_hand, right_hand, "
                "gaze_target, and a props list",
            )
        # Action return discipline: a segment either declares
        # that its action returns to rest, or it visibly ends
        # where it started.
        if segment.get("return_to_rest") is not True and _pose_diff(
            start_pose, end_pose
        ):
            return fail(
                "action_not_returned",
                f"segment {index} ends away from its start pose "
                "without declaring return_to_rest",
            )
        starts.append(start_pose)
        ends.append(end_pose)

    teleport_risks: list[dict[str, Any]] = []
    for index in range(len(segments) - 1):
        diff = _pose_diff(ends[index], starts[index + 1])
        if not diff:
            continue
        following = segments[index + 1]
        if following.get("cut_from_previous") is True:
            teleport_risks.append(
                {
                    "boundary": index,
                    "fields": diff,
                    "reason": "declared cut breaks the pose chain",
                }
            )
            continue
        return fail(
            "pose_handoff_mismatch",
            f"segment {index} end pose differs from segment "
            f"{index + 1} start pose in: {', '.join(diff)}; "
            "declare cut_from_previous to mark the teleport risk",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "segment_count": len(segments),
        "handoff_count": max(len(segments) - 1, 0),
        "teleport_risks": teleport_risks,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_segment_pose_handoff(params.get("plan"))
    report_path = out_dir / "segment_pose_handoff_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_segment_pose_handoff_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.segment_pose_handoff_gate",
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
                "segment pose handoff gate: structured start and "
                "end poses per segment, end pose equals next "
                "start pose field by field, action return to "
                "rest, declared cuts marked as teleport risks."
            ),
        )
    )
    return ["qa.segment_pose_handoff_gate"]


__all__ = [
    "POSE_FIELDS",
    "check_segment_pose_handoff",
    "register_segment_pose_handoff_gate_capabilities_once",
]
