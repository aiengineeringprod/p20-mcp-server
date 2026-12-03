"""Prompt registry. One module per prompt. Prompt text carries tenant data only inside fenced blocks."""

from . import handoff_summary, triage_case

PROMPT_MODULES = [triage_case, handoff_summary]
PROMPTS_BY_NAME = {module.PROMPT.name: module for module in PROMPT_MODULES}


def list_prompts() -> list:
    return [module.PROMPT for module in PROMPT_MODULES]
