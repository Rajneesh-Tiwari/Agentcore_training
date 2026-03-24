# Module 03 — Environment Setup & First Agent

> **Goal**: Install the AgentCore SDK, write a minimal agent, test it locally, containerize it, and deploy it to Amazon Bedrock AgentCore Runtime.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Installing the AgentCore SDK](#2-installing-the-agentcore-sdk)
3. [AWS IAM Permissions for AgentCore](#3-aws-iam-permissions-for-agentcore)
4. [Understanding the Core SDK Pattern](#4-understanding-the-core-sdk-pattern)
5. [Building Your First Agent — Step by Step](#5-building-your-first-agent--step-by-step)
6. [The AgentCore Starter Toolkit (FAST Template)](#6-the-agentcore-starter-toolkit-fast-template)
7. [Local Development and Testing Workflow](#7-local-development-and-testing-workflow)
8. [Bridging Note — Comparison with Manual LangGraph Deployment](#8-bridging-note--comparison-with-manual-langgraph-deployment)
9. [Summary](#9-summary)

---

## 1. Prerequisites

Before starting, make sure you have the following ready.

### Software

| Tool | Minimum Version | Check Command |
|------|-----------------|---------------|
| Python | 3.10+ | `python3 --version` |
| pip | latest | `pip --version` |
| AWS CLI | v2 | `aws --version` |
| Docker | 20.10+ | `docker --version` |
| git | any | `git --version` |

### AWS Account Setup

1. **AWS account** with Amazon Bedrock AgentCore access enabled in your target region (e.g., `us-east-1`).
2. **AWS CLI configured** with credentials:
   ```bash
   aws configure
   # Provide: Access Key ID, Secret Access Key, Region (us-east-1), Output format (json)
   ```
3. **Bedrock model access** — request access to at least one foundation model (e.g., Anthropic Claude, Amazon Nova) in the Bedrock console under *Model access*.
4. **ECR repository** — you will create one during deployment.

### Python Environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

---

## 2. Installing the AgentCore SDK

There are two packages you should know about:

| Package | Purpose | Install |
|---------|---------|---------|
| `bedrock-agentcore` | Core SDK for building agents (provides `BedrockAgentCoreApp`, decorators, runtime hooks) | `pip install bedrock-agentcore` |
| `bedrock-agentcore[ag-ui]` | Optional extras for AG-UI protocol support | `pip install "bedrock-agentcore[ag-ui]"` |
| `bedrock-agentcore[a2a]` | Optional extras for A2A protocol support | `pip install "bedrock-agentcore[a2a]"` |
| `bedrock-agentcore-starter-toolkit` | CLI toolkit for scaffolding, local dev, and one-command deploy | `pip install bedrock-agentcore-starter-toolkit` |

Install both:

```bash
pip install bedrock-agentcore bedrock-agentcore-starter-toolkit
```

Verify installation:

```bash
python3 -c "from bedrock_agentcore.runtime import BedrockAgentCoreApp; print('SDK OK')"
agentcore --help
```

---

## 3. AWS IAM Permissions for AgentCore

AgentCore requires specific IAM permissions for both the **developer** (you) and the **runtime execution role** (assumed by your deployed agent).

### 3.1 Developer Permissions

For using the Starter Toolkit CLI (`agentcore deploy`), attach this policy to your IAM user or role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "IAMRoleManagement",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole",
        "iam:DeleteRole",
        "iam:GetRole",
        "iam:PutRolePolicy",
        "iam:DeleteRolePolicy",
        "iam:AttachRolePolicy",
        "iam:DetachRolePolicy",
        "iam:TagRole",
        "iam:ListRolePolicies",
        "iam:ListAttachedRolePolicies"
      ],
      "Resource": [
        "arn:aws:iam::*:role/*BedrockAgentCore*",
        "arn:aws:iam::*:role/service-role/*BedrockAgentCore*"
      ]
    },
    {
      "Sid": "IAMPassRoleAccess",
      "Effect": "Allow",
      "Action": ["iam:PassRole"],
      "Resource": [
        "arn:aws:iam::*:role/AmazonBedrockAgentCore*",
        "arn:aws:iam::*:role/service-role/AmazonBedrockAgentCore*"
      ]
    },
    {
      "Sid": "CodeBuildProjectAccess",
      "Effect": "Allow",
      "Action": [
        "codebuild:StartBuild",
        "codebuild:BatchGetBuilds",
        "codebuild:ListBuildsForProject",
        "codebuild:CreateProject",
        "codebuild:UpdateProject",
        "codebuild:BatchGetProjects"
      ],
      "Resource": [
        "arn:aws:codebuild:*:*:project/bedrock-agentcore-*",
        "arn:aws:codebuild:*:*:build/bedrock-agentcore-*"
      ]
    },
    {
      "Sid": "ECRAccess",
      "Effect": "Allow",
      "Action": [
        "ecr:CreateRepository",
        "ecr:DescribeRepositories",
        "ecr:InitiateLayerUpload",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart",
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:ListImages",
        "ecr:TagResource",
        "ecr:GetAuthorizationToken"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatchLogsAccess",
      "Effect": "Allow",
      "Action": [
        "logs:GetLogEvents",
        "logs:DescribeLogGroups",
        "logs:DescribeLogStreams"
      ],
      "Resource": [
        "arn:aws:logs:*:*:log-group:/aws/bedrock-agentcore/*",
        "arn:aws:logs:*:*:log-group:/aws/codebuild/*"
      ]
    },
    {
      "Sid": "S3Access",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket",
        "s3:CreateBucket",
        "s3:PutLifecycleConfiguration"
      ],
      "Resource": [
        "arn:aws:s3:::bedrock-agentcore-*",
        "arn:aws:s3:::bedrock-agentcore-*/*"
      ]
    },
    {
      "Sid": "AgentCoreRuntimeAccess",
      "Effect": "Allow",
      "Action": [
        "bedrock-agentcore:CreateAgentRuntime",
        "bedrock-agentcore:CreateAgentRuntimeEndpoint",
        "bedrock-agentcore:InvokeAgentRuntime",
        "bedrock-agentcore:GetAgentRuntime",
        "bedrock-agentcore:ListAgentRuntimes",
        "bedrock-agentcore:UpdateAgentRuntime",
        "bedrock-agentcore:DeleteAgentRuntime",
        "bedrock-agentcore:GetAgentRuntimeEndpoint",
        "bedrock-agentcore:ListAgentRuntimeEndpoints",
        "bedrock-agentcore:DeleteAgentRuntimeEndpoint"
      ],
      "Resource": "*"
    }
  ]
}
```

> **Shortcut**: For learning purposes you can attach the AWS-managed policy `BedrockAgentCoreFullAccess`. Use the scoped policy above for production workloads.

### 3.2 Runtime Execution Role

When you create an AgentCore Runtime, it assumes a **service role** to pull your container from ECR, write logs, invoke Bedrock models, and more. The trust policy must allow the AgentCore service principal:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "bedrock-agentcore.amazonaws.com"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": { "aws:SourceAccount": "<YOUR_ACCOUNT_ID>" },
        "ArnLike": { "aws:SourceArn": "arn:aws:bedrock-agentcore:<REGION>:<YOUR_ACCOUNT_ID>:*" }
      }
    }
  ]
}
```

The execution role needs these permissions:

- **ECR**: `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer`, `ecr:GetAuthorizationToken`
- **CloudWatch Logs**: `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`, `logs:DescribeLogStreams`, `logs:DescribeLogGroups`
- **X-Ray**: `xray:PutTraceSegments`, `xray:PutTelemetryRecords`, `xray:GetSamplingRules`, `xray:GetSamplingTargets`
- **CloudWatch Metrics**: `cloudwatch:PutMetricData` (namespace: `bedrock-agentcore`)
- **Bedrock Model Invocation**: `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`
- **AgentCore Identity**: `bedrock-agentcore:GetWorkloadAccessToken` and related actions

See `code_examples/deploy.sh` for the full role creation commands.

---

## 4. Understanding the Core SDK Pattern

The AgentCore Python SDK centers on one class and one decorator:

### `BedrockAgentCoreApp`

This is the main application wrapper. It handles:
- HTTP server lifecycle (health checks, `/invoke` endpoint)
- Session management integration with AgentCore Runtime
- Protocol negotiation (HTTP, MCP, A2A, AG-UI)

### `@app.entrypoint`

This decorator marks the function that AgentCore calls when your agent receives a request. Think of it as the equivalent of a `@app.route("/invoke")` in Flask, but purpose-built for agent invocation.

### Minimal Pattern

```python
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

@app.entrypoint
def my_agent(payload, context):
    """Called every time the agent is invoked."""
    user_input = payload.get("prompt", "")
    return {"response": f"You said: {user_input}"}

if __name__ == "__main__":
    app.run()
```

> **Note:** The `context` parameter provides session metadata (e.g., `context.session_id`). It is optional in local testing but available in production.

**What happens at runtime:**

1. AgentCore Runtime spins up a microVM for each session.
2. Your container starts and `app.run()` launches an HTTP server.
3. AgentCore routes incoming `InvokeAgentRuntime` calls to your `@app.entrypoint` function.
4. The function receives the request payload and returns a response dict.
5. The session stays alive for follow-up messages (up to 8 hours, with 15-minute idle timeout).

---

## 5. Building Your First Agent — Step by Step

### Step 1: Write the Agent Code

Create a file called `hello_agent.py` (see `code_examples/hello_agent.py` for the full version):

```python
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

@app.entrypoint
def hello_agent(payload, context):
    user_input = payload.get("prompt", "Hello!")
    session_id = getattr(context, "session_id", "unknown")

    return {
        "response": f"Hello from AgentCore! You said: '{user_input}'",
        "session_id": session_id
    }

if __name__ == "__main__":
    app.run()
```

### Step 2: Test Locally

You can test locally by simply running the script (it starts a local HTTP server):

```bash
python3 hello_agent.py
```

In another terminal, invoke it with curl:

```bash
curl -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hi there!"}'
```

Expected response:

```json
{
  "response": "Hello from AgentCore! You said: 'Hi there!'",
  "session_id": "unknown"
}
```

### Step 3: Containerize (Dockerfile for arm64)

AgentCore Runtime uses **arm64 (Graviton)** architecture. Your Dockerfile must target this platform. See `code_examples/Dockerfile` for the full file.

```dockerfile
FROM --platform=linux/arm64 python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8080
CMD ["python3", "hello_agent.py"]
```

Create `requirements.txt`:

```
bedrock-agentcore
```

Build the image (targeting arm64):

```bash
docker buildx build --platform linux/arm64 -t hello-agent:latest .
```

### Step 4: Push to Amazon ECR

```bash
# Set variables
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION="us-east-1"
REPO_NAME="hello-agent"

# Create ECR repository
aws ecr create-repository --repository-name $REPO_NAME --region $AWS_REGION

# Authenticate Docker to ECR
aws ecr get-login-password --region $AWS_REGION | \
  docker login --username AWS --password-stdin \
  ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com

# Tag and push
IMAGE_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${REPO_NAME}:latest"
docker tag hello-agent:latest $IMAGE_URI
docker push $IMAGE_URI
```

### Step 5: Create the Runtime via AWS CLI

```bash
# Create the execution role first (see deploy.sh for full commands)

# Create the AgentCore Runtime
aws bedrock-agentcore create-agent-runtime \
  --agent-runtime-name "hello-agent" \
  --description "My first AgentCore agent" \
  --agent-runtime-artifact "{\"containerConfiguration\": {\"containerUri\": \"${IMAGE_URI}\"}}" \
  --role-arn "arn:aws:iam::${AWS_ACCOUNT_ID}:role/AgentCoreRuntimeExecutionRole" \
  --network-configuration "{\"networkMode\": \"PUBLIC\"}" \
  --protocol-configuration "{\"serverProtocol\": \"HTTP\"}" \
  --region $AWS_REGION
```

This creates:
- **Version 1** (V1) of your Runtime automatically.
- A **DEFAULT endpoint** that points to V1.

### Step 6: Create a Custom Endpoint (optional)

The DEFAULT endpoint is created automatically. You can create additional endpoints for different environments:

```bash
aws bedrock-agentcore create-agent-runtime-endpoint \
  --agent-runtime-id "<RUNTIME_ID>" \
  --name "dev-endpoint" \
  --description "Development endpoint" \
  --region $AWS_REGION
```

### Step 7: Invoke the Agent

```bash
RUNTIME_ARN="arn:aws:bedrock-agentcore:${AWS_REGION}:${AWS_ACCOUNT_ID}:runtime/hello-agent"

aws bedrock-agentcore invoke-agent-runtime \
  --agent-runtime-id "<RUNTIME_ID>" \
  --agent-runtime-endpoint-id "<ENDPOINT_ID>" \
  --runtime-session-id "session-001" \
  --payload '{"prompt": "Hello from the cloud!"}' \
  --region $AWS_REGION
```

Or using the Starter Toolkit CLI:

```bash
agentcore invoke '{"prompt": "Hello from the cloud!"}'
```

---

## 6. The AgentCore Starter Toolkit (FAST Template)

The **AgentCore Starter Toolkit** (`bedrock-agentcore-starter-toolkit`) is a CLI that dramatically simplifies the workflow above. It provides a **FAST** (Framework-Agnostic Starter Template) experience.

### Install

```bash
pip install bedrock-agentcore-starter-toolkit
```

### Core Commands

| Command | What It Does |
|---------|-------------|
| `agentcore create` | Scaffold a new agent project interactively |
| `agentcore dev` | Start local development server |
| `agentcore invoke --dev "Hello!"` | Invoke your local agent during development |
| `agentcore deploy` | Package, build, push, and deploy in one command |
| `agentcore invoke '{"prompt": "..."}' ` | Invoke the deployed agent |

### Scaffold a New Agent

```bash
agentcore create
```

The interactive wizard asks you to choose:

1. **Agent framework**: Strands Agents, LangGraph, OpenAI Agents SDK, or Google Agent Development Kit (ADK)
2. **Model provider**: Amazon Bedrock, OpenAI, Google Gemini, Anthropic Claude, Amazon Nova, Meta Llama, Mistral
3. **Infrastructure as Code** (optional): Terraform or CDK

It generates a complete project with:
- Agent source code with `BedrockAgentCoreApp` and `@app.entrypoint` wired up
- `requirements.txt` with all dependencies
- Pre-configured Gateway, Memory, and Observability hooks
- Auth model configuration
- Ready-to-deploy structure

### Deploy in One Command

```bash
agentcore deploy
```

Behind the scenes, `agentcore deploy`:
1. Consolidates your Python code into a zip file.
2. Builds a container image (targeting arm64).
3. Pushes it to an ECR repository (auto-created if needed).
4. Creates or updates the AgentCore Runtime.
5. Configures CloudWatch logging.

### End-to-End Example

```bash
# 1. Create project
agentcore create

# 2. Test locally
cd my-agent/
agentcore dev
# In another terminal:
agentcore invoke --dev "What can you do?"

# 3. Deploy
agentcore deploy

# 4. Invoke the deployed agent
agentcore invoke '{"prompt": "Tell me a joke"}'
```

---

## 7. Local Development and Testing Workflow

### Option A: Direct Python Execution

The simplest approach for rapid iteration:

```bash
# Terminal 1 — run the agent
python3 hello_agent.py

# Terminal 2 — invoke it
curl -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "test"}'
```

### Option B: Starter Toolkit Dev Server

```bash
agentcore dev
# Then in another terminal:
agentcore invoke --dev "test message"
```

This more closely mirrors the production environment because the toolkit injects the same session management and protocol handling that AgentCore Runtime provides.

### Option C: Docker Local Testing

Test your containerized agent exactly as it will run in production:

```bash
# Build
docker buildx build --platform linux/arm64 -t hello-agent:latest .

# Run
docker run -p 8080:8080 hello-agent:latest

# Invoke
curl -X POST http://localhost:8080/invoke \
  -H "Content-Type: application/json" \
  -d '{"prompt": "testing in Docker"}'
```

### Recommended Workflow

```
Write code  -->  Test with `python3` or `agentcore dev`  -->  Fix bugs
    |
    v
Docker build  -->  Test with `docker run`  -->  Fix container issues
    |
    v
`agentcore deploy`  or  manual ECR push + CLI deploy  -->  Production
```

---

## 8. Bridging Note — Comparison with Manual LangGraph Deployment

If you have previously deployed a LangGraph agent to production, you know the pain. Here is how AgentCore compares:

| Concern | Manual LangGraph Deployment | AgentCore Runtime |
|---------|---------------------------|-------------------|
| **Web server** | You write Flask/FastAPI, manage routes, health checks, CORS | `BedrockAgentCoreApp` handles it; you write one function |
| **Containerization** | You write a Dockerfile, pick a base image, manage deps | Same Dockerfile, but AgentCore provides conventions and arm64 guidance |
| **Container registry** | You manage ECR/DockerHub yourself | `agentcore deploy` auto-creates ECR repos |
| **Compute** | You provision ECS/EKS/Lambda, set up ALB, configure autoscaling | AgentCore Runtime manages compute, scaling, and microVM isolation |
| **Session management** | You build session state with Redis/DynamoDB | Built-in: each session gets an isolated microVM with 8-hour lifetime |
| **Auth** | You implement auth middleware (JWT validation, etc.) | Declare auth model (IAM SigV4 or OAuth 2.0); AgentCore validates tokens |
| **Versioning / rollback** | You build CI/CD pipelines with blue-green or canary | Automatic versioning; update the endpoint pointer for instant rollback |
| **Observability** | You instrument OpenTelemetry, set up dashboards | Built-in CloudWatch logs, X-Ray traces, metrics |
| **Multi-protocol** | You implement REST only (maybe add WebSocket manually) | HTTP, MCP, A2A, AG-UI, and WebSocket streaming out of the box |
| **Cost at zero traffic** | ALB + ECS minimum tasks always running | Sessions scale to zero; you pay per invocation |

**Key takeaway**: AgentCore eliminates the undifferentiated heavy lifting of deploying, scaling, and securing agents. You focus on agent logic; AgentCore handles the platform.

---

## 9. Summary

In this module you learned:

- How to install the AgentCore SDK (`bedrock-agentcore`) and Starter Toolkit (`bedrock-agentcore-starter-toolkit`).
- The IAM permissions your AWS account needs for development and for the runtime execution role.
- The `BedrockAgentCoreApp` + `@app.entrypoint` pattern that is the foundation of every AgentCore agent.
- How to build, test locally, containerize, push to ECR, and deploy a hello-world agent.
- How to use the Starter Toolkit CLI (`agentcore create`, `agentcore dev`, `agentcore deploy`) for a streamlined workflow.
- How AgentCore compares to manually deploying a LangGraph agent.

**Next up**: [Module 04 — Runtime Deep Dive](../04_runtime/) goes deeper into microVM sessions, protocol support (HTTP, MCP, A2A), versioning strategies, and scaling behavior.

---

## References

- [AgentCore Developer Guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/)
- [AgentCore Starter Toolkit](https://aws.github.io/bedrock-agentcore-starter-toolkit/index.html)
- [AgentCore Runtime Permissions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-permissions.html)
- [AgentCore Python SDK (GitHub)](https://github.com/aws/bedrock-agentcore-sdk-python)
- [AgentCore Samples](https://github.com/awslabs/amazon-bedrock-agentcore-samples)
