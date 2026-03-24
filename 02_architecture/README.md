# Module 02 — Architecture & Core Concepts

> **Goal**: Understand how Amazon Bedrock AgentCore's 9 services fit together, how a
> request flows end-to-end, and how the resource model maps to real AWS resources.
> By the end of this module you should be able to whiteboard the full architecture
> from memory.

---

## Table of Contents

1. [High-Level Architecture](#1-high-level-architecture)
2. [End-to-End Request Flow](#2-end-to-end-request-flow)
3. [Deep Dive: The 9 Services](#3-deep-dive-the-9-services)
4. [Resource Model](#4-resource-model-runtimes--versions--endpoints--sessions)
5. [Key AWS Resources Involved](#5-key-aws-resources-involved)
6. [Deployment Models](#6-deployment-models)
7. [Bridging Note: AgentCore vs. DIY with LangGraph](#7-bridging-note-agentcore-vs-diy-with-langgraph)
8. [Summary Cheat Sheet](#8-summary-cheat-sheet)

---

## 1. High-Level Architecture

Amazon Bedrock AgentCore is a **managed agentic platform** composed of 9 services that
together cover the full lifecycle of an AI agent: deploy, run, connect to tools,
authenticate, remember, observe, evaluate, and govern.

The following ASCII diagram shows how the services connect. Read it from left to
right -- a user request enters through the **Endpoint**, is handled by the
**Runtime**, and fans out to the other services as needed.

```
                          AMAZON BEDROCK AGENTCORE
 +----------------------------------------------------------------------------------+
 |                                                                                  |
 |                            +--------------+                                      |
 |                            | OBSERVABILITY | (telemetry at every step)            |
 |                            |  (OTEL / CW) |<-------------------------+           |
 |                            +------+-------+                          |           |
 |                                   | traces, metrics, logs            |           |
 |                                   v                                  |           |
 |  +--------+   +----------+   +------------------+   +------------+  |           |
 |  |  USER  |-->| ENDPOINT |-->|     RUNTIME      |-->|   MEMORY   |  |           |
 |  | / App  |   |  (ARN)   |   |  (microVM per    |   | (short +   |  |           |
 |  +--------+   +----------+   |   session)       |   |  long +    |  |           |
 |                    ^          |                  |   |  episodic) |  |           |
 |                    |          +------+-----------+   +------------+  |           |
 |               IDENTITY              |                                |           |
 |            (inbound auth:           |  tool calls                    |           |
 |             SigV4 / OAuth)          v                                |           |
 |                              +--------------+                        |           |
 |                              |   GATEWAY    |                        |           |
 |                              | (tool registry                        |           |
 |                              |  + MCP + OAuth                        |           |
 |                              |  + semantic                           |           |
 |                              |    search)   |                        |           |
 |                              +--+---+---+---+                        |           |
 |                    +------------+   |   +------------+               |           |
 |                    v                v                v               |           |
 |              +----------+   +--------------+  +----------+          |           |
 |              |  POLICY  |   |    CODE      |  | BROWSER  |          |           |
 |              | (Cedar   |   | INTERPRETER  |  | (managed |          |           |
 |              |  rules   |   | (sandboxed   |  | Chromium)|          |           |
 |              |  enforce |   |  Py/JS/TS)   |  +----------+          |           |
 |              |  before  |   +--------------+                        |           |
 |              |  tool    |                                            |           |
 |              |  exec)   |   +--------------+                        |           |
 |              +----------+   | EVALUATIONS  |<-----------------------+           |
 |                             | (online +    |                                    |
 |                             |  on-demand   |                                    |
 |                             |  scoring)    |                                    |
 |                             +--------------+                                    |
 |                                                                                  |
 |  ----- External: ECR (images) . CloudWatch (logs) . IAM (perms) ------          |
 |                  Cognito / Okta / Entra ID (IdP)                                |
 +----------------------------------------------------------------------------------+
```

**Key insight**: The Runtime is the "brain" that orchestrates everything. Gateway is
the "hands" that reach out to external tools. Every other service is a cross-cutting
concern (security, memory, observability, governance) that plugs in at well-defined
interception points.

---

## 2. End-to-End Request Flow

Here is the step-by-step path of a single user request through AgentCore.

```
 +------------------------------------------------------------------------+
 | 1. USER sends request (HTTP or WebSocket)                              |
 |    |                                                                   |
 |    v                                                                   |
 | 2. IDENTITY validates inbound auth (SigV4 or OAuth 2.0 bearer token)  |
 |    |- Token verified against IdP (Cognito, Okta, Entra ID, Auth0)     |
 |    +- Invalid? --> 401 Unauthorized                                    |
 |    |                                                                   |
 |    v                                                                   |
 | 3. ENDPOINT resolves to a specific Runtime VERSION                     |
 |    |                                                                   |
 |    v                                                                   |
 | 4. RUNTIME receives request                                            |
 |    |- If new sessionId --> spin up dedicated microVM (CPU/mem/fs)      |
 |    |- If existing sessionId --> route to existing microVM              |
 |    +- OBSERVABILITY: span begins, session metrics emitted              |
 |    |                                                                   |
 |    v                                                                   |
 | 5. AGENT LOGIC executes inside microVM                                 |
 |    |- Reads from MEMORY (short-term context, long-term preferences)    |
 |    |- Calls LLM (any model: Claude, Nova, Llama, GPT, Gemini)         |
 |    +- LLM decides which tool(s) to invoke                              |
 |    |                                                                   |
 |    v                                                                   |
 | 6. Tool call routed to GATEWAY                                         |
 |    |- POLICY intercepts: evaluates Cedar rules before execution        |
 |    |   +- Denied? --> deterministic block, logged to CloudWatch        |
 |    |- Gateway performs semantic search to resolve tool                  |
 |    |- Gateway translates MCP --> target protocol (REST API / Lambda)   |
 |    |- IDENTITY (outbound) injects credentials for the target service   |
 |    |   |- User-delegated: acts on behalf of end user                   |
 |    |   +- Autonomous: acts with service-level credentials              |
 |    +- OBSERVABILITY: tool-call span recorded                           |
 |    |                                                                   |
 |    v                                                                   |
 | 7. External service (Jira, Slack, Salesforce, custom API) responds     |
 |    |                                                                   |
 |    v                                                                   |
 | 8. Response flows back through GATEWAY --> RUNTIME                     |
 |    |- Agent may iterate (call more tools, refine answer)               |
 |    |- MEMORY: new events written to short-term; extraction triggers    |
 |    |   long-term consolidation in background                           |
 |    +- EVALUATIONS (online): real-time quality scoring of the trace     |
 |    |                                                                   |
 |    v                                                                   |
 | 9. Final response returned to USER                                     |
 |    |- OBSERVABILITY: span ends, latency/token/error metrics finalized  |
 |    +- Session enters IDLE state (15-min inactivity timeout)            |
 +------------------------------------------------------------------------+
```

---

## 3. Deep Dive: The 9 Services

### 3.1 Runtime -- The Execution Engine

**What it does**: Provides a secure, serverless, auto-scaling environment for running
your containerized agent code.

**Key concepts**:

| Concept | Detail |
|---------|--------|
| **MicroVM isolation** | Every session gets its own microVM with dedicated CPU, memory, and filesystem. No cross-session data leakage. On termination the entire VM is destroyed and memory is sanitized. |
| **Session lifecycle** | `ACTIVE` (processing) <-> `IDLE` (waiting, context preserved) -> `TERMINATED` (15-min inactivity, 8-hour max lifetime, or unhealthy). A new request to a terminated session creates a fresh microVM. |
| **Protocols** | HTTP (request/response), WebSocket (bidirectional streaming), MCP (tool servers), A2A (agent-to-agent). |
| **Cold starts** | Optimized for fast cold starts -- suitable for real-time interactive agents. |
| **Long-running tasks** | Sessions can persist up to **8 hours** for async workloads (background task handling via `/ping` endpoint). |
| **Framework agnostic** | LangGraph, CrewAI, LlamaIndex, Strands Agents, Google ADK, OpenAI Agents SDK, or plain Python. |

**How it fits**: Runtime is the central orchestrator. It calls Memory for context,
Gateway for tools, and emits telemetry to Observability -- all from within the
isolated microVM.

---

### 3.2 Memory -- Context That Persists

**What it does**: Managed memory infrastructure so agents can remember across turns
and across sessions.

**Three memory strategies**:

| Type | Scope | How It Works |
|------|-------|-------------|
| **Short-term** | Single session | Stores raw turn-by-turn events (each user message and agent response). Partitioned by `sessionId` + `actorId`. Used for in-conversation context ("What about tomorrow?" resolves to the city mentioned 3 turns ago). |
| **Long-term** | Cross-session | Automatically extracts structured insights (preferences, facts, summaries) from short-term events via a background **extraction + consolidation** pipeline. Persists indefinitely. |
| **Episodic** | Cross-session | Captures *meaningful completed episodes* (not raw events). Uses a 3-step pipeline: **Extraction** (detect episode boundaries), **Consolidation** (summarize into structured records with situation/intent/assessment/justification), **Reflection** (generate cross-episode insights and patterns). Higher quality but slower to generate. |

**Partitioning with Actor ID and Namespaces**:

Memory is organized hierarchically using **namespaces** with forward-slash separators:

```
/strategy/{memoryStrategyId}/actor/{actorId}/session/{sessionId}/
```

- **`actorId`** -- identifies *who* the memory belongs to (end user, agent, or combination)
- **`strategyId`** -- which memory strategy (summarization, episodic, etc.)
- **`sessionId`** -- which conversation

This enables granular scoping:

| Granularity | Namespace Pattern | Use Case |
|-------------|-------------------|----------|
| Per session per actor | `/strategy/{id}/actor/{id}/session/{id}/` | Session-specific memory |
| Per actor (all sessions) | `/strategy/{id}/actor/{id}/` | User preferences across sessions |
| Per strategy (all actors) | `/strategy/{id}/` | Shared knowledge base |
| Global | `/` | Organization-wide memory |

IAM policies can restrict access by namespace prefix, enabling **multi-tenant memory
isolation**.

**Memory stores** are shareable across multiple agents -- e.g., a "customer
preferences" memory store can be read by both a support agent and a sales agent.

---

### 3.3 Gateway -- The Tool Hub

**What it does**: Converts APIs, Lambda functions, and services into MCP-compatible
tools, then exposes them to agents through a single secure endpoint.

**Core capabilities**:

1. **Tool Registry** -- Register tools from OpenAPI specs, Smithy models, or Lambda
   functions. Connect to existing MCP servers. 1-click integrations for Salesforce,
   Slack, Jira, Asana, Zendesk.

2. **Protocol Translation** -- Agent speaks MCP; Gateway translates to REST API calls,
   Lambda invocations, or other protocols. No manual protocol plumbing.

3. **Semantic Tool Discovery** -- Built-in semantic search across thousands of registered
   tools. Agents find the right tool by describing what they need, not by knowing
   exact tool names. Minimizes prompt bloat and reduces latency.

4. **Composition** -- Multiple APIs, Lambda functions, and MCP servers combined behind
   a single Gateway endpoint.

5. **Credential Injection** -- Gateway handles OAuth token refresh and credential
   injection for each tool independently (via Identity service).

6. **Dual Authentication**:
   - **Ingress**: verifies the agent/user calling the Gateway
   - **Egress**: manages credentials for the downstream tool/service

---

### 3.4 Identity -- Who Is Calling, and On Whose Behalf?

**What it does**: Centralized identity and credential management for both inbound
(who can invoke the agent) and outbound (what the agent can access) authentication.

**Inbound authentication** (who can call the agent):

| Method | How It Works |
|--------|-------------|
| **AWS IAM (SigV4)** | Standard AWS credential-based signing |
| **OAuth 2.0** | Agent validates bearer tokens against configured IdP (Cognito, Okta, Entra ID, Auth0). Config includes discovery URL, allowed audiences, allowed clients. |

**Outbound authentication** (what the agent can access):

| Mode | Description |
|------|-------------|
| **User-delegated** | Agent acts on behalf of the end user using their OAuth credentials (e.g., reading *their* Slack messages) |
| **Autonomous** | Agent acts with its own service-level credentials (e.g., posting to a shared channel) |

**Supported methods**: OAuth 2.0, API keys.

**Credential management**: Credentials are stored and rotated securely by AgentCore --
never exposed in agent code or logs. Integrated natively with Runtime and Gateway.

**Authentication flow**:
```
End user --> Identity Provider (Cognito/Okta/Entra ID)
         --> receives bearer token
         --> sends token to Agent Endpoint (Authorization header)
         --> Runtime validates token with IdP
         --> valid? --> process request
         --> invalid? --> reject with 401
```

---

### 3.5 Policy -- Deterministic Guardrails

**What it does**: Intercepts tool calls at the Gateway and evaluates them against
Cedar policies *before* execution. Provides deterministic (not probabilistic)
enforcement that cannot be bypassed by prompt injection.

**Where it intercepts**: Between the agent and the tools, at the **Gateway** layer.

```
Agent --> "call Jira.createTicket(project=SECRET)" --> Gateway
  --> Policy Engine evaluates Cedar rules
  --> DENY (project=SECRET is forbidden)
  --> Tool call never reaches Jira
  --> Decision logged to CloudWatch
```

**Policy language**: [Cedar](https://www.cedarpolicy.com/) -- AWS's open-source
authorization language. Alternatively, policies can be authored in **natural
language** and AgentCore auto-generates + validates the Cedar (using automated
reasoning to check for overly permissive or unsatisfiable rules).

**What you can control**:

- **Which tools** the agent can call
- **Which actions** within a tool are allowed
- **Parameter-level restrictions** (e.g., "allow Jira.createTicket only if
  project is in [PROJ-A, PROJ-B]")
- **User-based restrictions** (e.g., "only admin users can trigger deployment
  tools")

**Key property**: Enforcement happens *outside* the agent's code and LLM reasoning.
Even if the model is manipulated via prompt injection, the Cedar policy is a hard
gate that cannot be circumvented.

---

### 3.6 Evaluations -- Measuring Agent Quality

**What it does**: Automated, LLM-as-a-judge scoring of agent traces to measure task
completion quality, tool accuracy, and custom metrics.

**Two modes**:

| Mode | When It Runs | Use Case |
|------|-------------|----------|
| **Online** | Real-time, during agent operation | Production quality monitoring, alerting on degradation |
| **On-demand** | Batch processing of collected traces | Pre-deployment testing, regression analysis, A/B comparisons |

**How it plugs in**:

1. Agent code is instrumented with **OpenTelemetry** or **OpenInference**
2. Traces flow into AgentCore Observability (CloudWatch)
3. Evaluations consume those traces and apply evaluators (built-in or custom)
4. Results feed back into the Observability dashboard

**Evaluator types**:

- **Built-in** (e.g., `Builtin.Helpfulness`) -- publicly accessible, maintained by AWS
- **Custom** -- account-specific, IAM-controlled, for domain-specific quality criteria

**Supported frameworks**: Strands Agents, LangGraph (must be instrumented with OTEL or OpenInference).

**Status**: Currently in **preview**.

---

### 3.7 Observability -- See Everything

**What it does**: Unified tracing, debugging, and monitoring of agent workflows in
production.

**Telemetry collection points**:

| Source | What Is Collected |
|--------|------------------|
| **Runtime** | Session count, latency, duration, token usage, error rates |
| **Gateway** | Tool call traces, protocol translation metrics |
| **Memory** | Read/write operations, extraction pipeline metrics (optional spans + logs) |
| **Agent code** | Custom spans, traces, and metrics via OTEL instrumentation |

**Standards**: All telemetry emitted in **OpenTelemetry (OTEL)-compatible format** --
plugs into any OTEL-compatible monitoring stack.

**Storage**: Amazon **CloudWatch** (metrics, spans, logs). Accessible via console,
CLI, and SDKs.

**Dashboard**: CloudWatch console provides a built-in observability dashboard with
trace visualizations, latency graphs, and error breakdowns.

---

### 3.8 Code Interpreter -- Sandboxed Code Execution

**What it does**: Provides an isolated sandbox where agents can write and execute code
to solve computational problems, generate charts, process data, etc.

| Aspect | Detail |
|--------|--------|
| **Languages** | Python, JavaScript, TypeScript |
| **Isolation** | Fully sandboxed -- code runs in a secure environment separate from the agent's microVM |
| **Use case** | Math/data problems, chart generation, file processing, dynamic computations |
| **Integration** | Available as a tool via Gateway; agent calls it like any other tool |

---

### 3.9 Browser -- Web Interaction for Agents

**What it does**: Provides managed, cloud-based Chromium instances that agents can
control to interact with web applications.

| Aspect | Detail |
|--------|--------|
| **Engine** | Managed Chromium |
| **Capabilities** | Navigate websites, fill forms, click buttons, extract information, take screenshots |
| **Frameworks** | Works with Playwright, BrowserUse, and other browser automation libraries |
| **Security** | Fully managed environment -- no need to provision or secure headless browsers yourself |
| **Use case** | Agents that need to interact with web apps that lack APIs (legacy portals, internal tools) |

---

## 4. Resource Model: Runtimes -> Versions -> Endpoints -> Sessions

Understanding the resource hierarchy is essential for deploying and managing agents.

```
+-------------------------------------------------------------+
|                    AgentCore Runtime                         |
|  (your containerized agent -- has a unique identity)         |
|                                                              |
|  +--------------------------------------------------------+  |
|  |  Version 1 (V1) -- auto-created with Runtime          |  |
|  |  Version 2 (V2) -- created on config update           |  |
|  |  Version 3 (V3) -- created on next config update      |  |
|  |  ...                                                   |  |
|  |  (Immutable snapshots: container image, protocol       |  |
|  |   settings, network config, environment variables)     |  |
|  +--------------------------------------------------------+  |
|                                                              |
|  +--------------------------------------------------------+  |
|  |  DEFAULT Endpoint -- auto-created, always points to    |  |
|  |                      latest version                    |  |
|  |  "staging" Endpoint -- custom, pinned to V2            |  |
|  |  "prod" Endpoint -- custom, pinned to V3               |  |
|  |  (Each endpoint has a unique ARN for invocation)       |  |
|  +--------------------------------------------------------+  |
|                                                              |
|  +--------------------------------------------------------+  |
|  |  Session abc-123 -- microVM #1 (user Alice)            |  |
|  |  Session def-456 -- microVM #2 (user Bob)              |  |
|  |  Session ghi-789 -- microVM #3 (user Charlie)          |  |
|  |  (Each session = isolated microVM with own CPU/mem/fs) |  |
|  +--------------------------------------------------------+  |
+-------------------------------------------------------------+
```

**Lifecycle details**:

- **Runtime**: Created via `CreateAgentRuntime`. Immutable versions track every update.
- **Version**: Automatically created on each configuration change (container image,
  protocol, network). Provides rollback capability.
- **Endpoint**: Addressable entry point. `DEFAULT` always tracks latest version. Custom
  endpoints can be pinned to specific versions for blue-green or canary deployments.
  Supports **zero-downtime updates**.
- **Session**: Created on first `InvokeAgentRuntime` (or `InvokeAgentRuntimeWithWebSocketStream`)
  call with a given `runtimeSessionId`. Runtime can auto-generate the ID if omitted.
  Max lifetime: **8 hours**. Idle timeout: **15 minutes**. Post-termination: microVM
  destroyed, memory sanitized. Note: session state is **ephemeral** -- use AgentCore
  Memory for durable context across sessions.

**Endpoint lifecycle states**:
```
CREATING --> READY <--> UPDATING
    |                       |
    v                       v
CREATE_FAILED          UPDATE_FAILED
```

**Session lifecycle states**:
```
ACTIVE <--> IDLE --> TERMINATED
```

---

## 5. Key AWS Resources Involved

AgentCore is a managed service, but it integrates with several AWS building blocks:

| AWS Service | Role in AgentCore |
|-------------|------------------|
| **Amazon ECR** | Stores container images for agent code. You push your image; AgentCore pulls it to create Runtime versions. |
| **Amazon CloudWatch** | Stores all observability data -- metrics, traces (spans), and logs. Provides the built-in Observability dashboard. |
| **AWS IAM** | Controls *who can manage and invoke* AgentCore resources. Resource-based policies on Runtimes and Gateways. Namespace-scoped policies for Memory access. |
| **Amazon Cognito** (or Okta, Entra ID, Auth0) | Identity Provider for OAuth 2.0 inbound authentication. AgentCore Identity validates tokens against your configured IdP. |
| **AWS Lambda** | One of the tool backends that Gateway can invoke (alongside REST APIs and MCP servers). |
| **VPC** | AgentCore supports VPC connectivity across all services for private network access to internal resources. |

---

## 6. Deployment Models

AgentCore supports two ways to package your agent code:

### Container-Based (Primary)

```
Your Agent Code (Python + framework)
        |
        v
Add HTTP endpoints (via AgentCore SDK)
        |
        v
Package dependencies (requirements.txt / Dockerfile)
        |
        v
Build container image
        |
        v
Push to Amazon ECR
        |
        v
CreateAgentRuntime (references ECR image URI)
        |
        v
V1 + DEFAULT Endpoint auto-created
        |
        v
Ready to invoke via InvokeAgentRuntime API
```

**Tools for building**:
- **AgentCore Starter Toolkit** -- CLI that scaffolds, builds, and deploys
- **AgentCore Python SDK** -- Framework-aware helpers for LangGraph, Strands, etc.
- **Direct AWS SDK** -- Full control via `CreateAgentRuntime` API

### ZIP-Based (Lightweight)

For simpler agents, you can package code as a ZIP file instead of a full container.
AgentCore handles the runtime environment. This is analogous to Lambda's ZIP
deployment model -- suitable when you do not need custom system dependencies.

---

## 7. Bridging Note: AgentCore vs. DIY with LangGraph

If you have built agents with LangGraph or LangChain, you already understand the
agent loop: LLM reasons, picks a tool, executes, observes, repeats. **AgentCore does
not replace your framework** -- it wraps it in production infrastructure.

Here is what you would need to build yourself without AgentCore, and what AgentCore
provides as a managed service:

| Concern | DIY with LangGraph | AgentCore Managed |
|---------|-------------------|-------------------|
| **Hosting** | Provision EC2/ECS/EKS, configure auto-scaling, manage containers, handle health checks | **Runtime**: serverless, auto-scaling from zero to thousands, per-session microVM isolation |
| **State / Memory** | Build your own persistence layer (Redis, DynamoDB, Postgres), implement extraction pipelines, manage TTLs | **Memory**: managed short-term, long-term, and episodic memory with namespace partitioning and IAM access control |
| **Tool Authentication** | Implement OAuth flows per tool, manage token refresh, store secrets in Secrets Manager, wire up each integration | **Gateway + Identity**: 1-click OAuth for popular tools, automatic token refresh, credential injection, user-delegated and autonomous modes |
| **Tool Registry** | Hard-code tool lists in your agent, no discovery mechanism, prompt grows with tool count | **Gateway**: semantic search across thousands of tools, single MCP endpoint, dynamic discovery |
| **Guardrails** | Write custom middleware, hope the LLM respects system prompts, no hard enforcement | **Policy**: deterministic Cedar rules enforced at Gateway before tool execution -- cannot be bypassed by prompt injection |
| **Monitoring** | Instrument with OTEL manually, build dashboards, set up alerting | **Observability**: built-in OTEL collection, CloudWatch dashboards, trace visualizations out of the box |
| **Quality Measurement** | Build custom eval harnesses, run offline benchmarks, no real-time scoring | **Evaluations**: online (real-time) and on-demand (batch) LLM-as-judge scoring with built-in and custom evaluators |
| **Sandboxed Code Exec** | Spin up Docker containers or Lambda functions for code execution, manage security | **Code Interpreter**: managed sandboxed environment for Python/JS/TS |
| **Web Browsing** | Run headless Chrome in Docker, manage Playwright, handle crashes and resource limits | **Browser**: managed Chromium instances, works with Playwright/BrowserUse |
| **Session Isolation** | Shared process space, risk of cross-user data leakage, manual cleanup | **Runtime**: hardware-level microVM isolation per session, automatic memory sanitization |
| **Multi-agent Comms** | Custom HTTP/gRPC between services, no discovery protocol | **Runtime**: native A2A protocol support, agent discovery |

**The takeaway**: LangGraph gives you the *agent logic* (reasoning loop, state
machine, tool binding). AgentCore gives you the *production infrastructure*
(hosting, security, memory, tools, governance, observability). They are
complementary -- you write your LangGraph agent and deploy it *on* AgentCore Runtime.

---

## 8. Summary Cheat Sheet

| Service | One-Line Summary | Interacts With |
|---------|-----------------|----------------|
| **Runtime** | Serverless microVM-per-session execution engine | All other services |
| **Memory** | Managed short-term, long-term, and episodic memory with namespace partitioning | Runtime (reads/writes), Observability (metrics) |
| **Gateway** | Tool registry + MCP translation + semantic discovery + credential injection | Runtime (tool calls), Identity (outbound auth), Policy (interception) |
| **Identity** | Inbound (SigV4/OAuth) + outbound (OAuth/API keys) credential management | Runtime (inbound auth), Gateway (outbound auth) |
| **Policy** | Deterministic Cedar rules enforced at Gateway before tool execution | Gateway (intercepts tool calls), CloudWatch (audit logs) |
| **Evaluations** | Online + on-demand LLM-as-judge quality scoring | Observability (consumes traces), CloudWatch (stores results) |
| **Observability** | OTEL-compatible tracing, metrics, and logs stored in CloudWatch | Runtime, Gateway, Memory (collection points), Evaluations (feeds traces) |
| **Code Interpreter** | Sandboxed Python/JS/TS execution | Gateway (exposed as a tool), Runtime (agent calls it) |
| **Browser** | Managed Chromium for web interaction | Gateway (exposed as a tool), Runtime (agent calls it) |

---

## What's Next

In **Module 03 -- Setup & First Agent**, you will install the AgentCore SDK, configure
your AWS account, and deploy your first containerized agent to Runtime.

---

## References

- [What is Amazon Bedrock AgentCore?](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)
- [How AgentCore Runtime Works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- [AgentCore Memory Organization](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-organization.html)
- [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html)
- [AgentCore Policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html)
- [AgentCore FAQs](https://aws.amazon.com/bedrock/agentcore/faqs/)
