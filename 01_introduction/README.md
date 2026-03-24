# Module 01: Introduction & Ecosystem Overview

## What is Amazon Bedrock AgentCore?

Amazon Bedrock AgentCore is a **fully managed agentic platform** for building, deploying, and operating AI agents securely at scale. Announced in preview in July 2025 and generally available since October 2025, AgentCore provides the **production infrastructure layer** that sits beneath your agent code -- regardless of which framework or foundation model you use.

In short: AgentCore is the answer to the question *"I built an agent that works on my laptop -- now how do I run it in production with enterprise-grade security, observability, memory, and governance?"*

### Key characteristics

| Property | Detail |
|---|---|
| **Framework-agnostic** | Works with LangGraph, LangChain, CrewAI, LlamaIndex, Google ADK, OpenAI Agents SDK, Strands Agents, AutoGen, or your own custom code |
| **Model-agnostic** | Compatible with any foundation model -- Anthropic Claude, Amazon Nova, OpenAI GPT, Google Gemini, Meta Llama, Mistral, and others -- whether hosted on Bedrock or elsewhere |
| **Serverless** | No infrastructure to provision or manage; consumption-based pricing |
| **Enterprise-grade** | Session isolation via dedicated microVMs, VPC connectivity, AWS PrivateLink, IAM/OAuth integration |
| **Protocol-native** | First-class support for MCP (Model Context Protocol), A2A (Agent-to-Agent), and AG-UI |

---

## The Problem AgentCore Solves

Building a working agent prototype is relatively straightforward with modern frameworks. The hard part is everything that comes *after* the prototype:

| Challenge | What you need | What AgentCore provides |
|---|---|---|
| **Deployment & Scaling** | Serverless hosting that scales from 0 to thousands of concurrent sessions | **Runtime** -- dedicated microVM per session, up to 8-hour async workloads |
| **Memory & Context** | Persistent short-term and long-term memory across sessions | **Memory** -- managed memory stores with semantic extraction |
| **Tool Integration** | A secure, governed way to expose APIs/databases/services to agents | **Gateway** -- turns APIs, Lambda functions, and MCP servers into agent-ready tools |
| **Authentication** | Agents acting on behalf of users need proper identity delegation | **Identity** -- integrates with Cognito, Okta, Azure Entra ID, Auth0 |
| **Governance** | Deterministic guardrails so agents cannot exceed their boundaries | **Policy** -- natural-language or Cedar-based rules enforced in real time |
| **Quality Assurance** | Continuous evaluation of agent behavior in production | **Evaluations** -- automated sampling, scoring, and quality signals |
| **Observability** | Tracing, debugging, and performance monitoring at scale | **Observability** -- OpenTelemetry-compatible, CloudWatch-integrated |
| **Code Execution** | Secure sandboxed environments for generated code | **Code Interpreter** -- isolated Python/JS/TS execution |
| **Web Interaction** | Agents that can browse, fill forms, and interact with web UIs | **Browser** -- cloud-based browser automation (Playwright/BrowserUse) |

Without AgentCore, teams spend months building this infrastructure themselves. AgentCore collapses that work into a few lines of code.

---

## AgentCore's 9 Services at a Glance

### 1. Runtime

The serverless execution environment for your agents. Each user session runs inside a **dedicated microVM** with isolated CPU, memory, and filesystem. Supports real-time conversational workloads (low-latency) and long-running asynchronous tasks (up to 8 hours). When a session ends, the microVM is terminated and memory is sanitized.

### 2. Memory

Gives agents persistent context. **Short-term memory** maintains multi-turn conversation state within a session. **Long-term memory** retains knowledge across sessions so agents learn and personalize over time. Memory stores can be shared across multiple agents.

### 3. Gateway

A unified endpoint that transforms your existing APIs, Lambda functions, OpenAPI specs, Smithy models, and remote MCP servers into agent-accessible tools. Includes **semantic search** for intelligent tool discovery (agents find the right tool from hundreds without manual wiring) and 1-click integrations with Salesforce, Slack, Jira, Asana, Zendesk, and more.

### 4. Identity

Manages authentication and credential delegation for agents. Integrates with existing identity providers (Amazon Cognito, Okta, Microsoft Azure Entra ID, Auth0) -- no user migration required. Enables agents to securely access AWS resources and third-party services on behalf of users via OAuth 2.0, SigV4, and API keys.

### 5. Policy

Enforces deterministic rules over what agents can and cannot do. Policies can be written in **natural language** (automatically compiled to Cedar policy language) or directly in Cedar. Integrates with Gateway to provide fine-grained, tool-level access control. Runs in real time with no performance degradation.

### 6. Evaluations (Preview)

Continuously monitors agent quality in production by sampling and scoring live interactions. Supports both **built-in evaluators** (task completion, edge-case handling, output reliability) and **custom evaluators**. Provides data-driven quality signals to catch regressions before users do.

### 7. Observability

Full visibility into agent workflows for debugging and performance optimization. Built on **OpenTelemetry** standards, integrated with Amazon CloudWatch. Provides detailed trace visualizations showing every step of agent reasoning, tool calls, and responses.

### 8. Code Interpreter

A secure, sandboxed execution environment where agents can generate and run code (Python, JavaScript, TypeScript). Useful for data analysis, visualization generation, mathematical computation, and any task requiring dynamic code execution.

### 9. Browser

A cloud-based browser runtime that allows agents to interact with web applications -- navigating pages, filling forms, clicking buttons, extracting information. Supports Playwright and BrowserUse frameworks. Enables automation of workflows that require web UI interaction.

---

## Framework-Agnostic and Model-Agnostic Design

AgentCore does not prescribe how you build your agent. The integration pattern is the same regardless of framework:

```python
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

@app.entrypoint
def my_agent(payload, context):
    user_message = payload.get("prompt")
    # --- Your agent logic here (LangGraph, CrewAI, Strands, custom, etc.) ---
    result = your_agent_function(user_message)
    return {"result": result}

app.run()
```

This `BedrockAgentCoreApp` wrapper is the only AgentCore-specific code. Everything inside the entrypoint is your framework of choice.

**Supported frameworks** (non-exhaustive): LangGraph, LangChain, CrewAI, LlamaIndex, Google ADK, OpenAI Agents SDK, Strands Agents, Microsoft AutoGen, or completely custom code.

**Supported models** (non-exhaustive): Anthropic Claude, Amazon Nova, OpenAI GPT, Google Gemini, Meta Llama, Mistral -- whether accessed through Amazon Bedrock, direct API calls, or self-hosted endpoints.

---

## Coming from LangGraph / LangChain

If you have experience building agents with LangGraph or LangChain, the most important thing to understand is that **AgentCore is not a competitor -- it is the production infrastructure layer that runs underneath your LangGraph/LangChain agents.**

### Comparison Table

| Dimension | LangGraph / LangChain | Amazon Bedrock AgentCore |
|---|---|---|
| **What it is** | Agent **framework** (Python/JS library) | Agent **infrastructure platform** (managed cloud service) |
| **Primary role** | Define agent logic: prompts, chains, tool use, state graphs, memory structures | Deploy, host, scale, secure, observe, and govern agents in production |
| **Where it runs** | In your application process (local, server, container) | Managed serverless environment on AWS |
| **Memory** | In-process memory classes (ConversationBufferMemory, etc.) that you must persist yourself | Fully managed persistent memory service (short-term + long-term) |
| **Tool integration** | Tool abstractions you wire up in code | Gateway service that exposes APIs as MCP-compatible tools with semantic discovery |
| **Identity / Auth** | Not provided (you build it) | Managed identity delegation with OAuth, SigV4, API keys |
| **Governance** | Not provided (you build it) | Policy engine with natural-language or Cedar rules |
| **Observability** | LangSmith (separate paid product) | Built-in OpenTelemetry + CloudWatch |
| **Evaluation** | LangSmith evaluations (separate paid product) | Built-in Evaluations service |
| **Scaling** | You manage (Kubernetes, serverless, etc.) | Automatic -- zero to thousands of concurrent sessions |
| **Session isolation** | Not provided (you build it) | Dedicated microVM per session |
| **Cost model** | Open-source library (free); LangSmith is paid | Consumption-based pay-per-use |

### How They Complement Each Other

```
+-----------------------------------------------------+
|                  Your Application                    |
+-----------------------------------------------------+
|    LangGraph / LangChain / CrewAI / Strands / ...   |  <-- Agent Framework
|    (defines agent logic, prompts, tool use, graphs)  |      (the "brain")
+-----------------------------------------------------+
|             Amazon Bedrock AgentCore                 |  <-- Infrastructure Platform
|    (Runtime, Memory, Gateway, Identity, Policy,      |      (the "body")
|     Evaluations, Observability, Code Interpreter,    |
|     Browser)                                         |
+-----------------------------------------------------+
|                      AWS Cloud                       |
+-----------------------------------------------------+
```

**In practice**: You write your agent in LangGraph exactly as you do today. Then you wrap it with `BedrockAgentCoreApp`, containerize it, and deploy it to AgentCore Runtime. Your LangGraph agent now has managed memory, tool gateway, identity delegation, policy guardrails, observability, and auto-scaling -- all without changing your agent code.

---

## Bedrock Agents vs. Bedrock AgentCore

These are two distinct offerings within Amazon Bedrock. Here is when to use each:

| Aspect | Bedrock Agents | Bedrock AgentCore |
|---|---|---|
| **Approach** | **Managed, guided agent builder** -- AWS handles orchestration, prompting, and tool routing | **Bring-your-own-agent platform** -- you write agent logic in any framework; AgentCore handles infrastructure |
| **Framework** | Proprietary (Bedrock-native orchestration) | Any open-source or custom framework |
| **Model support** | Amazon Bedrock models | Any model, anywhere |
| **Customization** | Moderate -- configure via console/API with action groups and knowledge bases | Full -- complete control over agent logic, prompting, orchestration |
| **Best for** | Teams that want the fastest path to a working agent with minimal code | Teams with existing agents (built in LangGraph, CrewAI, etc.) that need production infrastructure |
| **VPC support** | Limited | Full VPC connectivity, PrivateLink |
| **Protocol support** | Bedrock-native | MCP, A2A, AG-UI |
| **When to choose** | You want AWS to handle orchestration *and* infrastructure | You want to own orchestration; you want AWS to handle infrastructure |

> **Note**: If you are already using Bedrock Agents, you can continue to do so. AgentCore is the path forward for teams that want framework flexibility, model flexibility, and deeper infrastructure capabilities.

---

## Strands Agents: AWS's Open-Source Agent Framework

[Strands Agents](https://github.com/strands-agents) is an **open-source, model-driven agent framework** created by AWS (Apache 2.0 license). While AgentCore works with *any* framework, Strands has the deepest native integration with AgentCore services.

### Key Facts

| Property | Detail |
|---|---|
| **Language support** | Python (GA), TypeScript (preview) |
| **License** | Apache 2.0 |
| **GitHub** | [github.com/strands-agents](https://github.com/strands-agents) |
| **Approach** | Model-driven -- the LLM handles planning and tool selection autonomously |
| **Model support** | Amazon Bedrock, Anthropic, OpenAI, Google Gemini, Ollama, and others |
| **Multi-agent** | Built-in Graph, Swarm, and Workflow patterns |
| **Protocol support** | Native MCP support |
| **Deployment targets** | AgentCore Runtime, AWS Lambda, Fargate, EKS, Docker, Kubernetes |
| **Observability** | Built-in OpenTelemetry instrumentation |

### Why It Matters for This Course

Throughout this training, you will see examples using Strands Agents because of its seamless AgentCore integration. However, every concept applies equally to LangGraph, CrewAI, or any other framework -- the `BedrockAgentCoreApp` wrapper is framework-agnostic.

### Minimal Strands Example

```python
from strands import Agent
from strands_tools import calculator

agent = Agent(tools=[calculator])
response = agent("What is 42 * 17?")
print(response.message)
```

---

## Key Terminology Glossary

| Term | Definition |
|---|---|
| **Runtime** | The foundational AgentCore service that hosts your agent code. A Runtime is a deployable unit containing your containerized agent application and its configuration. Each Runtime can have multiple Versions and Endpoints. |
| **Version** | An immutable snapshot of a Runtime's complete configuration. Created automatically on first creation (V1) and on each subsequent update (V2, V3, ...). Versions are numbered sequentially and cannot be modified after creation. |
| **Endpoint** | An addressable access point that maps to a specific Runtime Version. The `DEFAULT` endpoint auto-updates to the latest version. Custom endpoints (e.g., `production`, `staging`) are pinned to a specific version and must be explicitly updated. Each endpoint has a unique ARN. |
| **Session** | An individual interaction context between a user and a Runtime. Each session runs in a dedicated microVM. Sessions persist for up to 8 hours and maintain context across multiple invocations. Identified by a `runtimeSessionId`. |
| **Actor ID** | The identifier of the actor (an end-user or an agent) interacting with AgentCore services. Used in Memory to organize and track conversation context per actor, and in Identity to associate workload identities with specific actors. |
| **Gateway** | A managed service that acts as an MCP server, providing a unified access point for agents to discover and invoke tools. A Gateway can have multiple Targets. |
| **Gateway Target** | A specific API, Lambda function, OpenAPI spec, Smithy model, or remote MCP server attached to a Gateway. Each Target represents a tool or set of tools that agents can invoke through the Gateway. |
| **Agent Card** | A JSON metadata document (served at `/.well-known/agent-card.json`) that describes an A2A server's identity, capabilities, skills, service endpoint, and authentication requirements. Used for automatic agent discovery in the A2A (Agent-to-Agent) protocol. |
| **MCP (Model Context Protocol)** | An open protocol for connecting agents to tools. AgentCore Gateway natively supports MCP, allowing any MCP-compatible client to interact with Gateway-hosted tools. |
| **A2A (Agent-to-Agent)** | An open protocol for inter-agent communication. AgentCore Runtime supports A2A, enabling agents to discover and collaborate with other agents via Agent Cards and JSON-RPC messaging. |
| **Workload Identity** | An agent's identity in the AgentCore Identity system. Implemented as workload identities with agent-specific attributes. Managed through the Agent Identity Directory. |
| **Agent Identity Directory** | The centralized registry of all workload identities within your AWS account. Serves as the authoritative source for managing agent identities -- whether created automatically by AgentCore Runtime/Gateway or manually via CLI/SDK. |
| **Cedar** | The policy language used by AgentCore Policy to express fine-grained access control rules. Policies can be authored in natural language (auto-compiled to Cedar) or written directly in Cedar. |
| **BedrockAgentCoreApp** | The Python wrapper class from the `bedrock-agentcore` SDK (imported from `bedrock_agentcore.runtime`) that adapts your agent code (any framework) to run on AgentCore Runtime. You define an `@app.entrypoint` function that receives a `payload` dict and a `context` object, and returns results. |

---

## What Comes Next

In the following modules, we will dive deep into each AgentCore service:

| Module | Topic |
|---|---|
| **02** | AgentCore Runtime -- deploying and scaling agents |
| **03** | Environment Setup & First Agent -- SDK installation, local testing, and deployment |
| **04** | Runtime Deep Dive -- microVM sessions, protocol support, versioning, and scaling |
| **05** | Memory -- short-term and long-term agent memory |
| **06** | Gateway & Tool Connectivity -- exposing APIs and services to agents |
| **07** | Identity -- authentication and credential delegation |
| **08** | Policy -- governance and guardrails |
| **09** | Evaluations & Observability -- quality monitoring, tracing, and debugging |
| **10** | Multi-Agent Architectures -- A2A, MCP, and orchestration patterns |

---

## References

- [Amazon Bedrock AgentCore Developer Guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)
- [Amazon Bedrock AgentCore Product Page](https://aws.amazon.com/bedrock/agentcore/)
- [Amazon Bedrock AgentCore FAQs](https://aws.amazon.com/bedrock/agentcore/faqs/)
- [AgentCore Runtime -- How It Works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- [AgentCore Runtime Versioning and Endpoints](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html)
- [Using Any Agent Framework with AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/using-any-agent-framework.html)
- [Gateway Core Concepts](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-core-concepts.html)
- [A2A Protocol Contract](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a-protocol-contract.html)
- [Strands Agents SDK on GitHub](https://github.com/strands-agents)
- [AgentCore Samples on GitHub](https://github.com/awslabs/amazon-bedrock-agentcore-samples/)
