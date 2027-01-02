"""Speech-rate budget schema, fake layer.

Contract-only shape of a speech budget: a declared model
profile, total duration, dialogue text, and tiered pauses.
This module executes nothing: ``executed_here`` is always
false, no voice is synthesized, and no paid model is called
here. Clean-room contract restating the speech-rate
discipline measured in the upstream read-only checkout (see
``DIGITAL_HUMAN_REAL_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

MODEL_PROFILES = ("seedance", "wan_family")
PAUSE_TIERS = ("comma", "sentence", "thinking")


def compile_speech_rate_budget(plan: Any) -> dict[str, Any]:
    """Validate the contract shape; raise CapabilityError on a bad shape."""
    if not isinstance(plan, dict):
        raise CapabilityError("speech budget plan must be an object")
    profile = plan.get("model_profile")
    if profile not in MODEL_PROFILES:
        raise CapabilityError(
            "declare the model profile: " + ", ".join(MODEL_PROFILES)
        )
    total = plan.get("total_duration_sec")
    if not isinstance(total, (int, float)) or isinstance(total, bool) or total <= 0:
        raise CapabilityError("declare the total clip duration in seconds")
    dialogue = plan.get("dialogue")
    if not isinstance(dialogue, str) or not dialogue.strip():
        raise CapabilityError("the plan needs its dialogue text")
    pauses = plan.get("pauses")
    if not isinstance(pauses, list) or not pauses:
        raise CapabilityError("budget pauses by tier")
    for index, pause in enumerate(pauses):
        if not isinstance(pause, dict) or pause.get("tier") not in PAUSE_TIERS:
            raise CapabilityError(
                f"pause {index} tier must be comma, sentence, or thinking"
            )
    return {
        "contract": "speech-rate-budget-v1",
        "model_profile": profile,
        "total_duration_sec": float(total),
        "pause_count": len(pauses),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_speech_rate_budget(params.get("plan"))
    contract_path = out_dir / "speech_rate_budget_contract.json"
    contract_path.write_text(
        json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(contract_path),
        qa={
            "report_json": str(contract_path),
            "contract": contract["contract"],
            "executed_here": False,
        },
    )


def register_speech_rate_budget_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.speech_rate_budget_schema",
            kind="video",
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
            layer="obase",
            description=(
                "speech-rate budget schema: contract-only shape "
                "of model profile, dialogue, and tiered pauses; "
                "executed_here false."
            ),
        )
    )
    return ["video.speech_rate_budget_schema"]


__all__ = [
    "compile_speech_rate_budget",
    "register_speech_rate_budget_schema_capabilities_once",
]
