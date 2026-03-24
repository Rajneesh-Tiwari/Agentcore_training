"""
Module 12 -- Multi-Agent Communication
Example: Orchestrator Delegating to Specialist Agents

This example demonstrates the hub-and-spoke orchestration pattern where a
central orchestrator agent:
  1. Receives a user request.
  2. Analyzes the request to determine which specialist agent(s) to invoke.
  3. Delegates work to specialist agents via A2A or MCP protocols.
  4. Aggregates results and returns a unified response.

Architecture:
                        +----------------+
                        |  ORCHESTRATOR  |
                        |  (this agent)  |
                        +---+----+---+---+
                            |    |   |
                  +---------+    |   +----------+
                  |              |              |
                  v              v              v
            +-----------+  +-----------+  +-----------+
            |   MATH    |  | RESEARCH  |  |  WRITER   |
            |   Agent   |  |   Agent   |  |   Agent   |
            |  (A2A)    |  |  (MCP)    |  |  (A2A)    |
            +-----------+  +-----------+  +-----------+

Prerequisites:
  pip install strands-agents bedrock-agentcore httpx a2a-sdk mcp

Deployment:
  pip install bedrock-agentcore-starter-toolkit
  agentcore configure -e orchestrator.py --protocol HTTP
  agentcore launch

Environment variables:
  MATH_AGENT_ARN     -- ARN of the deployed Math A2A agent
  RESEARCH_AGENT_ARN -- ARN of the deployed Research MCP agent
  WRITER_AGENT_ARN   -- ARN of the deployed Writer A2A agent
  BEARER_TOKEN       -- OAuth bearer token for AgentCore authentication
"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from uuid import uuid4

import httpx

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

REGION = os.environ.get("AWS_REGION", "us-west-2")
BEARER_TOKEN = os.environ.get("BEARER_TOKEN", "")
AGENTCORE_BASE_URL = f"https://bedrock-agentcore.{REGION}.amazonaws.com"


# ---------------------------------------------------------------------------
# Agent Registry -- defines the specialist agents the orchestrator can call
# ---------------------------------------------------------------------------


@dataclass
class AgentInfo:
    """Metadata about a specialist agent."""

    name: str
    arn: str
    protocol: str  # "a2a" or "mcp"
    description: str
    capabilities: list[str] = field(default_factory=list)


# In production, this registry could be populated dynamically by fetching
# Agent Cards or querying AgentCore Gateway's semantic search.
AGENT_REGISTRY: dict[str, AgentInfo] = {
    "math": AgentInfo(
        name="Math & Conversion Agent",
        arn=os.environ.get(
            "MATH_AGENT_ARN",
            "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/math-agent",
        ),
        protocol="a2a",
        description="Performs arithmetic calculations and unit conversions.",
        capabilities=["arithmetic", "unit_conversion", "math"],
    ),
    "research": AgentInfo(
        name="Research Assistant",
        arn=os.environ.get(
            "RESEARCH_AGENT_ARN",
            "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/research-agent",
        ),
        protocol="mcp",
        description="Searches knowledge bases, summarizes text, analyzes sentiment.",
        capabilities=["search", "summarize", "sentiment", "research"],
    ),
    "writer": AgentInfo(
        name="Writing Assistant",
        arn=os.environ.get(
            "WRITER_AGENT_ARN",
            "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/writer-agent",
        ),
        protocol="a2a",
        description="Drafts reports, emails, and documents from structured input.",
        capabilities=["writing", "drafting", "report", "email"],
    ),
}


# ---------------------------------------------------------------------------
# Protocol clients -- A2A and MCP communication
# ---------------------------------------------------------------------------


def _encode_arn(arn: str) -> str:
    """URL-encode an ARN for use in AgentCore runtime URLs."""
    return arn.replace(":", "%3A").replace("/", "%2F")


def _build_runtime_url(arn: str) -> str:
    """Build the AgentCore runtime invocation URL for a given agent ARN."""
    encoded_arn = _encode_arn(arn)
    return f"{AGENTCORE_BASE_URL}/runtimes/{encoded_arn}/invocations"


def _build_headers(session_id: str | None = None) -> dict[str, str]:
    """Build authentication headers for AgentCore requests."""
    headers = {"Content-Type": "application/json"}
    if BEARER_TOKEN:
        headers["Authorization"] = f"Bearer {BEARER_TOKEN}"
    if session_id:
        headers["X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"] = session_id
    return headers


async def call_a2a_agent(agent: AgentInfo, message: str) -> dict:
    """Send a message to an A2A agent and return the response.

    Uses the JSON-RPC message/send method for synchronous communication.

    Args:
        agent: The AgentInfo for the target A2A agent.
        message: The text message to send.

    Returns:
        A dict containing the agent's response.
    """
    url = _build_runtime_url(agent.arn)
    session_id = str(uuid4())
    headers = _build_headers(session_id)

    # JSON-RPC request following the A2A protocol
    payload = {
        "jsonrpc": "2.0",
        "id": f"req-{uuid4().hex[:8]}",
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "parts": [{"kind": "text", "text": message}],
                "messageId": uuid4().hex,
            }
        },
    }

    logger.info("Calling A2A agent '%s': %s", agent.name, message[:80])

    async with httpx.AsyncClient(timeout=300) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()

    logger.info("A2A agent '%s' responded", agent.name)
    return result


async def call_mcp_agent(agent: AgentInfo, tool_name: str, arguments: dict) -> dict:
    """Call a specific tool on an MCP agent.

    Args:
        agent: The AgentInfo for the target MCP agent.
        tool_name: The name of the MCP tool to invoke.
        arguments: The arguments to pass to the tool.

    Returns:
        A dict containing the tool's response.
    """
    # For a full MCP client, use the mcp library's streamablehttp_client.
    # This simplified version uses direct HTTP for demonstration.
    url = _build_runtime_url(agent.arn) + "?qualifier=DEFAULT"
    headers = _build_headers()

    # MCP uses JSON-RPC for tool calls
    payload = {
        "jsonrpc": "2.0",
        "id": f"req-{uuid4().hex[:8]}",
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments,
        },
    }

    logger.info(
        "Calling MCP tool '%s' on agent '%s'", tool_name, agent.name
    )

    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()

    logger.info("MCP tool '%s' responded", tool_name)
    return result


async def list_mcp_tools(agent: AgentInfo) -> list[dict]:
    """List available tools on an MCP agent.

    Args:
        agent: The AgentInfo for the target MCP agent.

    Returns:
        A list of tool descriptions.
    """
    url = _build_runtime_url(agent.arn) + "?qualifier=DEFAULT"
    headers = _build_headers()

    payload = {
        "jsonrpc": "2.0",
        "id": f"req-{uuid4().hex[:8]}",
        "method": "tools/list",
        "params": {},
    }

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()

    return result.get("result", {}).get("tools", [])


async def fetch_agent_card(agent: AgentInfo) -> dict | None:
    """Fetch the Agent Card from an A2A agent for discovery.

    Args:
        agent: The AgentInfo for the target A2A agent.

    Returns:
        The Agent Card as a dict, or None if unavailable.
    """
    url = _build_runtime_url(agent.arn) + "/.well-known/agent-card.json"
    headers = _build_headers(session_id=str(uuid4()))

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.warning("Could not fetch Agent Card for '%s': %s", agent.name, e)
        return None


# ---------------------------------------------------------------------------
# Routing logic -- determine which agent(s) to call
# ---------------------------------------------------------------------------

# Keyword-based routing (simplified). In production, use an LLM to analyze
# the user's request and decide which agents to delegate to.
ROUTING_KEYWORDS: dict[str, list[str]] = {
    "math": [
        "calculate", "math", "arithmetic", "add", "subtract", "multiply",
        "divide", "convert", "conversion", "unit", "formula", "equation",
    ],
    "research": [
        "search", "find", "look up", "research", "knowledge", "document",
        "summarize", "summary", "sentiment", "analyze",
    ],
    "writer": [
        "write", "draft", "compose", "report", "email", "document",
        "format", "create a", "prepare",
    ],
}


def route_request(user_message: str) -> list[str]:
    """Determine which specialist agents should handle this request.

    Uses keyword matching as a simple routing strategy. In production, you
    would use an LLM to analyze the request, or leverage AgentCore Gateway's
    semantic tool discovery.

    Args:
        user_message: The user's message text.

    Returns:
        A list of agent keys from AGENT_REGISTRY.
    """
    message_lower = user_message.lower()
    matched_agents = []

    for agent_key, keywords in ROUTING_KEYWORDS.items():
        for keyword in keywords:
            if keyword in message_lower:
                if agent_key not in matched_agents:
                    matched_agents.append(agent_key)
                break

    # Default to research if no match
    if not matched_agents:
        logger.info("No routing match found, defaulting to research agent")
        matched_agents = ["research"]

    logger.info("Routed to agents: %s", matched_agents)
    return matched_agents


# ---------------------------------------------------------------------------
# Orchestrator -- the main coordination logic
# ---------------------------------------------------------------------------


async def orchestrate(user_message: str) -> dict:
    """Main orchestration function: route, delegate, aggregate.

    This is the core of the hub-and-spoke pattern:
    1. Analyze the user's request to determine target agents.
    2. Dispatch to the relevant specialist agents (in parallel when possible).
    3. Aggregate results into a unified response.

    Args:
        user_message: The user's natural language request.

    Returns:
        A dict with the orchestrated response.
    """
    logger.info("=" * 60)
    logger.info("ORCHESTRATOR received: %s", user_message)
    logger.info("=" * 60)

    # Step 1: Route the request
    target_agents = route_request(user_message)

    # Step 2: Dispatch to specialist agents in parallel
    tasks = []
    for agent_key in target_agents:
        agent = AGENT_REGISTRY[agent_key]

        if agent.protocol == "a2a":
            # A2A agents receive the full user message and reason about it
            tasks.append(
                (agent_key, call_a2a_agent(agent, user_message))
            )
        elif agent.protocol == "mcp":
            # MCP agents require a specific tool call. The orchestrator
            # decides which tool to use based on the request.
            # In production, an LLM would make this decision.
            tasks.append(
                (
                    agent_key,
                    call_mcp_agent(
                        agent,
                        "search_knowledge_base",
                        {"query": user_message, "max_results": 3},
                    ),
                )
            )

    # Execute all agent calls concurrently
    results = {}
    agent_responses = await asyncio.gather(
        *[task for _, task in tasks],
        return_exceptions=True,
    )

    for (agent_key, _), response in zip(tasks, agent_responses):
        if isinstance(response, Exception):
            logger.error(
                "Agent '%s' failed: %s", agent_key, response
            )
            results[agent_key] = {
                "status": "error",
                "error": str(response),
            }
        else:
            results[agent_key] = {
                "status": "success",
                "response": response,
            }

    # Step 3: Aggregate results
    aggregated = {
        "request": user_message,
        "agents_consulted": target_agents,
        "results": results,
        "summary": _build_summary(target_agents, results),
    }

    logger.info("ORCHESTRATOR completed. Agents consulted: %s", target_agents)
    return aggregated


def _build_summary(agents: list[str], results: dict) -> str:
    """Build a human-readable summary from agent results.

    In production, you would use an LLM to synthesize the results into a
    coherent response. This simplified version concatenates results.
    """
    parts = []
    for agent_key in agents:
        agent = AGENT_REGISTRY[agent_key]
        result = results.get(agent_key, {})

        if result.get("status") == "success":
            parts.append(f"[{agent.name}]: Responded successfully.")
        else:
            parts.append(
                f"[{agent.name}]: Failed -- {result.get('error', 'unknown error')}"
            )

    return " | ".join(parts)


# ---------------------------------------------------------------------------
# HTTP server -- expose the orchestrator as an AgentCore HTTP agent
# ---------------------------------------------------------------------------

# The orchestrator itself is deployed as an HTTP-protocol agent on AgentCore
# (port 8080, path /invocations).

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    import uvicorn

    app = FastAPI(
        title="Multi-Agent Orchestrator",
        description="Hub-and-spoke orchestrator that delegates to specialist agents.",
    )

    @app.get("/ping")
    def health_check():
        """Health check endpoint required by AgentCore Runtime."""
        return {"status": "healthy"}

    @app.post("/invocations")
    async def handle_invocation(request: Request):
        """Handle incoming requests and delegate to specialist agents.

        Expected request body:
        {
            "message": "Your question or task here"
        }

        Returns aggregated results from all consulted specialist agents.
        """
        body = await request.json()
        user_message = body.get("message", "")

        if not user_message:
            return JSONResponse(
                status_code=400,
                content={"error": "Missing 'message' field in request body."},
            )

        result = await orchestrate(user_message)
        return JSONResponse(content=result)

except ImportError:
    logger.warning(
        "FastAPI/uvicorn not installed. HTTP server endpoint not available. "
        "Install with: pip install fastapi uvicorn"
    )
    app = None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        # Run a local demo without starting the HTTP server.
        # Requires the specialist agents to be running (locally or deployed).
        async def demo():
            print("\n--- Demo: Multi-Agent Orchestrator ---\n")

            # Example 1: Math request -> routes to math agent
            print("Request 1: 'Calculate 42 * 17 and convert to hexadecimal'")
            result1 = await orchestrate(
                "Calculate 42 * 17 and convert to hexadecimal"
            )
            print(json.dumps(result1, indent=2))

            print()

            # Example 2: Research request -> routes to research agent
            print("Request 2: 'Search for information about A2A protocol'")
            result2 = await orchestrate(
                "Search for information about A2A protocol"
            )
            print(json.dumps(result2, indent=2))

            print()

            # Example 3: Multi-agent request -> routes to both research and writer
            print(
                "Request 3: 'Research multi-agent patterns and write a summary report'"
            )
            result3 = await orchestrate(
                "Research multi-agent patterns and write a summary report"
            )
            print(json.dumps(result3, indent=2))

        asyncio.run(demo())
    elif app is not None:
        # Start the HTTP server for AgentCore deployment
        HOST = "0.0.0.0"
        PORT = 8080  # Required port for HTTP agents in AgentCore Runtime
        logger.info("Starting orchestrator HTTP server on %s:%d", HOST, PORT)
        uvicorn.run(app, host=HOST, port=PORT)
    else:
        print(
            "ERROR: FastAPI not installed. Run: pip install fastapi uvicorn\n"
            "Or run in demo mode: python orchestrator.py --demo"
        )
        sys.exit(1)


# ===========================================================================
# Usage examples
# ===========================================================================
#
# 1. Start the specialist agents first:
#      python a2a_agent.py          # Math agent on port 9000
#      python mcp_server_agent.py   # Research agent on port 8000
#
# 2a. Run the orchestrator as an HTTP server:
#      python orchestrator.py
#      curl -X POST http://localhost:8080/invocations \
#        -H "Content-Type: application/json" \
#        -d '{"message": "Calculate 100 * 5 and summarize the result"}'
#
# 2b. Or run in demo mode (sends pre-defined requests):
#      python orchestrator.py --demo
#
# 3. For AgentCore deployment:
#      agentcore configure -e orchestrator.py --protocol HTTP
#      agentcore launch
