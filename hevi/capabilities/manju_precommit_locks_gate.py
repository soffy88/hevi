"""Manju precommit locks gate (``qa.manju_precommit_locks_gate``).

Before any writing starts, the user locks the job one
item at a time: source, generation route, aspect,
delivery form, asset board format, scene stationing
plan, and style. A multi-segment job also locks the
segment seam. Every lock is recorded in a lock ledger
with the value, a source of ``user``, the user's own
words as evidence, and a timestamp. A lock filled in
by a default, by the agent, by inference, or by a
preset is not a lock at all: the check fails. A
shortcut pack that locks several items with one word
is refused outright, and the style lock freezes once
chosen. The paid cloud model line from the upstream
method is refused here: hevi runs the free route, so
a route naming a paid cloud model fails the gate and
the budget gate decides the free route instead. When
the ledger fails, no contract table is built and no
later stage starts.

Clean-room restatement of the precommit lock method
measured in the upstream read-only checkout (see
``MANJU_LAOLI_ATTRIBUTION.md``). This gate judges the
shape and the discipline of a ledger. It renders no
video, calls no model, and spends nothing.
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

# The seven locks every job carries. A multi-segment job
# adds the seam lock D.
REQUIRED_LOCKS = (
    "source",
    "route",
    "aspect",
    "delivery",
    "board_format",
    "scene_plan",
    "style",
)
MULTI_SEGMENT_LOCK = "seam"

# Route values the free-route gate refuses: paid cloud
# model lines. The route lock names the hevi route, not
# a paid model.
PAID_ROUTE_WORDS = frozenset(
    {"seedance", "sora", "veo", "kling", "runway", "pika", "luma", "hailuo"}
)

# Sources that prove the value was not chosen by the
# user. Anything else that is not exactly "user" also
# fails: only the user's own choice counts.
BAD_SOURCES = frozenset({"default", "agent", "infer", "inferred", "preset", "auto", "assume"})

# Evidence phrases that prove the value was guessed or
# filled in without asking.
FORBIDDEN_EVIDENCE = (
    "go with the default",
    "use the default",
    "decided by itself",
    "not asked",
    "guessed",
    "assumed",
)

# Marks that prove the evidence is the user's own words
# or an explicit choice on a card.
EVIDENCE_MARKS = (
    "user's own words",
    "user chose",
    "user confirmed",
    "user specified",
    "user replied",
    "checked on the card",
)

# Lock names the ledger may use, including the seam lock
# for multi-segment jobs.
LOCK_NAMES = frozenset((*REQUIRED_LOCKS, MULTI_SEGMENT_LOCK))

_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def check_manju_precommit_locks(ledger: Any) -> dict[str, Any]:
    """Validate a precommit lock ledger.

    Verdicts are ``pass`` / ``fail`` only. The ledger
    fails when it is not an object, misses a required
    lock, repeats a lock, carries a lock whose source
    is not the user, lacks user evidence or a timestamp,
    smuggles a shortcut pack, leaves the style lock
    unfrozen, or names a paid cloud route.
    """
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    if not isinstance(ledger, dict):
        return fail("ledger_not_object", "ledger must be a JSON object")
    if ledger.get("shortcut_pack"):
        return fail(
            "shortcut_pack_refused",
            "one word may not lock several items; every lock is chosen one at a time",
        )
    locks = ledger.get("locks")
    if not isinstance(locks, list) or not locks:
        return fail("locks_missing", "at least one lock must be recorded")
    multi_segment = ledger.get("multi_segment") is True
    needed = list(REQUIRED_LOCKS)
    if multi_segment:
        needed.append(MULTI_SEGMENT_LOCK)
    seen: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(locks):
        if not isinstance(row, dict):
            return fail("lock_not_object", f"lock {index} must be an object")
        name = row.get("name")
        if name not in LOCK_NAMES:
            return fail(
                "lock_name_unknown",
                f"lock {index} name must be one of {sorted(LOCK_NAMES)}",
            )
        if name in seen:
            return fail(
                "lock_duplicate",
                f"lock {name} appears twice; a later row must not silently overwrite it",
            )
        seen[name] = row
        if not _non_empty(row.get("value")):
            return fail(
                "lock_value_missing",
                f"lock {name} needs a chosen value",
            )
        src = row.get("src")
        if src != "user":
            return fail(
                "lock_src_not_user",
                f"lock {name} source must be user, got {src!r}; a "
                "default, agent choice, inference, or preset is "
                "not a lock",
            )
        evidence = row.get("evidence")
        if not _non_empty(evidence):
            return fail(
                "lock_evidence_missing",
                f"lock {name} needs the user's own words as evidence",
            )
        lowered = str(evidence).lower()
        if any(mark in lowered for mark in FORBIDDEN_EVIDENCE):
            return fail(
                "lock_evidence_forbidden",
                f"lock {name} evidence shows the value was filled in without asking",
            )
        if not any(mark in lowered for mark in EVIDENCE_MARKS):
            return fail(
                "lock_evidence_unproven",
                f"lock {name} evidence must quote the user or name an explicit choice on a card",
            )
        timestamp = row.get("ts")
        if not isinstance(timestamp, str) or not _TIMESTAMP_RE.match(timestamp):
            return fail(
                "lock_timestamp_missing",
                f"lock {name} needs a timestamp like YYYY-MM-DDTHH:MM",
            )
    for name in needed:
        if name not in seen:
            return fail(
                "lock_missing",
                f"required lock {name} is not in the ledger",
            )
    route = seen["route"].get("value")
    if isinstance(route, str) and any(word in route.lower() for word in PAID_ROUTE_WORDS):
        return fail(
            "paid_route_refused",
            "the route lock names a paid cloud model; hevi runs the free route",
        )
    if ledger.get("style_frozen") is not True:
        return fail(
            "style_not_frozen",
            "the style lock freezes once chosen; style_frozen must be true",
        )
    return {"verdict": "pass", "ok": True, "issues": [], "executed_here": False}


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_manju_precommit_locks(params.get("ledger"))
    report_path = out_dir / "manju_precommit_locks_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_manju_precommit_locks_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.manju_precommit_locks_gate",
            kind="line",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "ledger": {"type": "object"},
                },
                "required": ["ledger"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="oskill",
            description=(
                "manju precommit locks gate: seven locks plus a "
                "seam lock for multi-segment jobs, each chosen by "
                "the user one at a time with verbatim evidence and "
                "a timestamp in a lock ledger, no defaults, no "
                "shortcut pack, frozen style lock, paid cloud "
                "routes refused."
            ),
        )
    )
    return ["qa.manju_precommit_locks_gate"]


__all__ = [
    "BAD_SOURCES",
    "EVIDENCE_MARKS",
    "FORBIDDEN_EVIDENCE",
    "LOCK_NAMES",
    "MULTI_SEGMENT_LOCK",
    "PAID_ROUTE_WORDS",
    "REQUIRED_LOCKS",
    "check_manju_precommit_locks",
    "register_manju_precommit_locks_gate_capabilities_once",
]
