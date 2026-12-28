"""Remote gallery retrieval gate.

Clean-room method only; see ``POSE_GALLERY_INC_ATTRIBUTION.md``.
A public read-only gallery endpoint may be queried only through an
allowlist of read-only tools, without credentials, with a browser
user agent, SFW on by default, per-item license attribution kept,
low-frequency cached requests, and a local fallback when the site
is unavailable. The gate judges a record; it connects to nothing.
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

READ_ONLY_TOOLS: frozenset[str] = frozenset(
    {
        "get_gallery_stats",
        "search_characters",
        "search_poses",
        "search_costumes",
        "search_portraits",
        "get_item_detail",
        "compose_character_recipe",
        "build_character_sheet_prompt",
    }
)

PROTOCOL_VERSIONS: frozenset[str] = frozenset(
    {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
)

FALLBACKS: frozenset[str] = frozenset({"local_pose_library", "local_collection"})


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


def _fail_factory(issues: list[dict[str, Any]]):
    def fail(code: str, detail: str) -> dict[str, Any]:
        return {
            "verdict": "fail",
            "ok": False,
            "issues": [*issues, _issue(code, detail)],
            "executed_here": False,
        }

    return fail


def check_remote_gallery_retrieval(claim: Any) -> dict[str, Any]:
    """Validate a remote read-only gallery retrieval declaration."""
    issues: list[dict[str, Any]] = []
    fail = _fail_factory(issues)
    if not isinstance(claim, dict):
        return fail("claim_not_object", "remote retrieval claim must be an object")
    if _contains_secret(claim):
        return fail("secret_in_record", "credentials and cookies never enter the record")
    endpoint = claim.get("endpoint")
    if not isinstance(endpoint, str) or not endpoint.startswith("https://"):
        return fail("endpoint_not_https", "remote endpoint must be an https URL")
    if claim.get("transport") != "streamable_http_stateless":
        return fail("transport_invalid", "transport must be stateless streamable HTTP")
    if claim.get("protocol_version") not in PROTOCOL_VERSIONS:
        return fail("protocol_unknown", "protocol version must be a declared MCP revision")
    tools = claim.get("tools")
    if not isinstance(tools, list) or not tools:
        return fail("tools_missing", "declared tools are required")
    if len(set(tools)) != len(tools) or not set(tools) <= READ_ONLY_TOOLS:
        return fail("tool_not_allowlisted", "only the eight read-only tools may be declared")
    if claim.get("write_tools_refused") is not True:
        return fail("write_tools_not_refused", "write and generation tools must be refused")
    if claim.get("credentials_sent") is not False:
        return fail("credentials_sent", "retrieval is credential-free; send no key or cookie")
    if claim.get("browser_user_agent") is not True:
        return fail("user_agent_missing", "a browser user agent header is required")
    timeout = claim.get("timeout_s")
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
        return fail("timeout_invalid", "timeout_s must be a number")
    if timeout <= 0 or timeout > 30:
        return fail("timeout_out_of_range", "timeout_s must be within 30 seconds")
    if claim.get("fallback") not in FALLBACKS:
        return fail("fallback_missing", "site outage must fall back to the local library")
    if claim.get("license_attribution_preserved") is not True:
        return fail("license_dropped", "per-item license attribution must be preserved")
    if claim.get("sfw_default") is not True:
        return fail("sfw_default_off", "SFW filtering must default on")
    include_nsfw = claim.get("include_nsfw")
    if not isinstance(include_nsfw, bool):
        return fail("include_nsfw_undeclared", "include_nsfw must be declared explicitly")
    if include_nsfw and claim.get("owner_authorized_nsfw") is not True:
        return fail("nsfw_unauthorized", "include_nsfw needs explicit owner authorization")
    if claim.get("character_search_client_filter") is not True:
        return fail(
            "character_filter_missing",
            "character search has no server SFW filter; client-side category "
            "interception is mandatory",
        )
    if claim.get("bulk_download") is not False:
        return fail("bulk_download", "bulk downloading gallery images is refused")
    rate = claim.get("max_requests_per_minute")
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or rate <= 0 or rate > 30:
        return fail("rate_invalid", "request rate must be self-limited to at most 30/min")
    if claim.get("cache_enabled") is not True:
        return fail("cache_disabled", "responses must be cached to stay low-frequency")
    results = claim.get("results")
    if not isinstance(results, list) or not results:
        return fail("results_missing", "sample retrieval results are required")
    for index, item in enumerate(results):
        if not isinstance(item, dict):
            return fail("result_not_object", f"result {index} must be an object")
        license_text = item.get("license")
        if not isinstance(license_text, str) or not license_text.strip():
            return fail("result_license_missing", f"result {index} needs its license line")
        url = item.get("image_url")
        if not isinstance(url, str) or not url.startswith("https://"):
            return fail("result_url_invalid", f"result {index} image_url must be https")
        if item.get("is_nsfw") is True and not include_nsfw:
            return fail("nsfw_leaked", f"result {index} is NSFW while SFW filtering is on")
    return {
        "verdict": "pass",
        "ok": True,
        "issues": [],
        "tools_declared": sorted(tools),
        "results_checked": len(results),
        "executed_here": False,
    }


def _render(
    params: dict[str, Any], out_dir: Any, *, duration: float, aspect: str, seed: int
) -> CapabilityResult:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = check_remote_gallery_retrieval(params.get("claim"))
    report_path = out_dir / "remote_gallery_retrieval_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return CapabilityResult(
        duration_s=0.0,
        sha256=compute_sha256(report_path),
        qa={"report_json": str(report_path), "verdict": report["verdict"]},
    )


def register_remote_gallery_retrieval_gate_capabilities_once() -> list[str]:
    global _Registered
    if _Registered:
        return []
    _Registered = True
    register(
        Capability(
            name="qa.remote_gallery_retrieval_gate",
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
                "Remote gallery retrieval gate: read-only tool allowlist, no credentials, browser user agent, SFW default, license attribution, local fallback."
            ),
        )
    )
    return ["qa.remote_gallery_retrieval_gate"]


__all__ = [
    "FALLBACKS",
    "PROTOCOL_VERSIONS",
    "READ_ONLY_TOOLS",
    "check_remote_gallery_retrieval",
    "register_remote_gallery_retrieval_gate_capabilities_once",
]
