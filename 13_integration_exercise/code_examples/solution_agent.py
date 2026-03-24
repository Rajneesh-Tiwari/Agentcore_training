"""
Module 13 -- Integration Exercise: Team Knowledge Assistant (SOLUTION)
======================================================================
REFERENCE SOLUTION -- Do not look at this until you have attempted the
starter code yourself. Use this to check your work or unblock yourself.

Framework: Strands Agents
Services:  Runtime, Memory, Gateway, Policy, Observability
"""

# ========================== SOLUTION ================================

import os
import json
import logging
from typing import Any

# ------------------------------------------------------------------
# AgentCore SDK imports
# ------------------------------------------------------------------
from bedrock_agentcore.runtime import AgentCoreApp
from bedrock_agentcore.memory import MemoryClient
from bedrock_agentcore.gateway import GatewayClient
from bedrock_agentcore.observability import tracer

# Framework imports (Strands Agents)
from strands import Agent
from strands.tools import tool

# ------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------
AGENT_NAME = "team-knowledge-assistant"
MEMORY_STORE_NAME = "team_knowledge"
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

OBSERVABILITY_METADATA = {
    "team_name": os.environ.get("TEAM_NAME", "my-team"),
    "environment": os.environ.get("ENVIRONMENT", "dev"),
    "use_case": "knowledge_assistant",
}

# ------------------------------------------------------------------
# System Prompt
# ------------------------------------------------------------------
SYSTEM_PROMPT = """You are a Team Knowledge Assistant. Your responsibilities:

1. Answer questions by searching the team's shared knowledge base.
2. Save new knowledge entries when a user asks you to remember something.
3. Look up real-time external information when needed (weather, news, etc.).
4. You can READ and CREATE knowledge entries, but you must NEVER DELETE them.
   If a user asks to delete something, politely decline and explain that
   deletion is not permitted by policy.
5. Maintain a friendly, professional conversation and remember context.

Available tools:
- save_knowledge: Save a new entry to the team knowledge base.
- search_knowledge: Search the team knowledge base for relevant entries.
- external_lookup: Query an external data source via the Gateway.

Always cite which tool you used when answering from the knowledge base or
an external source."""

# ------------------------------------------------------------------
# Global clients (initialized once, reused across requests)
# ------------------------------------------------------------------
memory_client: MemoryClient = None
gateway_client: GatewayClient = None


# ==================================================================
# MEMORY SETUP
# ==================================================================

def create_memory_client() -> MemoryClient:
    """
    Initialize the AgentCore Memory client with both short-term
    and long-term memory capabilities.
    """
    client = MemoryClient(
        region=AWS_REGION,
        memory_store=MEMORY_STORE_NAME,
    )
    return client


# ==================================================================
# GATEWAY TOOL SETUP
# ==================================================================

def create_gateway_client() -> GatewayClient:
    """
    Initialize the AgentCore Gateway client.
    The external tool (e.g., a weather API) must already be registered
    in the AgentCore console or via the SDK before this agent runs.
    """
    client = GatewayClient(region=AWS_REGION)
    return client


# ==================================================================
# TOOL DEFINITIONS
# ==================================================================

@tool
def save_knowledge(entry: str) -> str:
    """
    Save a knowledge entry to the team's long-term memory store.

    Args:
        entry: The text content to save (e.g., "Standup is at 9:15 AM").
    Returns:
        Confirmation message.
    """
    global memory_client
    memory_client.save(
        content=entry,
        memory_store=MEMORY_STORE_NAME,
        metadata={"source": "user", "type": "knowledge"},
    )
    return f"Saved to knowledge base: {entry}"


@tool
def search_knowledge(query: str) -> str:
    """
    Search the team's long-term memory store for relevant entries.

    Args:
        query: The search query (e.g., "when is standup?").
    Returns:
        Matching knowledge entries or a not-found message.
    """
    global memory_client
    results = memory_client.search(
        query=query,
        memory_store=MEMORY_STORE_NAME,
        max_results=5,
    )
    if results:
        entries = [r.content for r in results]
        return "\n".join(entries)
    return "No matching knowledge entries found."


@tool
def external_lookup(query: str) -> str:
    """
    Query an external data source via the AgentCore Gateway.

    This example uses a weather API registered as a Gateway tool.
    Replace 'weather_api' with whatever tool name you registered.

    Args:
        query: The lookup query (e.g., "weather in Seattle").
    Returns:
        Response from the external tool.
    """
    global gateway_client
    response = gateway_client.invoke_tool(
        tool_name="weather_api",
        parameters={"query": query},
    )
    return response.get("result", "No result returned from external tool.")


# ==================================================================
# POLICY SETUP
# ==================================================================

CEDAR_POLICY = """
// Team Knowledge Assistant Policy
// Permits: read (search) and create (save) on all resources.
// Denies:  delete on all resources.

permit(
    principal,
    action in [Action::"read", Action::"create"],
    resource
);

forbid(
    principal,
    action == Action::"delete",
    resource
);
"""


def attach_policy(app: AgentCoreApp) -> None:
    """
    Attach the Cedar policy to the agent so tool calls are
    intercepted and enforced at runtime.
    """
    app.attach_policy(
        policy=CEDAR_POLICY,
        description="Read and create only -- no deletions permitted",
    )


# ==================================================================
# OBSERVABILITY SETUP
# ==================================================================

def add_observability_metadata(span) -> None:
    """
    Add custom metadata tags to the current trace span for
    filtering and attribution in CloudWatch.
    """
    for key, value in OBSERVABILITY_METADATA.items():
        span.set_attribute(key, value)


# ==================================================================
# AGENT CREATION
# ==================================================================

def create_agent(session_id: str) -> Agent:
    """
    Build the Strands Agent with all tools, memory, and
    observability configured.

    Args:
        session_id: Unique identifier for this conversation session.
    Returns:
        A configured Agent instance ready to handle queries.
    """
    global memory_client, gateway_client

    # Initialize clients if not already done
    if memory_client is None:
        memory_client = create_memory_client()
    if gateway_client is None:
        gateway_client = create_gateway_client()

    # Build the agent with session-scoped short-term memory
    agent = Agent(
        system_prompt=SYSTEM_PROMPT,
        tools=[save_knowledge, search_knowledge, external_lookup],
        memory=memory_client.session(session_id),
    )
    return agent


# ==================================================================
# REQUEST HANDLER
# ==================================================================

def handle_request(session_id: str, user_message: str) -> str:
    """
    Process a single user message within a session.

    Args:
        session_id: The conversation session ID.
        user_message: The user's input text.
    Returns:
        The agent's response text.
    """
    with tracer.start_as_current_span("handle_request") as span:
        # -- Observability: tag the span with custom metadata --
        add_observability_metadata(span)
        span.set_attribute("session_id", session_id)
        span.set_attribute("user_message_length", len(user_message))

        # -- Create agent and invoke --
        agent = create_agent(session_id)
        response = agent(user_message)

        # -- Tag the response length for monitoring --
        response_text = str(response)
        span.set_attribute("response_length", len(response_text))

        return response_text


# ==================================================================
# AGENTCORE RUNTIME ENTRY POINT
# ==================================================================

def main():
    """
    Create the AgentCore application, attach the policy,
    register the request handler, and start serving.
    """
    logging.info("Starting Team Knowledge Assistant on AgentCore Runtime...")

    # 1. Create the AgentCore application
    app = AgentCoreApp(name=AGENT_NAME)

    # 2. Attach the Cedar policy for read/create-only enforcement
    attach_policy(app)
    logging.info("Cedar policy attached: read and create permitted, delete denied.")

    # 3. Register the HTTP request handler
    @app.route("/invoke")
    def invoke(request):
        session_id = request.get("session_id", "default")
        user_message = request.get("message", "")

        if not user_message:
            return {"error": "No message provided. Include a 'message' field."}

        response = handle_request(session_id, user_message)
        return {
            "session_id": session_id,
            "response": response,
        }

    # 4. Health check endpoint (useful for monitoring)
    @app.route("/health")
    def health(request):
        return {"status": "healthy", "agent": AGENT_NAME}

    # 5. Start serving
    logging.info(f"Agent '{AGENT_NAME}' is ready. Listening for requests...")
    app.serve()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
