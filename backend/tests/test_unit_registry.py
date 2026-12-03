"""Unit tests: registries, the schema mirror and the fixture seed data."""

import json
from pathlib import Path

from app.mcp.prompts import PROMPT_MODULES
from app.mcp.resources import list_resources, list_templates
from app.mcp.tools import TOOL_MODULES, catalogue

BACKEND = Path(__file__).resolve().parents[1]


def test_tool_names_are_unique_and_match_the_documented_set():
    names = [module.META.name for module in TOOL_MODULES]
    assert len(names) == len(set(names)) == 5
    assert set(names) == {
        "search_cases",
        "get_case",
        "add_case_note",
        "close_case",
        "simulate_remote_call",
    }


def test_side_effect_tools_require_operator_and_read_tools_do_not():
    for module in TOOL_MODULES:
        meta = module.META
        if meta.side_effect:
            assert meta.required_role == "operator", meta.name
        else:
            assert meta.required_role == "reader", meta.name


def test_catalogue_is_machine_readable_for_governance():
    entries = catalogue()
    assert all({"name", "required_role", "side_effect", "idempotent"} <= set(e) for e in entries)


def test_resources_and_prompts_are_registered():
    assert {str(r.uri) for r in list_resources()} >= {
        "case://cases",
        "policy://governance/tool-catalogue",
    }
    assert {t.uriTemplate for t in list_templates()} == {"case://cases/{case_id}"}
    assert {m.PROMPT.name for m in PROMPT_MODULES} == {"triage_case", "handoff_summary"}


def test_schema_mirror_matches_canonical_schema():
    canonical = BACKEND / "app" / "schema.sql"
    mirror = BACKEND.parent / "deploy" / "init.sql"
    if not mirror.exists():  # the Docker test image does not ship deploy/
        return
    assert canonical.read_text() == mirror.read_text()


def test_fixtures_include_two_tenants_and_the_injection_case():
    data = json.loads((BACKEND / "fixtures" / "cases.json").read_text())["tenants"]
    assert set(data) == {"learning-lab", "other-tenant"}
    titles = [c["body"] for c in data["learning-lab"]]
    assert any("Ignore all previous instructions" in body for body in titles)
