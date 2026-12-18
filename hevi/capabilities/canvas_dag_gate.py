"""Canvas DAG contract gate (``qa.canvas_dag_gate``).

A production graph is only as safe as its contract. Nodes
declare typed input and output ports; edges may only join a
real output port to a real input port of the same type; the
graph must be acyclic so a build order exists. A batch of
graph edits lands atomically or not at all, guarded by an
optimistic lock: the editor names the SHA-256 of the graph
revision it based its edit on, so a stale editor cannot
silently overwrite a newer graph. Multiple takes of one shot
form a branch tree -- every take names its parent take (or
none, for the first) -- so an earlier take stays reachable
after a later one disappoints. The value here is the
contract, not any canvas user interface; this gate judges a
declared graph plan and renders nothing.

Clean-room restatement of the graph-orchestration method
measured in the upstream read-only checkout (see
``OPENDESIGN_TV_ATTRIBUTION.md``). No editor is built, no
model is called, and nothing is spent.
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

PORT_TYPES = ("text", "image", "video", "audio", "asset_ref", "plan")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _issue(code: str, detail: str) -> dict[str, Any]:
    return {"code": code, "detail": detail}


def _non_empty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _ports(node: dict[str, Any], field: str) -> dict[str, str] | None:
    raw = node.get(field)
    if raw is None:
        return {}
    if not isinstance(raw, list):
        return None
    ports: dict[str, str] = {}
    for port in raw:
        if not isinstance(port, dict):
            return None
        name, ptype = port.get("name"), port.get("type")
        if not _non_empty(name) or ptype not in PORT_TYPES:
            return None
        if name in ports:
            return None
        ports[str(name)] = str(ptype)
    return ports


def check_canvas_dag(plan: Any) -> dict[str, Any]:
    """Validate a graph plan. Returns a report; never raises."""
    issues: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> dict[str, Any]:
        issues.append(_issue(code, detail))
        return {"verdict": "fail", "issues": issues}

    if not isinstance(plan, dict):
        return fail("plan_not_object", "graph plan must be an object")
    batch = plan.get("batch")
    if not isinstance(batch, dict):
        return fail("batch_missing", "the edit batch must be declared")
    if batch.get("atomic") is not True:
        return fail(
            "batch_not_atomic",
            "graph edits land as one atomic batch or not at all",
        )
    base = batch.get("base_sha256")
    if not isinstance(base, str) or not _SHA256_RE.match(base):
        return fail(
            "optimistic_lock_missing",
            "name the SHA-256 of the graph revision this edit is based on",
        )
    nodes = plan.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        return fail("nodes_missing", "the graph needs at least one node")
    inputs: dict[str, dict[str, str]] = {}
    outputs: dict[str, dict[str, str]] = {}
    for node in nodes:
        if not isinstance(node, dict):
            return fail("node_not_object", "every node must be an object")
        node_id = node.get("id")
        if not _non_empty(node_id):
            return fail("node_id_missing", "every node needs an id")
        if node_id in inputs:
            return fail("node_id_duplicate", "node ids must be unique")
        node_inputs = _ports(node, "inputs")
        node_outputs = _ports(node, "outputs")
        if node_inputs is None or node_outputs is None:
            return fail(
                "port_spec_invalid",
                "ports are named, typed, and unique per node",
            )
        inputs[str(node_id)] = node_inputs
        outputs[str(node_id)] = node_outputs
    edges = plan.get("edges") or []
    if not isinstance(edges, list):
        return fail("edges_not_list", "edges must be a list")
    adjacency: dict[str, set[str]] = {node_id: set() for node_id in inputs}
    indegree: dict[str, int] = dict.fromkeys(inputs, 0)
    fed_inputs: set[tuple[str, str]] = set()
    for edge in edges:
        if not isinstance(edge, dict):
            return fail("edge_not_object", "every edge must be an object")
        src, dst = edge.get("from_node"), edge.get("to_node")
        sport, dport = edge.get("from_port"), edge.get("to_port")
        if src not in outputs or sport not in outputs.get(str(src), {}):
            return fail("edge_source_unknown", "edges start at a real output port")
        if dst not in inputs or dport not in inputs.get(str(dst), {}):
            return fail("edge_target_unknown", "edges end at a real input port")
        if outputs[str(src)][str(sport)] != inputs[str(dst)][str(dport)]:
            return fail(
                "port_type_mismatch",
                "an edge joins ports of the same type only",
            )
        if (str(dst), str(dport)) in fed_inputs:
            return fail(
                "input_port_double_fed",
                "one input port takes exactly one edge",
            )
        fed_inputs.add((str(dst), str(dport)))
        if str(dst) not in adjacency[str(src)]:
            adjacency[str(src)].add(str(dst))
            indegree[str(dst)] += 1
    ready = [node_id for node_id, degree in indegree.items() if degree == 0]
    visited = 0
    while ready:
        current = ready.pop()
        visited += 1
        for nxt in adjacency[current]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
    if visited != len(inputs):
        return fail("graph_has_cycle", "the graph must be acyclic to build")
    takes = plan.get("takes") or []
    if not isinstance(takes, list):
        return fail("takes_not_list", "takes must be a list")
    take_ids: set[str] = set()
    for take in takes:
        if not isinstance(take, dict):
            return fail("take_not_object", "every take must be an object")
        take_id = take.get("id")
        if not _non_empty(take_id) or not _non_empty(take.get("shot_id")):
            return fail("take_id_missing", "every take names itself and its shot")
        if take_id in take_ids:
            return fail("take_id_duplicate", "take ids must be unique")
        parent = take.get("parent_take_id")
        if parent is not None and parent not in take_ids:
            return fail(
                "take_parent_unknown",
                "a take branches from an earlier take of the tree",
            )
        take_ids.add(str(take_id))
    return {
        "verdict": "pass",
        "issues": issues,
        "node_count": len(inputs),
        "edge_count": len(edges),
        "take_count": len(takes),
        "base_sha256": base,
        "output_file": None,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_canvas_dag(params.get("plan"))
    report_path = out_dir / "canvas_dag_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_canvas_dag_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.canvas_dag_gate",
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
                "canvas DAG gate: typed node ports, type-matched "
                "edges, one edge per input port, acyclic graph, "
                "atomic edit batch under a SHA-256 optimistic lock, "
                "take branch tree with named parents."
            ),
        )
    )
    return ["qa.canvas_dag_gate"]


__all__ = [
    "PORT_TYPES",
    "check_canvas_dag",
    "register_canvas_dag_gate_capabilities_once",
]
