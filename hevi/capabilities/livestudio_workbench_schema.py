"""LiveStudio workbench schema (``video.livestudio_workbench_schema``).

Fake-level contract for one director workbench layout: the
five panels, the media library, the standby rotation pool,
the trigger rules, and the 720x1280 output window. The
contract certifies the shape of the plan only. It builds no
page, reads no live feed, and connects to no platform:
every compiled contract declares ``executed_here: false``
and ``output_file: None``.

Clean-room restatement of the workbench layout found in
the upstream read-only checkout (see
``LIVESTUDIO_LIVE_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.livestudio_workbench_gate import (
    OUTPUT_HEIGHT,
    OUTPUT_WIDTH,
    PANELS,
    TRIGGERS,
)
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def compile_livestudio_workbench(plan: Any) -> dict[str, Any]:
    """Compile one workbench layout contract.

    ``plan`` carries ``panels`` (all five), ``media_library``
    (at least one named clip with a positive duration),
    ``idle_pool`` (a non-empty subset of the library),
    ``rules`` (each with a known trigger and a library
    clip), and ``output_window`` (exactly 720x1280).
    Raises :class:`CapabilityError` on any shape violation.
    The returned contract records that nothing was executed
    here.
    """
    if not isinstance(plan, dict):
        raise CapabilityError("livestudio workbench plan must be an object")
    if plan.get("executed_here") is True:
        raise CapabilityError("workbench claims are refused here; this contract builds nothing")
    panels = plan.get("panels")
    if not isinstance(panels, list) or not set(panels) >= PANELS:
        missing = sorted(PANELS - set(panels or []))
        raise CapabilityError(f"all five workbench panels are required; missing {missing}")
    library = plan.get("media_library")
    if not isinstance(library, list) or not library:
        raise CapabilityError("the media library must list at least one clip")
    clip_names: set[str] = set()
    for clip in library:
        if not isinstance(clip, dict) or not clip.get("name"):
            raise CapabilityError("every library clip needs a name")
        duration = clip.get("duration_seconds")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
            raise CapabilityError("every library clip needs a positive duration_seconds")
        clip_names.add(str(clip["name"]))
    idle_pool = plan.get("idle_pool")
    if not isinstance(idle_pool, list) or not idle_pool:
        raise CapabilityError("the standby rotation pool must list at least one clip")
    if not set(idle_pool) <= clip_names:
        unknown = sorted(set(idle_pool) - clip_names)
        raise CapabilityError(f"idle pool names clips outside the library: {unknown}")
    rules = plan.get("rules")
    if not isinstance(rules, list):
        raise CapabilityError("rules must be a list (possibly empty)")
    for rule in rules:
        if not isinstance(rule, dict):
            raise CapabilityError("every rule must be an object")
        if rule.get("trigger") not in TRIGGERS:
            raise CapabilityError(
                "rule trigger must be one of join, follow, like, gift, share, chat"
            )
        if rule.get("clip") not in clip_names:
            raise CapabilityError("every rule clip must name a clip in the library")
    output = plan.get("output_window")
    if not isinstance(output, dict):
        raise CapabilityError("the output window must declare width and height")
    if output.get("width") != OUTPUT_WIDTH or output.get("height") != OUTPUT_HEIGHT:
        raise CapabilityError("the output window must be exactly 720x1280 (9:16)")
    return {
        "contract": "livestudio-workbench",
        "panels": sorted(PANELS),
        "clip_count": len(clip_names),
        "idle_pool": list(idle_pool),
        "rule_count": len(rules),
        "output_window": {"width": OUTPUT_WIDTH, "height": OUTPUT_HEIGHT},
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_livestudio_workbench(params.get("plan"))
    contract_path = out_dir / "livestudio_workbench_contract.json"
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


def register_livestudio_workbench_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.livestudio_workbench_schema",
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
                "livestudio workbench schema: contract-only layout of "
                "five panels, media library, idle pool, rules, and "
                "720x1280 output window; executed_here false."
            ),
        )
    )
    return ["video.livestudio_workbench_schema"]


__all__ = [
    "compile_livestudio_workbench",
    "register_livestudio_workbench_schema_capabilities_once",
]
