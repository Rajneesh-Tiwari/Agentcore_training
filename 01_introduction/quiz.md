# Module 01 Quiz: Introduction & Ecosystem Overview

Test your understanding of Amazon Bedrock AgentCore fundamentals. Answers are provided at the bottom of this file.

---

## Multiple Choice Questions

### Q1. What best describes Amazon Bedrock AgentCore?

A) An open-source Python framework for building AI agents
B) A managed cloud platform for deploying, scaling, and operating AI agents in production
C) A foundation model hosting service similar to Amazon SageMaker
D) A low-code visual builder for creating chatbots

---

### Q2. Which of the following is TRUE about AgentCore's framework support?

A) AgentCore only works with Strands Agents, AWS's recommended framework
B) AgentCore supports LangGraph and CrewAI but not OpenAI Agents SDK
C) AgentCore is framework-agnostic and works with any agent framework including LangGraph, CrewAI, Strands, Google ADK, and custom code
D) AgentCore requires you to rewrite your agent using the Bedrock-native orchestration API

---

### Q3. How does AgentCore Runtime provide session isolation?

A) By using separate Docker containers shared across multiple sessions
B) By running each session in a dedicated microVM with isolated CPU, memory, and filesystem
C) By assigning different IAM roles to each session
D) By using thread-level isolation within a single process

---

### Q4. What is the relationship between AgentCore and LangGraph/LangChain?

A) AgentCore is a replacement for LangGraph/LangChain
B) AgentCore is a competitor that offers the same functionality as LangGraph but on AWS
C) AgentCore is the production infrastructure layer that runs underneath agents built with LangGraph/LangChain (or any framework)
D) LangGraph/LangChain must be removed before deploying to AgentCore

---

### Q5. What is an AgentCore Gateway?

A) A network load balancer for distributing traffic to agent containers
B) A unified endpoint that transforms APIs, Lambda functions, and MCP servers into agent-accessible tools with semantic discovery
C) A VPN connection between your on-premises network and AgentCore
D) A web portal for managing agent deployments

---

### Q6. When should you choose Bedrock AgentCore over Bedrock Agents?

A) When you want AWS to handle both agent orchestration and infrastructure
B) When you have existing agents built with open-source frameworks (LangGraph, CrewAI, etc.) and need production infrastructure with framework/model flexibility
C) When you want the fastest possible agent setup with no custom code
D) When you only need to use Amazon Bedrock models

---

### Q7. What is an Agent Card in the AgentCore ecosystem?

A) A billing identifier for tracking agent usage costs
B) A JSON metadata document that describes an A2A server's identity, capabilities, skills, and authentication requirements for agent discovery
C) A visual dashboard card showing agent health metrics
D) A configuration file used to define agent prompts and tools

---

## Short Answer Questions

### Q8.

Name the 9 services that make up Amazon Bedrock AgentCore and write one sentence describing the purpose of each.

---

### Q9.

Explain the relationship between a Runtime, a Version, and an Endpoint in AgentCore. How does the DEFAULT endpoint behave differently from a custom endpoint when a new Version is created?

---

### Q10.

You have a production agent built with LangGraph that uses `ConversationBufferMemory` for context and LangSmith for tracing. You want to deploy it on AgentCore. Which AgentCore services would replace or augment each of these capabilities, and what is the one piece of AgentCore-specific code you need to add to your agent?

---

---

## Answer Key

### Q1: **B**
Amazon Bedrock AgentCore is a managed cloud platform for deploying, scaling, and operating AI agents in production. It is not a framework (A), not a model-hosting service (C), and not a low-code chatbot builder (D).

### Q2: **C**
AgentCore is framework-agnostic by design. It works with any open-source framework (LangGraph, LangChain, CrewAI, LlamaIndex, Google ADK, OpenAI Agents SDK, Strands Agents, AutoGen) as well as completely custom agent code.

### Q3: **B**
AgentCore Runtime runs each user session in a dedicated microVM with completely isolated CPU, memory, and filesystem resources. When a session ends, the microVM is terminated and memory is sanitized, preventing cross-session data contamination.

### Q4: **C**
AgentCore is the production infrastructure layer (the "body") that runs underneath agent frameworks like LangGraph/LangChain (the "brain"). They are complementary: the framework defines agent logic; AgentCore handles deployment, scaling, security, memory, observability, and governance. You do NOT need to replace your framework.

### Q5: **B**
AgentCore Gateway acts as a managed MCP server that transforms existing APIs, Lambda functions, OpenAPI specs, Smithy models, and remote MCP servers into agent-accessible tools. It provides semantic search for intelligent tool discovery and includes 1-click integrations with popular services like Salesforce, Slack, and Jira.

### Q6: **B**
Choose AgentCore when you have existing agents built with open-source or custom frameworks and need production infrastructure with full framework and model flexibility. Choose Bedrock Agents (A/C) when you want AWS to handle both orchestration and infrastructure with a guided, lower-code approach. AgentCore works with any model, not just Bedrock models (D).

### Q7: **B**
An Agent Card is a JSON metadata document served at `/.well-known/agent-card.json` that describes an A2A (Agent-to-Agent) server's identity, capabilities, skills, service endpoint, and authentication requirements. It enables automatic agent discovery in multi-agent systems using the A2A protocol.

### Q8: Sample Answer

1. **Runtime** -- Serverless execution environment that hosts agents in isolated microVMs with per-session isolation.
2. **Memory** -- Managed persistent memory providing short-term (within session) and long-term (across sessions) context for agents.
3. **Gateway** -- Unified endpoint that transforms APIs and services into agent-accessible tools with semantic discovery.
4. **Identity** -- Authentication and credential delegation service that integrates with existing identity providers.
5. **Policy** -- Governance engine that enforces deterministic rules (natural language or Cedar) over agent actions in real time.
6. **Evaluations** -- Automated quality monitoring that samples and scores live agent interactions.
7. **Observability** -- OpenTelemetry-based tracing and debugging integrated with Amazon CloudWatch.
8. **Code Interpreter** -- Secure sandboxed environment for agents to generate and execute Python/JS/TS code.
9. **Browser** -- Cloud-based browser runtime enabling agents to interact with web applications.

### Q9: Sample Answer

A **Runtime** is the deployable unit containing your containerized agent application and its configuration. A **Version** is an immutable snapshot of the Runtime's complete configuration, created automatically on initial creation (V1) and on each subsequent update (V2, V3, etc.). An **Endpoint** is an addressable access point that maps to a specific Version.

The **DEFAULT endpoint** automatically points to the latest Version -- when a new Version is created, DEFAULT advances to it without any action needed. A **custom endpoint** (e.g., `production` or `staging`) is pinned to a specific Version and does NOT auto-update; it must be explicitly updated via the `update_agent_runtime_endpoint()` API to point to a new Version. This allows safe rollout patterns where you test a new Version via DEFAULT before promoting it to production.

### Q10: Sample Answer

- **ConversationBufferMemory** would be replaced/augmented by AgentCore **Memory**, which provides managed short-term and long-term memory persistence without you needing to handle storage yourself.
- **LangSmith tracing** would be replaced/augmented by AgentCore **Observability**, which provides OpenTelemetry-based tracing and CloudWatch integration for monitoring agent workflows.
- The one piece of AgentCore-specific code is wrapping your LangGraph agent with **`BedrockAgentCoreApp`**: you import it from `bedrock_agentcore.runtime`, create an app instance, define an `@app.entrypoint` function that receives the payload and calls your LangGraph graph, and call `app.run()`. Your LangGraph code itself remains unchanged.
