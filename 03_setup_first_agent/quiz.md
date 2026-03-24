# Module 03 — Quiz: Environment Setup & First Agent

Test your understanding of the AgentCore SDK, deployment workflow, and runtime architecture.

---

## Multiple Choice Questions

### Q1. Which Python package provides the `BedrockAgentCoreApp` class and the `@app.entrypoint` decorator?

- A) `boto3`
- B) `bedrock-agentcore-starter-toolkit`
- C) `bedrock-agentcore`
- D) `aws-cdk-lib`

<details>
<summary>Answer</summary>

**C) `bedrock-agentcore`**

The core SDK package `bedrock-agentcore` provides `BedrockAgentCoreApp` and the `@app.entrypoint` decorator. The starter toolkit (`bedrock-agentcore-starter-toolkit`) is a separate CLI tool for scaffolding and deployment convenience.
</details>

---

### Q2. What CPU architecture does AgentCore Runtime use for running containers?

- A) x86_64 (Intel/AMD)
- B) arm64 (AWS Graviton)
- C) Both x86_64 and arm64 (auto-detected)
- D) It depends on the region

<details>
<summary>Answer</summary>

**B) arm64 (AWS Graviton)**

AgentCore Runtime runs containers on AWS Graviton (arm64) processors. Your Dockerfile must use `--platform=linux/arm64` and an arm64-compatible base image.
</details>

---

### Q3. When you call `CreateAgentRuntime`, which resources are automatically created?

- A) Only the Runtime — you must create versions and endpoints manually
- B) The Runtime and Version 1 only
- C) The Runtime, Version 1, and a DEFAULT endpoint
- D) The Runtime, Version 1, a DEFAULT endpoint, and a CloudWatch log group

<details>
<summary>Answer</summary>

**C) The Runtime, Version 1, and a DEFAULT endpoint**

`CreateAgentRuntime` automatically creates Version 1 (V1) of the Runtime and a DEFAULT endpoint that points to V1. The DEFAULT endpoint automatically updates to reference the latest version whenever the runtime is updated.
</details>

---

### Q4. What is the maximum lifetime of a single AgentCore Runtime session?

- A) 15 minutes
- B) 1 hour
- C) 4 hours
- D) 8 hours

<details>
<summary>Answer</summary>

**D) 8 hours**

A session can persist for up to 8 hours of total runtime. Sessions also terminate after 15 minutes of inactivity (idle timeout). After termination, the microVM is destroyed and memory is sanitized.
</details>

---

### Q5. Which AWS service principal must be trusted in the AgentCore Runtime execution role's trust policy?

- A) `lambda.amazonaws.com`
- B) `ecs-tasks.amazonaws.com`
- C) `bedrock-agentcore.amazonaws.com`
- D) `bedrock.amazonaws.com`

<details>
<summary>Answer</summary>

**C) `bedrock-agentcore.amazonaws.com`**

The execution role's trust policy must allow `bedrock-agentcore.amazonaws.com` to assume the role. This is distinct from the Bedrock service principal (`bedrock.amazonaws.com`) used for other Bedrock features.
</details>

---

## Short Answer Questions

### Q6. Describe the purpose of the `@app.entrypoint` decorator and what the decorated function receives and returns.

<details>
<summary>Answer</summary>

The `@app.entrypoint` decorator registers a function as the handler for incoming agent invocations. When AgentCore Runtime receives an `InvokeAgentRuntime` request, it routes the call to this function.

- **Receives two parameters**:
  - `payload`: A `dict` containing the request body (typically includes keys like `"prompt"` for user input).
  - `context`: A context object providing session metadata (e.g., `context.session_id` for the unique session identifier).
- **Returns**: A `dict` that AgentCore serializes as JSON and sends back to the caller as the response.

It is analogous to a route handler in Flask or FastAPI, but purpose-built for agent invocation rather than general HTTP routing.
</details>

---

### Q7. Explain the difference between the `agentcore dev` and `agentcore deploy` commands from the Starter Toolkit. When would you use each?

<details>
<summary>Answer</summary>

- **`agentcore dev`** starts a local development server that mimics the AgentCore Runtime environment. It runs your agent on your machine with session management and protocol handling injected, allowing you to test with `agentcore invoke --dev "message"`. Use this during development for rapid iteration without any cloud resources.

- **`agentcore deploy`** packages your agent code into a zip, builds a container image (targeting arm64), pushes it to ECR, and creates or updates an AgentCore Runtime with a live endpoint. Use this when you are ready to deploy your agent to the cloud for real invocations.

In short: `dev` is for local testing, `deploy` is for production deployment.
</details>

---

### Q8. Why does AgentCore provide a dedicated microVM per session instead of sharing a container across sessions? Name at least two benefits.

<details>
<summary>Answer</summary>

AgentCore provides a dedicated microVM per session for several reasons:

1. **Security isolation**: Complete isolation between sessions prevents cross-session data contamination. One user's data cannot leak to another user's session.

2. **Context persistence**: Each session's microVM maintains its own CPU, memory, and filesystem state across multiple interactions in the same conversation, without needing external state stores.

3. **Clean teardown**: When a session ends, the entire microVM is terminated and memory is sanitized, ensuring no residual data persists.

4. **Resource guarantees**: Each session gets dedicated compute resources, preventing noisy-neighbor problems where one session's workload degrades another's performance.
</details>
