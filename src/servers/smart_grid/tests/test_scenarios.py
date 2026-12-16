"""Smart Grid scenario JSON shape tests."""

from __future__ import annotations

import json
from pathlib import Path

from servers.smart_grid.direct_adapter import get_tools

_SCENARIOS_DIR = Path(__file__).resolve().parents[3] / "scenarios" / "local"
_REQUIRED_FIELDS = {
    "id",
    "type",
    "text",
    "category",
    "characteristic_form",
    "expected_tools",
    "ground_truth",
    "difficulty",
    "domain_tags",
}
_NEGATIVE_REQUIRED_FIELDS = {
    "id",
    "type",
    "text",
    "category",
    "characteristic_form",
    "expected_tools",
    "domain_tags",
}
_VALID_TYPES = {"FMSR", "IoT", "Multi", "TSFM", "WO"}
_VALID_DIFFICULTIES = {"easy", "medium", "hard"}
_TOOLS = {tool.name: tool.domain for tool in get_tools()}


def _matches_tool_contract(record: dict) -> bool:
    tools = record["expected_tools"]
    if not tools or any(tool not in _TOOLS for tool in tools):
        return False
    domains = {_TOOLS[tool] for tool in tools}
    if domains != {tag.lower() for tag in record["domain_tags"]}:
        return False
    if record["type"] == "Multi":
        return len(domains) > 1
    return domains == {record["type"].lower()}


def _load(filename: str) -> list[dict]:
    path = _SCENARIOS_DIR / filename
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(raw, list), f"{filename} must be a JSON array"
    return raw


def test_smart_grid_scenarios_count():
    records = _load("smart_grid.json")
    assert {r["id"] for r in records} == {"AOB-FMSR-001"} | {
        f"SGT-{index:03d}" for index in range(1, 36)
    }


def test_smart_grid_negative_checks_count():
    records = _load("smart_grid_negative_checks.json")
    assert {r["id"] for r in records} == {f"SG-NEG-{i:03d}" for i in range(1, 6)}


def test_smart_grid_scenarios_have_expected_shape():
    for raw in _load("smart_grid.json"):
        missing = _REQUIRED_FIELDS - set(raw)
        assert not missing, f"{raw.get('id', '<missing id>')} missing {sorted(missing)}"
        assert raw["type"] in _VALID_TYPES
        assert raw["difficulty"] in _VALID_DIFFICULTIES
        assert isinstance(raw["text"], str) and raw["text"].strip()
        assert (
            isinstance(raw["characteristic_form"], str)
            and raw["characteristic_form"].strip()
        )
        assert isinstance(raw["expected_tools"], list) and raw["expected_tools"]
        assert isinstance(raw["ground_truth"], dict) and raw["ground_truth"]
        assert isinstance(raw["domain_tags"], list) and raw["domain_tags"]
        assert _matches_tool_contract(raw), raw["id"]


def test_smart_grid_negative_checks_have_expected_shape():
    for raw in _load("smart_grid_negative_checks.json"):
        missing = _NEGATIVE_REQUIRED_FIELDS - set(raw)
        assert not missing, f"{raw.get('id', '<missing id>')} missing {sorted(missing)}"
        assert not _matches_tool_contract(raw), raw["id"]


def test_smart_grid_scenario_ids_unique():
    main = _load("smart_grid.json")
    neg = _load("smart_grid_negative_checks.json")
    ids = [r["id"] for r in main + neg]
    assert len(ids) == len(set(ids)), f"duplicate scenario IDs detected: {ids}"
