"""KV-to-video budget routing schema (``video.kv_budget_route_schema``).

Fake-level contract for one budget routing plan: the
declared routes A/B/C, the selected route, the fallback
route, the cost basis, and the budget cap. The contract
certifies the shape of the plan only: it does not judge
whether the selected route is cheapest, whether the
route fits the budget, or whether a paid route is
justified. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the routing contract found in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.kv_budget_route_gate import (
    COST_BASIS,
    EVIDENCE_LABELS,
    MODEL_TIERS,
    ROUTES,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def compile_kv_budget_route(plan: Any) -> dict[str, Any]:
    """Compile one budget routing contract.

    ``plan`` carries ``routes`` (a non-empty list of
    route objects with a route letter, a non-negative
    estimated cost per accepted video, a model tier, and
    an evidence label), ``selected_route`` (one of the
    declared letters), ``fallback_route`` (one of the
    declared letters), ``cost_basis`` of
    per_accepted_video, and ``budget_cap`` (a number or
    null). Raises :class:`CapabilityError` on any shape
    violation. The returned contract records that
    nothing was executed here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("kv budget route plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("plan claims are refused here; this contract builds nothing")
    routes = plan.get("routes")
    if not isinstance(routes, list) or not routes:
        raise CapabilityError("at least one route must be declared")
    letters: set[str] = set()
    for route in routes:
        if not isinstance(route, dict):
            raise CapabilityError("every route must be an object")
        letter = route.get("route")
        if letter not in ROUTES:
            raise CapabilityError("route must be one of A, B, C")
        if letter in letters:
            raise CapabilityError(f"route {letter} is declared more than once")
        letters.add(letter)
        cost = route.get("estimated_cost_per_accepted_video")
        if not _is_number(cost) or cost < 0:
            raise CapabilityError(
                f"route {letter} needs a non-negative estimated_cost_per_accepted_video"
            )
        if route.get("model_tier") not in MODEL_TIERS:
            raise CapabilityError(f"route {letter} model_tier must be free or paid")
        if route.get("evidence_label") not in EVIDENCE_LABELS:
            raise CapabilityError(f"route {letter} evidence_label is unknown")
    if plan.get("selected_route") not in letters:
        raise CapabilityError("selected_route must be one of the declared routes")
    if plan.get("fallback_route") not in letters:
        raise CapabilityError("fallback_route must be one of the declared routes")
    if plan.get("cost_basis") != COST_BASIS:
        raise CapabilityError("cost_basis must be per_accepted_video")
    cap = plan.get("budget_cap")
    if cap is not None and (not _is_number(cap) or cap < 0):
        raise CapabilityError("budget_cap must be a non-negative number or null")
    return {
        "contract": "kv-budget-route-v1",
        "routes": sorted(letters),
        "selected_route": plan.get("selected_route"),
        "fallback_route": plan.get("fallback_route"),
        "cost_basis": COST_BASIS,
        "budget_cap": cap,
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_kv_budget_route(params.get("plan"))
    contract_path = out_dir / "kv_budget_route_contract.json"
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


def register_kv_budget_route_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.kv_budget_route_schema",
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
                "kv-to-video budget route schema: contract-only shape of "
                "an A/B/C routing plan with selected and fallback routes, "
                "per-accepted-video cost basis, and budget cap; "
                "executed_here false."
            ),
        )
    )
    return ["video.kv_budget_route_schema"]


__all__ = [
    "compile_kv_budget_route",
    "register_kv_budget_route_schema_capabilities_once",
]
