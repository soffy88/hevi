"""GNM method graft tests (clean-room, method only)."""

from __future__ import annotations

import copy

import pytest

from hevi.capabilities import list_capabilities
from hevi.capabilities.errors import CapabilityError
from hevi.capabilities.head_fitting_gate import check_head_fitting
from hevi.capabilities.head_fitting_schema import compile_head_fitting
from hevi.capabilities.openxr_blendshape_export_gate import (
    CORE_CHANNELS,
    check_openxr_blendshape_export,
)
from hevi.capabilities.openxr_blendshape_export_schema import (
    compile_openxr_blendshape_export,
)
from hevi.capabilities.parametric_head_asset_gate import check_parametric_head_asset
from hevi.capabilities.parametric_head_asset_schema import compile_parametric_head_asset
from hevi.capabilities.semantic_sampling_vocabulary_gate import (
    check_semantic_sampling_vocabulary,
)
from hevi.capabilities.semantic_sampling_vocabulary_schema import (
    compile_semantic_sampling_vocabulary,
)

NAMES = {
    "qa.parametric_head_asset_gate": "oskill",
    "qa.head_fitting_gate": "oskill",
    "qa.semantic_sampling_vocabulary_gate": "oskill",
    "qa.openxr_blendshape_export_gate": "oskill",
    "video.parametric_head_asset_schema": "obase",
    "video.head_fitting_schema": "obase",
    "video.semantic_sampling_vocabulary_schema": "obase",
    "video.openxr_blendshape_export_schema": "obase",
}


def _asset() -> dict:
    return {
        "asset_id": "head-1",
        "identity": {"identity_id": "person-a", "dimensions": 120, "locked": True},
        "expression": {"dimensions": 200},
        "decoupled": True,
        "parts": ["skin", "eyeballs", "teeth", "tongue", "hair_cap"],
        "source": {"kind": "synthetic", "authorization_declared": True},
        "texture": {"layout": "udim", "tiles": 4},
        "scene_uses": [{"scene_id": "s1", "identity_id": "person-a", "use": "dialogue"}],
    }


def _fit() -> dict:
    return {
        "fit_id": "fit-1",
        "line": "general",
        "subject_kind": "synthetic",
        "identity_id": "person-a",
        "shared_identity": True,
        "input_kind": "video",
        "inputs": [
            {"input_id": "f1", "identity_id": "person-a", "uncertainty": 0.1},
            {"input_id": "f2", "identity_id": "person-a", "uncertainty": 0.2},
        ],
        "anatomical_constraints": ["jaw_limits", "eyelid_contact"],
        "temporal_smoothing": True,
        "residual": 0.02,
    }


def _vocabulary() -> dict:
    return {
        "vocabulary_id": "vocab-1",
        "declared_by": "hevi",
        "as_of": "2026-12-21",
        "entries": [
            {
                "label": "calm_smile",
                "kind": "expression",
                "range": [0.0, 0.6],
                "verified_on": "2026-12-01",
            },
            {
                "label": "broad_face",
                "kind": "identity",
                "range": [-1.0, 1.0],
                "verified_on": "2026-12-01",
            },
        ],
        "sampling": {"seed": 42, "scope": ["calm_smile"]},
    }


def _export() -> dict:
    names = sorted(CORE_CHANNELS) + [f"channel{i:02d}" for i in range(61)]
    return {
        "export_id": "exp-1",
        "source_asset_id": "head-1",
        "identity_locked": True,
        "channel_count": 68,
        "channels": [
            {"name": name, "value": 0.5, "source_param": f"expr_{name}"}
            for name in names
        ],
        "missing_channels": [],
    }


def test_registry_names_and_layers() -> None:
    caps = {c.name: c for c in list_capabilities()}
    for name, layer in NAMES.items():
        assert name in caps
        assert caps[name].layer == layer


def test_asset_passes() -> None:
    assert check_parametric_head_asset(_asset())["ok"] is True


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r["identity"].update(locked=False),
        lambda r: r.update(decoupled=False),
        lambda r: r.update(parts=["skin", "eyeballs"]),
        lambda r: r["source"].update(kind="scraped"),
        lambda r: r["source"].update(authorization_declared=False),
        lambda r: r["texture"].update(tiles=0),
        lambda r: r["scene_uses"][0].update(identity_id="person-b"),
        lambda r: r["scene_uses"][0].update(use="face_swap"),
        lambda r: r.update(executed_here=True),
        lambda r: r.update(api_key="x"),
    ],
)
def test_asset_refusals(mutate) -> None:
    record = _asset()
    mutate(record)
    assert check_parametric_head_asset(record)["ok"] is False


def test_asset_param_overlap_refused() -> None:
    record = _asset()
    record["identity"]["params"] = ["a", "b"]
    record["expression"]["params"] = ["b", "c"]
    assert check_parametric_head_asset(record)["ok"] is False


def test_fit_passes() -> None:
    assert check_head_fitting(_fit())["ok"] is True


def test_fit_real_person_with_authorization_passes() -> None:
    record = _fit()
    record["subject_kind"] = "real_person"
    record["portrait_authorization"] = {"granted": True, "scopes": ["head_fitting"]}
    assert check_head_fitting(record)["ok"] is True


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(shared_identity=False),
        lambda r: r["inputs"][0].update(identity_id="person-b"),
        lambda r: r["inputs"][0].update(uncertainty=0.9),
        lambda r: r["inputs"][0].pop("uncertainty"),
        lambda r: r.update(anatomical_constraints=[]),
        lambda r: r.update(temporal_smoothing=False),
        lambda r: r.update(residual=0.5),
        lambda r: r.update(purpose="identity_clone"),
        lambda r: r.update(subject_kind="real_person"),
        lambda r: r.update(
            subject_kind="real_person",
            portrait_authorization={"granted": True, "scopes": ["poster"]},
        ),
        lambda r: r.update(
            line="kids",
            subject_kind="real_person",
            portrait_authorization={"granted": True, "scopes": ["head_fitting"]},
        ),
    ],
)
def test_fit_refusals(mutate) -> None:
    record = _fit()
    mutate(record)
    assert check_head_fitting(record)["ok"] is False


def test_vocabulary_passes() -> None:
    assert check_semantic_sampling_vocabulary(_vocabulary())["ok"] is True


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(declared_by="upstream"),
        lambda r: r.update(purpose="real_person_replication"),
        lambda r: r["entries"][0].update(range=[0.6, 0.6]),
        lambda r: r["entries"][0].pop("verified_on"),
        lambda r: r["entries"][0].update(verified_on="2027-01-01"),
        lambda r: r["entries"][1].update(purpose="identity_clone"),
        lambda r: r["sampling"].pop("seed"),
        lambda r: r["sampling"].update(scope=["unknown_label"]),
        lambda r: r["entries"][0].update(verified_on="2025-01-01"),
    ],
)
def test_vocabulary_refusals(mutate) -> None:
    record = _vocabulary()
    mutate(record)
    assert check_semantic_sampling_vocabulary(record)["ok"] is False


def test_export_passes() -> None:
    assert check_openxr_blendshape_export(_export())["ok"] is True


def test_export_missing_with_zero_fill_passes() -> None:
    record = _export()
    dropped = record["channels"].pop()
    record["missing_channels"] = [dropped["name"]]
    record["missing_handling"] = "zero_fill"
    assert check_openxr_blendshape_export(record)["ok"] is True


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(identity_locked=False),
        lambda r: r.update(channel_count=52),
        lambda r: r["channels"][0].update(value=1.5),
        lambda r: r["channels"][0].update(value=float("nan")),
        lambda r: r["channels"][0].pop("source_param"),
        lambda r: r["channels"].pop(),
        lambda r: r.update(purpose="face_swap"),
    ],
)
def test_export_refusals(mutate) -> None:
    record = _export()
    mutate(record)
    assert check_openxr_blendshape_export(record)["ok"] is False


def test_export_missing_refuse_handling_fails() -> None:
    record = _export()
    dropped = record["channels"].pop()
    record["missing_channels"] = [dropped["name"]]
    record["missing_handling"] = "refuse"
    assert check_openxr_blendshape_export(record)["ok"] is False


def test_schemas_compile_and_refuse_execution() -> None:
    assert compile_parametric_head_asset(
        {"asset_id": "head-1", "identity_id": "person-a"}
    )["executed_here"] is False
    assert compile_head_fitting({"fit_id": "fit-1", "identity_id": "person-a"})[
        "output_file"
    ] is None
    assert compile_semantic_sampling_vocabulary(
        {"vocabulary_id": "vocab-1", "declared_by": "hevi"}
    )["executed_here"] is False
    assert compile_openxr_blendshape_export(
        {"export_id": "exp-1", "source_asset_id": "head-1"}
    )["executed_here"] is False
    with pytest.raises(CapabilityError):
        compile_head_fitting(
            {"fit_id": "fit-1", "identity_id": "person-a", "executed_here": True}
        )


def test_gates_do_not_mutate_records() -> None:
    for record, check in [
        (_asset(), check_parametric_head_asset),
        (_fit(), check_head_fitting),
        (_vocabulary(), check_semantic_sampling_vocabulary),
        (_export(), check_openxr_blendshape_export),
    ]:
        snapshot = copy.deepcopy(record)
        check(record)
        assert record == snapshot
