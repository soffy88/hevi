"""Shot-tier prompt gate (``qa.shot_tier_prompt_gate``).

Clean-room method graft; see ``BENCHMARK_TEARDOWN_ATTRIBUTION.md``.
Prompt length is not a quality dial: a close-up single take can
absorb thousands of characters of micro-physiology detail, while the
same text pasted onto a full-body dance or multi-cut piece steals
attention from limbs and beat points and the movement shrinks. This
gate checks that a prompt's length tier matches its declared shot
form, and warns on the mismatch. It judges a record only; it never
truncates, pads, or blocks generation.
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

# tier -> (min_chars, max_chars, shot forms it fits)
TIERS: dict[str, dict[str, Any]] = {
    "micro_physiology": {
        "min_chars": 1200,
        "max_chars": 3500,
        "forms": ("closeup_single_take", "extreme_closeup", "selfie"),
        "weight": "face micro-texture, breath, blink and gaze order, "
                  "skin and light defects",
    },
    "strong_verb": {
        "min_chars": 500,
        "max_chars": 1200,
        "forms": ("full_body_dance", "multi_cut", "segmented_long",
                  "costume_change"),
        "weight": "limb verbs, weight transfer, cut points and beat "
                  "timestamps; face detail kept light",
    },
}

FORM_TO_TIER: dict[str, str] = {
    form: tier for tier, spec in TIERS.items() for form in spec["forms"]
}


def check_shot_tier_prompt(record: Any) -> dict[str, Any]:
    """Validate tier fit for one prompt record.

    Record: {shot_form, prompt} or {shot_form, prompt_chars} plus
    optional segment_count for segmented pieces (length judged per
    segment). Warnings never block; verdict fail means the declared
    form and the length tier disagree.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, {"code": code, "detail": detail}],
            "blocks_generation": False,
            "executed_here": False,
        }

    if not isinstance(record, dict):
        return fail("record_not_object", "shot tier record must be an object")
    form = record.get("shot_form")
    if form not in FORM_TO_TIER:
        return fail(
            "shot_form_unknown",
            f"shot_form must be one of {sorted(FORM_TO_TIER)}",
        )
    tier = FORM_TO_TIER[form]
    spec = TIERS[tier]

    prompt = record.get("prompt")
    chars = record.get("prompt_chars")
    if isinstance(prompt, str) and prompt:
        chars = len(prompt)
    if not isinstance(chars, int) or isinstance(chars, bool) or chars <= 0:
        return fail(
            "prompt_length_missing",
            "supply prompt text or a positive prompt_chars count",
        )
    segments = record.get("segment_count", 1)
    if not isinstance(segments, int) or isinstance(segments, bool) or segments < 1:
        return fail("segment_count_invalid", "segment_count must be >= 1")
    per_segment = chars / segments

    warnings: list[dict[str, Any]] = []
    if per_segment > spec["max_chars"]:
        warnings.append(
            {
                "code": "tier_overlong",
                "detail": (
                    f"{tier} tier caps at {spec['max_chars']} chars per "
                    f"segment; got {per_segment:.0f}. Detail weight "
                    f"belongs on: {spec['weight']}"
                ),
            }
        )
    if per_segment < spec["min_chars"]:
        warnings.append(
            {
                "code": "tier_underfilled",
                "detail": (
                    f"{tier} tier starts at {spec['min_chars']} chars per "
                    f"segment; got {per_segment:.0f}. Underwritten "
                    f"prompts are filled by random completion"
                ),
            }
        )
    return {
        "verdict": "pass" if not warnings else "fail",
        "ok": not warnings,
        "issues": warnings,
        "shot_form": form,
        "tier": tier,
        "tier_range_chars": [spec["min_chars"], spec["max_chars"]],
        "prompt_chars": chars,
        "segment_count": segments,
        "chars_per_segment": round(per_segment, 1),
        "weight_guidance": spec["weight"],
        "blocks_generation": False,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_shot_tier_prompt(params.get("record"))
    report_path = out_dir / "shot_tier_prompt_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_shot_tier_prompt_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.shot_tier_prompt_gate",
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
                "Shot-tier prompt gate: close-up single takes use the "
                "1200-3500 char micro-physiology tier, full-body/multi-"
                "cut/segmented pieces the 500-1200 char strong-verb "
                "tier per segment; mismatch warns, never blocks."
            ),
        )
    )
    return ["qa.shot_tier_prompt_gate"]


__all__ = [
    "FORM_TO_TIER",
    "TIERS",
    "check_shot_tier_prompt",
    "register_shot_tier_prompt_gate_capabilities_once",
]
