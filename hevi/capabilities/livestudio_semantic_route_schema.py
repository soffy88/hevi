"""LiveStudio semantic route schema (``video.livestudio_semantic_route_schema``).

Fake-level contract for one semantic routing request: the
viewer line (1-500 characters), the candidate rules (at
most 254, unique ids of the form ``r[0-9]+``), the routing
settings (threshold in (0, 1], timeout 250-10000 ms,
concurrency cap), and the answer shape (a choice plus a
confidence in [0, 1]). The contract certifies the shape of
the plan only. It calls no model, spends nothing, and
connects to no endpoint: every compiled contract declares
``executed_here: false`` and ``output_file: None``. No key
value is ever carried in a plan -- only ``has_key``.

Clean-room restatement of the routing rules found in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.livestudio_semantic_route_gate import (
    MEASURED_MAX_CONCURRENCY,
    MEASURED_MAX_RULES,
    MEASURED_MAX_TEXT_CHARS,
    MEASURED_THRESHOLD,
    MEASURED_TIMEOUT_MS,
    TIMEOUT_MAX_MS,
    TIMEOUT_MIN_MS,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False

_RULE_ID_RE = re.compile(r"^r[0-9]+$")


def compile_livestudio_semantic_route(plan: Any) -> dict[str, Any]:
    """Compile one semantic-route request contract.

    ``plan`` carries ``text`` (1-500 characters), ``rules``
    (at most 254, each with a unique id matching ``r[0-9]+``
    and a description), ``threshold`` (default 0.8),
    ``timeout_ms`` (default 2500), ``max_concurrency``
    (default 4), and ``has_key`` (boolean only; a key value
    is refused). Raises :class:`CapabilityError` on any shape
    violation. The returned contract records that nothing
    was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("livestudio semantic route plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("route claims are refused here; this contract calls no model")
    if "key" in plan or "api_key" in plan:
        raise CapabilityError("a plan must never carry a key value; only has_key is allowed")
    text = plan.get("text")
    if not isinstance(text, str) or not text.strip():
        raise CapabilityError("text must be a non-empty string")
    if len(text) > MEASURED_MAX_TEXT_CHARS:
        raise CapabilityError("text must be at most 500 characters")
    rules = plan.get("rules")
    if not isinstance(rules, list) or not rules:
        raise CapabilityError("rules must be a non-empty list")
    if len(rules) > MEASURED_MAX_RULES:
        raise CapabilityError("at most 254 candidate rules")
    seen: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict):
            raise CapabilityError("every rule must be an object")
        rule_id = rule.get("id")
        if not isinstance(rule_id, str) or not _RULE_ID_RE.match(rule_id):
            raise CapabilityError("every rule id must match r[0-9]+")
        if rule_id in seen:
            raise CapabilityError(f"duplicate rule id {rule_id!r}")
        seen.add(rule_id)
        if not isinstance(rule.get("description"), str) or not rule["description"]:
            raise CapabilityError("every rule needs a non-empty description")
    threshold = plan.get("threshold", MEASURED_THRESHOLD)
    if (
        not isinstance(threshold, (int, float))
        or isinstance(threshold, bool)
        or not 0 < threshold <= 1
    ):
        raise CapabilityError("threshold must be a number in (0, 1]")
    timeout_ms = plan.get("timeout_ms", MEASURED_TIMEOUT_MS)
    if (
        not isinstance(timeout_ms, int)
        or isinstance(timeout_ms, bool)
        or not TIMEOUT_MIN_MS <= timeout_ms <= TIMEOUT_MAX_MS
    ):
        raise CapabilityError("timeout_ms must be an integer in 250-10000")
    max_concurrency = plan.get("max_concurrency", MEASURED_MAX_CONCURRENCY)
    if (
        not isinstance(max_concurrency, int)
        or isinstance(max_concurrency, bool)
        or max_concurrency < 1
    ):
        raise CapabilityError("max_concurrency must be an integer of at least 1")
    return {
        "contract": "livestudio-semantic-route",
        "text_chars": len(text),
        "rule_count": len(rules),
        "rule_ids": sorted(seen),
        "threshold": threshold,
        "timeout_ms": timeout_ms,
        "max_concurrency": max_concurrency,
        "has_key": bool(plan.get("has_key", False)),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_livestudio_semantic_route(params.get("plan"))
    contract_path = out_dir / "livestudio_semantic_route_contract.json"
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


def register_livestudio_semantic_route_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.livestudio_semantic_route_schema",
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
                "livestudio semantic route schema: contract-only "
                "routing request, text 1-500 chars, at most 254 "
                "rules with r[0-9]+ ids, threshold and timeout, "
                "has_key only; executed_here false."
            ),
        )
    )
    return ["video.livestudio_semantic_route_schema"]


__all__ = [
    "compile_livestudio_semantic_route",
    "register_livestudio_semantic_route_schema_capabilities_once",
]
