"""Review symptom taxonomy gate (``qa.review_symptom_gate``).

Reviewing a rendered film means naming what is wrong
at the frame where it is wrong, and saying how the
diagnosis was verified. A missing frame, a freeze run,
a speed change at a seam, and playback overload can
all look like the same stutter to the eye; they are
different faults with different fixes, told apart by
different evidence. Every finding therefore carries
its frame, its symptom class, the verification method
that class requires, and the evidence fields that
separate it from its neighbours. A finding without
its evidence is an opinion, and opinions do not get
films fixed.

Clean-room restatement of the review symptom method
measured in the upstream read-only checkout (see
``ASTRA_ANIMATION_ATTRIBUTION.md``); class names are
generic fault shapes stated in hevi's own terms. This
gate judges a review record declaration only; it plays
no film and renders nothing.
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

# Symptom class to the verification method that class
# requires. The method is part of the diagnosis: a
# freeze is proven by comparing neighbouring frames,
# overload by timing decode against the frame budget,
# and neither proves the other.
SYMPTOM_VERIFICATION = {
    "missing_frame": "frame_count_against_grid",
    "freeze_frame": "neighbour_frame_compare",
    "seam_speed_change": "seam_speed_measure",
    "playback_overload": "decode_time_measure",
    "one_frame_offset": "frame_by_frame_compare",
    "audio_drift": "av_sync_measure",
}
SYMPTOMS = frozenset(SYMPTOM_VERIFICATION)
# A freeze run is at least two identical frames in a
# row; one repeated frame is a one-frame offset, a
# different fault.
MIN_FREEZE_RUN_FRAMES = 2
# Seam speed outside ten percent either way is a speed
# change; inside it, the seam is doing its job.
SEAM_SPEED_TOLERANCE = 0.1
# Audio drift a viewer can catch starts near a frame
# at common rates; below this it is measurement noise.
MIN_AUDIO_DRIFT_MS = 20.0


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _check_evidence(symptom: str, evidence: Any) -> str | None:
    """Return a failure detail when evidence does not
    separate the symptom from its neighbours."""
    if not isinstance(evidence, dict):
        return "every finding carries its evidence record"
    if symptom == "missing_frame":
        expected = evidence.get("expected_frame_count")
        actual = evidence.get("actual_frame_count")
        if not _is_number(expected) or not _is_number(actual):
            return "a missing frame declares expected and actual frame counts"
        if actual >= expected:
            return "actual frame count below expected is what missing means"
    elif symptom == "freeze_frame":
        run = evidence.get("run_length_frames")
        if not _is_number(run) or run < MIN_FREEZE_RUN_FRAMES:
            return "a freeze run is at least two identical frames in a row"
    elif symptom == "seam_speed_change":
        speed_in = evidence.get("speed_in")
        speed_out = evidence.get("speed_out")
        if not _is_number(speed_in) or not _is_number(speed_out) or speed_in == 0:
            return "a seam speed change declares the speed in and out"
        if abs(speed_out / speed_in - 1.0) <= SEAM_SPEED_TOLERANCE:
            return "seam speed inside ten percent is not a speed change"
    elif symptom == "playback_overload":
        decode_ms = evidence.get("decode_ms")
        budget_ms = evidence.get("frame_budget_ms")
        if not _is_number(decode_ms) or not _is_number(budget_ms) or budget_ms <= 0:
            return "playback overload declares decode time and frame budget"
        if decode_ms <= budget_ms:
            return "decode inside the frame budget is not overload"
    elif symptom == "one_frame_offset":
        offset = evidence.get("offset_frames")
        if offset not in (1, -1):
            return "a one-frame offset is exactly one frame, either way"
    elif symptom == "audio_drift":
        drift_ms = evidence.get("drift_ms")
        if not _is_number(drift_ms):
            return "audio drift declares its measured drift in milliseconds"
        if abs(drift_ms) < MIN_AUDIO_DRIFT_MS:
            return "drift below twenty milliseconds is measurement noise"
    return None


def check_review_symptoms(record: Any) -> dict[str, Any]:
    """Validate one review symptom record.

    Verdicts are ``pass`` / ``fail`` only. The record
    fails when it is not an object, when fps or the
    reviewed frame count is missing, when a finding
    lacks its frame, names an unknown symptom, uses a
    verification method its symptom class does not
    require, or carries evidence that does not separate
    the symptom from its neighbours. An empty findings
    list over a positive reviewed span is a clean
    review and passes.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(record, dict):
        return fail("record_not_object", "record must be a JSON object")
    fps = record.get("fps")
    if not _is_number(fps) or fps <= 0:
        return fail("fps_missing", "the review needs a positive fps")
    reviewed = record.get("reviewed_frames")
    if not isinstance(reviewed, int) or isinstance(reviewed, bool) or reviewed <= 0:
        return fail(
            "reviewed_frames_missing",
            "the review declares how many frames were actually reviewed",
        )
    findings = record.get("findings")
    if not isinstance(findings, list):
        return fail(
            "findings_missing",
            "findings are declared as a list, empty when the review is clean",
        )
    finding_ids: set[str] = set()
    for finding in findings:
        if not isinstance(finding, dict) or not _non_empty_str(finding.get("finding_id")):
            return fail("finding_not_object", "every finding needs a finding_id")
        if finding["finding_id"] in finding_ids:
            return fail(
                "finding_duplicated",
                f"finding {finding['finding_id']} is declared twice",
            )
        finding_ids.add(finding["finding_id"])
        frame = finding.get("frame")
        if not isinstance(frame, int) or isinstance(frame, bool) or frame < 0:
            return fail(
                "finding_frame_missing",
                "a finding is located at the frame where it is wrong",
            )
        if frame >= reviewed:
            return fail(
                "finding_outside_reviewed_span",
                "a finding cannot sit outside the frames actually reviewed",
            )
        symptom = finding.get("symptom")
        if symptom not in SYMPTOMS:
            return fail(
                "symptom_unknown",
                "symptom is one of the named fault classes: missing "
                "frame, freeze frame, seam speed change, playback "
                "overload, one-frame offset, audio drift",
            )
        if finding.get("verification") != SYMPTOM_VERIFICATION[symptom]:
            return fail(
                "verification_mismatch",
                f"{symptom} is verified by "
                f"{SYMPTOM_VERIFICATION[symptom]}; the method is part "
                "of the diagnosis",
            )
        detail = _check_evidence(symptom, finding.get("evidence"))
        if detail is not None:
            return fail("evidence_does_not_separate", detail)
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_review_symptoms(params.get("plan"))
    report_path = out_dir / "review_symptom_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_review_symptom_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.review_symptom_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "plan": {"type": "object"},
                },
                "required": ["plan"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Review symptom taxonomy gate: every finding located "
                "at its frame, named by fault class (missing frame, "
                "freeze frame, seam speed change, playback overload, "
                "one-frame offset, audio drift), verified by the "
                "method its class requires, with evidence that "
                "separates it from neighbouring faults."
            ),
        )
    )
    return ["qa.review_symptom_gate"]


__all__ = [
    "MIN_AUDIO_DRIFT_MS",
    "MIN_FREEZE_RUN_FRAMES",
    "SEAM_SPEED_TOLERANCE",
    "SYMPTOMS",
    "SYMPTOM_VERIFICATION",
    "check_review_symptoms",
    "register_review_symptom_gate_capabilities_once",
]
