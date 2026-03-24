# Module 02 Quiz -- Architecture & Core Concepts

Test your understanding of AgentCore's architecture, request flow, service
interactions, and resource hierarchy. Try to answer without looking back at the
README first.

---

## Multiple Choice Questions (7)

### Q1. Session Isolation Model

What isolation mechanism does AgentCore Runtime use to separate concurrent user
sessions?

- A) Docker containers sharing a host kernel
- B) Separate threads within a single process
- C) Dedicated microVMs with isolated CPU, memory, and filesystem per session
- D) Kubernetes pods with shared node resources

---

### Q2. Policy Enforcement Point

Where in the architecture does the Policy service intercept and enforce Cedar rules?

- A) Inside the LLM's system prompt, before it generates a response
- B) At the Gateway layer, before tool calls are executed
- C) At the Runtime layer, after the tool call returns
- D) At the Endpoint layer, before the request reaches Runtime

---

### Q3. Memory Partitioning

An agent uses the namespace pattern `/strategies/{memoryStrategyId}/actors/{actorId}/`.
What scope does this provide for long-term memory?

- A) Global memory shared across all actors and strategies
- B) Memory scoped to a specific session only
- C) Memory scoped to a specific actor across all their sessions for a given strategy
- D) Memory scoped to a specific strategy across all actors

---

### Q4. Resource Hierarchy

Which statement about the AgentCore resource model is correct?

- A) Each Endpoint can reference multiple Versions simultaneously
- B) Version 1 must be manually created after calling `CreateAgentRuntime`
- C) The DEFAULT Endpoint automatically points to the latest version and updates when the runtime is updated
- D) Sessions are shared across Endpoints of the same Runtime

---

### Q5. Outbound Authentication Modes

Your agent needs to read a user's private Slack messages on their behalf. Which
Identity outbound authentication mode should you use?

- A) Autonomous mode with service-level credentials
- B) User-delegated mode with the end user's OAuth credentials
- C) SigV4 signing with IAM role assumption
- D) API key authentication with a shared Slack bot token

---

### Q6. Evaluation Modes

You want to run quality checks on your agent in real-time during production traffic.
Which evaluation mode should you configure?

- A) On-demand evaluation
- B) Offline evaluation
- C) Online evaluation
- D) Batch evaluation

---

### Q7. Gateway Capabilities

An agent needs to find the right tool among 500 registered tools to complete a task.
Which Gateway capability helps the agent discover the appropriate tool without
listing all 500 in the prompt?

- A) Protocol translation
- B) Credential injection
- C) Semantic tool discovery (semantic search)
- D) Tool composition

---

## Short Answer Questions (3)

### Q8. Request Flow Trace

Describe the sequence of AgentCore services involved when a user sends a message to
an agent that needs to call an external API (e.g., creating a calendar event via
Google Calendar). List the services in order from request to response, and note
what each service does at that step.

*(Write 5-8 sentences.)*

---

### Q9. Episodic vs. Long-term Memory

Explain the difference between long-term memory and episodic memory in AgentCore.
When would you choose episodic memory over standard long-term memory? Describe the
three-step pipeline that episodic memory uses.

*(Write 4-6 sentences.)*

---

### Q10. Why Deterministic Policy Matters

A colleague suggests that instead of using AgentCore Policy with Cedar rules, you
could just add instructions in the LLM's system prompt like "Never call the
deployment tool for non-admin users." Explain why the Policy service provides
stronger guarantees, and describe the architectural reason this is the case.

*(Write 3-5 sentences.)*

---

## Answer Key

<details>
<summary>Click to reveal answers</summary>

### Q1: **C**
AgentCore Runtime uses dedicated microVMs per session, each with completely isolated
CPU, memory, and filesystem resources. When a session terminates, the entire microVM
is destroyed and memory is sanitized, preventing any cross-session data contamination.

### Q2: **B**
Policy intercepts tool calls at the **Gateway** layer, before they are executed
against the target service. This is a deterministic enforcement point outside the
agent's code -- even if the LLM is manipulated via prompt injection, the Cedar policy
blocks forbidden calls before they reach the tool.

### Q3: **C**
The pattern `/strategies/{memoryStrategyId}/actors/{actorId}/` scopes long-term memory
to a specific actor across all their sessions for a given strategy. This means the
agent remembers user preferences from session to session, but different users' memories
remain isolated.

### Q4: **C**
The DEFAULT Endpoint is auto-created with `CreateAgentRuntime` and automatically
updates to reference the latest version when the runtime configuration changes.
Version 1 is also auto-created (not manual). Each Endpoint references exactly one
Version. Sessions are per-endpoint, running in individual microVMs.

### Q5: **B**
User-delegated mode enables the agent to act on behalf of the end user using their
OAuth credentials. This is the correct choice when the agent needs to access
user-specific private resources (like their Slack messages). Autonomous mode would
use the agent's own credentials, which would not have access to the user's private
messages.

### Q6: **C**
Online evaluation runs in real-time during agent operation. On-demand evaluation is
for batch processing of previously collected traces. Online evaluation is the correct
choice for monitoring quality during live production traffic.

### Q7: **C**
Semantic tool discovery (semantic search) allows agents to search across thousands of
registered tools by describing what they need in natural language. The Gateway finds
the most relevant tools based on task context, avoiding the need to list all tools in
the agent's prompt.

### Q8: Example answer
The user's request first hits the **Endpoint**, which resolves to a Runtime Version.
**Identity** validates the inbound authentication (SigV4 or OAuth token). The
**Runtime** receives the request and either creates a new microVM (if new session) or
routes to an existing one. The agent logic inside the microVM reads **Memory** for
context, then calls the LLM which decides to invoke the Google Calendar API. The tool
call goes to the **Gateway**, where **Policy** evaluates Cedar rules to ensure the
call is permitted. Gateway uses **Identity** (outbound) to inject the user's OAuth
credentials for Google Calendar, then translates the MCP request to the Google
Calendar REST API. The response flows back through Gateway to Runtime, where the
agent may write new events to **Memory** and **Observability** records the trace. The
final response is returned to the user.

### Q9: Example answer
Long-term memory continuously extracts structured information (preferences, facts,
summaries) from raw short-term events using a two-step extraction + consolidation
pipeline. Episodic memory, by contrast, waits until it detects a completed meaningful
episode before generating a record -- it does not record every interaction. Episodic
memory uses a three-step pipeline: (1) **Extraction** to analyze interactions and
detect episode completion, (2) **Consolidation** to combine extractions into a
structured record with situation, intent, assessment, and justification, and (3)
**Reflection** to generate cross-episode insights and patterns. You would choose
episodic memory when you need higher-quality, contextually rich records (e.g.,
troubleshooting workflows, support cases) rather than a continuous stream of
extracted facts.

### Q10: Example answer
The Policy service provides stronger guarantees because it operates at the Gateway
layer, *outside* the agent's code and the LLM's reasoning. System prompt instructions
are probabilistic -- the LLM might ignore them due to prompt injection, context
overflow, or model limitations. Cedar policies are deterministic: they intercept
every tool call at the Gateway before it reaches the target service, and a DENY
decision physically prevents the call from executing regardless of what the LLM
intended. This architectural separation (enforcement outside the model's control)
makes Policy immune to prompt manipulation attacks.

</details>
