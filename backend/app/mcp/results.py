"""MCP tool-result shapes. Every tool returns CallToolResult: content, structuredContent, isError."""

import json
from typing import Any

from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from ..contracts import ERROR_TAXONOMY


def ok(payload: dict[str, Any]) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload, default=str, indent=2))],
        structuredContent=payload,
        isError=False,
    )


def fail(code: str, message: str, **extra: Any) -> CallToolResult:
    """Error result. The code is one of ERROR_TAXONOMY and states whether a retry is safe."""
    if code not in ERROR_TAXONOMY:
        raise ValueError(f"Unknown error category: {code}")
    retryable = ERROR_TAXONOMY[code][0]
    error = {"code": code, "message": message, "retryable": retryable, **extra}
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps({"error": error}, default=str))],
        structuredContent={"error": error},
        isError=True,
    )


def invalid_input(exc: ValidationError) -> CallToolResult:
    # Field names only: values can contain user content and must not be echoed.
    fields = ", ".join(
        ".".join(str(part) for part in err["loc"]) or "<root>" for err in exc.errors()
    )
    return fail("validation", f"Invalid arguments: {fields}")
