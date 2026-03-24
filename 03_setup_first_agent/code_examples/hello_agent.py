"""
hello_agent.py — A minimal Amazon Bedrock AgentCore agent.

This file demonstrates the foundational pattern for every AgentCore agent:
  1. Import and instantiate BedrockAgentCoreApp.
  2. Define an entrypoint function with the @app.entrypoint decorator.
  3. Call app.run() to start the agent's HTTP server.

When deployed to AgentCore Runtime, the platform routes InvokeAgentRuntime
requests to the entrypoint function. Locally, it starts an HTTP server on
port 8080 that you can test with curl.

Usage (local):
    python3 hello_agent.py
    # Then in another terminal:
    curl -X POST http://localhost:8080/invoke \
      -H "Content-Type: application/json" \
      -d '{"prompt": "Hi there!"}'
"""

import datetime
from bedrock_agentcore.runtime import BedrockAgentCoreApp

# ---------------------------------------------------------------------------
# 1. Create the application instance.
#    BedrockAgentCoreApp handles:
#      - HTTP server lifecycle (health checks at /ping, invocation at /invoke)
#      - Session context propagation from AgentCore Runtime
#      - Protocol negotiation (HTTP, MCP, A2A)
# ---------------------------------------------------------------------------
app = BedrockAgentCoreApp()


# ---------------------------------------------------------------------------
# 2. Define the entrypoint.
#    The @app.entrypoint decorator registers this function as the handler
#    for every incoming invocation. It receives a dict payload and a context
#    object from AgentCore Runtime, and must return a dict.
# ---------------------------------------------------------------------------
@app.entrypoint
def hello_agent(payload: dict, context) -> dict:
    """
    A simple greeting agent that echoes the user's input.

    Parameters
    ----------
    payload : dict
        The request body sent by the caller. Common keys:
        - "prompt"            : The user's text input.
    context : object
        Session context provided by AgentCore Runtime. Includes:
        - context.session_id  : Unique session identifier.

    Returns
    -------
    dict
        A response dict that AgentCore serializes as JSON back to the caller.
    """
    # Extract user input with a sensible default.
    user_input = payload.get("prompt", "")
    session_id = getattr(context, "session_id", "local-session")

    # Build a greeting response.
    greeting = f"Hello from AgentCore! You said: '{user_input}'"
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # In a real agent you would call a foundation model here, e.g.:
    #   from strands import Agent
    #   agent = Agent(model="us.anthropic.claude-sonnet-4-20250514")
    #   result = agent(user_input)

    return {
        "response": greeting,
        "session_id": session_id,
        "timestamp": timestamp,
    }


# ---------------------------------------------------------------------------
# 3. Start the agent.
#    app.run() launches the HTTP server:
#      - In production (AgentCore Runtime): listens on port 8080 inside the
#        microVM, serving requests routed by the Runtime.
#      - Locally: starts a development server on http://localhost:8080.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run()
