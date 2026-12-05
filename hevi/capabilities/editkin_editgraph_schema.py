"""Editkin EditGraph schema (``video.editkin_editgraph_schema``).

Fake-level contract for one EditGraph project document:
schema version 1-8 (8 current, lower versions carry
ordered migrations stepping up to 8), a non-negative
revision, a project identity, frame size and fps, and a
list of structured commands, each with a known type and
an audit record; batch commands nest further commands.
The contract certifies the shape of the document only:
it does not run the undo/redo probe and it edits no
project. Every compiled contract declares
``executed_here: false`` and ``output_file: None``.

Clean-room restatement of the command model found in
the upstream read-only checkout (see
``EDITKIN_ATTRIBUTION.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hevi.capabilities.editkin_editgraph_gate import (
    CLIP_COMMANDS,
    COMMAND_TYPES,
    CURRENT_SCHEMA_VERSION,
    MAX_BATCH_DEPTH,
    SUPPORTED_SCHEMA_VERSIONS,
)
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.registry import (
    Capability,
    CapabilityResult,
    compute_sha256,
    register,
)

_Registered = False


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_command(command: Any, depth: int) -> None:
    if not isinstance(command, dict):
        raise CapabilityError("every command must be an object")
    ctype = command.get("type")
    if ctype not in COMMAND_TYPES:
        raise CapabilityError(f"unknown command type {ctype!r}")
    audit = command.get("audit")
    if not isinstance(audit, dict) or not audit.get("actor"):
        raise CapabilityError(f"command {ctype} needs an audit actor")
    if not _is_int(audit.get("at")) or audit["at"] < 0:
        raise CapabilityError(f"command {ctype} needs an audit time")
    if ctype in CLIP_COMMANDS and not command.get("clipId"):
        raise CapabilityError(f"command {ctype} needs a clipId")
    if ctype == "add_clip":
        clip = command.get("clip")
        if not isinstance(clip, dict) or not clip.get("id"):
            raise CapabilityError("add_clip needs a clip with an id")
    if ctype == "move_clip":
        start = command.get("timelineStart")
        if not _is_number(start) or start < 0:
            raise CapabilityError("move_clip needs timelineStart >= 0")
    if ctype == "batch":
        if depth >= MAX_BATCH_DEPTH:
            raise CapabilityError(f"batch nesting is limited to {MAX_BATCH_DEPTH}")
        nested = command.get("commands")
        if not isinstance(nested, list) or not nested:
            raise CapabilityError("a batch command needs at least one command")
        for sub in nested:
            _check_command(sub, depth + 1)


def compile_editkin_editgraph(project: Any) -> dict[str, Any]:
    """Compile one EditGraph document contract.

    ``project`` carries ``schemaVersion`` 1-8 (below 8
    with ordered migrations to 8), ``revision`` >= 0,
    ``id`` and ``name``, positive ``width``/``height``,
    positive ``fps``, and ``commands`` (each with a known
    type and an audit record). Raises
    :class:`CapabilityError` on any shape violation. The
    returned contract records that nothing was executed
    here.
    """
    if not isinstance(project, dict):
        raise CapabilityError("editkin EditGraph project must be an object")
    if project.get("executed_here") is True:
        raise CapabilityError("project claims are refused here; this contract builds nothing")
    version = project.get("schemaVersion")
    if not _is_int(version) or version not in SUPPORTED_SCHEMA_VERSIONS:
        raise CapabilityError("schemaVersion must be 1-8; anything else is refused")
    if version < CURRENT_SCHEMA_VERSION:
        migrations = project.get("migrations")
        expected = [
            {"from_version": v, "to_version": v + 1} for v in range(version, CURRENT_SCHEMA_VERSION)
        ]
        if not isinstance(migrations, list) or migrations != expected:
            raise CapabilityError(
                f"schemaVersion {version} needs ordered migrations "
                f"{version}..{CURRENT_SCHEMA_VERSION}"
            )
    if not _is_int(project.get("revision")) or project["revision"] < 0:
        raise CapabilityError("revision must be a non-negative integer")
    if not project.get("id") or not project.get("name"):
        raise CapabilityError("project needs an id and a name")
    if not _is_int(project.get("width")) or project["width"] <= 0:
        raise CapabilityError("project width must be a positive integer")
    if not _is_int(project.get("height")) or project["height"] <= 0:
        raise CapabilityError("project height must be a positive integer")
    if not _is_number(project.get("fps")) or project["fps"] <= 0:
        raise CapabilityError("project fps must be positive")
    commands = project.get("commands")
    if not isinstance(commands, list):
        raise CapabilityError("commands must be a list (possibly empty)")
    for command in commands:
        _check_command(command, 0)
    return {
        "contract": "editkin-editgraph",
        "schema_version": version,
        "revision": project["revision"],
        "command_count": len(commands),
        "executed_here": False,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    contract = compile_editkin_editgraph(params.get("project"))
    contract_path = out_dir / "editkin_editgraph_contract.json"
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


def register_editkin_editgraph_schema_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="video.editkin_editgraph_schema",
            kind="video",
            aspects=["16:9", "9:16"],
            params_schema={
                "type": "object",
                "properties": {
                    "project": {"type": "object"},
                },
                "required": ["project"],
                "additionalProperties": False,
            },
            cpu_cost_hint=0.0,
            render=_render,
            has_media_output=False,
            layer="obase",
            description=(
                "editkin EditGraph schema: contract-only shape "
                "of a schema-version-8 project document with "
                "ordered migrations, structured audited commands, "
                "and nested batches; executed_here false."
            ),
        )
    )
    return ["video.editkin_editgraph_schema"]


__all__ = [
    "compile_editkin_editgraph",
    "register_editkin_editgraph_schema_capabilities_once",
]
