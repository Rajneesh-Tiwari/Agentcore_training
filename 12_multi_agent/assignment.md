# Module 12 -- Multi-Agent Communication: Assignment

> **Time estimate**: 45-60 minutes
>
> **Objective**: Deploy two specialist agents using the A2A protocol and build
> a simple orchestrator that delegates tasks between them.

---

## Scenario

You are building a **research assistant system** composed of three components:

1. **Calculator Agent** (A2A) -- handles math questions and unit conversions.
2. **Knowledge Agent** (A2A) -- answers questions about a domain knowledge base.
3. **Orchestrator** -- receives user requests and routes them to the appropriate specialist.

---

## Prerequisites

- Python 3.10+
- AWS account with AgentCore access (or run locally for development)
- Packages installed:
  ```bash
  pip install strands-agents[a2a] bedrock-agentcore strands-agents-tools
  pip install fastapi uvicorn httpx
  ```

---

## Tasks

### Task 1: Build the Calculator Agent (15 min)

Create `calculator_agent.py` -- an A2A agent that can:
- Evaluate arithmetic expressions (addition, subtraction, multiplication, division).
- Convert between at least 3 pairs of units (e.g., km/miles, kg/lbs, Celsius/Fahrenheit).

**Requirements**:
- Use the A2A protocol (port 9000).
- Expose an Agent Card at `/.well-known/agent-card.json`.
- Include a `/ping` health check endpoint.
- Define at least two tools: one for calculation, one for unit conversion.

**Hint**: Use `code_examples/a2a_agent.py` as a starting point.

**Verification**:
```bash
# Start the agent
python calculator_agent.py

# In another terminal, verify the Agent Card:
curl http://localhost:9000/.well-known/agent-card.json | jq .

# Test a calculation:
curl -X POST http://localhost:9000/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-1",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "What is 256 * 3.14?"}],
        "messageId": "msg-001"
      }
    }
  }'
```

---

### Task 2: Build the Knowledge Agent (15 min)

Create `knowledge_agent.py` -- an A2A agent that can:
- Answer questions about a topic of your choice (e.g., AWS services, programming languages, or a hobby).
- Store at least 5 knowledge entries.
- Search the knowledge base by keyword.

**Requirements**:
- Use the A2A protocol (port 9001 for local testing to avoid conflict with the calculator agent).
- Expose an Agent Card with a `skills` section that describes the knowledge domain.
- The agent should be able to say "I don't know" when the question is outside its domain.

**Verification**:
```bash
python knowledge_agent.py

curl http://localhost:9001/.well-known/agent-card.json | jq .

curl -X POST http://localhost:9001/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-2",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "Tell me about your knowledge domain"}],
        "messageId": "msg-002"
      }
    }
  }'
```

---

### Task 3: Build the Orchestrator (15 min)

Create `my_orchestrator.py` -- an HTTP agent that:
- Receives user requests on port 8080 at `/invocations`.
- Analyzes the request to determine which specialist agent to call.
- Calls the appropriate agent via A2A JSON-RPC.
- Returns the specialist's response to the user.

**Requirements**:
- Route math/calculation requests to the Calculator Agent.
- Route knowledge/information requests to the Knowledge Agent.
- If a request could involve both agents, call them in parallel and aggregate results.
- Handle errors gracefully (if a specialist agent is unreachable, return a meaningful error).

**Hint**: Use `code_examples/orchestrator.py` as a reference for the routing and A2A calling patterns.

**Verification**:
```bash
# Start all three agents (in separate terminals):
python calculator_agent.py    # Port 9000
python knowledge_agent.py     # Port 9001
python my_orchestrator.py     # Port 8080

# Test routing to calculator:
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"message": "Calculate 100 divided by 7"}'

# Test routing to knowledge agent:
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"message": "What do you know about Python?"}'

# Test multi-agent routing:
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"message": "Calculate 2^10 and search for information about binary numbers"}'
```

---

### Bonus Task: Agent Discovery (10 min, optional)

Enhance your orchestrator to dynamically discover specialist agents:

1. On startup, fetch Agent Cards from all known agent URLs.
2. Parse the Agent Card `skills` and `description` fields.
3. Use the parsed information for routing decisions instead of hard-coded keyword lists.

This simulates how a production orchestrator would use Agent Cards for dynamic capability discovery.

---

## Deliverables

| File | Description |
|------|-------------|
| `calculator_agent.py` | A2A calculator agent with Agent Card |
| `knowledge_agent.py` | A2A knowledge agent with Agent Card |
| `my_orchestrator.py` | HTTP orchestrator that routes between the two agents |

---

## Evaluation Criteria

| Criterion | Points |
|-----------|--------|
| Calculator agent starts, serves Agent Card, and handles A2A messages | 25 |
| Knowledge agent starts, serves Agent Card, and handles A2A messages | 25 |
| Orchestrator correctly routes requests to the right specialist | 25 |
| Orchestrator handles parallel delegation and error cases | 15 |
| Code is clean, well-commented, and follows the patterns from the module | 10 |
| **Total** | **100** |

---

## Common Pitfalls

1. **Port conflicts**: Run each agent on a different port for local testing. In AgentCore Runtime, each agent gets its own container, so they all use their default port.

2. **Forgetting `/ping`**: AgentCore Runtime checks the `/ping` endpoint for health. If it is missing, your agent will not pass health checks.

3. **JSON-RPC format**: A2A uses JSON-RPC 2.0. Make sure your requests include `jsonrpc`, `id`, and `method` fields.

4. **Blocking calls**: Use `asyncio.gather()` for parallel agent calls. Do not call agents sequentially when they can run concurrently.

5. **Error handling**: Always handle the case where a specialist agent is down. The orchestrator should return a partial result rather than crashing.

---

## Extension Ideas (for further learning)

- Add a third specialist agent (e.g., a weather agent or code review agent).
- Implement SSE streaming so the orchestrator streams partial results as each specialist responds.
- Deploy all three agents to AgentCore Runtime and test end-to-end with OAuth authentication.
- Replace keyword-based routing with an LLM-based router that reads Agent Cards.
- Add an MCP-protocol agent alongside the A2A agents and have the orchestrator handle both protocols.
