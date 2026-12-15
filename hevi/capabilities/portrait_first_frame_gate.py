"""Portrait first-frame inspection gate (``qa.portrait_first_frame_gate``).

Before a still portrait is animated, the frame itself is
inspected and the findings recorded. A second face in the
frame gives the model a second identity to drift toward, so
exactly one subject face may be present. Platform buttons
and interface chrome baked into the pixels must not ride
into generation. A watermark is declared as found, never
quietly planned around: hiding it is not a goal here, and
sacrificing the frame to dodge it is not allowed either.
The nose direction is read now because it decides the safe
head-turn side later. Every real element in the frame is
inventoried with a keep decision, so the prompt can only
direct what is actually there. A real person needs portrait
authorization already passed; this gate never grants it.

Clean-room restatement of the first-frame inspection method
measured in the upstream read-only checkout (see
``REALISTIC_PORTRAIT_ATTRIBUTION.md``). This gate judges the
inspection record. It reads no pixels itself, calls no
model, and spends nothing.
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

SUBJECT_SOURCES = ("synthetic_character", "authorized_portrait", "real_person")
NOSE_DIRECTIONS = ("left", "right", "front")
WATERMARK_KINDS = ("none", "platform_logo", "text_overlay", "other")
ELEMENT_KINDS = ("person", "prop", "background", "text", "animal", "lighting")
MIN_SHORT_SIDE_PX = 720


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_portrait_first_frame(record: Any) -> dict[str, Any]:
    """Validate a first-frame inspection record. Never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(record, dict):
        return fail("record_not_object", "inspection record must be an object")
    subject = record.get("subject")
    if not isinstance(subject, dict):
        return fail("subject_missing", "the record names its subject")
    source = subject.get("source")
    if source not in SUBJECT_SOURCES:
        return fail(
            "subject_source_unknown",
            "subject source is synthetic_character, authorized_portrait, or real_person",
        )
    if source != "synthetic_character" and subject.get("portrait_authorization_passed") is not True:
        return fail(
            "portrait_authorization_missing",
            "a real person in the frame needs portrait authorization "
            "already passed before inspection proceeds to generation",
        )
    frame = record.get("frame")
    if not isinstance(frame, dict):
        return fail("frame_missing", "frame dimensions are recorded")
    width = frame.get("width_px")
    height = frame.get("height_px")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        return fail("frame_size_invalid", "frame width and height are positive pixels")
    if min(width, height) < MIN_SHORT_SIDE_PX:
        return fail(
            "frame_too_small",
            "the short side carries at least 720 pixels of real detail",
        )
    faces = record.get("faces")
    if not isinstance(faces, list) or not faces:
        return fail("faces_missing", "every face found in the frame is listed")
    subjects = 0
    for face in faces:
        if not isinstance(face, dict):
            return fail("face_not_object", "every face entry is an object")
        if not _non_empty(face.get("id")):
            return fail("face_id_missing", "every face entry carries an id")
        if face.get("is_subject") is True:
            subjects += 1
    if subjects != 1:
        return fail(
            "subject_face_count_wrong",
            "exactly one subject face anchors the animation",
        )
    if len(faces) > 1:
        return fail(
            "second_face_present",
            "a second face is a second identity to drift toward; crop or choose another frame",
        )
    if record.get("ui_chrome_present") is not False:
        return fail(
            "ui_chrome_present",
            "platform buttons and interface chrome do not ride into generation",
        )
    watermark = record.get("watermark")
    if not isinstance(watermark, dict):
        return fail("watermark_undeclared", "watermark state is declared as found")
    if watermark.get("kind") not in WATERMARK_KINDS:
        return fail("watermark_kind_unknown", "watermark kind comes from the fixed set")
    if watermark.get("plan") == "hide_or_remove":
        return fail(
            "watermark_evasion_planned",
            "a watermark is recorded, never hidden or removed as a plan",
        )
    if record.get("nose_direction") not in NOSE_DIRECTIONS:
        return fail(
            "nose_direction_missing",
            "nose direction is read now; it decides the safe turn side",
        )
    elements = record.get("elements")
    if not isinstance(elements, list) or not elements:
        return fail("elements_missing", "real elements in the frame are inventoried")
    seen_names: set[str] = set()
    kept = 0
    for element in elements:
        if not isinstance(element, dict):
            return fail("element_not_object", "every element entry is an object")
        name = element.get("name")
        if not _non_empty(name):
            return fail("element_name_missing", "every element is named")
        if name in seen_names:
            return fail("element_repeated", "each element is inventoried once")
        seen_names.add(str(name))
        if element.get("kind") not in ELEMENT_KINDS:
            return fail("element_kind_unknown", "element kind comes from the fixed set")
        if not isinstance(element.get("keep"), bool):
            return fail("element_keep_undeclared", "every element carries a keep decision")
        if element.get("keep") is True:
            kept += 1
    if kept == 0:
        return fail("nothing_kept", "at least the subject and setting are kept")
    return {
        "verdict": "pass",
        "issues": issues,
        "subject_source": source,
        "frame_px": [width, height],
        "face_count": len(faces),
        "nose_direction": record.get("nose_direction"),
        "watermark_kind": watermark.get("kind"),
        "element_count": len(elements),
        "kept_count": kept,
        "video_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_portrait_first_frame(params.get("plan"))
    report_path = out_dir / "portrait_first_frame_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_portrait_first_frame_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.portrait_first_frame_gate",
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
                "portrait first-frame gate: exactly one subject face "
                "and no second face, no interface chrome, watermark "
                "declared as found with no evasion plan, nose "
                "direction read for the safe turn side, real elements "
                "inventoried with keep decisions, portrait "
                "authorization for real people."
            ),
        )
    )
    return ["qa.portrait_first_frame_gate"]


__all__ = [
    "ELEMENT_KINDS",
    "MIN_SHORT_SIDE_PX",
    "NOSE_DIRECTIONS",
    "SUBJECT_SOURCES",
    "WATERMARK_KINDS",
    "check_portrait_first_frame",
    "register_portrait_first_frame_gate_capabilities_once",
]
