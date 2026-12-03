"""Shared metadata for MCP tools: name, role gate, side-effect flag and the JSON input schema."""

from dataclasses import dataclass

from mcp.types import Tool, ToolAnnotations
from pydantic import BaseModel

from ...contracts import Role


@dataclass(frozen=True)
class ToolMeta:
    name: str
    description: str
    required_role: Role
    side_effect: bool
    idempotent: bool
    input_model: type[BaseModel]

    def tool(self) -> Tool:
        return Tool(
            name=self.name,
            description=self.description,
            inputSchema=self.input_model.model_json_schema(),
            annotations=ToolAnnotations(
                readOnlyHint=not self.side_effect,
                destructiveHint=self.side_effect,
                idempotentHint=self.idempotent,
                openWorldHint=False,
            ),
        )

    def summary(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "required_role": self.required_role,
            "side_effect": self.side_effect,
            "idempotent": self.idempotent,
            "input_schema": self.input_model.model_json_schema(),
        }


CASE_ID_PATTERN = r"^CASE-[0-9]{4}$"
IDEMPOTENCY_KEY_PATTERN = r"^[A-Za-z0-9._-]{1,128}$"
