"""KV-to-video budget routing gate (``qa.kv_budget_route_gate``).

One approved Key Visual and one commercial brief are routed
through a production path by budget and by what the creator
can actually access. Three routes exist: A, the minimal-budget
default (short controllable shots, no forced character sheets);
B, the controlled-reference workflow (smallest useful identity
set, reference-conditioned multi-shot generation); C, the
single-pass long-form path (one KV, one continuous time axis,
native audio). The route is chosen by expected cost per
accepted video, never by a single generation price and never
by a model's advertised maximum duration. When the budget is
unknown the plan is budget-sensitive and route A is the only
selection. A selected route whose expected cost exceeds the
cap is refused, and a selected route that costs more than its
fallback must carry a written justification. A selected route
that depends on paid cloud models must state why the free
route cannot do the job: hevi is free-route-first, and the
upstream paid model names are never adopted as defaults.

Evidence labels stay separate: documented capability,
creator-observed outcome, independently tested result. A plan
that claims an independently tested result without a
reference is refused.

Clean-room restatement of the routing method measured in
the upstream read-only checkout (see
``KV_TO_VIDEO_DIRECTOR_ATTRIBUTION.md``). This gate judges
the shape and the routing decision of a plan declaration
only; it calls no model, spends nothing, and generates no
video.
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

# The three routes, cheapest default first.
ROUTE_A = "A"
ROUTE_B = "B"
ROUTE_C = "C"
ROUTES: tuple[str, ...] = (ROUTE_A, ROUTE_B, ROUTE_C)

ROUTE_NAMES = {
    ROUTE_A: "minimal_budget",
    ROUTE_B: "controlled_reference",
    ROUTE_C: "long_form_single_pass",
}

# Cost is always compared per accepted video, never per raw
# generation and never by advertised maximum duration.
COST_BASIS = "per_accepted_video"

# The three evidence labels, kept separate. A preview or an
# anecdotal demo is never a benchmark.
EVIDENCE_LABELS = frozenset(
    {
        "documented_capability",
        "creator_observed",
        "independently_tested",
    }
)

MODEL_TIERS = frozenset({"free", "paid"})


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_kv_budget_route(plan: Any) -> dict[str, Any]:
    """Validate a KV-to-video budget routing plan.

    Verdicts are ``pass`` / ``fail`` only. The plan fails
    when it is not an object, when no routes are declared,
    when a route letter is unknown or repeated, when a
    route lacks a non-negative cost per accepted video, a
    model tier, or a known evidence label, when an
    independently tested claim carries no reference, when
    route C is declared without verified access, when the
    selected route is not declared, when the cost basis is
    not per accepted video, when an unknown budget selects
    anything but route A, when the selected route costs
    more than the budget cap, when a selected route that
    costs more than its fallback carries no justification,
    or when a selected paid route does not state why the
    free route cannot do the job.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(plan, dict):
        return fail("plan_not_object", "plan must be a JSON object")
    routes = plan.get("routes")
    if not isinstance(routes, list) or not routes:
        return fail("routes_missing", "at least one route must be declared")
    by_letter: dict[str, dict[str, Any]] = {}
    for route in routes:
        if not isinstance(route, dict):
            return fail("route_not_object", "every route must be an object")
        letter = route.get("route")
        if letter not in ROUTES:
            return fail(
                "route_unknown",
                f"route must be one of A, B, C, got {letter!r}",
            )
        if letter in by_letter:
            return fail(
                "route_duplicated",
                f"route {letter} is declared more than once",
            )
        by_letter[letter] = route
        cost = route.get("estimated_cost_per_accepted_video")
        if not _is_number(cost) or cost < 0:
            return fail(
                "route_cost_missing",
                f"route {letter} needs a non-negative estimated_cost_per_accepted_video",
            )
        if route.get("model_tier") not in MODEL_TIERS:
            return fail(
                "route_model_tier_unknown",
                f"route {letter} model_tier must be free or paid",
            )
        label = route.get("evidence_label")
        if label not in EVIDENCE_LABELS:
            return fail(
                "route_evidence_label_unknown",
                f"route {letter} evidence_label must be documented_capability, "
                "creator_observed, or independently_tested",
            )
        if label == "independently_tested" and not _non_empty_str(route.get("evidence_ref")):
            return fail(
                "tested_claim_without_reference",
                f"route {letter} claims an independently tested result without an evidence_ref",
            )
        if letter == ROUTE_C and route.get("access_verified") is not True:
            return fail(
                "route_c_access_unverified",
                "route C requires access_verified true: endpoint, pricing, "
                "duration, and input limits must be checked before execution",
            )
    selected = plan.get("selected_route")
    if selected not in by_letter:
        return fail(
            "selected_route_undeclared",
            "selected_route must be one of the declared routes",
        )
    if plan.get("cost_basis") != COST_BASIS:
        return fail(
            "cost_basis_not_per_accepted_video",
            "cost_basis must be per_accepted_video: compare expected cost "
            "per accepted video, not per raw generation or max duration",
        )
    cap = plan.get("budget_cap")
    if cap is None:
        if selected != ROUTE_A:
            return fail(
                "unknown_budget_must_default_to_a",
                "with no budget cap the plan is budget-sensitive and route A is the only selection",
            )
    else:
        if not _is_number(cap) or cap < 0:
            return fail(
                "budget_cap_invalid",
                "budget_cap must be a non-negative number or null",
            )
        if by_letter[selected]["estimated_cost_per_accepted_video"] > cap:
            return fail(
                "route_over_budget",
                f"selected route {selected} costs more than the budget cap; "
                "refuse the expensive route and present a cheaper fallback",
            )
    fallback = plan.get("fallback_route")
    if fallback not in by_letter:
        return fail(
            "fallback_route_undeclared",
            "fallback_route must be one of the declared routes",
        )
    if fallback == selected:
        return fail(
            "fallback_same_as_selected",
            "fallback_route must differ from selected_route",
        )
    selected_cost = by_letter[selected]["estimated_cost_per_accepted_video"]
    fallback_cost = by_letter[fallback]["estimated_cost_per_accepted_video"]
    if selected_cost > fallback_cost and not _non_empty_str(plan.get("cheap_first_justification")):
        return fail(
            "cheap_first_unjustified",
            f"selected route {selected} costs more than fallback {fallback}; "
            "a cheap-first justification is required",
        )
    if by_letter[selected].get("model_tier") == "paid" and not _non_empty_str(
        plan.get("free_route_unavailable")
    ):
        return fail(
            "paid_route_without_reason",
            f"selected route {selected} depends on paid cloud models; state "
            "why the free route cannot do the job",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_kv_budget_route(params.get("plan"))
    report_path = out_dir / "kv_budget_route_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_kv_budget_route_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.kv_budget_route_gate",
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
                "kv-to-video budget route gate: routes A/B/C by expected "
                "cost per accepted video, unknown budget defaults to A, "
                "over-cap routes refused, costlier-than-fallback selections "
                "need a cheap-first justification, paid selections need a "
                "free-route-unavailable reason."
            ),
        )
    )
    return ["qa.kv_budget_route_gate"]


__all__ = [
    "COST_BASIS",
    "EVIDENCE_LABELS",
    "MODEL_TIERS",
    "ROUTES",
    "ROUTE_A",
    "ROUTE_B",
    "ROUTE_C",
    "ROUTE_NAMES",
    "check_kv_budget_route",
    "register_kv_budget_route_gate_capabilities_once",
]
