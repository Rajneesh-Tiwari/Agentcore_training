# Module 03 — Assignment: Build, Test, and Deploy Your First Agent

**Estimated time**: 45-60 minutes

---

## Objective

Set up your development environment, write a simple AgentCore agent, test it locally, and deploy it to Amazon Bedrock AgentCore Runtime.

---

## Part 1: Environment Setup (10 minutes)

### 1.1 Create a Python virtual environment

```bash
mkdir ~/my-first-agent && cd ~/my-first-agent
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

### 1.2 Install the AgentCore packages

```bash
pip install bedrock-agentcore bedrock-agentcore-starter-toolkit
```

### 1.3 Verify installation

```bash
python3 -c "from bedrock_agentcore.runtime import BedrockAgentCoreApp; print('SDK installed successfully')"
agentcore --help
```

### 1.4 Verify AWS CLI configuration

```bash
aws sts get-caller-identity
```

You should see your AWS Account ID, User ARN, and User ID. If this fails, run `aws configure` first.

**Checkpoint**: All four commands above should succeed without errors.

---

## Part 2: Write Your Agent (10 minutes)

### 2.1 Create the agent file

Create a file `agent.py` in your `~/my-first-agent/` directory with the following requirements:

- Import and instantiate `BedrockAgentCoreApp`.
- Define a function decorated with `@app.entrypoint`.
- The function should:
  - Accept a `payload` dict.
  - Extract a `"prompt"` field from the payload.
  - Return a dict with at least:
    - `"response"`: A string that includes the user's prompt (you can transform it however you like -- reverse it, uppercase it, add a greeting, etc.)
    - `"agent_name"`: A string with your agent's name.
- Call `app.run()` in the `if __name__ == "__main__":` block.

> **Hint**: Refer to `code_examples/hello_agent.py` if you get stuck, but try writing it from scratch first.

### 2.2 Create `requirements.txt`

```
bedrock-agentcore
```

**Checkpoint**: You should have `agent.py` and `requirements.txt` in your project directory.

---

## Part 3: Test Locally (10 minutes)

### 3.1 Run the agent

```bash
python3 agent.py
```

The agent should start an HTTP server on port 8080.

### 3.2 Test with curl

Open a second terminal (activate the same virtual environment) and run:

```bash
# Basic invocation
curl -s -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, agent!"}' | python3 -m json.tool

# Health check
curl -s http://localhost:8080/ping
```

### 3.3 Test edge cases

Try these invocations and verify your agent handles them gracefully:

```bash
# Empty prompt
curl -s -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{}' | python3 -m json.tool

# Long prompt
curl -s -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "This is a longer message to test how the agent handles more text content."}' | python3 -m json.tool
```

**Checkpoint**: All curl commands return valid JSON responses without errors.

---

## Part 4: Containerize (10 minutes)

### 4.1 Write a Dockerfile

Create a `Dockerfile` in your project directory with these requirements:

- Use `--platform=linux/arm64` (AgentCore runs on Graviton).
- Base image: `python:3.12-slim`.
- Install dependencies from `requirements.txt`.
- Copy your agent code.
- Expose port 8080.
- Run `python3 agent.py` as the CMD.

> **Hint**: Refer to `code_examples/Dockerfile` if needed.

### 4.2 Build the image

```bash
docker buildx build --platform linux/arm64 -t my-first-agent:latest .
```

### 4.3 Test the container locally

```bash
docker run -p 8080:8080 my-first-agent:latest
```

In another terminal:

```bash
curl -s -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello from Docker!"}' | python3 -m json.tool
```

**Checkpoint**: The containerized agent responds correctly, matching the behavior from Part 3.

---

## Part 5: Deploy to AgentCore Runtime (15 minutes)

> **Note**: This part requires an AWS account with AgentCore access and appropriate IAM permissions. If you do not have access yet, document the commands you *would* run and skip to the deliverables section.

### Option A: Starter Toolkit (recommended for first deployment)

```bash
agentcore deploy
```

Follow the prompts. Once deployment completes:

```bash
agentcore invoke '{"prompt": "Hello from the cloud!"}'
```

### Option B: Manual deployment (for deeper understanding)

Follow the steps in `code_examples/deploy.sh` or run it directly:

```bash
# Review the script first
cat ../code_examples/deploy.sh

# Run it (from your project directory)
chmod +x ../code_examples/deploy.sh
../code_examples/deploy.sh
```

**Checkpoint**: You receive a JSON response from the deployed agent.

---

## Deliverables

Submit the following:

1. **`agent.py`** — Your agent source code.
2. **`Dockerfile`** — Your Dockerfile.
3. **`local_test_output.txt`** — Copy-paste the curl output from Part 3 (at least two invocations).
4. **`deployment_evidence.txt`** — One of:
   - The JSON response from invoking your deployed agent (Part 5), OR
   - The sequence of AWS CLI commands you would run to deploy, with brief comments explaining each step.

---

## Stretch Goals (optional)

If you finish early, try these enhancements:

1. **Add session awareness**: Modify your agent to maintain a counter of how many messages it has received in the current session. Return the count in the response. (Hint: use a module-level variable -- it persists within a microVM session.)

2. **Use the Starter Toolkit scaffolding**: Run `agentcore create`, choose a framework (e.g., Strands Agents), and explore the generated project structure. Compare it to what you wrote manually.

3. **Create a custom endpoint**: After deploying, create a second endpoint named `"test-endpoint"` using the AWS CLI and invoke your agent through it.

---

## Key Takeaways

After completing this assignment, you should be able to:

- Install and configure the AgentCore SDK from scratch.
- Write an agent using the `BedrockAgentCoreApp` + `@app.entrypoint` pattern.
- Test an agent locally using direct Python execution and curl.
- Build an arm64 Docker container for AgentCore Runtime.
- Deploy an agent using either the Starter Toolkit CLI or manual AWS CLI commands.
- Understand the relationship between Runtimes, Versions, and Endpoints.
