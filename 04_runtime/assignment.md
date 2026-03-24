# Module 04 Assignment -- Blue/Green Deployment with AgentCore Runtime

**Estimated time:** 45-60 minutes

## Objective

Deploy an AI agent to Amazon Bedrock AgentCore Runtime with two versions and custom endpoints, then perform a blue/green promotion to verify zero-downtime version switching.

---

## Prerequisites

- AWS account with Bedrock AgentCore access enabled
- AWS CLI v2 configured (`aws configure`)
- Python 3.10+ with `uv` or `pip`
- Docker (for building arm64 images) **or** `uv` (for ZIP deployment)
- An IAM role with AgentCore Runtime permissions

---

## Part 1: Build Two Versions of an Agent (15 min)

### 1.1 Create the V1 agent

Create a file called `main.py` with a simple HTTP-mode agent:

```python
import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI()

AGENT_VERSION = "1.0.0"  # <-- This is what changes between versions

@app.get("/ping")
async def ping():
    return {"status": "Healthy", "time_of_last_update": int(time.time())}

@app.post("/invocations")
async def invocations(request: Request):
    body = await request.json()
    prompt = body.get("prompt", "")
    return JSONResponse({
        "response": f"[V1] You said: {prompt}",
        "version": AGENT_VERSION,
        "status": "success"
    })
```

Note how the response includes `[V1]` -- this lets you verify which version is serving traffic.

### 1.2 Create a `requirements.txt`

```
fastapi
uvicorn
```

### 1.3 Choose your deployment method

**Option A -- ZIP deployment (faster, recommended for this exercise):**

```bash
uv pip install \
    --python-platform aarch64-manylinux2014 \
    --python-version 3.13 \
    --target=deployment_package \
    --only-binary=:all: \
    -r requirements.txt

cd deployment_package && zip -r ../agent_v1.zip . && cd ..
zip agent_v1.zip main.py
```

**Option B -- Container deployment:**

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

```bash
docker buildx build --platform linux/arm64 -t my-agent:v1 .
# Tag and push to ECR
```

### 1.4 Create the V2 agent

Copy `main.py` and change two things:

```python
AGENT_VERSION = "2.0.0"
# In the response:
"response": f"[V2] You said: {prompt} -- now with improved logic!",
```

Build a second ZIP or container image for V2.

---

## Part 2: Deploy V1 and Create Custom Endpoints (15 min)

### 2.1 Deploy V1 to AgentCore

Using the starter toolkit:

```bash
pip install bedrock-agentcore-starter-toolkit
agentcore configure -e main.py --protocol HTTP
agentcore launch
```

Or using the AWS CLI (adjust for your deployment method):

```bash
aws bedrock-agentcore-control create-agent-runtime \
    --region us-west-2 \
    --agent-runtime-name "blue-green-demo" \
    --agent-runtime-artifact '{"containerConfiguration": {"containerUri": "<ECR_URI_V1>"}}' \
    --network-configuration '{"networkMode": "PUBLIC"}' \
    --protocol-configuration '{"serverProtocol": "HTTP"}' \
    --role-arn "<YOUR_ROLE_ARN>"
```

Record the **Runtime ID** and **Runtime ARN** from the output.

### 2.2 Create PROD and STAGING custom endpoints

```bash
RUNTIME_ID="<your-runtime-id>"

# PROD endpoint -> version 1
aws bedrock-agentcore-control create-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-id "${RUNTIME_ID}" \
    --name "PROD" \
    --agent-runtime-version "1" \
    --description "Production traffic"

# STAGING endpoint -> version 1
aws bedrock-agentcore-control create-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-id "${RUNTIME_ID}" \
    --name "STAGING" \
    --agent-runtime-version "1" \
    --description "Staging / QA traffic"
```

### 2.3 Verify both endpoints serve V1

Invoke the agent through each endpoint and confirm the response contains `[V1]`:

```bash
RUNTIME_ARN="<your-runtime-arn>"

# Test PROD
aws bedrock-agentcore invoke-agent-runtime \
    --region us-west-2 \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "PROD" \
    --runtime-session-id "test-prod-$(date +%s)" \
    --payload '{"prompt": "Hello from PROD"}'

# Test STAGING
aws bedrock-agentcore invoke-agent-runtime \
    --region us-west-2 \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "STAGING" \
    --runtime-session-id "test-staging-$(date +%s)" \
    --payload '{"prompt": "Hello from STAGING"}'
```

Both should return `[V1]`.

---

## Part 3: Deploy V2 and Perform Blue/Green Cutover (15 min)

### 3.1 Update the runtime with V2

```bash
aws bedrock-agentcore-control update-agent-runtime \
    --region us-west-2 \
    --agent-runtime-id "${RUNTIME_ID}" \
    --agent-runtime-artifact '{"containerConfiguration": {"containerUri": "<ECR_URI_V2>"}}' \
    --network-configuration '{"networkMode": "PUBLIC"}' \
    --role-arn "<YOUR_ROLE_ARN>"
```

This creates version 2. The DEFAULT endpoint auto-advances to V2, but PROD and STAGING remain on V1.

### 3.2 Point STAGING at V2

```bash
STAGING_ENDPOINT_ID="<staging-endpoint-id>"

aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-endpoint-id "${STAGING_ENDPOINT_ID}" \
    --agent-runtime-version "2"
```

### 3.3 Test STAGING (should return V2)

```bash
aws bedrock-agentcore invoke-agent-runtime \
    --region us-west-2 \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "STAGING" \
    --runtime-session-id "test-staging-v2-$(date +%s)" \
    --payload '{"prompt": "Hello from STAGING"}'
```

Verify the response contains `[V2]`.

### 3.4 Verify PROD still serves V1

```bash
aws bedrock-agentcore invoke-agent-runtime \
    --region us-west-2 \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "PROD" \
    --runtime-session-id "test-prod-still-v1-$(date +%s)" \
    --payload '{"prompt": "Hello from PROD"}'
```

Verify the response still contains `[V1]`. Production is unaffected.

### 3.5 Promote PROD to V2

```bash
PROD_ENDPOINT_ID="<prod-endpoint-id>"

aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-endpoint-id "${PROD_ENDPOINT_ID}" \
    --agent-runtime-version "2"
```

### 3.6 Final verification

```bash
aws bedrock-agentcore invoke-agent-runtime \
    --region us-west-2 \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "PROD" \
    --runtime-session-id "test-prod-v2-$(date +%s)" \
    --payload '{"prompt": "Hello from PROD"}'
```

Verify the response now contains `[V2]`. Blue/green deployment complete.

---

## Part 4: Rollback (5 min)

### 4.1 Roll PROD back to V1

```bash
aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-endpoint-id "${PROD_ENDPOINT_ID}" \
    --agent-runtime-version "1"
```

### 4.2 Verify rollback

Invoke PROD again and confirm it returns `[V1]`.

---

## Cleanup

Delete all resources when done to avoid charges:

```bash
# Delete custom endpoints
aws bedrock-agentcore-control delete-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-endpoint-id "${PROD_ENDPOINT_ID}"

aws bedrock-agentcore-control delete-agent-runtime-endpoint \
    --region us-west-2 \
    --agent-runtime-endpoint-id "${STAGING_ENDPOINT_ID}"

# Delete the runtime (also deletes the DEFAULT endpoint and all versions)
aws bedrock-agentcore-control delete-agent-runtime \
    --region us-west-2 \
    --agent-runtime-id "${RUNTIME_ID}"
```

---

## Deliverables

When you are done, you should be able to answer these questions:

1. What version number was automatically assigned when you called `CreateAgentRuntime`?
2. After calling `UpdateAgentRuntime`, which endpoint(s) auto-advanced and which stayed on V1?
3. How many API calls did it take to promote PROD from V1 to V2?
4. How many API calls did it take to roll back PROD to V1?
5. What would happen if you sent a request with an old session ID after the version switch?

---

## Bonus Challenge

Extend the exercise:

- Add a third version (V3) and practice rolling STAGING forward while PROD stays on V2.
- Configure OAuth authentication on the PROD endpoint and test with a bearer token.
- Deploy the same agent in MCP mode and verify tool discovery from an MCP client.
