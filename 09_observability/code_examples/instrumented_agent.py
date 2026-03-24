"""
Module 09 -- Observability: Instrumented Agent Example

This example demonstrates how to build an AgentCore-hosted agent with:
  1. ADOT (AWS Distro for OpenTelemetry) auto-instrumentation
  2. Custom spans with domain-specific attributes
  3. Session ID propagation via OTEL baggage
  4. Metadata tagging for debugging and filtering
  5. Error handling with span status reporting
  6. A PII-masking span processor

Prerequisites:
  pip install aws-opentelemetry-distro>=0.10.0 boto3 strands-agents[otel]

Run with auto-instrumentation:
  opentelemetry-instrument python instrumented_agent.py

If deploying on AgentCore Runtime, use this as your Dockerfile CMD:
  CMD ["opentelemetry-instrument", "python", "instrumented_agent.py"]
"""

import json
import logging
import re
import time
from typing import Any, Dict

# ---------------------------------------------------------------------------
# OpenTelemetry imports
# ---------------------------------------------------------------------------
from opentelemetry import trace, baggage, context, metrics
from opentelemetry.trace import StatusCode, SpanKind
from opentelemetry.sdk.trace import SpanProcessor

# ---------------------------------------------------------------------------
# Strands Agents + AgentCore Runtime SDK
# ---------------------------------------------------------------------------
from strands import Agent, tool
from strands.models import BedrockModel
from bedrock_agentcore.runtime import BedrockAgentCoreApp

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MODEL_ID = "us.anthropic.claude-sonnet-4-20250514"
AGENT_VERSION = "v1.2.0"
DEPLOYMENT_ENV = "production"

# ---------------------------------------------------------------------------
# Initialize OpenTelemetry tracer and meter
# ---------------------------------------------------------------------------
tracer = trace.get_tracer(
    "support-ticket-agent",
    schema_url="https://opentelemetry.io/schemas/1.21.0",
)

meter = metrics.get_meter("support-ticket-agent")

# Custom metrics
ticket_counter = meter.create_counter(
    name="tickets.created",
    description="Number of support tickets created",
    unit="1",
)

tool_call_duration = meter.create_histogram(
    name="tool.call.duration",
    description="Duration of individual tool calls",
    unit="ms",
)

token_usage_counter = meter.create_counter(
    name="tokens.consumed",
    description="Total tokens consumed by LLM calls",
    unit="1",
)


# ===========================================================================
# PII Masking Span Processor
# ===========================================================================
class PIIMaskingProcessor(SpanProcessor):
    """
    Intercepts spans before export and masks PII patterns in string attributes.

    This prevents sensitive data (emails, SSNs, phone numbers, credit card
    numbers) from being stored in CloudWatch or any other telemetry backend.
    """

    PII_PATTERNS = {
        "email": re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
        "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "phone": re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"),
        "credit_card": re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"),
    }

    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span):
        """Mask PII in span attributes before they are exported."""
        if not hasattr(span, "_attributes") or span._attributes is None:
            return
        for key, value in list(span._attributes.items()):
            if isinstance(value, str):
                masked = value
                for pattern_name, pattern in self.PII_PATTERNS.items():
                    masked = pattern.sub(f"[REDACTED-{pattern_name.upper()}]", masked)
                if masked != value:
                    span._attributes[key] = masked
                    logger.info("Masked PII in span attribute '%s'", key)

    def shutdown(self):
        pass

    def force_flush(self, timeout_millis=None):
        pass


# ===========================================================================
# Custom Tools with Instrumented Spans
# ===========================================================================
@tool
def search_tickets(query: str, project: str = "SUPPORT") -> str:
    """Search for existing support tickets matching a query in the ticketing system."""
    with tracer.start_as_current_span(
        "tool.search_tickets",
        kind=SpanKind.CLIENT,
        attributes={
            "tool.name": "search_tickets",
            "tool.query": query,
            "tool.project": project,
            "deployment.version": AGENT_VERSION,
        },
    ) as span:
        start = time.monotonic()
        try:
            # --- Simulated ticket search ---
            logger.info("Searching tickets: project=%s, query='%s'", project, query)

            # Simulate varying latency
            time.sleep(0.1)

            results = [
                {
                    "ticket_id": "SUPPORT-1234",
                    "title": "Login page returns 500 error",
                    "status": "open",
                    "priority": "high",
                },
                {
                    "ticket_id": "SUPPORT-1235",
                    "title": "Password reset email not received",
                    "status": "in_progress",
                    "priority": "medium",
                },
            ]

            span.set_attribute("tool.result_count", len(results))
            span.set_status(StatusCode.OK)

            return json.dumps(results, indent=2)

        except Exception as exc:
            span.set_status(StatusCode.ERROR, str(exc))
            span.record_exception(exc)
            raise

        finally:
            duration_ms = (time.monotonic() - start) * 1000
            tool_call_duration.record(
                duration_ms, {"tool.name": "search_tickets", "tool.project": project}
            )


@tool
def create_ticket(
    title: str, description: str, priority: str = "medium", project: str = "SUPPORT"
) -> str:
    """Create a new support ticket in the ticketing system."""
    with tracer.start_as_current_span(
        "tool.create_ticket",
        kind=SpanKind.CLIENT,
        attributes={
            "tool.name": "create_ticket",
            "tool.project": project,
            "tool.priority": priority,
            "deployment.version": AGENT_VERSION,
        },
    ) as span:
        start = time.monotonic()
        try:
            logger.info(
                "Creating ticket: project=%s, priority=%s, title='%s'",
                project,
                priority,
                title,
            )
            time.sleep(0.15)

            ticket_id = f"{project}-{int(time.time()) % 10000}"
            result = {
                "ticket_id": ticket_id,
                "title": title,
                "status": "open",
                "priority": priority,
                "message": f"Ticket {ticket_id} created successfully.",
            }

            # Record custom metric
            ticket_counter.add(1, {"project": project, "priority": priority})

            span.set_attribute("tool.ticket_id", ticket_id)
            span.set_status(StatusCode.OK)
            span.add_event("ticket_created", {"ticket_id": ticket_id})

            return json.dumps(result, indent=2)

        except Exception as exc:
            span.set_status(StatusCode.ERROR, str(exc))
            span.record_exception(exc)
            raise

        finally:
            duration_ms = (time.monotonic() - start) * 1000
            tool_call_duration.record(
                duration_ms, {"tool.name": "create_ticket", "tool.project": project}
            )


@tool
def get_customer_info(customer_id: str) -> str:
    """Retrieve customer information by customer ID."""
    with tracer.start_as_current_span(
        "tool.get_customer_info",
        kind=SpanKind.CLIENT,
        attributes={
            "tool.name": "get_customer_info",
            # NOTE: We use customer_id (opaque ID), NOT the customer's name/email.
            # PII should never be set as a span attribute directly.
            "tool.customer_id": customer_id,
            "deployment.version": AGENT_VERSION,
        },
    ) as span:
        start = time.monotonic()
        try:
            logger.info("Fetching customer info: customer_id=%s", customer_id)
            time.sleep(0.05)

            info = {
                "customer_id": customer_id,
                "name": "Jane Doe",
                "plan": "enterprise",
                "account_age_days": 456,
                "open_tickets": 3,
            }

            span.set_attribute("customer.plan", info["plan"])
            span.set_attribute("customer.account_age_days", info["account_age_days"])
            span.set_status(StatusCode.OK)

            return json.dumps(info, indent=2)

        except Exception as exc:
            span.set_status(StatusCode.ERROR, str(exc))
            span.record_exception(exc)
            raise

        finally:
            duration_ms = (time.monotonic() - start) * 1000
            tool_call_duration.record(
                duration_ms, {"tool.name": "get_customer_info"}
            )


# ===========================================================================
# Agent Configuration
# ===========================================================================
SYSTEM_PROMPT = """You are a helpful IT support agent. You can:
1. Search for existing support tickets using search_tickets
2. Create new support tickets using create_ticket
3. Look up customer information using get_customer_info

When a user reports an issue:
- First check if a similar ticket already exists
- If yes, reference the existing ticket
- If no, create a new ticket with appropriate priority
- Always be empathetic and professional

Priority guidelines:
- critical: service is completely down for multiple users
- high: major functionality is broken for some users
- medium: a feature is degraded but workarounds exist
- low: cosmetic issues or feature requests
"""

model = BedrockModel(model_id=MODEL_ID)

agent = Agent(
    model=model,
    tools=[search_tickets, create_ticket, get_customer_info],
    system_prompt=SYSTEM_PROMPT,
)


# ===========================================================================
# AgentCore Runtime Entrypoint
# ===========================================================================
app = BedrockAgentCoreApp()


@app.entrypoint
def handle_request(payload: Dict[str, Any]) -> str:
    """
    Main entrypoint for the AgentCore Runtime.

    This function:
      1. Extracts the user prompt and optional session/customer metadata
      2. Sets up OTEL baggage for session correlation
      3. Creates a root span with metadata tags
      4. Invokes the agent
      5. Records token usage metrics
      6. Returns the agent's response
    """
    prompt = payload.get("prompt", "")
    session_id = payload.get("session_id", "unknown")
    customer_id = payload.get("customer_id", "anonymous")
    request_source = payload.get("source", "api")

    # -----------------------------------------------------------------------
    # Propagate session ID via OTEL baggage so all downstream spans can
    # access it (including cross-service calls).
    # -----------------------------------------------------------------------
    ctx = baggage.set_baggage("session.id", session_id)
    ctx = baggage.set_baggage("customer.id", customer_id, context=ctx)
    token = context.attach(ctx)

    try:
        with tracer.start_as_current_span(
            "agent.handle_request",
            kind=SpanKind.SERVER,
            attributes={
                # --- Standard attributes ---
                "agent.name": "support-ticket-agent",
                "agent.version": AGENT_VERSION,
                "deployment.environment": DEPLOYMENT_ENV,
                # --- Request metadata ---
                "request.source": request_source,
                "request.prompt_length": len(prompt),
                # --- Session correlation ---
                "session.id": session_id,
                "customer.id": customer_id,
            },
        ) as span:

            logger.info(
                "Processing request: session=%s, customer=%s, prompt_length=%d",
                session_id,
                customer_id,
                len(prompt),
            )

            # --- Invoke the agent ---
            with tracer.start_as_current_span("agent.invoke_llm") as llm_span:
                response = agent(prompt)

                # Extract and record token usage if available
                if hasattr(response, "metrics") and response.metrics:
                    input_tokens = getattr(response.metrics, "input_tokens", 0)
                    output_tokens = getattr(response.metrics, "output_tokens", 0)

                    llm_span.set_attribute("llm.input_tokens", input_tokens)
                    llm_span.set_attribute("llm.output_tokens", output_tokens)
                    llm_span.set_attribute("llm.model_id", MODEL_ID)

                    token_usage_counter.add(
                        input_tokens + output_tokens,
                        {"model": MODEL_ID, "direction": "total"},
                    )

            # --- Extract the response text ---
            response_text = response.message["content"][0]["text"]

            span.set_attribute("response.length", len(response_text))
            span.set_status(StatusCode.OK)
            span.add_event("request_completed", {
                "session.id": session_id,
                "response_length": len(response_text),
            })

            logger.info(
                "Request completed: session=%s, response_length=%d",
                session_id,
                len(response_text),
            )

            return response_text

    except Exception as exc:
        logger.error("Request failed: session=%s, error=%s", session_id, exc)
        # The current span (if active) will be marked as errored by ADOT.
        # Re-raise so the Runtime returns a proper error response.
        raise

    finally:
        context.detach(token)


# ===========================================================================
# Main
# ===========================================================================
if __name__ == "__main__":
    app.run()
