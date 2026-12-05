"""LiveStudio semantic route gate (``qa.livestudio_semantic_route_gate``).

Optional, default-off semantic matching: when no keyword
rule matches a line, a language model picks a rule by
description and returns a choice plus a confidence in
[0, 1]; only a choice at or above the threshold matches.
The route is fail-closed: disabled means no match, an
enabled route without a key refuses with ``model_key``,
and at most 4 decisions run at once. Unmatched lines are
recorded on a misses leaderboard ordered by hit count.
No key value is ever carried in a plan -- only a boolean
``has_key`` -- and a plan that smuggles a key string fails.

Clean-room restatement of the routing rules measured in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``). The gate drives the
routing logic with injected model answers; it calls no
model, spends nothing, and connects to no endpoint.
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

# Measured defaults from the upstream routing settings.
MEASURED_THRESHOLD = 0.8
MEASURED_TIMEOUT_MS = 2500
MEASURED_MAX_CONCURRENCY = 4
MEASURED_MISSES_LIMIT = 100
MEASURED_MAX_RULES = 254
MEASURED_MAX_TEXT_CHARS = 500

TIMEOUT_MIN_MS = 250
TIMEOUT_MAX_MS = 10000

_RULE_ID_RE = re.compile(r"^r[0-9]+$")

# Outcomes, as named upstream.
OUTCOMES: frozenset[str] = frozenset(
    {"matched", "no_match", "model_key", "model_busy", "model_error"}
)


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def decide_semantic(
    config: dict[str, Any],
    text: str,
    rules: list[dict[str, Any]],
    model_answer: dict[str, Any] | None,
    *,
    pending: int = 0,
) -> dict[str, Any]:
    """Route one line through the semantic matcher.

    ``config`` carries ``enabled`` (default False),
    ``threshold`` (default 0.8), ``timeout_ms`` (default
    2500), ``max_concurrency`` (default 4), and ``has_key``.
    ``model_answer`` is the injected model reply
    (``{"choice": <rule id or "ignore">, "confidence": <0-1>}``)
    or None when the model was not called. ``pending`` is the
    number of decisions already in flight. The returned dict
    always carries ``outcome`` and, for a miss, ``miss`` True.
    No network call happens here.
    """
    if not config.get("enabled", False):
        return {"outcome": "no_match", "miss": True}
    if not rules:
        return {"outcome": "no_match", "miss": True}
    if not config.get("has_key", False):
        return {"outcome": "model_key", "miss": False}
    if pending >= config.get("max_concurrency", MEASURED_MAX_CONCURRENCY):
        return {"outcome": "model_busy", "miss": False}
    if model_answer is None:
        return {"outcome": "model_error", "miss": False}
    choice = model_answer.get("choice")
    confidence = model_answer.get("confidence")
    rule_ids = {rule.get("id") for rule in rules}
    if (
        not isinstance(choice, str)
        or choice not in rule_ids | {"ignore"}
        or not _is_number(confidence)
        or not 0 <= confidence <= 1
    ):
        return {"outcome": "model_error", "miss": False}
    threshold = config.get("threshold", MEASURED_THRESHOLD)
    if choice == "ignore" or confidence < threshold:
        return {"outcome": "no_match", "miss": True, "confidence": confidence}
    return {
        "outcome": "matched",
        "miss": False,
        "id": choice,
        "confidence": confidence,
    }


def check_livestudio_semantic_route(plan: Any) -> dict[str, Any]:
    """Validate a semantic-route declaration and probe it.

    Verdicts are ``pass`` / ``fail`` only. The plan fails when
    it is not an object, when it carries a key value instead
    of a ``has_key`` boolean, when the threshold is outside
    (0, 1], when the timeout is outside 250-10000 ms, when
    the concurrency cap is below 1, when the misses
    leaderboard is not declared with a limit of at most 100
    ordered by hits, or when any step of the routing probe
    fails (disabled means no match, enabled without a key
    refuses, below-threshold means no match, at-threshold
    matches, a busy route refuses).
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
    if "key" in plan or "api_key" in plan:
        return fail(
            "key_in_plan_refused",
            "a plan must never carry a key value; only has_key is allowed",
        )
    threshold = plan.get("threshold", MEASURED_THRESHOLD)
    if not _is_number(threshold) or not 0 < threshold <= 1:
        return fail(
            "threshold_invalid",
            "threshold must be a number in (0, 1]",
        )
    timeout_ms = plan.get("timeout_ms", MEASURED_TIMEOUT_MS)
    if not _is_int(timeout_ms) or not TIMEOUT_MIN_MS <= timeout_ms <= TIMEOUT_MAX_MS:
        return fail(
            "timeout_invalid",
            "timeout_ms must be an integer in 250-10000",
        )
    max_concurrency = plan.get("max_concurrency", MEASURED_MAX_CONCURRENCY)
    if not _is_int(max_concurrency) or max_concurrency < 1:
        return fail(
            "concurrency_invalid",
            "max_concurrency must be an integer of at least 1",
        )
    misses = plan.get("misses_leaderboard")
    if not isinstance(misses, dict):
        return fail(
            "misses_leaderboard_missing",
            "a misses leaderboard must be declared",
        )
    limit = misses.get("limit", MEASURED_MISSES_LIMIT)
    if not _is_int(limit) or limit < 1 or limit > MEASURED_MISSES_LIMIT:
        return fail(
            "misses_limit_invalid",
            "misses leaderboard limit must be an integer in 1-100",
        )
    if misses.get("order_by") != "hits_desc":
        return fail(
            "misses_order_invalid",
            "misses leaderboard must order by hits descending",
        )
    if not isinstance(plan.get("enabled", False), bool):
        return fail("enabled_not_boolean", "enabled must be a boolean")
    config = {
        "enabled": plan.get("enabled", False),
        "threshold": threshold,
        "timeout_ms": timeout_ms,
        "max_concurrency": max_concurrency,
        "has_key": plan.get("has_key", False),
    }
    rules = [{"id": "r1", "description": "welcome reply"}]
    probe: list[tuple[str, dict[str, Any], str]] = [
        (
            "disabled_no_match",
            decide_semantic(
                {**config, "enabled": False},
                "hello",
                rules,
                {"choice": "r1", "confidence": 0.99},
            ),
            "no_match",
        ),
        (
            "no_key_refuses",
            decide_semantic(
                {**config, "enabled": True, "has_key": False},
                "hello",
                rules,
                {"choice": "r1", "confidence": 0.99},
            ),
            "model_key",
        ),
        (
            "below_threshold_no_match",
            decide_semantic(
                {**config, "enabled": True, "has_key": True},
                "hello",
                rules,
                {"choice": "r1", "confidence": 0.5},
            ),
            "no_match",
        ),
        (
            "at_threshold_matches",
            decide_semantic(
                {**config, "enabled": True, "has_key": True},
                "hello",
                rules,
                {"choice": "r1", "confidence": 0.8},
            ),
            "matched",
        ),
        (
            "busy_refuses",
            decide_semantic(
                {**config, "enabled": True, "has_key": True},
                "hello",
                rules,
                {"choice": "r1", "confidence": 0.99},
                pending=4,
            ),
            "model_busy",
        ),
    ]
    for label, result, want in probe:
        if result.get("outcome") != want:
            return fail(
                label,
                f"probe {label}: got {result.get('outcome')!r}, want {want!r}",
            )
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_livestudio_semantic_route(params.get("plan"))
    report_path = out_dir / "livestudio_semantic_route_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_livestudio_semantic_route_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.livestudio_semantic_route_gate",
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
                "livestudio semantic route gate: default off, "
                "threshold in (0, 1], timeout 250-10000 ms, "
                "concurrency cap, no key means model_key refusal, "
                "misses leaderboard by hits."
            ),
        )
    )
    return ["qa.livestudio_semantic_route_gate"]


__all__ = [
    "MEASURED_MAX_CONCURRENCY",
    "MEASURED_MAX_RULES",
    "MEASURED_MAX_TEXT_CHARS",
    "MEASURED_MISSES_LIMIT",
    "MEASURED_THRESHOLD",
    "MEASURED_TIMEOUT_MS",
    "OUTCOMES",
    "TIMEOUT_MAX_MS",
    "TIMEOUT_MIN_MS",
    "check_livestudio_semantic_route",
    "decide_semantic",
    "register_livestudio_semantic_route_gate_capabilities_once",
]
