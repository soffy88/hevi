"""Latency and VRAM budget gate (``qa.latency_vram_budget_gate``).

Discipline for one realtime pipeline budget record: every
stage (VAD, ASR, LLM, TTS, video, upscale) declares a latency
budget and a measured value with its measurement source and
the hardware it was measured on; upstream author-reported
numbers never serve as the threshold basis; stage budgets fit
inside the total budget; anything measured over budget is
refused or explicitly downgraded, never silently shipped;
the VRAM budget carries its measured peak the same way.

Clean-room restatement; see ``LOCAVATAR_ATTRIBUTION.md``.
The gate judges budget records; it benchmarks nothing.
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

STAGES = frozenset({"vad", "asr", "llm", "tts", "video", "upscale"})
MEASUREMENT_SOURCES = frozenset({"measured_here", "vendor_doc", "independent_benchmark"})
OVER_BUDGET_ACTIONS = frozenset({"refuse", "downgrade"})
SECRET_FIELDS = frozenset({"api_key", "apikey", "secret", "token", "password"})


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_latency_vram_budget(record: Any) -> dict[str, Any]:
    """Validate one latency and VRAM budget record."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append({"code": code, "detail": detail})
        return {"verdict": "fail", "ok": False, "issues": issues, "executed_here": False}

    if not isinstance(record, dict):
        return fail("record_not_object", "the budget record must be an object")
    if record.get("executed_here") is True:
        return fail("record_claims_execution", "this gate judges records; it benchmarks nothing")
    for field in SECRET_FIELDS:
        if field in record:
            return fail("secret_in_record", "keys and secrets never enter a budget record")
    hardware = record.get("hardware")
    if not isinstance(hardware, str) or not hardware:
        return fail("hardware_undeclared", "the measurement hardware is declared")
    measured_on = record.get("measured_on")
    if not isinstance(measured_on, str) or not measured_on:
        return fail("measured_on_missing", "the measurement date is recorded")
    stages = record.get("stages")
    if not isinstance(stages, dict) or set(stages) != STAGES:
        return fail(
            "stages_incomplete",
            "vad, asr, llm, tts, video, and upscale stages are all budgeted",
        )
    budget_sum = 0.0
    measured_sum = 0.0
    over_budget = False
    for name in sorted(STAGES):
        stage = stages[name]
        if not isinstance(stage, dict):
            return fail("stage_not_object", "every stage budget is an object")
        if stage.get("source") == "upstream_author_report":
            return fail(
                "author_numbers_as_threshold",
                "upstream author-reported numbers never serve as the threshold basis",
            )
        if stage.get("source") not in MEASUREMENT_SOURCES:
            return fail("stage_source_undeclared", "every stage declares its measurement source")
        budget = stage.get("budget_ms")
        measured = stage.get("measured_ms")
        if not _is_number(budget) or budget <= 0 or not _is_number(measured) or measured < 0:
            return fail("stage_numbers_invalid", "stage budget and measured values are numbers")
        budget_sum += budget
        measured_sum += measured
        if measured > budget:
            over_budget = True
    total_budget = record.get("total_budget_ms")
    if not _is_number(total_budget) or total_budget <= 0:
        return fail("total_budget_missing", "the total latency budget is a positive number")
    if budget_sum > total_budget:
        return fail("stage_budgets_exceed_total", "stage budgets fit inside the total budget")
    if measured_sum > total_budget:
        over_budget = True
    vram = record.get("vram")
    if not isinstance(vram, dict):
        return fail("vram_missing", "the VRAM budget is recorded")
    if vram.get("source") == "upstream_author_report":
        return fail(
            "author_numbers_as_threshold",
            "upstream author-reported numbers never serve as the threshold basis",
        )
    if vram.get("source") not in MEASUREMENT_SOURCES:
        return fail("vram_source_undeclared", "the VRAM peak declares its measurement source")
    vram_budget = vram.get("budget_gib")
    vram_peak = vram.get("peak_measured_gib")
    if (
        not _is_number(vram_budget)
        or vram_budget <= 0
        or not _is_number(vram_peak)
        or vram_peak < 0
    ):
        return fail("vram_numbers_invalid", "VRAM budget and measured peak are numbers")
    if vram_peak > vram_budget:
        over_budget = True
    if over_budget and record.get("over_budget_action") not in OVER_BUDGET_ACTIONS:
        return fail(
            "over_budget_unhandled",
            "anything over budget is refused or explicitly downgraded",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_latency_vram_budget(params.get("record"))
    report_path = out_dir / "latency_vram_budget_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_latency_vram_budget_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.latency_vram_budget_gate",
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
                "Latency and VRAM budget gate: every stage "
                "budgeted with measured value, source, and "
                "hardware; author-reported numbers never the "
                "threshold basis; stage budgets fit the total; "
                "over-budget refused or downgraded."
            ),
        )
    )
    return ["qa.latency_vram_budget_gate"]


__all__ = [
    "MEASUREMENT_SOURCES",
    "OVER_BUDGET_ACTIONS",
    "SECRET_FIELDS",
    "STAGES",
    "check_latency_vram_budget",
    "register_latency_vram_budget_gate_capabilities_once",
]
