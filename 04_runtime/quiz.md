# Module 04 Quiz -- Runtime Deep Dive

Test your understanding of Amazon Bedrock AgentCore Runtime concepts. Answers are at the bottom.

---

## Multiple Choice Questions

### Q1. What isolation model does AgentCore Runtime use for each agent session?

A) Shared container with namespace isolation (like ECS tasks on EC2)
B) Dedicated microVM per session with memory sanitization
C) Kubernetes pod with resource limits
D) Process-level isolation within a shared VM

---

### Q2. What happens when a session has been idle for 15 minutes?

A) The session state is persisted to S3 and the microVM hibernates.
B) The session receives a warning callback, then terminates after 5 more minutes.
C) The microVM is terminated, memory is sanitized, and the session is destroyed.
D) The session is moved to a lower-priority compute tier.

---

### Q3. Which CPU architecture is required for AgentCore Runtime containers?

A) x86_64 (Intel/AMD)
B) arm64 (AWS Graviton)
C) Both x86_64 and arm64 are supported
D) Architecture is determined automatically at deployment time

---

### Q4. An agent runtime has versions V1, V2, and V3. You have not created any custom endpoints. Which version does the DEFAULT endpoint point to?

A) V1 (always the first version)
B) V2 (the middle version)
C) V3 (the latest version)
D) Whichever version you explicitly set

---

### Q5. You want to test a new version in staging before promoting it to production. What is the correct approach?

A) Create two separate agent runtimes and manually switch DNS.
B) Use the DEFAULT endpoint for production and a custom endpoint for staging, both on the same runtime.
C) Create custom PROD and STAGING endpoints; update STAGING to the new version, test, then update PROD.
D) Deploy the new version and rely on the automatic canary rollout.

---

### Q6. Which port and path does an MCP-mode agent listen on?

A) Port 8080, path `/invocations`
B) Port 8000, path `/mcp`
C) Port 9000, path `/`
D) Port 443, path `/.well-known/mcp`

---

### Q7. In A2A protocol mode, how does agent discovery work?

A) Agents register with a central service registry.
B) Each agent publishes an Agent Card at `/.well-known/agent-card.json` describing its capabilities.
C) Agents broadcast UDP multicast messages on the VPC.
D) Discovery is manual -- you must hard-code each agent's endpoint.

---

## Short Answer Questions

### Q8. Compare ZIP deployment and container (ECR) deployment across three dimensions: maximum package size, session creation rate, and best use case.

*(Write 3-4 sentences.)*

---

### Q9. Explain why session state in AgentCore Runtime is described as "ephemeral" and what engineers should do if they need data to survive across sessions.

*(Write 2-3 sentences.)*

---

### Q10. A colleague proposes deploying a LangGraph agent on ECS Fargate with an ALB for sticky sessions and CodeDeploy for blue/green releases. Identify two specific operational concerns that AgentCore Runtime eliminates compared to this ECS-based approach.

*(Write 3-4 sentences.)*

---

---

## Answers

### Q1: **B**
AgentCore Runtime runs each session in a dedicated microVM with completely isolated CPU, memory, and filesystem. After termination, memory is sanitized to prevent data leakage between sessions.

### Q2: **C**
After 15 minutes of inactivity, the session is terminated. The microVM is destroyed and memory is sanitized. A subsequent request with the same session ID creates an entirely new execution environment.

### Q3: **B**
AgentCore Runtime exclusively supports arm64 containers running on AWS Graviton processors. x86_64 images are not supported.

### Q4: **C**
The DEFAULT endpoint always points to the latest version. Each call to `UpdateAgentRuntime` creates a new version and automatically advances the DEFAULT endpoint.

### Q5: **C**
Create custom PROD and STAGING endpoints pinned to specific versions. Update STAGING to the new version, run tests, then update PROD to promote. If problems arise, roll PROD back to the previous version with a single API call.

### Q6: **B**
MCP-mode agents listen on port 8000 at the `/mcp` path, using the streamable-HTTP transport. Port 8080 is for HTTP mode and port 9000 is for A2A mode.

### Q7: **B**
A2A agents publish an Agent Card -- a JSON document at `/.well-known/agent-card.json` -- that describes the agent's identity, capabilities, skills, authentication requirements, and service endpoint. This enables automatic discovery in multi-agent ecosystems.

### Q8
ZIP deployment supports packages up to 250 MB (zipped) / 750 MB (unzipped), while container deployment supports up to 1 GB. ZIP deployment allows 25 new sessions per second versus approximately 0.16 sessions per second for containers, making ZIP significantly faster for cold starts. ZIP is best suited for rapid prototyping and development workflows, while containers are preferred for production workloads with complex dependencies or existing Docker CI/CD pipelines.

### Q9
Session state is ephemeral because the microVM is completely destroyed (with memory sanitization) when a session ends, whether from inactivity timeout, maximum lifetime expiry, or explicit termination. No in-memory data carries over -- a new request with the same session ID creates a fresh microVM. Engineers who need data persistence across sessions should use AgentCore Memory, which provides short-term, long-term, and episodic memory backed by durable storage.

### Q10
First, AgentCore Runtime eliminates the need to configure and maintain sticky sessions. On ECS with an ALB, you must set up cookie-based affinity and handle edge cases like instance drain and rebalancing; AgentCore natively routes the same session ID to the same microVM. Second, blue/green deployment on ECS with CodeDeploy requires configuring deployment groups, target groups, listeners, and rollback alarms. With AgentCore, you call `UpdateAgentRuntimeEndpoint` to point a custom endpoint at a different immutable version -- one API call with instant rollback capability.
