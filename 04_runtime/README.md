# Module 04 --- Runtime Deep Dive

This module provides a thorough exploration of **Amazon Bedrock AgentCore Runtime**, the managed infrastructure layer that hosts and executes your AI agents. By the end of this module you will understand the execution model, networking, protocol options, versioning strategy, and deployment patterns used to run agents in production.

---

## Table of Contents

1. [Runtime Architecture](#1-runtime-architecture)
2. [Session Lifecycle](#2-session-lifecycle)
3. [Container Requirements](#3-container-requirements)
4. [Deployment Options: Container vs ZIP](#4-deployment-options-container-vs-zip)
5. [Versioning and Endpoints](#5-versioning-and-endpoints)
6. [Blue/Green Deployment with Custom Endpoints](#6-bluegreen-deployment-with-custom-endpoints)
7. [Protocol Modes](#7-protocol-modes)
8. [WebSocket Support](#8-websocket-support)
9. [Scaling Behavior](#9-scaling-behavior)
10. [Environment Variables and Configuration](#10-environment-variables-and-configuration)
11. [VPC and PrivateLink Support](#11-vpc-and-privatelink-support)
12. [Bridging Note: Comparison with LangGraph on ECS/EKS](#12-bridging-note-comparison-with-langgraph-on-ecseks)
13. [Key Takeaways](#13-key-takeaways)
14. [Further Reading](#14-further-reading)

---

## 1. Runtime Architecture

### MicroVM Isolation Per Session

AgentCore Runtime executes every agent session inside a **dedicated microVM**. Each microVM provides:

- **CPU, memory, and filesystem isolation** -- one session cannot observe or interfere with another.
- **Memory sanitization** -- when a session terminates, the microVM is destroyed and its memory is scrubbed. There is no possibility of data leaking between sessions.

This is a deliberate design choice for enterprise AI workloads where agent behavior is non-deterministic and could process sensitive data. The model is conceptually similar to AWS Lambda's Firecracker microVM approach but purpose-built for long-running, stateful agent conversations.

```
 User Request
      |
      v
 +--------------------------+
 | AgentCore Runtime        |
 |  +--------------------+  |
 |  | microVM (Session A)|  |    <-- dedicated CPU, memory, filesystem
 |  |  +--------------+  |  |
 |  |  | Container    |  |  |    <-- your agent code (arm64)
 |  |  | POST /invoc. |  |  |
 |  |  | GET  /ping   |  |  |
 |  |  +--------------+  |  |
 |  +--------------------+  |
 |                          |
 |  +--------------------+  |
 |  | microVM (Session B)|  |    <-- completely separate
 |  |  +--------------+  |  |
 |  |  | Container    |  |  |
 |  |  +--------------+  |  |
 |  +--------------------+  |
 +--------------------------+
```

### Containerized Execution

Inside each microVM, your agent runs as a containerized application. You bring your own container image (pushed to Amazon ECR) or a ZIP archive (uploaded to S3). The Runtime pulls the artifact, starts the container, and routes traffic to it.

---

## 2. Session Lifecycle

A **session** is the unit of execution. It maps 1:1 with a microVM and preserves conversational context across multiple invocations.

### Creation

- The caller supplies a `runtimeSessionId` (or lets AgentCore generate one).
- On the first invocation for a given session ID, AgentCore provisions a new microVM, starts the container, and routes the request.
- Subsequent requests with the same session ID are routed to the same microVM, preserving in-memory state.

### Active and Idle States

| State | Description |
|-------|-------------|
| **Active** | Currently processing a request or running background tasks. |
| **Idle** | Not processing, but microVM is alive and context is retained. |
| **Terminated** | microVM destroyed; memory sanitized. |

### Timeouts and Limits

| Parameter | Value |
|-----------|-------|
| **Idle timeout** | 15 minutes of inactivity (configurable down to shorter windows via `idleRuntimeSessionTimeout`). |
| **Maximum session duration** | 8 hours total runtime. |

If either limit is reached, the session terminates automatically.

### Cleanup

After termination:

1. The microVM is destroyed.
2. Memory is sanitized.
3. A subsequent request with the same `runtimeSessionId` creates an **entirely new** microVM -- no state carries over.

**Important:** Session state is ephemeral. For durable memory across sessions, use AgentCore Memory (Module 05).

### Health Reporting

Your container reports its status via `GET /ping`:

| Status Value | Meaning |
|-------------|---------|
| `Healthy` | Ready to accept new work. |
| `HealthyBusy` | Operational but busy with asynchronous tasks; session remains active (idle timer does not fire). |

```json
{
  "status": "Healthy",
  "time_of_last_update": 1719500000
}
```

---

## 3. Container Requirements

AgentCore Runtime imposes specific requirements on your container image.

### Architecture

- **arm64 only** (AWS Graviton). x86_64 images will not work.

### Required Endpoints

Your container **must** implement two HTTP endpoints on `0.0.0.0:8080`:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/invocations` | POST | Primary agent interaction. Accepts JSON; returns JSON or SSE stream. |
| `/ping` | GET | Health check. Returns JSON with `status` field. |

### Port Assignments by Protocol

| Protocol | Port | Mount Path |
|----------|------|------------|
| **HTTP** | 8080 | `/invocations`, `/ping`, `/ws` |
| **MCP** | 8000 | `/mcp` |
| **A2A** | 9000 | `/` |

### Minimal Dockerfile Example (HTTP Protocol)

```dockerfile
FROM python:3.13-slim

# AgentCore requires arm64 -- build with: docker buildx build --platform linux/arm64
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

### Minimal Server Skeleton

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI()

@app.get("/ping")
async def ping():
    return {"status": "Healthy", "time_of_last_update": 0}

@app.post("/invocations")
async def invocations(request: Request):
    body = await request.json()
    prompt = body.get("prompt", "")
    # --- your agent logic here ---
    return JSONResponse({"response": f"Echo: {prompt}", "status": "success"})
```

---

## 4. Deployment Options: Container vs ZIP

AgentCore supports two packaging methods.

### Container (ECR)

1. Build an arm64 Docker image.
2. Push to Amazon ECR.
3. Reference the ECR URI when calling `CreateAgentRuntime`.

Best for: production workloads, complex native dependencies, existing CI/CD pipelines with Docker.

### ZIP File (S3 -- Direct Code Deployment)

1. Install dependencies as arm64 wheels into a local directory.
2. ZIP the directory together with your entrypoint.
3. Upload to S3; reference the S3 path in `CreateAgentRuntime`.

Best for: rapid prototyping, small packages, simpler dependency trees.

### Comparison

| Dimension | ZIP (Direct Code) | Container (ECR) |
|-----------|-------------------|-----------------|
| **Max package size** | 250 MB zipped / 750 MB unzipped | Up to 1 GB |
| **Session creation rate** | 25 new sessions/second | 0.16 new sessions/second |
| **Deployment speed** | Faster iterations | Slower builds |
| **Customization** | Python + pip wheels only | Full Dockerfile control |
| **Best fit** | Dev / prototyping | Production / CI-CD |

### Building an arm64 ZIP Package

```bash
uv pip install \
  --python-platform aarch64-manylinux2014 \
  --python-version 3.13 \
  --target=deployment_package \
  --only-binary=:all: \
  -r pyproject.toml

cd deployment_package && zip -r ../deployment_package.zip . && cd ..
zip deployment_package.zip main.py
```

### Supported Python Runtimes

| Runtime | Deprecation Date |
|---------|-----------------|
| `PYTHON_3_14` | 2030-06-30 |
| `PYTHON_3_13` (recommended) | 2029-06-30 |
| `PYTHON_3_12` | 2028-10-31 |
| `PYTHON_3_11` | 2026-06-30 |
| `PYTHON_3_10` | 2026-06-30 |

---

## 5. Versioning and Endpoints

### Immutable Versions

Every time you create or update an AgentCore Runtime, the system captures an **immutable version** -- a complete snapshot of:

- Container image (or ZIP artifact)
- Protocol settings
- Network configuration
- Environment variables

Versions are numbered sequentially: V1, V2, V3, etc. Once created, a version cannot be modified.

```
CreateAgentRuntime   -->  V1 (auto-created)
UpdateAgentRuntime   -->  V2
UpdateAgentRuntime   -->  V3
```

### The DEFAULT Endpoint

When you call `CreateAgentRuntime`, a **DEFAULT** endpoint is automatically created. It always points to the **latest version**. When you call `UpdateAgentRuntime`, the DEFAULT endpoint automatically advances to the new version.

```
V1  <-- DEFAULT (initially)
V2  <-- DEFAULT (after first update)
V3  <-- DEFAULT (after second update)
```

The DEFAULT endpoint has a unique ARN and can be invoked directly. It is convenient for development and for workloads that always want the latest code.

### Custom Endpoints

Custom endpoints are created with `CreateAgentRuntimeEndpoint`. Each custom endpoint:

- Is pinned to a **specific version** until you explicitly update it.
- Has its own ARN for invocation.
- Transitions through lifecycle states: `CREATING` -> `READY` -> `UPDATING` -> `READY` (or `*_FAILED`).

Custom endpoints are the foundation of controlled rollouts and blue/green deployments.

### Endpoint Lifecycle States

| State | Description |
|-------|-------------|
| `CREATING` | Initial provisioning. |
| `CREATE_FAILED` | Provisioning failed (check IAM permissions, image validity). |
| `READY` | Accepting requests. |
| `UPDATING` | Being re-pointed to a different version. |
| `UPDATE_FAILED` | Update failed; endpoint remains on previous version. |

---

## 6. Blue/Green Deployment with Custom Endpoints

Blue/green deployment lets you release a new version with **zero downtime** and instant rollback capability.

### Strategy

```
                    +-----------+
  Traffic --------->| PROD      |----> V2 (blue - current)
                    | endpoint  |
                    +-----------+

                    +-----------+
  QA traffic ------>| STAGING   |----> V3 (green - candidate)
                    | endpoint  |
                    +-----------+
```

### Step-by-Step

1. **Deploy new code** -- call `UpdateAgentRuntime`. This creates V3. The DEFAULT endpoint advances automatically, but your PROD custom endpoint stays on V2.
2. **Test on staging** -- your STAGING custom endpoint is pointed at V3. Run integration tests against it.
3. **Promote** -- call `UpdateAgentRuntimeEndpoint` on the PROD endpoint to point it at V3.
4. **Rollback** (if needed) -- call `UpdateAgentRuntimeEndpoint` on PROD to point it back at V2. Since V2 is immutable, it is always available.

See `code_examples/versioning_demo.sh` for the full CLI walkthrough.

---

## 7. Protocol Modes

AgentCore Runtime supports three protocol modes. You choose one when creating the runtime.

### 7.1 HTTP (REST)

The default mode. Your container exposes `POST /invocations` and `GET /ping` on port 8080.

- **Request**: JSON body with a `prompt` field (or your custom schema).
- **Response**: JSON body or SSE stream (`Content-Type: text/event-stream`).
- **Use case**: Traditional request/response agents, REST API backends.

### 7.2 MCP (Model Context Protocol)

MCP lets you expose your agent as a **tool server** that any MCP-compatible client can discover and call.

- **Port**: 8000
- **Path**: `/mcp`
- **Transport**: Streamable HTTP (stateless or stateful)
- **Session continuity**: The platform injects an `Mcp-Session-Id` header automatically.

**Stateless mode** (recommended for simple tool servers):

```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP(host="0.0.0.0", stateless_http=True)

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
```

**Stateful mode** (for multi-turn interactions, LLM sampling, progress notifications):

```python
mcp = FastMCP(host="0.0.0.0", stateless_http=False)
```

Deployment:

```bash
agentcore configure -e my_mcp_server.py --protocol MCP
agentcore launch
```

See `code_examples/mcp_agent.py` for a complete example.

### 7.3 A2A (Agent-to-Agent)

A2A enables **multi-agent communication** using the JSON-RPC 2.0 protocol with built-in agent discovery via **Agent Cards**.

- **Port**: 9000
- **Path**: `/` (root)
- **Discovery**: `GET /.well-known/agent-card.json` returns metadata about the agent's identity, capabilities, and skills.
- **Message format**: JSON-RPC 2.0 with `message/send` method.

**Request example**:

```json
{
  "jsonrpc": "2.0",
  "id": "req-001",
  "method": "message/send",
  "params": {
    "message": {
      "role": "user",
      "parts": [{"kind": "text", "text": "What is 101 * 11?"}],
      "messageId": "msg-uuid-here"
    }
  }
}
```

**Agent Card**: A JSON document at `/.well-known/agent-card.json` that describes the agent's identity, capabilities, skills, authentication requirements, and service endpoint. It enables automatic agent discovery in multi-agent ecosystems.

**Error mapping**: A2A servers return errors as JSON-RPC error objects (with HTTP 200). AgentCore maps runtime exceptions to standard JSON-RPC error codes:

| JSON-RPC Code | Meaning |
|---------------|---------|
| -32501 | Resource not found |
| -32502 | Validation error |
| -32503 | Rate limit exceeded |
| -32504 | Resource conflict |
| -32505 | Runtime client error |

Deployment:

```bash
agentcore configure -e my_a2a_server.py --protocol A2A
agentcore launch
```

### Protocol Comparison

| Aspect | HTTP | MCP | A2A |
|--------|------|-----|-----|
| Port | 8080 | 8000 | 9000 |
| Path | `/invocations` | `/mcp` | `/` |
| Format | JSON / SSE | MCP RPC | JSON-RPC 2.0 |
| Discovery | None | Tool listing | Agent Cards |
| Best for | REST APIs, chatbots | Tool servers | Multi-agent systems |

---

## 8. WebSocket Support

In HTTP protocol mode, AgentCore also supports **WebSocket connections** for real-time, bidirectional streaming.

### Endpoint

`GET /ws` on port 8080 initiates a WebSocket upgrade.

### Connection Flow

```
Client                            AgentCore Runtime
  |                                      |
  |--- GET /ws (Upgrade: websocket) ---->|
  |<-- 101 Switching Protocols ----------|
  |                                      |
  |--- text/binary message ------------->|
  |<-- text/binary response -------------|
  |<-- text/binary response -------------|
  |         ...                          |
  |--- close --------------------------->|
```

### Message Formats

**JSON (recommended)**:

```json
{
  "prompt": "Summarize this document",
  "session_id": "session-uuid",
  "message_type": "user_message"
}
```

**Plain text** and **binary** (images, audio, compressed data) are also supported.

### API

AgentCore exposes `InvokeAgentRuntimeWithWebSocketStream` as the managed entry point. The service handles the WebSocket lifecycle -- your container only needs to implement the `/ws` handler using a framework like FastAPI/Starlette:

```python
from fastapi import FastAPI, WebSocket

app = FastAPI()

@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    while True:
        data = await websocket.receive_text()
        # stream partial results back
        await websocket.send_text(f"Received: {data}")
```

---

## 9. Scaling Behavior

### Auto-Scaling

AgentCore Runtime automatically provisions microVMs as sessions are created and destroys them when sessions end. You do not configure instance counts, ASGs, or scaling policies.

### Cold Starts

The first invocation of a new session incurs a cold start while the microVM boots and the container starts. Subsequent invocations within the same session are warm.

**Mitigation strategies:**

- Keep container images small (fewer layers, smaller base images).
- Use ZIP deployment for faster session creation (25 sessions/sec vs 0.16 sessions/sec for containers).
- Pre-warm by sending a lightweight initial request if latency-sensitive.

### Session Creation Rate Limits

| Deployment Type | Session Creation Rate |
|-----------------|----------------------|
| ZIP (direct code) | 25 new sessions/second |
| Container (ECR) | 0.16 new sessions/second (~1 every 6 seconds) |

### Billing

AgentCore Runtime uses **consumption-based billing**. You are charged for:

- Active session time (while the microVM is running).
- Invocation count and duration.

There is no charge for idle infrastructure when no sessions are active.

---

## 10. Environment Variables and Configuration

### System-Provided Environment Variables

AgentCore injects several environment variables into your container at runtime:

| Variable | Description |
|----------|-------------|
| `AGENTCORE_RUNTIME_URL` | The full URL of this runtime instance (used by A2A for agent card URLs). |

### Lifecycle Configuration

Set via `CreateAgentRuntime` or `UpdateAgentRuntime`:

```python
lifecycleConfiguration={
    'idleRuntimeSessionTimeout': 300,   # seconds (default: 900 = 15 min)
    'maxLifetime': 1800                  # seconds (default: 28800 = 8 hours)
}
```

### Network Configuration

```python
networkConfiguration={
    'networkMode': 'PUBLIC'   # or 'VPC' for private networking
}
```

### Authentication Configuration

Two dimensions of auth:

**Inbound** (who can call the agent):
- AWS IAM (SigV4)
- OAuth 2.0 with discovery URL, allowed audiences, and allowed clients

**Outbound** (what the agent can call):
- OAuth tokens (user-delegated or autonomous)
- API keys
- Managed via AgentCore Identity

---

## 11. VPC and PrivateLink Support

For workloads that must not traverse the public internet, AgentCore Runtime supports:

- **VPC mode**: Set `networkMode: 'VPC'` in the network configuration. The runtime microVM runs inside your VPC with access to private subnets, RDS databases, internal APIs, etc.
- **PrivateLink**: Access the AgentCore control plane and data plane APIs via VPC endpoints, keeping all traffic on the AWS backbone.

This is critical for regulated industries (healthcare, finance) where data residency and network isolation are non-negotiable.

---

## 12. Bridging Note: Comparison with LangGraph on ECS/EKS

If you have deployed LangGraph agents on ECS or EKS, the following comparison highlights what AgentCore Runtime gives you out of the box versus what you had to build yourself.

| Concern | LangGraph on ECS/EKS | AgentCore Runtime |
|---------|----------------------|-------------------|
| **Isolation** | Shared container hosts; you manage task/pod isolation. | Dedicated microVM per session with memory sanitization. |
| **Scaling** | You configure ASG / HPA, target tracking, desired counts. | Fully automatic. No scaling config needed. |
| **Session affinity** | You build sticky sessions (ALB cookies, Redis state). | Built-in. Same session ID routes to same microVM. |
| **Health checks** | You configure ECS health checks or K8s liveness probes. | `GET /ping` contract; Runtime manages restarts. |
| **Versioning** | You manage task definitions / Deployments / Helm charts. | Immutable versions + DEFAULT/custom endpoints. |
| **Blue/green** | CodeDeploy or Argo Rollouts with manual config. | `UpdateAgentRuntimeEndpoint` -- one API call. |
| **Protocols** | You implement and host MCP/A2A yourself. | Native protocol support for HTTP, MCP, A2A. |
| **Cold start** | ECS tasks ~30-60s; K8s pods ~10-30s. | microVM cold starts (ZIP: very fast; Container: ~6s per session). |
| **Billing** | Pay for running instances even when idle. | Consumption-based; no charge when no sessions active. |

**Key takeaway**: AgentCore Runtime eliminates the undifferentiated heavy lifting of container orchestration, scaling, session management, and protocol implementation so you can focus on agent logic.

---

## 13. Key Takeaways

1. Every session runs in an isolated microVM with sanitized memory -- enterprise-grade security by default.
2. Sessions live up to 8 hours and time out after 15 minutes of inactivity.
3. Containers must be arm64 and expose `POST /invocations` + `GET /ping` on port 8080 (HTTP mode).
4. ZIP deployment is faster to iterate; container deployment supports larger and more customized packages.
5. Versions are immutable snapshots. The DEFAULT endpoint auto-advances; custom endpoints give you controlled rollouts.
6. Three protocol modes (HTTP, MCP, A2A) cover REST APIs, tool servers, and multi-agent communication.
7. WebSocket support enables real-time bidirectional streaming.
8. Scaling is fully managed and billing is consumption-based.

---

## 14. Further Reading

- [Runtime How It Works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- [HTTP Protocol Contract](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-http-protocol-contract.html)
- [MCP Protocol Mode](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-mcp.html)
- [A2A Protocol Mode](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a.html)
- [Direct Code Deployment](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-code-deploy.html)
- [Troubleshooting](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-troubleshooting.html)
- [AgentCore Samples on GitHub](https://github.com/awslabs/amazon-bedrock-agentcore-samples)
