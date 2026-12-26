"""Danmaku command routing isolation gate.

Clean-room method only; see ``CYBER_XIAOYA_INC_ATTRIBUTION.md``.
Audience commands travel a two-layer path apart from conversation:
local alias matching at zero token cost, a prefilter, then an
isolated compiler with no chat history and structured output only.
Commands never enter conversation memory. Automatic firing needs
explicit owner approval; without it the gate refuses auto mode.
The gate judges records only and executes nothing.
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

MODES: frozenset[str] = frozenset({"off", "confirm", "auto"})
OUTCOMES: frozenset[str] = frozenset({"fire", "none", "deny"})
MAX_CONFIRMATION_TTL_S = 180

_SECRET_KEYS = frozenset(
    {"api_key", "apikey", "secret", "token", "password", "cookie", "authorization"}
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _contains_secret(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in _SECRET_KEYS or _contains_secret(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_secret(item) for item in value)
    return False


def check_danmaku_command_routing_isolation(claim: Any) -> dict[str, Any]:
    """Validate isolated two-layer routing from danmaku to commands."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(claim, dict):
        return fail("claim_not_object", "command routing claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "secrets and cookies never enter the record")

    mode = claim.get("mode")
    if mode not in MODES:
        return fail("mode_unknown", "mode must be off, confirm, or auto")
    if mode == "auto" and claim.get("auto_approved_by_owner") is not True:
        return fail(
            "auto_not_approved",
            "auto firing requires explicit owner approval and is refused by default",
        )

    ttl = claim.get("confirmation_ttl_s")
    if not isinstance(ttl, (int, float)) or isinstance(ttl, bool):
        return fail("confirmation_ttl_missing", "confirmation expiry must be declared")
    if ttl <= 0 or ttl > MAX_CONFIRMATION_TTL_S:
        return fail("confirmation_ttl_invalid", "confirmation must expire within 180 seconds")

    t0 = claim.get("t0_local_alias")
    if not isinstance(t0, dict):
        return fail("t0_missing", "the local alias layer must be declared")
    if t0.get("enabled") is not True:
        return fail("t0_disabled", "local alias matching must be enabled")
    if t0.get("token_cost") != 0:
        return fail("t0_not_zero_token", "local alias matching must cost zero tokens")
    aliases = t0.get("aliases")
    if not isinstance(aliases, dict) or not aliases:
        return fail("aliases_missing", "local command aliases must be declared")
    if any(not isinstance(k, str) or not k.strip() for k in aliases):
        return fail("alias_invalid", "local command aliases must be non-empty names")
    if any(not isinstance(v, str) or not v.strip() for v in aliases.values()):
        return fail("alias_target_invalid", "local aliases must name a command")

    if claim.get("prefilter_enabled") is not True:
        return fail("prefilter_disabled", "a prefilter must sit between alias and compiler")

    compiler = claim.get("compiler")
    if not isinstance(compiler, dict):
        return fail("compiler_missing", "the isolated command compiler must be declared")
    if compiler.get("isolated_from_chat") is not True:
        return fail("compiler_not_isolated", "the compiler must be isolated from chat")
    if compiler.get("history_included") is not False:
        return fail("compiler_history_included", "the compiler must receive no chat history")
    if compiler.get("output_format") != "structured_json":
        return fail("compiler_output_unstructured", "compiler output must be structured JSON")
    allowlist = compiler.get("slot_allowlist")
    if not isinstance(allowlist, list) or not allowlist:
        return fail("slot_allowlist_missing", "compiler slots need an explicit allowlist")
    if len(set(allowlist)) != len(allowlist) or any(
        not isinstance(slot, str) or not slot.strip() for slot in allowlist
    ):
        return fail("slot_allowlist_invalid", "compiler slot allowlist entries must be unique")
    if compiler.get("redline_refusal") is not True:
        return fail("redline_refusal_missing", "the compiler must refuse redline commands")

    isolation = claim.get("isolation")
    if not isinstance(isolation, dict):
        return fail("isolation_missing", "command and conversation isolation must be declared")
    if isolation.get("commands_enter_conversation_memory") is not False:
        return fail(
            "commands_enter_memory",
            "commands must never enter conversation memory",
        )
    if isolation.get("shares_chat_llm_context") is not False:
        return fail("shared_chat_context", "command routing must not share chat LLM context")
    if isolation.get("separate_cache") is not True:
        return fail("cache_not_separate", "command routing needs a cache apart from chat")

    decisions = claim.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        return fail("decisions_missing", "routing decisions are required")
    allowed_slots = set(allowlist)
    fired = 0
    for index, decision in enumerate(decisions):
        if not isinstance(decision, dict):
            return fail("decision_not_object", f"decision {index} must be an object")
        outcome = decision.get("outcome")
        if outcome not in OUTCOMES:
            return fail("outcome_unknown", f"decision {index} outcome must be fire, none, or deny")
        if decision.get("layer") not in {"t0", "t2"}:
            return fail("decision_layer_unknown", f"decision {index} layer must be t0 or t2")
        slots = decision.get("slots", {})
        if not isinstance(slots, dict):
            return fail("decision_slots_invalid", f"decision {index} slots must be an object")
        if not set(slots) <= allowed_slots:
            return fail(
                "slot_not_allowlisted",
                f"decision {index} uses a slot outside the allowlist",
            )
        if decision.get("entered_conversation_memory") is not False:
            return fail(
                "decision_entered_memory",
                f"decision {index} must not enter conversation memory",
            )
        executed = decision.get("executed")
        if outcome != "fire" and executed is not False:
            return fail("non_fire_executed", f"decision {index} none/deny must not execute")
        if outcome == "fire":
            fired += 1
            if mode == "off":
                return fail("fire_while_off", f"decision {index} cannot fire while mode is off")
            if executed is not True:
                return fail("fire_not_executed", f"decision {index} fire must record execution")
            if mode == "confirm":
                if decision.get("confirmation_status") != "confirmed":
                    return fail(
                        "fire_unconfirmed",
                        f"decision {index} needs confirmation in confirm mode",
                    )
                age = decision.get("confirmation_age_s")
                if not isinstance(age, (int, float)) or isinstance(age, bool):
                    return fail(
                        "confirmation_age_missing",
                        f"decision {index} confirmation age is required",
                    )
                if age < 0 or age > ttl:
                    return fail(
                        "confirmation_expired",
                        f"decision {index} confirmation has expired",
                    )

    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "mode": mode,
        "decisions_checked": len(decisions),
        "commands_fired": fired,
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_danmaku_command_routing_isolation(params.get("claim"))
    report_path = out_dir / "danmaku_command_routing_isolation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_danmaku_command_routing_isolation_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.danmaku_command_routing_isolation_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {"claim": {"type": "object"}},
                "required": ["claim"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "Danmaku command routing isolation gate: zero-token local aliases, "
                "prefilter, history-free structured compiler with slot allowlist, "
                "fire/none/deny, confirmation expiry, auto only with owner approval, "
                "commands never in conversation memory."
            ),
        )
    )
    return ["qa.danmaku_command_routing_isolation_gate"]


__all__ = [
    "MAX_CONFIRMATION_TTL_S",
    "MODES",
    "OUTCOMES",
    "check_danmaku_command_routing_isolation",
    "register_danmaku_command_routing_isolation_gate_capabilities_once",
]
