"""Photo reverse-prompt schema.

Capability ``video.ugc_photo_reverse_schema``.
Fake-level contract for one photo reverse-prompt
record: the word count, the identity detail count,
and the de-identification declaration. The contract
certifies the shape of the record only: it does not
read a photo, count words in a real prompt, or judge
resemblance. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the reverse-prompt contract
found in the upstream read-only checkout (see
``MUSE_UGC_ATTRIBUTION.md``).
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


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compile_ugc_photo_reverse(plan: Any) -> dict[str, Any]:
    """Compile one photo reverse-prompt contract.

    ``plan`` carries ``prompt_word_count`` (integer),
    ``prompt_language``, ``identity_details`` (a
    non-empty list), and ``deidentified``. Raises
    :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was
    executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("ugc photo reverse plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    words = plan.get("prompt_word_count")
    if not _is_number(words) or int(words) != words:
        raise CapabilityError("prompt_word_count must be an integer")
    if plan.get("prompt_language") != "en":
        raise CapabilityError("the reverse prompt is written in English")
    details = plan.get("identity_details")
    if not isinstance(details, list) or not details:
        raise CapabilityError("the visible identity details must be listed")
    if plan.get("deidentified") is not True:
        raise CapabilityError("de-identification must be declared explicitly")
    return {
        "contract": "ugc-photo-reverse-v1",
        "prompt_word_count": words,
        "identity_detail_count": len(details),
        "deidentified": True,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_ugc_photo_reverse(params.get("plan"))
    contract_path = out_dir / "ugc_photo_reverse_contract.json"
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(contract_path),
        qa={
            "report_json": str(contract_path),
            "contract": contract["contract"],
            "executed_here": False,
        },
    )


def register_ugc_photo_reverse_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.ugc_photo_reverse_schema",
            kind="video",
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
            layer="obase",
            description=(
                "photo reverse-prompt schema: contract-only shape of a "
                "reverse record with word count, identity detail "
                "count, and de-identification declaration; "
                "executed_here false."
            ),
        )
    )
    return ["video.ugc_photo_reverse_schema"]


__all__ = [
    "compile_ugc_photo_reverse",
    "register_ugc_photo_reverse_schema_capabilities_once",
]
