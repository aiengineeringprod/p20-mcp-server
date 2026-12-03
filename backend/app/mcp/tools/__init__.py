"""Tool registry. One module per tool; the order here is the order MCP clients see."""

from . import add_case_note, close_case, get_case, search_cases, simulate_remote_call

TOOL_MODULES = [search_cases, get_case, add_case_note, close_case, simulate_remote_call]
TOOLS_BY_NAME = {module.META.name: module for module in TOOL_MODULES}


def catalogue() -> list[dict]:
    return [module.META.summary() for module in TOOL_MODULES]
