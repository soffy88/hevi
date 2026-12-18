"""Provider queue gate (``qa.provider_queue_gate``).

Paid generation jobs fail in expensive ways: a queue that
runs more jobs than a provider allows, a retry that submits
a second paid job because the first one's outcome was never
checked, a cancellation that leaves a job running. This gate
judges the scheduling plan before anything is submitted.
Each provider declares a concurrency ceiling and the running
jobs must fit under it; queued jobs wait their turn. Every
job carries an idempotency key, unique across the plan, so a
resubmission is recognizable. A job whose outcome is unknown
-- submitted, then silence -- may only be retried after the
outcome has been verified with the provider; retrying blind
is how one shot gets billed twice. Cancelled jobs name what
they were when cancelled, and a running job cannot be marked
cancelled without a provider-side stop being declared. No
credential material belongs in a plan: a field that looks
like a key or secret fails the gate outright.

Clean-room restatement of the queue-scheduling method
measured in the upstream read-only checkout (see
``OPENDESIGN_TV_ATTRIBUTION.md``). No provider is contacted,
no key is read, and nothing is spent; this complements the
budget routing and cost ledger already in hevi.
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

JOB_STATES = ("queued", "running", "succeeded", "failed", "cancelled", "unknown")
_SECRET_HINTS = ("api_key", "apikey", "secret", "token", "password", "credential")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _contains_secret_field(value: Any) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            lowered = str(key).lower()
            if any(hint in lowered for hint in _SECRET_HINTS):
                return True
            if _contains_secret_field(item):
                return True
    elif isinstance(value, list):
        return any(_contains_secret_field(item) for item in value)
    return False


def check_provider_queue(plan: Any) -> dict[str, Any]:
    """Validate a queue plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "queue plan must be an object")
    if _contains_secret_field(plan):
        return fail(
            "credential_in_plan",
            "no key, token, or secret material belongs in a queue plan",
        )
    providers = plan.get("providers")
    if not isinstance(providers, list) or not providers:
        return fail("providers_missing", "at least one provider must be declared")
    seen_keys: set[str] = set()
    total_jobs = 0
    total_running = 0
    for provider in providers:
        if not isinstance(provider, dict):
            return fail("provider_not_object", "every provider must be an object")
        if not _non_empty(provider.get("id")):
            return fail("provider_id_missing", "every provider needs an id")
        ceiling = provider.get("max_concurrency")
        if not isinstance(ceiling, int) or isinstance(ceiling, bool) or ceiling < 1:
            return fail(
                "concurrency_ceiling_invalid",
                "each provider declares a positive concurrency ceiling",
            )
        jobs = provider.get("jobs") or []
        if not isinstance(jobs, list):
            return fail("jobs_not_list", "jobs must be a list")
        running = 0
        for job in jobs:
            if not isinstance(job, dict):
                return fail("job_not_object", "every job must be an object")
            if not _non_empty(job.get("id")):
                return fail("job_id_missing", "every job needs an id")
            key = job.get("idempotency_key")
            if not _non_empty(key):
                return fail(
                    "idempotency_key_missing",
                    "every job carries an idempotency key",
                )
            if key in seen_keys:
                return fail(
                    "idempotency_key_duplicate",
                    "idempotency keys are unique across the plan",
                )
            seen_keys.add(str(key))
            state = job.get("state")
            if state not in JOB_STATES:
                return fail("job_state_unknown", "job state must be a known state")
            attempts = job.get("attempts", 1)
            if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 1:
                return fail("attempts_invalid", "attempts counts from one")
            if state == "running":
                running += 1
            if (
                state == "unknown"
                and attempts > 1
                and job.get("outcome_verified_before_retry") is not True
            ):
                return fail(
                    "blind_retry",
                    "an unknown outcome is verified with the provider "
                    "before any retry, or one shot is billed twice",
                )
            if state == "cancelled":
                was = job.get("cancelled_from")
                if was not in ("queued", "running"):
                    return fail(
                        "cancel_origin_missing",
                        "a cancelled job names the state it was cancelled from",
                    )
                if was == "running" and job.get("provider_stop_declared") is not True:
                    return fail(
                        "cancel_without_stop",
                        "cancelling a running job declares the provider-side "
                        "stop, or the job keeps billing",
                    )
            total_jobs += 1
        if running > ceiling:
            return fail(
                "concurrency_exceeded",
                "running jobs fit under the provider ceiling; the rest queue",
            )
        total_running += running
    return {
        "verdict": "pass",
        "issues": issues,
        "provider_count": len(providers),
        "job_count": total_jobs,
        "running_count": total_running,
        "submitted_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_provider_queue(params.get("plan"))
    report_path = out_dir / "provider_queue_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_provider_queue_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.provider_queue_gate",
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
                "provider queue gate: per-provider concurrency "
                "ceilings with queued overflow, unique idempotency "
                "keys, unknown outcomes verified before retry so no "
                "shot is billed twice, cancellation origins with "
                "declared provider stops, no credential material "
                "in the plan."
            ),
        )
    )
    return ["qa.provider_queue_gate"]


__all__ = [
    "JOB_STATES",
    "check_provider_queue",
    "register_provider_queue_gate_capabilities_once",
]
