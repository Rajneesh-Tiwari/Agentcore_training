# Module 12 -- Multi-Agent Communication

> **Goal**: Understand how Amazon Bedrock AgentCore enables multiple agents to
> discover, communicate, and collaborate using standardized protocols (A2A, MCP,
> HTTP). By the end of this module you should be able to design a multi-agent
> system, choose the right communication protocol for each link, and implement
> an orchestrator that delegates work to specialist agents.

---

## Table of Contents

1. [Why Multi-Agent Systems Matter](#1-why-multi-agent-systems-matter)
2. [Three Protocol Modes: HTTP, MCP, A2A](#2-three-protocol-modes-http-mcp-a2a)
3. [A2A Deep Dive](#3-a2a-deep-dive)
4. [MCP Deep Dive](#4-mcp-deep-dive)
5. [Agent Discovery](#5-agent-discovery)
6. [Orchestration Patterns](#6-orchestration-patterns)
7. [Bridging Note: AgentCore vs. Framework-Level Multi-Agent](#7-bridging-note-agentcore-vs-framework-level-multi-agent)
8. [When to Use A2A vs MCP vs HTTP](#8-when-to-use-a2a-vs-mcp-vs-http)
9. [Summary Cheat Sheet](#9-summary-cheat-sheet)

---

## 1. Why Multi-Agent Systems Matter

A single monolithic agent can handle simple tasks, but real-world enterprise
workflows demand capabilities that are difficult to pack into one agent:

| Challenge | Multi-Agent Solution |
|-----------|---------------------|
| **Specialization** | Each agent masters a narrow domain (finance, legal, code review) instead of being mediocre at everything. Smaller, focused system prompts produce better results. |
| **Division of labor** | Complex tasks decompose naturally: a "research" agent gathers data, an "analysis" agent interprets it, a "writing" agent produces the final report. Agents work in parallel where possible. |
| **Independent scaling** | A compute-heavy code-generation agent can scale to GPU instances while a lightweight triage agent runs on minimal resources. |
| **Independent deployment** | Teams own their agents. The finance team updates the finance agent without redeploying the HR agent. Different release cadences, different models, different frameworks. |
| **Fault isolation** | If one specialist agent fails, the orchestrator can retry, fall back, or route to an alternative -- the entire system does not crash. |
| **Security boundaries** | Agents can run with different IAM roles, different tool access, different Cedar policies. The PII-handling agent has access to customer data; the reporting agent does not. |

**The fundamental insight**: Multi-agent systems let you compose capabilities at
the *agent* level, not just at the *tool* level. An agent is a tool that can
reason, ask clarifying questions, and adapt its approach -- something a static
API endpoint cannot do.

---

## 2. Three Protocol Modes: HTTP, MCP, A2A

AgentCore Runtime natively supports three communication protocols. Each agent is
deployed with exactly one protocol, but an orchestrator can call agents that use
different protocols.

```
+------------------------------------------------------------------+
|                    AgentCore Runtime                               |
|                                                                   |
|  +----------------+   +----------------+   +------------------+   |
|  |  HTTP Agent    |   |  MCP Agent     |   |  A2A Agent       |   |
|  |  Port: 8080    |   |  Port: 8000    |   |  Port: 9000      |   |
|  |  Path:         |   |  Path: /mcp    |   |  Path: /          |   |
|  |   /invocations |   |                |   |                   |   |
|  |                |   |  Exposes:      |   |  Exposes:         |   |
|  |  Req/Resp or   |   |  - Tools       |   |  - Agent Card     |   |
|  |  streaming     |   |  - Resources   |   |  - JSON-RPC tasks |   |
|  |                |   |  - Prompts     |   |  - SSE streaming  |   |
|  +----------------+   +----------------+   +------------------+   |
+------------------------------------------------------------------+
```

| Aspect | HTTP | MCP | A2A |
|--------|------|-----|-----|
| **Port** | 8080 | 8000 | 9000 |
| **Path** | `/invocations` | `/mcp` | `/` (root) |
| **Wire format** | Free-form JSON (you define the schema) | MCP standard (JSON-RPC) | A2A standard (JSON-RPC) |
| **Discovery** | None built-in | `tools/list`, `resources/list` | Agent Card at `/.well-known/agent-card.json` |
| **Interaction model** | Request/response or streaming | Tool calls and resource reads | Task lifecycle with multi-turn |
| **Best for** | Simple integrations, legacy services | Exposing discrete capabilities (tools, data) | Peer-to-peer agent collaboration with rich state |

---

## 3. A2A Deep Dive

### 3.1 What Is A2A?

The **Agent-to-Agent (A2A)** protocol is an open standard (see
[a2a-protocol.org](https://a2a-protocol.org/)) that enables agents built on
*any* framework to communicate. AgentCore provides enterprise-grade A2A support
with transparent proxying, SigV4/OAuth authentication, and session management.

### 3.2 Agent Cards

An **Agent Card** is a JSON metadata document that describes an agent's
capabilities, enabling automatic discovery. It lives at a well-known URL:

```
/.well-known/agent-card.json
```

A typical Agent Card contains:

```json
{
  "name": "Calculator Agent",
  "description": "Performs arithmetic operations: add, subtract, multiply, divide.",
  "url": "https://bedrock-agentcore.us-west-2.amazonaws.com/runtimes/<ARN>/invocations/",
  "version": "1.0.0",
  "capabilities": {
    "streaming": true,
    "pushNotifications": false
  },
  "skills": [
    {
      "id": "arithmetic",
      "name": "Arithmetic",
      "description": "Basic math operations",
      "examples": ["What is 42 * 17?", "Calculate 1000 / 7"]
    }
  ],
  "authentication": {
    "schemes": ["bearer"]
  }
}
```

**Retrieving an Agent Card** (Python):

```python
import os, json, requests
from uuid import uuid4
from urllib.parse import quote

def fetch_agent_card():
    agent_arn = os.environ["AGENT_ARN"]
    bearer_token = os.environ["BEARER_TOKEN"]
    escaped_arn = quote(agent_arn, safe="")

    url = (
        f"https://bedrock-agentcore.us-west-2.amazonaws.com"
        f"/runtimes/{escaped_arn}/invocations/.well-known/agent-card.json"
    )
    headers = {
        "Authorization": f"Bearer {bearer_token}",
        "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": str(uuid4()),
    }
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.json()
```

### 3.3 Task Lifecycle

A2A models work as **tasks** that progress through well-defined states:

```
                  +---> completed
                  |
submitted ---> working ---+---> failed
                  |
                  +---> input-required ---> (client sends more input)
                                |
                                +---> working ---> ...
```

| State | Meaning |
|-------|---------|
| **submitted** | The client has sent a `message/send` or `message/sendStream` request. The server has accepted it. |
| **working** | The agent is actively processing. During streaming, intermediate artifacts and status updates flow to the client. |
| **input-required** | The agent needs clarification or additional information from the client before it can continue. The client can respond, returning the task to `working`. |
| **completed** | The agent has finished successfully. The response contains the final result. |
| **failed** | Something went wrong. The response contains an error description. |

**Key points**:

- Tasks are **resumable**. If a task enters `input-required`, the client sends
  additional messages referencing the same task ID, and the agent continues.
- Tasks can produce **artifacts** (files, structured data) at any point during
  the `working` state.
- Each state transition is communicated via JSON-RPC responses or SSE events.

### 3.4 JSON-RPC Message Format

A2A uses JSON-RPC 2.0 over HTTP. The two primary methods are:

**Synchronous** -- `message/send`:
```json
{
  "jsonrpc": "2.0",
  "id": "req-001",
  "method": "message/send",
  "params": {
    "message": {
      "role": "user",
      "parts": [
        { "kind": "text", "text": "What is 101 * 11?" }
      ],
      "messageId": "msg-abc-123"
    }
  }
}
```

**Streaming** -- `message/sendStream`:
```json
{
  "jsonrpc": "2.0",
  "id": "req-002",
  "method": "message/sendStream",
  "params": {
    "message": {
      "role": "user",
      "parts": [
        { "kind": "text", "text": "Write a detailed analysis of Q4 results." }
      ],
      "messageId": "msg-def-456"
    }
  }
}
```

### 3.5 SSE Streaming

When using `message/sendStream`, the server returns a **Server-Sent Events
(SSE)** stream. Each event corresponds to a state transition or partial result:

```
event: task-status-update
data: {"taskId": "task-001", "status": "working"}

event: task-artifact-update
data: {"taskId": "task-001", "artifact": {"kind": "text", "text": "Preliminary finding..."}}

event: task-status-update
data: {"taskId": "task-001", "status": "completed"}

event: task-artifact-update
data: {"taskId": "task-001", "artifact": {"kind": "text", "text": "Final analysis..."}}
```

SSE streaming enables:
- **Real-time progress**: The client can render partial results as they arrive.
- **Cancellation**: The client can close the connection to signal it no longer
  needs the result.
- **Back-pressure**: Standard HTTP streaming semantics apply.

### 3.6 Push Notifications

For long-running tasks, A2A supports **push notifications** where the server
sends updates to a client-specified webhook URL instead of holding an open
connection:

1. Client includes a `pushNotification` configuration in the request with a
   callback URL.
2. Server returns immediately with task status `submitted`.
3. As the task progresses, the server POSTs status updates to the callback URL.
4. Client polls or listens at the callback URL for updates.

This is useful when tasks may take minutes or hours (e.g., data pipeline
execution, human-in-the-loop approval).

### 3.7 Multi-Turn Conversations

A2A natively supports multi-turn interactions:

```
Client                          A2A Agent
  |                                |
  |--- message/send (question) --->|
  |<-- status: input-required -----|  (agent needs clarification)
  |                                |
  |--- message/send (answer) ----->|  (same task ID)
  |<-- status: working ------------|
  |<-- status: completed ----------|  (final result)
```

The `input-required` state is the key mechanism. When an agent determines it
needs more information:

1. It returns a response with `status: input-required` and a message explaining
   what it needs.
2. The client sends another `message/send` referencing the same task.
3. The agent resumes processing.

This can happen multiple times within a single task, enabling complex
conversational workflows between agents.

### 3.8 Authentication in A2A

AgentCore adds enterprise authentication on top of the open A2A protocol:

| Method | Header |
|--------|--------|
| **OAuth 2.0** | `Authorization: Bearer <token>` |
| **AWS SigV4** | Standard AWS signature headers |
| **Session tracking** | `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: <uuid>` |

The AgentCore proxy handles token validation before the request reaches your
agent container -- your agent code does not need to implement auth logic.

### 3.9 Error Handling

A2A uses JSON-RPC error codes mapped to AgentCore exceptions:

| JSON-RPC Code | AgentCore Exception | HTTP Status |
|---------------|---------------------|-------------|
| N/A | `AccessDeniedException` | 403 |
| -32501 | `ResourceNotFoundException` | 404 |
| -32502 | `ValidationException` | 400 |
| -32503 | `ThrottlingException` | 429 |
| -32503 | `ServiceQuotaExceededException` | 429 |
| -32504 | `ResourceConflictException` | 409 |
| -32505 | `RuntimeClientError` | 424 |

---

## 4. MCP Deep Dive

### 4.1 What Is MCP?

The **Model Context Protocol (MCP)** is an open standard for exposing tools,
resources, and prompts that LLMs and agents can use. In AgentCore, an agent can
act as an **MCP server** -- exposing its capabilities for other agents or
clients to discover and invoke.

### 4.2 Agent as MCP Server

An MCP server agent exposes three types of capabilities:

```
+------------------------------------------+
|          MCP Server Agent                 |
|          (Port 8000, Path /mcp)           |
|                                           |
|  +----------+  +-----------+  +---------+ |
|  |  TOOLS   |  | RESOURCES |  | PROMPTS | |
|  | (actions |  | (read-only|  | (reusable| |
|  |  agent   |  |  data the |  |  prompt  | |
|  |  can     |  |  agent    |  |  templates| |
|  |  perform)|  |  exposes) |  |  )       | |
|  +----------+  +-----------+  +---------+ |
+------------------------------------------+
```

| Capability | MCP Method | Description |
|------------|-----------|-------------|
| **Tools** | `tools/list`, `tools/call` | Functions the agent can execute (e.g., `add_numbers`, `search_database`). Decorated with `@mcp.tool()`. |
| **Resources** | `resources/list`, `resources/read` | Read-only data endpoints (e.g., configuration, reference data). |
| **Prompts** | `prompts/list`, `prompts/get` | Reusable prompt templates that clients can retrieve and use. |

### 4.3 Execution Modes

| Mode | Configuration | Use Case |
|------|--------------|----------|
| **Stateless** | `FastMCP(host="0.0.0.0", stateless_http=True)` | Basic tool serving. Platform manages session continuity via `Mcp-Session-Id` header. Recommended default. |
| **Stateful** | `FastMCP(host="0.0.0.0", stateless_http=False)` | Multi-turn interactions, LLM-generated content (sampling), progress notifications. Preserves session state across requests. |

### 4.4 Creating an MCP Server

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(host="0.0.0.0", stateless_http=True)

@mcp.tool()
def search_documents(query: str, max_results: int = 5) -> list[dict]:
    """Search the knowledge base for relevant documents."""
    # Implementation here
    return results

@mcp.tool()
def summarize_text(text: str, max_length: int = 200) -> str:
    """Summarize a block of text to the specified length."""
    # Implementation here
    return summary

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
```

Key points:
- The `@mcp.tool()` decorator converts a Python function into an MCP tool.
- The function name becomes the tool name.
- The docstring becomes the tool description (used by LLMs for tool selection).
- Type hints define the parameter schema.

### 4.5 Connecting to Other MCP Servers

An agent can also act as an **MCP client**, connecting to other MCP servers to
use their tools:

```python
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def call_remote_mcp_tool():
    mcp_url = "https://bedrock-agentcore.us-west-2.amazonaws.com/runtimes/<ARN>/invocations?qualifier=DEFAULT"
    headers = {
        "authorization": f"Bearer {bearer_token}",
        "Content-Type": "application/json",
    }

    async with streamablehttp_client(mcp_url, headers, timeout=120,
                                      terminate_on_close=False) as (
        read_stream, write_stream, _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # Discover available tools
            tools = await session.list_tools()

            # Call a specific tool
            result = await session.call_tool(
                "search_documents",
                arguments={"query": "Q4 revenue", "max_results": 3}
            )
            return result
```

### 4.6 MCP vs A2A: The Fundamental Difference

| Aspect | MCP | A2A |
|--------|-----|-----|
| **Metaphor** | "Vending machine" -- client selects a specific tool and gets a result | "Colleague" -- client describes a goal and the agent decides how to achieve it |
| **Control** | Client controls what tool to call and with what parameters | Agent controls its own reasoning and tool usage |
| **State** | Stateless by default; optional stateful mode | Stateful task lifecycle with multi-turn |
| **Discovery** | `tools/list` returns available tools | Agent Card describes high-level capabilities and skills |
| **Best for** | Exposing discrete, well-defined capabilities | Delegating open-ended tasks that require reasoning |

---

## 5. Agent Discovery

For agents to collaborate, they need to find each other. AgentCore provides
several discovery mechanisms:

### 5.1 A2A Agent Cards

Every A2A agent exposes a card at `/.well-known/agent-card.json` that describes:
- Agent name, description, and version
- Supported capabilities (streaming, push notifications)
- Skills with descriptions and examples
- Authentication requirements

An orchestrator can fetch Agent Cards to understand what each agent can do and
route tasks accordingly.

### 5.2 MCP Tool Listing

MCP servers expose their capabilities via the `tools/list` method. A client can
discover all available tools, their parameters, and descriptions
programmatically.

### 5.3 AgentCore Gateway as a Discovery Layer

AgentCore Gateway provides **semantic tool discovery** -- agents describe what
they need in natural language, and Gateway finds the matching tool across all
registered sources (APIs, Lambda functions, MCP servers):

```
Orchestrator: "I need to create a Jira ticket"
    |
    v
Gateway (semantic search across 1000+ registered tools)
    |
    v
Match: Jira.createIssue (confidence: 0.97)
```

This eliminates the need for hard-coded tool names and reduces prompt bloat when
working with large tool registries.

### 5.4 Static Configuration

For simpler deployments, agents can be configured with a static registry of
known peers:

```python
AGENT_REGISTRY = {
    "calculator": {
        "arn": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/calc-agent",
        "protocol": "a2a",
        "description": "Arithmetic operations",
    },
    "researcher": {
        "arn": "arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/research-agent",
        "protocol": "mcp",
        "description": "Web search and document retrieval",
    },
}
```

---

## 6. Orchestration Patterns

### 6.1 Hub-and-Spoke (Centralized Orchestrator)

The most common pattern. A single orchestrator agent receives user requests and
delegates to specialist agents.

```
                    +---------------+
                    |  ORCHESTRATOR |
                    |  (hub agent)  |
                    +---+---+---+--+
                        |   |   |
              +---------+   |   +---------+
              |             |             |
              v             v             v
        +-----------+ +-----------+ +-----------+
        | RESEARCH  | | ANALYSIS  | | WRITING   |
        |   Agent   | |   Agent   | |   Agent   |
        | (spoke)   | | (spoke)   | | (spoke)   |
        +-----------+ +-----------+ +-----------+
```

**Advantages**: Simple to reason about, single point of control, easy to add
logging and policy enforcement at the orchestrator level.

**Disadvantages**: Orchestrator is a bottleneck and single point of failure.
All communication flows through it.

**Implementation**: The orchestrator uses an LLM to decide which specialist to
call based on the user's request. See `code_examples/orchestrator.py`.

### 6.2 Peer-to-Peer (Decentralized)

Agents communicate directly with each other without a central coordinator.

```
        +-----------+       +-----------+
        | Agent A   |<----->| Agent B   |
        +-----------+       +-----------+
              ^                   ^
              |                   |
              v                   v
        +-----------+       +-----------+
        | Agent C   |<----->| Agent D   |
        +-----------+       +-----------+
```

**Advantages**: No single point of failure, agents can initiate conversations,
more natural for collaborative workflows.

**Disadvantages**: Harder to debug, risk of infinite loops, no central
visibility. Requires careful protocol design to prevent circular delegation.

**When to use**: When agents represent different organizational units that need
to negotiate (e.g., procurement agent talks to supplier agent).

### 6.3 Pipeline (Sequential)

Agents are chained in a fixed sequence where each agent's output feeds into the
next agent's input.

```
+----------+     +----------+     +----------+     +----------+
|  INTAKE  | --> | RESEARCH | --> | ANALYSIS | --> |  REPORT  |
|  Agent   |     |  Agent   |     |  Agent   |     |  Agent   |
+----------+     +----------+     +----------+     +----------+
```

**Advantages**: Simple, predictable execution order. Easy to test each stage
independently. Natural fit for document processing workflows.

**Disadvantages**: No parallelism, no feedback loops. If the analysis agent
needs more research, it cannot ask the research agent to go back.

**When to use**: Well-defined linear workflows (e.g., ETL pipelines, document
processing chains, approval workflows).

### 6.4 Hybrid Patterns

Real systems often combine patterns. For example:

```
+---------------+
|  ORCHESTRATOR |
+---+-------+---+
    |       |
    v       v
+------+  +------+     +------+
|  A   |  |  B   |---->|  C   |   (B and C form a pipeline)
+------+  +------+     +------+
```

The orchestrator delegates to specialist A (hub-and-spoke), while specialist B
delegates to C (pipeline) without the orchestrator's involvement.

---

## 7. Bridging Note: AgentCore vs. Framework-Level Multi-Agent

If you have experience with multi-agent patterns in frameworks like LangGraph or
CrewAI, here is how AgentCore compares:

| Aspect | LangGraph Subgraphs | CrewAI Crews | AgentCore Multi-Agent |
|--------|--------------------|--------------|-----------------------|
| **Scope** | In-process subgraphs within a single application | In-process agents sharing a crew context | Distributed agents, each in its own microVM |
| **Protocol** | Python function calls between nodes | Python method calls between agents | Standardized protocols: A2A (JSON-RPC), MCP, HTTP |
| **Discovery** | Hard-coded graph edges | Hard-coded crew composition | Agent Cards (A2A), `tools/list` (MCP), semantic search (Gateway) |
| **Framework lock-in** | All nodes must be LangGraph | All agents must be CrewAI | Mix any frameworks: Agent A in LangGraph, Agent B in CrewAI, Agent C in Strands |
| **Deployment** | Single deployment unit | Single deployment unit | Independent deployment per agent |
| **Scaling** | Scales as a monolith | Scales as a monolith | Each agent scales independently |
| **State** | Shared LangGraph state object | Shared crew context | Explicit message passing via A2A tasks or MCP calls |
| **Auth / Security** | Application-level | Application-level | Per-agent IAM roles, Cedar policies, OAuth |

**The key insight**: LangGraph subgraphs and CrewAI crews provide
**in-process** multi-agent orchestration within a single application. AgentCore
provides **protocol-level standardization** that works **across** frameworks,
teams, and deployment boundaries. They are complementary:

- Use LangGraph subgraphs for tightly coupled agent logic within a single service.
- Use AgentCore A2A/MCP for communication between independently deployed agents,
  especially when different teams own different agents or when agents use
  different frameworks.

---

## 8. When to Use A2A vs MCP vs HTTP

### Decision Framework

```
Does the callee need to REASON about how to accomplish the task?
    |
    +-- YES --> Does it need multi-turn conversation?
    |               |
    |               +-- YES --> A2A (with input-required state)
    |               |
    |               +-- NO  --> A2A (single message/send)
    |
    +-- NO  --> Is it a well-defined tool with clear inputs/outputs?
                    |
                    +-- YES --> MCP (expose as @mcp.tool)
                    |
                    +-- NO  --> HTTP (custom request/response)
```

### Quick Reference

| Scenario | Protocol | Why |
|----------|----------|-----|
| Delegate "analyze this dataset" to a specialist agent | **A2A** | Agent needs to reason about approach, may ask for clarification |
| Expose a calculator function for other agents to call | **MCP** | Well-defined input/output, no reasoning needed |
| Call a legacy REST API that returns structured data | **HTTP** | No agent intelligence at the endpoint, just data retrieval |
| Two agents negotiating a plan together | **A2A** | Multi-turn, bidirectional, both agents reason |
| Expose a knowledge base for semantic search | **MCP** | Resource + tool exposure, stateless queries |
| Stream real-time progress from a long-running agent task | **A2A** | SSE streaming with task lifecycle states |
| Simple health check or status endpoint | **HTTP** | No protocol overhead needed |

### Can You Mix Protocols?

Yes. An orchestrator agent deployed with HTTP protocol can call:
- A2A agents (via HTTP POST with JSON-RPC payloads)
- MCP agents (via the MCP client library)
- Plain HTTP endpoints (via standard HTTP calls)

The orchestrator's own protocol determines how *it* is invoked by clients. The
protocols of downstream agents determine how the orchestrator *calls them*.

---

## 9. Summary Cheat Sheet

| Concept | Key Detail |
|---------|-----------|
| **A2A** | Open protocol for agent-to-agent communication. JSON-RPC over HTTP. Agent Cards for discovery. Task lifecycle: submitted -> working -> input-required -> completed/failed. Port 9000. |
| **MCP** | Open protocol for exposing tools/resources/prompts. Stateless or stateful modes. `@mcp.tool()` decorator. Port 8000, path `/mcp`. |
| **HTTP** | Standard request/response. Custom schema. Port 8080, path `/invocations`. Simplest but least discoverable. |
| **Agent Card** | JSON at `/.well-known/agent-card.json`. Name, description, capabilities, skills, auth requirements. |
| **Task states** | submitted, working, input-required, completed, failed |
| **SSE streaming** | `message/sendStream` returns Server-Sent Events for real-time updates. |
| **Push notifications** | For long-running tasks. Server POSTs updates to client webhook. |
| **Discovery** | Agent Cards (A2A), tools/list (MCP), semantic search (Gateway), static config. |
| **Hub-and-spoke** | Central orchestrator delegates to specialists. Most common pattern. |
| **Peer-to-peer** | Agents communicate directly. Good for negotiation/collaboration. |
| **Pipeline** | Sequential chain: A -> B -> C. Good for linear workflows. |
| **Framework interop** | A2A/MCP work across LangGraph, CrewAI, Strands, Google ADK, OpenAI Agents SDK. |

---

## What's Next

In **Module 13 -- Integration Exercise**, you will tie together everything from
the course: build a multi-tool agent using Runtime + Memory + Gateway + Policy,
incorporating the multi-agent patterns learned in this module.

---

## References

- [A2A Protocol Specification](https://a2a-protocol.org/)
- [AgentCore A2A Documentation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a.html)
- [AgentCore MCP Documentation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-mcp.html)
- [AgentCore FAQs](https://aws.amazon.com/bedrock/agentcore/faqs/)
- [MCP Specification](https://modelcontextprotocol.io/)
- [Strands Agents A2A Support](https://strandsagents.com/)
- [AgentCore Starter Toolkit](https://aws.github.io/bedrock-agentcore-starter-toolkit/index.html)
