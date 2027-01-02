"""Second-level storyboard format gate (``qa.second_level_storyboard_gate``).

A talking-head clip generated in one pass lives or dies on the
storyboard: if the plan only says "she introduces the product",
the model invents timing, expression, and gesture on its own.
This gate judges a declared storyboard plan in which the clip
is cut into short segments of two to five seconds, the segment
times run continuously from 0.0 with no gap and no overlap,
the segment durations sum to the declared total, and every
segment carries four written fields -- dialogue, expression,
gaze, and action -- so nothing is left for the model to
improvise. Each segment also reports its dialogue character
count against its duration; the detailed speech-rate budget
lives in ``qa.speech_rate_budget_gate``, this gate only
refuses segment densities no speaker could deliver.

Clean-room restatement of the storyboard discipline measured
in the upstream read-only checkout (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``). This gate judges a
declared plan; it generates no video, calls no model, and
spends nothing.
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

SEGMENT_MIN_SEC = 2.0
SEGMENT_MAX_SEC = 5.0
_EPS = 1e-6
# Broad plausibility band only; per-model rates are judged by
# qa.speech_rate_budget_gate.
SEGMENT_CPS_MIN = 1.5
SEGMENT_CPS_MAX = 6.0
REQUIRED_FIELDS = ("dialogue", "expression", "gaze", "action")
_SPOKEN_RE = re.compile(r"[0-9A-Za-z\u4e00-\u9fff]")
_SECRET_KEYS = ("api_key", "apikey", "token", "secret", "password", "cookie")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def spoken_char_count(text: str) -> int:
    """Count spoken characters, ignoring punctuation and spaces."""
    return len(_SPOKEN_RE.findall(text))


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


def check_second_level_storyboard(plan: Any) -> dict[str, Any]:
    """Validate a storyboard plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "storyboard plan must be an object")
    if _secret_key_present(plan):
        return fail(
            "secret_in_plan",
            "credentials never belong in a storyboard plan",
        )
    total = plan.get("total_duration_sec")
    if not _is_number(total) or float(total) <= 0:
        return fail(
            "total_duration_invalid",
            "declare the total clip duration in seconds",
        )
    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        return fail("segments_missing", "the storyboard needs segments")

    segment_reports: list[dict[str, Any]] = []
    expected_start = 0.0
    duration_sum = 0.0
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            return fail(
                "segment_not_object", f"segment {index} must be an object"
            )
        start, end = segment.get("start_sec"), segment.get("end_sec")
        if not _is_number(start) or not _is_number(end):
            return fail(
                "segment_time_missing",
                f"segment {index} needs numeric start_sec and end_sec",
            )
        start_f, end_f = float(start), float(end)
        if index == 0 and abs(start_f) > _EPS:
            return fail(
                "first_segment_not_zero",
                "the first segment starts at 0.0 seconds",
            )
        if abs(start_f - expected_start) > _EPS:
            return fail(
                "segments_not_continuous",
                f"segment {index} starts at {start_f} but the "
                f"previous segment ended at {expected_start}",
            )
        duration = end_f - start_f
        if duration < SEGMENT_MIN_SEC - _EPS or duration > SEGMENT_MAX_SEC + _EPS:
            return fail(
                "segment_duration_out_of_range",
                f"segment {index} runs {duration:.2f}s; segments "
                f"run {SEGMENT_MIN_SEC:.0f}-{SEGMENT_MAX_SEC:.0f}s",
            )
        for field in REQUIRED_FIELDS:
            if not _non_empty(segment.get(field)):
                return fail(
                    "segment_field_missing",
                    f"segment {index} must write its {field}",
                )
        chars = spoken_char_count(str(segment["dialogue"]))
        cps = chars / duration if duration > 0 else 0.0
        if cps < SEGMENT_CPS_MIN or cps > SEGMENT_CPS_MAX:
            return fail(
                "segment_dialogue_density_implausible",
                f"segment {index} packs {chars} spoken characters "
                f"into {duration:.2f}s ({cps:.2f} chars/sec)",
            )
        duration_sum += duration
        expected_start = end_f
        segment_reports.append(
            {
                "index": index,
                "start_sec": start_f,
                "end_sec": end_f,
                "duration_sec": duration,
                "dialogue_chars": chars,
                "chars_per_sec": round(cps, 3),
            }
        )
    if abs(duration_sum - float(total)) > 1e-6:
        return fail(
            "duration_sum_mismatch",
            f"segments sum to {duration_sum:.2f}s but the plan "
            f"declares {float(total):.2f}s",
        )
    return {
        "verdict": "pass",
        "issues": issues,
        "segment_count": len(segments),
        "total_duration_sec": float(total),
        "segments": segment_reports,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_second_level_storyboard(params.get("plan"))
    report_path = out_dir / "second_level_storyboard_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_second_level_storyboard_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.second_level_storyboard_gate",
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
                "second-level storyboard gate: 2-5s segments from "
                "0.0, continuous timing summing to the declared "
                "total, dialogue/expression/gaze/action written "
                "per segment, dialogue density plausibility."
            ),
        )
    )
    return ["qa.second_level_storyboard_gate"]


__all__ = [
    "REQUIRED_FIELDS",
    "SEGMENT_MAX_SEC",
    "SEGMENT_MIN_SEC",
    "check_second_level_storyboard",
    "register_second_level_storyboard_gate_capabilities_once",
    "spoken_char_count",
]
