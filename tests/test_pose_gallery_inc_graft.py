"""Pose gallery incremental graft tests (method only, clean-room)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.character_card_index_gate import (
    CARD_CATEGORIES,
    check_character_card_index,
)
from hevi.capabilities.character_card_index_schema import compile_character_card_index
from hevi.capabilities.character_card_recipe_gate import check_character_card_recipe
from hevi.capabilities.character_card_recipe_schema import compile_character_card_recipe
from hevi.capabilities.character_sheet_layout_gate import check_character_sheet_layout
from hevi.capabilities.character_sheet_layout_schema import compile_character_sheet_layout
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.remote_gallery_retrieval_gate import (
    READ_ONLY_TOOLS,
    check_remote_gallery_retrieval,
)
from hevi.capabilities.remote_gallery_retrieval_schema import (
    compile_remote_gallery_retrieval,
)

EXPECTED_NAMES = {
    "qa.remote_gallery_retrieval_gate",
    "qa.character_card_index_gate",
    "qa.character_card_recipe_gate",
    "qa.character_sheet_layout_gate",
    "video.remote_gallery_retrieval_schema",
    "video.character_card_index_schema",
    "video.character_card_recipe_schema",
    "video.character_sheet_layout_schema",
}


def _retrieval_claim() -> dict:
    return {
        "endpoint": "https://example.invalid/mcp",
        "transport": "streamable_http_stateless",
        "protocol_version": "2025-03-26",
        "tools": sorted(READ_ONLY_TOOLS),
        "write_tools_refused": True,
        "credentials_sent": False,
        "browser_user_agent": True,
        "timeout_s": 15,
        "fallback": "local_pose_library",
        "license_attribution_preserved": True,
        "sfw_default": True,
        "include_nsfw": False,
        "character_search_client_filter": True,
        "bulk_download": False,
        "max_requests_per_minute": 10,
        "cache_enabled": True,
        "results": [
            {
                "image_url": "https://example.invalid/a.webp",
                "license": "personal learning, no resale",
                "is_nsfw": False,
            }
        ],
    }


def _index_claim() -> dict:
    counts = dict.fromkeys(CARD_CATEGORIES, 0)
    counts["urban_professional"] = 70
    counts["pure_desire"] = 110
    counts["daily_casual"] = 820
    entry = {
        "category": "urban_professional",
        "style": "realistic",
        "views": {"front": True, "side": True, "back": True},
        "costume_breakdown": True,
        "color_palette": ["#111111", "#222222", "#333333"],
        "disposition": "released",
        "minor_related": False,
    }
    sensitive = dict(entry, category="pure_desire", disposition="blocked")
    return {
        "sensitive_default_blocked": True,
        "license_scope": "personal_learning_noncommercial",
        "commercial_use": False,
        "category_counts": counts,
        "declared_total": 1000,
        "entries": [entry, sensitive],
        "sample_category_counts": {"urban_professional": 1, "pure_desire": 1},
    }


def _recipe_claim() -> dict:
    component = {
        "kind": "character_card",
        "ref_id": "card-1",
        "source": "remote gallery",
        "license_scope": "personal_learning_noncommercial",
        "attribution_preserved": True,
    }
    pose = dict(component, kind="pose", ref_id="pose-1")
    return {
        "minor_related": False,
        "commercial_use": False,
        "identity_anchor": "same face, same hair",
        "outfit_anchor": "navy suit",
        "pose_anchor": "standing, arms relaxed",
        "components": [component, pose],
        "same_character": True,
        "view_consistency": True,
        "sensitive_category": False,
        "pose_system": "standard",
    }


def _sheet_claim() -> dict:
    return {
        "layout": "tri_view_sheet",
        "sections": [
            "front_view",
            "side_view",
            "back_view",
            "costume_breakdown",
            "color_palette",
        ],
        "identity_lock": True,
        "three_view_consistency": True,
        "same_outfit_across_views": True,
        "same_palette_across_views": True,
        "prompt_text": (
            "full body, eye level, neutral background, even lighting, "
            "standing, front side and back views of one character"
        ),
        "negative_constraints": ["no extra limbs", "no text"],
        "minor_related": False,
    }


def test_registry_contains_new_capabilities() -> None:
    names = {cap.name for cap in list_capabilities()}
    assert names >= EXPECTED_NAMES


def test_retrieval_passes() -> None:
    result = check_remote_gallery_retrieval(_retrieval_claim())
    assert result["ok"] is True
    assert result["executed_here"] is False


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c.update(tools=["search_poses", "delete_item"]),
        lambda c: c.update(credentials_sent=True),
        lambda c: c.update(browser_user_agent=False),
        lambda c: c.update(fallback="none"),
        lambda c: c.update(include_nsfw=True),
        lambda c: c.update(character_search_client_filter=False),
        lambda c: c.update(bulk_download=True),
        lambda c: c["results"][0].update(is_nsfw=True),
        lambda c: c["results"][0].update(license=""),
        lambda c: c.update(api_key="x"),
    ],
)
def test_retrieval_refusals(mutate) -> None:
    claim = _retrieval_claim()
    mutate(claim)
    assert check_remote_gallery_retrieval(claim)["ok"] is False


def test_retrieval_nsfw_with_owner_authorization_passes() -> None:
    claim = _retrieval_claim()
    claim["include_nsfw"] = True
    claim["owner_authorized_nsfw"] = True
    assert check_remote_gallery_retrieval(claim)["ok"] is True


def test_index_passes() -> None:
    result = check_character_card_index(_index_claim())
    assert result["ok"] is True
    assert result["entries_blocked"] == 1


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c.update(declared_total=999),
        lambda c: c.update(commercial_use=True),
        lambda c: c["entries"][1].update(disposition="released"),
        lambda c: c["entries"][0].update(minor_related=True),
        lambda c: c["entries"][0].update(views={"front": True}),
        lambda c: c.update(sample_category_counts={"urban_professional": 2}),
    ],
)
def test_index_refusals(mutate) -> None:
    claim = _index_claim()
    mutate(claim)
    assert check_character_card_index(claim)["ok"] is False


def test_index_sensitive_released_with_authorization_passes() -> None:
    claim = _index_claim()
    claim["entries"][1].update(
        disposition="released", explicit_authorization=True, adult_confirmed=True
    )
    assert check_character_card_index(claim)["ok"] is True


def test_recipe_passes() -> None:
    assert check_character_card_recipe(_recipe_claim())["ok"] is True


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c.update(minor_related=True),
        lambda c: c.update(identity_anchor=""),
        lambda c: c.update(components=c["components"][:1]),
        lambda c: c["components"][0].update(attribution_preserved=False),
        lambda c: c.update(sensitive_category=True),
        lambda c: c.update(pose_system="sexy"),
    ],
)
def test_recipe_refusals(mutate) -> None:
    claim = _recipe_claim()
    mutate(claim)
    assert check_character_card_recipe(claim)["ok"] is False


def test_recipe_portrait_needs_authorization() -> None:
    claim = _recipe_claim()
    portrait = dict(claim["components"][0], kind="portrait", ref_id="portrait-1")
    claim["components"].append(portrait)
    assert check_character_card_recipe(claim)["ok"] is False
    claim["portrait_reference_only"] = True
    assert check_character_card_recipe(claim)["ok"] is True


def test_sheet_passes() -> None:
    result = check_character_sheet_layout(_sheet_claim())
    assert result["ok"] is True
    assert len(result["physical_terms_present"]) >= 3


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c.update(layout="poster"),
        lambda c: c.update(sections=["front_view"]),
        lambda c: c.update(identity_lock=False),
        lambda c: c.update(prompt_text="beautiful stunning masterpiece"),
        lambda c: c.update(prompt_text="a person"),
        lambda c: c.update(minor_related=True),
    ],
)
def test_sheet_refusals(mutate) -> None:
    claim = _sheet_claim()
    mutate(claim)
    assert check_character_sheet_layout(claim)["ok"] is False


def test_schemas_are_fake_contracts() -> None:
    contracts = [
        compile_remote_gallery_retrieval(
            {
                "tools": ["search_poses"],
                "credentials_sent": False,
                "sfw_default": True,
                "fallback": "local_collection",
            }
        ),
        compile_character_card_index(
            {
                "declared_categories": sorted(CARD_CATEGORIES),
                "sensitive_default_blocked": True,
                "license_scope": "personal_learning_noncommercial",
            }
        ),
        compile_character_card_recipe(
            {
                "component_kinds": ["character_card", "pose"],
                "commercial_use": False,
                "minor_related": False,
            }
        ),
        compile_character_sheet_layout(
            {
                "layout": "full_reference_sheet",
                "sections": [
                    "front_view",
                    "side_view",
                    "back_view",
                    "costume_breakdown",
                    "color_palette",
                ],
                "identity_lock": True,
            }
        ),
    ]
    for contract in contracts:
        assert contract["executed_here"] is False
        assert contract["output_file"] is None


def test_schemas_refuse_execution_claims() -> None:
    with pytest.raises(CapabilityError):
        compile_remote_gallery_retrieval({"executed_here": True})
    with pytest.raises(CapabilityError):
        compile_character_card_index({"executed_here": True})
    with pytest.raises(CapabilityError):
        compile_character_card_recipe({"executed_here": True})
    with pytest.raises(CapabilityError):
        compile_character_sheet_layout({"executed_here": True})


def test_claims_are_not_mutated() -> None:
    claim = _index_claim()
    snapshot = copy.deepcopy(claim)
    check_character_card_index(claim)
    assert claim == snapshot
