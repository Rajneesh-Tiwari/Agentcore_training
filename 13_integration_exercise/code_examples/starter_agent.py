"""
Module 13 -- Integration Exercise: Team Knowledge Assistant (STARTER)
=====================================================================
Fill in the TODO sections to build a working Team Knowledge Assistant
that uses AgentCore Runtime, Memory, Gateway, Policy, and Observability.

Framework: Strands Agents (swap if you prefer LangGraph, CrewAI, etc.)
"""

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

# Framework imports (Strands Agents -- replace if using another framework)
from strands import Agent
from strands.tools import tool

# ------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------
AGENT_NAME = "team-knowledge-assistant"
MEMORY_STORE_NAME = "team_knowledge"
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

# Custom observability metadata -- used for tracing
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
5. Maintain a friendly, professional conversation and remember context.

Available tools:
- save_knowledge: Save a new entry to the team knowledge base.
- search_knowledge: Search the team knowledge base for relevant entries.
- external_lookup: Query an external data source via the Gateway.

Always cite which tool you used when answering from the knowledge base or
an external source."""


# ==================================================================
# MEMORY SETUP
# ==================================================================

def create_memory_client() -> MemoryClient:
    """
    Initialize the AgentCore Memory client with both short-term
    and long-term memory capabilities.
    """
    # TODO: Create and return a MemoryClient configured with:
    #   - Short-term memory scoped to session_id
    #   - Long-term memory using MEMORY_STORE_NAME
    #
    # Hint:
    #   client = MemoryClient(
    #       region=AWS_REGION,
    #       memory_store=MEMORY_STORE_NAME,
    #   )
    #   return client
    raise NotImplementedError("TODO: Implement create_memory_client()")


# ==================================================================
# GATEWAY TOOL SETUP
# ==================================================================

def create_gateway_client() -> GatewayClient:
    """
    Initialize the AgentCore Gateway client and register your
    external tool endpoint.
    """
    # TODO: Create and return a GatewayClient.
    #
    # Hint:
    #   client = GatewayClient(region=AWS_REGION)
    #   return client
    raise NotImplementedError("TODO: Implement create_gateway_client()")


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
    # TODO: Use the memory client to save `entry` to long-term memory.
    #
    # Hint:
    #   memory_client.save(
    #       content=entry,
    #       memory_store=MEMORY_STORE_NAME,
    #       metadata={"source": "user", "type": "knowledge"},
    #   )
    #   return f"Saved to knowledge base: {entry}"
    raise NotImplementedError("TODO: Implement save_knowledge()")


@tool
def search_knowledge(query: str) -> str:
    """
    Search the team's long-term memory store for relevant entries.

    Args:
        query: The search query (e.g., "when is standup?").
    Returns:
        Matching knowledge entries or a not-found message.
    """
    # TODO: Use the memory client to search long-term memory.
    #
    # Hint:
    #   results = memory_client.search(
    #       query=query,
    #       memory_store=MEMORY_STORE_NAME,
    #       max_results=5,
    #   )
    #   if results:
    #       return "\n".join([r.content for r in results])
    #   return "No matching knowledge entries found."
    raise NotImplementedError("TODO: Implement search_knowledge()")


@tool
def external_lookup(query: str) -> str:
    """
    Query an external data source via the AgentCore Gateway.

    Args:
        query: The lookup query (e.g., "weather in Seattle").
    Returns:
        Response from the external tool.
    """
    # TODO: Use the gateway client to invoke your registered external tool.
    #
    # Hint:
    #   response = gateway_client.invoke_tool(
    #       tool_name="weather_api",  # or whatever you registered
    #       parameters={"query": query},
    #   )
    #   return response.get("result", "No result returned.")
    raise NotImplementedError("TODO: Implement external_lookup()")


# ==================================================================
# POLICY SETUP
# ==================================================================

CEDAR_POLICY = """
// TODO: Write your Cedar policy here.
// Requirements:
//   - Permit read actions on all tools
//   - Permit create actions on the knowledge base
//   - Deny delete actions on all tools
//
// Hint -- a minimal Cedar policy:
//
// permit(
//     principal,
//     action in [Action::"read", Action::"create"],
//     resource
// );
//
// forbid(
//     principal,
//     action == Action::"delete",
//     resource
// );
"""


def attach_policy(app: AgentCoreApp) -> None:
    """
    Attach the Cedar policy to the agent so tool calls are
    intercepted and enforced at runtime.
    """
    # TODO: Attach CEDAR_POLICY to the AgentCore app.
    #
    # Hint:
    #   app.attach_policy(
    #       policy=CEDAR_POLICY,
    #       description="Read and create only -- no deletions permitted",
    #   )
    raise NotImplementedError("TODO: Implement attach_policy()")


# ==================================================================
# OBSERVABILITY SETUP
# ==================================================================

def add_observability_metadata(span) -> None:
    """
    Add custom metadata tags to the current trace span for
    filtering and attribution in CloudWatch.
    """
    # TODO: Set custom attributes on the span.
    #
    # Hint:
    #   for key, value in OBSERVABILITY_METADATA.items():
    #       span.set_attribute(key, value)
    raise NotImplementedError("TODO: Implement add_observability_metadata()")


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
    # TODO: Assemble and return the agent.
    #
    # Steps:
    #   1. Create memory client and configure session-scoped short-term memory
    #   2. Create gateway client
    #   3. Build the Agent with system_prompt, tools, and memory
    #   4. Return the agent
    #
    # Hint:
    #   memory_client = create_memory_client()
    #   gateway_client = create_gateway_client()
    #
    #   agent = Agent(
    #       system_prompt=SYSTEM_PROMPT,
    #       tools=[save_knowledge, search_knowledge, external_lookup],
    #       memory=memory_client.session(session_id),
    #   )
    #   return agent
    raise NotImplementedError("TODO: Implement create_agent()")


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
    # TODO: Create a trace span, add observability metadata,
    #       invoke the agent, and return the response.
    #
    # Hint:
    #   with tracer.start_as_current_span("handle_request") as span:
    #       add_observability_metadata(span)
    #       span.set_attribute("session_id", session_id)
    #
    #       agent = create_agent(session_id)
    #       response = agent(user_message)
    #       return str(response)
    raise NotImplementedError("TODO: Implement handle_request()")


# ==================================================================
# AGENTCORE RUNTIME ENTRY POINT
# ==================================================================

def main():
    """
    Create the AgentCore application, attach the policy,
    register the request handler, and start serving.
    """
    # TODO: Wire everything together and start the Runtime app.
    #
    # Hint:
    #   app = AgentCoreApp(name=AGENT_NAME)
    #   attach_policy(app)
    #
    #   @app.route("/invoke")
    #   def invoke(request):
    #       session_id = request.get("session_id", "default")
    #       user_message = request.get("message", "")
    #       response = handle_request(session_id, user_message)
    #       return {"response": response}
    #
    #   app.serve()
    raise NotImplementedError("TODO: Implement main()")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
