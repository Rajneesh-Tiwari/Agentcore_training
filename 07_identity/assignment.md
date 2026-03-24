# Module 07 -- Assignment: Configure an Agent with Cognito-Based Inbound Auth

**Estimated time:** 45-60 minutes

## Objective

By the end of this assignment you will have:

1. Created an Amazon Cognito user pool with a test user.
2. Deployed an AgentCore Runtime with a Custom JWT Authorizer backed by Cognito.
3. Obtained a Cognito JWT and invoked the agent using Bearer-token authentication.
4. Verified that the agent can read the authenticated user's identity from the JWT.

---

## Prerequisites

- AWS account with Bedrock AgentCore access enabled
- AWS CLI v2 installed and configured (`aws configure`)
- Python 3.10+ with a virtual environment
- `jq` installed (for parsing JSON in shell commands)
- Completion of Module 03 (Setup & First Agent) -- you should be comfortable deploying
  an agent to AgentCore Runtime

### Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install bedrock-agentcore boto3 strands-agents bedrock-agentcore-starter-toolkit pyjwt requests
```

---

## Step 1: Create a Cognito User Pool (10 min)

Create a Cognito user pool that will serve as the identity provider for your agent.

```bash
export REGION=$(aws configure get region)
export USERNAME="traininguser"
export PASSWORD="Tr@ining2025Secure!"

# Create user pool
export POOL_ID=$(aws cognito-idp create-user-pool \
  --pool-name "AgentCoreTrainingPool" \
  --policies '{"PasswordPolicy":{"MinimumLength":8,"RequireUppercase":true,"RequireLowercase":true,"RequireNumbers":true,"RequireSymbols":true}}' \
  --region $REGION \
  --query 'UserPool.Id' \
  --output text)

echo "User Pool ID: $POOL_ID"

# Create app client (no secret for simplicity)
export CLIENT_ID=$(aws cognito-idp create-user-pool-client \
  --user-pool-id $POOL_ID \
  --client-name "AgentCoreTrainingClient" \
  --no-generate-secret \
  --explicit-auth-flows "ALLOW_USER_PASSWORD_AUTH" "ALLOW_REFRESH_TOKEN_AUTH" \
  --region $REGION \
  --query 'UserPoolClient.ClientId' \
  --output text)

echo "Client ID: $CLIENT_ID"

# Create test user with permanent password
aws cognito-idp admin-create-user \
  --user-pool-id $POOL_ID \
  --username $USERNAME \
  --region $REGION \
  --message-action SUPPRESS > /dev/null

aws cognito-idp admin-set-user-password \
  --user-pool-id $POOL_ID \
  --username $USERNAME \
  --password $PASSWORD \
  --region $REGION \
  --permanent > /dev/null

echo "Test user created: $USERNAME"

# Build the OIDC discovery URL
export DISCOVERY_URL="https://cognito-idp.${REGION}.amazonaws.com/${POOL_ID}/.well-known/openid-configuration"
echo "Discovery URL: $DISCOVERY_URL"
```

**Checkpoint:** Verify the discovery URL returns valid JSON:
```bash
curl -s "$DISCOVERY_URL" | jq .issuer
```
You should see: `"https://cognito-idp.<region>.amazonaws.com/<pool-id>"`

---

## Step 2: Write the Agent Code (10 min)

Create a file named `identity_agent.py`:

```python
"""Agent that reads the authenticated user's JWT claims."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp
import jwt
import json

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context):
    """Echo back the authenticated user's identity."""
    auth_header = context.request_headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        return {"error": "Missing or invalid Authorization header"}

    token = auth_header.removeprefix("Bearer ")

    # Decode without signature verification (Runtime already validated it)
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.InvalidTokenError as exc:
        return {"error": f"JWT decode failed: {exc}"}

    user_sub = claims.get("sub", "unknown")
    username = claims.get("username", "unknown")
    issuer = claims.get("iss", "unknown")

    app.logger.info("Authenticated request from user=%s sub=%s", username, user_sub)

    return {
        "greeting": f"Hello, {username}! Your identity has been verified.",
        "user_sub": user_sub,
        "issuer": issuer,
        "token_use": claims.get("token_use"),
        "scopes": claims.get("scope", "").split(),
        "prompt_echo": payload.get("prompt", ""),
    }


if __name__ == "__main__":
    app.run()
```

Create a `requirements.txt`:
```
bedrock-agentcore
boto3
pyjwt
strands-agents
```

---

## Step 3: Deploy with JWT Authorizer (10 min)

### Option A: Using the AgentCore CLI

```bash
agentcore configure \
  --entrypoint identity_agent.py \
  --name identity-training-agent \
  --execution-role "$EXECUTION_ROLE_ARN" \
  --requirements-file requirements.txt \
  --authorizer-config "{\"customJWTAuthorizer\":{\"discoveryUrl\":\"$DISCOVERY_URL\",\"allowedClients\":[\"$CLIENT_ID\"]}}" \
  --request-header-allowlist "Authorization" \
  --disable-otel

agentcore launch
```

Wait for the agent to reach `ACTIVE` status. Note the agent ARN.

```bash
export AGENT_RUNTIME_ARN="<arn-from-launch-output>"
```

### Option B: Using the Python SDK

```python
import boto3, os

client = boto3.client("bedrock-agentcore-control", region_name=os.environ["REGION"])

response = client.create_agent_runtime(
    agentRuntimeName="identity-training-agent",
    agentRuntimeArtifact={
        "containerConfiguration": {
            "containerUri": os.environ["CONTAINER_URI"],
        }
    },
    authorizerConfiguration={
        "customJWTAuthorizer": {
            "discoveryUrl": os.environ["DISCOVERY_URL"],
            "allowedClients": [os.environ["CLIENT_ID"]],
        }
    },
    networkConfiguration={"networkMode": "PUBLIC"},
    roleArn=os.environ["EXECUTION_ROLE_ARN"],
)
print(response["agentRuntimeArn"])
```

---

## Step 4: Invoke the Agent with a Bearer Token (10 min)

### 4a. Obtain a Cognito access token

```bash
export TOKEN=$(aws cognito-idp initiate-auth \
  --client-id "$CLIENT_ID" \
  --auth-flow USER_PASSWORD_AUTH \
  --auth-parameters USERNAME="$USERNAME",PASSWORD="$PASSWORD" \
  --region $REGION \
  --query 'AuthenticationResult.AccessToken' \
  --output text)

echo "Token obtained (${#TOKEN} chars)"
```

### 4b. Inspect the token (optional but educational)

```bash
echo "$TOKEN" | cut -d '.' -f2 | tr '_-' '/+' | \
  awk '{l=4-length($0)%4; if(l<4) printf "%s",$0; for(i=0;i<l;i++) printf "="; print ""}' | \
  base64 -d | jq .
```

You should see claims including `sub`, `iss`, `client_id`, `username`, `exp`, and `scope`.

### 4c. Invoke the agent

**Using curl:**

```bash
ESCAPED_ARN=$(python3 -c "import urllib.parse; print(urllib.parse.quote('$AGENT_RUNTIME_ARN', safe=''))")
ENDPOINT="https://bedrock-agentcore.${REGION}.amazonaws.com"

curl -s -X POST \
  "${ENDPOINT}/runtimes/${ESCAPED_ARN}/invocations?qualifier=DEFAULT" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: training-session-001" \
  -d '{"prompt": "Who am I?"}' | jq .
```

**Using the starter toolkit:**

```bash
agentcore invoke '{"prompt": "Who am I?"}' --bearer-token "$TOKEN"
```

**Expected output (structure):**

```json
{
  "greeting": "Hello, traininguser! Your identity has been verified.",
  "user_sub": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "issuer": "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_XXXXXXXXX",
  "token_use": "access",
  "scopes": ["aws.cognito.signin.user.admin"],
  "prompt_echo": "Who am I?"
}
```

---

## Step 5: Verify Auth Enforcement (5 min)

Confirm that the JWT authorizer rejects unauthorized requests:

### 5a. Request with no token

```bash
curl -s -X POST \
  "${ENDPOINT}/runtimes/${ESCAPED_ARN}/invocations?qualifier=DEFAULT" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Can I get in without a token?"}' | jq .
```

Expected: `401 Unauthorized` with a `WWW-Authenticate` header.

### 5b. Request with an invalid token

```bash
curl -s -X POST \
  "${ENDPOINT}/runtimes/${ESCAPED_ARN}/invocations?qualifier=DEFAULT" \
  -H "Authorization: Bearer this-is-not-a-real-token" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Can I get in with a fake token?"}' | jq .
```

Expected: `401 Unauthorized`.

### 5c. Request with an expired token

Wait for the token to expire (default: 60 minutes) or set a shorter expiration on
the Cognito app client. Then retry the invocation.

Expected: `401 Unauthorized`.

---

## Step 6: Clean Up (5 min)

```bash
# Delete the agent runtime
aws bedrock-agentcore-control delete-agent-runtime \
  --agent-runtime-id "<agent-runtime-id>" \
  --region $REGION

# Delete the Cognito resources
aws cognito-idp delete-user-pool-client \
  --user-pool-id $POOL_ID \
  --client-id $CLIENT_ID \
  --region $REGION

aws cognito-idp delete-user-pool \
  --user-pool-id $POOL_ID \
  --region $REGION

echo "Cleanup complete."
```

---

## Deliverables

When you have completed this assignment, you should be able to confirm:

- [ ] Cognito user pool created and discovery URL returning valid OIDC metadata
- [ ] Agent deployed with `customJWTAuthorizer` configuration
- [ ] Successful invocation using a valid Cognito Bearer token
- [ ] Agent response includes the authenticated user's `sub`, `username`, and `issuer`
- [ ] Requests without a token or with an invalid token are rejected with 401

---

## Stretch Goals (Optional)

1. **Add scope validation:** Modify the authorizer config to require a specific scope
   (e.g., `"allowedScopes": ["openid"]`). Update the Cognito client to include
   custom scopes via a resource server and verify that tokens without the required
   scope are rejected.

2. **Try a different IdP:** Replace Cognito with Auth0 or Okta. Create a free-tier
   account, configure an application, and update the `discoveryUrl` and
   `allowedClients` accordingly. Verify that the same agent code works without
   modification.

3. **Add outbound OAuth:** Extend the agent to call an external API (e.g., Google
   Drive) using `@requires_access_token`. Combine inbound Cognito auth with
   outbound Google OAuth in a single agent.
