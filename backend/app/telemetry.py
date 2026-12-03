"""OpenTelemetry spans and Prometheus metrics for MCP calls. Labels never include tenant content."""

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import Counter, Histogram

tracer = trace.get_tracer("p20-mcp-server", "1.0.0")
mcp_requests = Counter(
    "p20_mcp_requests", "MCP requests by method and outcome", ["method", "outcome"]
)
tool_calls = Counter("p20_tool_calls", "Tool calls by tool and outcome", ["tool", "outcome"])
policy_denials = Counter("p20_policy_denials", "Denied calls by reason", ["reason"])
tool_retries = Counter(
    "p20_tool_retries", "Retry attempts scheduled for dependency calls", ["tool"]
)
tool_latency = Histogram(
    "p20_tool_duration_seconds",
    "Tool execution latency including retries",
    ["tool"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)


def configure_tracing() -> TracerProvider:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    provider = TracerProvider(resource=Resource.create({"service.name": "p20-mcp-server"}))
    trace.set_tracer_provider(provider)
    if not endpoint:
        return provider
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces"))
    )
    return provider
