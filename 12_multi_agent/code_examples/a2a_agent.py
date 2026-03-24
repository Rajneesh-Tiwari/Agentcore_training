"""
Module 12 -- Multi-Agent Communication
Example: A2A Agent with Agent Card

This example demonstrates how to create an agent that communicates using the
A2A (Agent-to-Agent) protocol on Amazon Bedrock AgentCore. The agent:
  1. Exposes an Agent Card at /.well-known/agent-card.json for discovery.
  2. Handles JSON-RPC messages via the A2A protocol.
  3. Uses the Strands Agents SDK with A2A support.

Prerequisites:
  pip install strands-agents[a2a] bedrock-agentcore strands-agents-tools uvicorn fastapi

Deployment:
  pip install bedrock-agentcore-starter-toolkit
  agentcore configure -e a2a_agent.py --protocol A2A
  agentcore launch

Local testing:
  python a2a_agent.py
  curl http://localhost:9000/.well-known/agent-card.json | jq .
  curl -X POST http://localhost:9000/ -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":"1","method":"message/send","params":{"message":{"role":"user","parts":[{"kind":"text","text":"What is 42 * 17?"}],"messageId":"msg-001"}}}'
"""

import logging
import os

import uvicorn
from fastapi import FastAPI
from strands import Agent
from strands.multiagent.a2a import A2AServer

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

HOST = "0.0.0.0"
PORT = 9000  # Required port for A2A agents in AgentCore Runtime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tools -- define the capabilities this agent provides
# ---------------------------------------------------------------------------


def calculator(expression: str) -> str:
    """Evaluate a mathematical expression and return the result.

    Args:
        expression: A mathematical expression to evaluate (e.g., '42 * 17').

    Returns:
        The result of the evaluation as a string.
    """
    try:
        # WARNING: In production, use a safe math parser instead of eval().
        # This is simplified for demonstration purposes.
        allowed_chars = set("0123456789+-*/.() ")
        if not all(c in allowed_chars for c in expression):
            return f"Error: Expression contains invalid characters: {expression}"
        result = eval(expression)  # noqa: S307
        return f"Result: {expression} = {result}"
    except Exception as e:
        return f"Error evaluating '{expression}': {e}"


def unit_converter(value: float, from_unit: str, to_unit: str) -> str:
    """Convert a value between common units.

    Args:
        value: The numeric value to convert.
        from_unit: The source unit (e.g., 'km', 'miles', 'kg', 'lbs').
        to_unit: The target unit.

    Returns:
        The converted value as a string.
    """
    conversion_factors = {
        ("km", "miles"): 0.621371,
        ("miles", "km"): 1.60934,
        ("kg", "lbs"): 2.20462,
        ("lbs", "kg"): 0.453592,
        ("celsius", "fahrenheit"): lambda v: v * 9 / 5 + 32,
        ("fahrenheit", "celsius"): lambda v: (v - 32) * 5 / 9,
        ("meters", "feet"): 3.28084,
        ("feet", "meters"): 0.3048,
    }

    key = (from_unit.lower(), to_unit.lower())
    if key not in conversion_factors:
        return f"Error: Conversion from '{from_unit}' to '{to_unit}' is not supported."

    factor = conversion_factors[key]
    if callable(factor):
        result = factor(value)
    else:
        result = value * factor

    return f"{value} {from_unit} = {result:.4f} {to_unit}"


# ---------------------------------------------------------------------------
# Agent creation
# ---------------------------------------------------------------------------

# The Strands Agent wraps the tools and connects to an LLM for reasoning.
# In production, configure the model provider via environment variables or
# the Strands model configuration.
agent = Agent(
    name="Math & Conversion Agent",
    description=(
        "A specialist agent that performs arithmetic calculations and unit "
        "conversions. It can evaluate mathematical expressions and convert "
        "between common units (distance, weight, temperature)."
    ),
    tools=[calculator, unit_converter],
    # Disable the default streaming callback handler since A2A manages
    # response delivery.
    callback_handler=None,
)

# ---------------------------------------------------------------------------
# A2A Server setup
# ---------------------------------------------------------------------------

# The runtime URL is injected by AgentCore when deployed. For local
# development, default to localhost.
runtime_url = os.environ.get("AGENTCORE_RUNTIME_URL", f"http://127.0.0.1:{PORT}/")
logger.info("Runtime URL: %s", runtime_url)

# Create the A2A server. Setting serve_at_root=True mounts the A2A
# endpoints at "/" regardless of the runtime URL path structure.
a2a_server = A2AServer(
    agent=agent,
    http_url=runtime_url,
    serve_at_root=True,
)

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Math & Conversion A2A Agent",
    description="An A2A-protocol agent for math and unit conversions.",
)


@app.get("/ping")
def health_check():
    """Health check endpoint required by AgentCore Runtime."""
    return {"status": "healthy"}


# Mount the A2A server at root -- this serves:
#   GET  /.well-known/agent-card.json  (Agent Card for discovery)
#   POST /                             (JSON-RPC message handling)
app.mount("/", a2a_server.to_fastapi_app())

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("Starting A2A agent on %s:%d", HOST, PORT)
    logger.info("Agent Card: http://%s:%d/.well-known/agent-card.json", HOST, PORT)
    logger.info("A2A Endpoint: http://%s:%d/", HOST, PORT)
    uvicorn.run(app, host=HOST, port=PORT)


# ===========================================================================
# Client usage example (for testing against this agent)
# ===========================================================================
#
# The code below shows how to invoke this agent from a Python client using
# the A2A client library. It is NOT part of the server -- run it separately.
#
# Prerequisites:
#   pip install a2a-sdk httpx
#
# Usage:
#   export AGENTCORE_RUNTIME_URL="http://localhost:9000/"
#   python -c "
#   import asyncio
#   from a2a_agent import send_message_to_agent
#   asyncio.run(send_message_to_agent('What is 256 / 16?'))
#   "
# ---------------------------------------------------------------------------

async def send_message_to_agent(text: str):
    """Send a message to this A2A agent and print the response.

    This is a standalone client function for testing purposes.
    """
    import httpx
    from uuid import uuid4

    from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
    from a2a.types import Message, Part, Role, TextPart

    runtime_url = os.environ.get("AGENTCORE_RUNTIME_URL", "http://localhost:9000/")
    bearer_token = os.environ.get("BEARER_TOKEN", "")
    session_id = str(uuid4())

    headers = {}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
        headers["X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"] = session_id

    async with httpx.AsyncClient(timeout=300, headers=headers) as httpx_client:
        # Step 1: Fetch Agent Card to discover capabilities
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=runtime_url)
        agent_card = await resolver.get_agent_card()
        logger.info("Agent Card: %s", agent_card.name)
        logger.info("Description: %s", agent_card.description)

        # Step 2: Create A2A client from the Agent Card
        config = ClientConfig(httpx_client=httpx_client, streaming=False)
        factory = ClientFactory(config)
        client = factory.create(agent_card)

        # Step 3: Send a message
        msg = Message(
            kind="message",
            role=Role.user,
            parts=[Part(TextPart(kind="text", text=text))],
            message_id=uuid4().hex,
        )

        logger.info("Sending: %s", text)
        async for event in client.send_message(msg):
            logger.info("Response: %s", event)
