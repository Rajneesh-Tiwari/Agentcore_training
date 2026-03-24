"""
Module 07 -- Code Example: Cognito Inbound Authentication
==========================================================

This example demonstrates how to:
  1. Create an Amazon Cognito user pool and app client (setup helper).
  2. Deploy an AgentCore Runtime with a Custom JWT Authorizer pointing to Cognito.
  3. Obtain a Cognito JWT and invoke the agent with Bearer-token authentication.
  4. Read and decode the propagated JWT inside the agent code.

Prerequisites:
  pip install bedrock-agentcore boto3 strands-agents pyjwt requests

Environment variables:
  AWS_REGION           -- AWS region (default: us-east-1)
  COGNITO_POOL_ID      -- (set after running create_cognito_resources)
  COGNITO_CLIENT_ID    -- (set after running create_cognito_resources)
  COGNITO_USERNAME     -- test username
  COGNITO_PASSWORD     -- test password
  AGENT_RUNTIME_ARN    -- ARN of the deployed agent runtime
  EXECUTION_ROLE_ARN   -- IAM role ARN for the agent runtime
  CONTAINER_URI        -- ECR image URI for the agent container
"""

import json
import os
import urllib.parse

import boto3
import jwt  # PyJWT
import requests


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = os.environ.get("AWS_REGION", "us-east-1")


# ===========================================================================
# Part 1: Cognito User Pool Setup (run once)
# ===========================================================================
def create_cognito_resources(
    pool_name: str = "AgentCoreTrainingPool",
    client_name: str = "AgentCoreTrainingClient",
    username: str = "testuser",
    password: str = "TrainingP@ss2025!",
) -> dict:
    """Create a Cognito user pool, app client, and test user.

    Returns a dict with pool_id, client_id, discovery_url, username, and
    password so downstream steps can configure the agent runtime.
    """
    cognito = boto3.client("cognito-idp", region_name=REGION)

    # --- Create user pool ---------------------------------------------------
    pool_resp = cognito.create_user_pool(
        PoolName=pool_name,
        Policies={
            "PasswordPolicy": {
                "MinimumLength": 8,
                "RequireUppercase": True,
                "RequireLowercase": True,
                "RequireNumbers": True,
                "RequireSymbols": True,
            }
        },
        AutoVerifiedAttributes=["email"],
    )
    pool_id = pool_resp["UserPool"]["Id"]
    print(f"[+] Created user pool: {pool_id}")

    # --- Create app client (no secret -- suitable for public clients) -------
    client_resp = cognito.create_user_pool_client(
        UserPoolId=pool_id,
        ClientName=client_name,
        GenerateSecret=False,
        ExplicitAuthFlows=[
            "ALLOW_USER_PASSWORD_AUTH",
            "ALLOW_REFRESH_TOKEN_AUTH",
        ],
    )
    client_id = client_resp["UserPoolClient"]["ClientId"]
    print(f"[+] Created app client: {client_id}")

    # --- Create test user with permanent password ---------------------------
    cognito.admin_create_user(
        UserPoolId=pool_id,
        Username=username,
        MessageAction="SUPPRESS",  # Do not send welcome email
    )
    cognito.admin_set_user_password(
        UserPoolId=pool_id,
        Username=username,
        Password=password,
        Permanent=True,
    )
    print(f"[+] Created test user: {username}")

    discovery_url = (
        f"https://cognito-idp.{REGION}.amazonaws.com/{pool_id}"
        f"/.well-known/openid-configuration"
    )

    result = {
        "pool_id": pool_id,
        "client_id": client_id,
        "discovery_url": discovery_url,
        "username": username,
        "password": password,
    }
    print(f"\n[*] Cognito setup complete. Export these values:")
    print(f'    export COGNITO_POOL_ID="{pool_id}"')
    print(f'    export COGNITO_CLIENT_ID="{client_id}"')
    print(f'    export COGNITO_USERNAME="{username}"')
    print(f'    export COGNITO_PASSWORD="{password}"')
    return result


# ===========================================================================
# Part 2: Deploy Agent Runtime with JWT Authorizer
# ===========================================================================
def deploy_agent_with_jwt_auth(
    agent_name: str = "cognito-auth-agent",
    container_uri: str | None = None,
    execution_role_arn: str | None = None,
    discovery_url: str | None = None,
    allowed_client_ids: list[str] | None = None,
) -> dict:
    """Create an AgentCore Runtime with a Cognito-backed JWT authorizer.

    This is the Python-SDK equivalent of:
        agentcore configure ... --authorizer-config '{"customJWTAuthorizer": {...}}'
        agentcore launch
    """
    container_uri = container_uri or os.environ["CONTAINER_URI"]
    execution_role_arn = execution_role_arn or os.environ["EXECUTION_ROLE_ARN"]
    pool_id = os.environ.get("COGNITO_POOL_ID", "")
    discovery_url = discovery_url or (
        f"https://cognito-idp.{REGION}.amazonaws.com/{pool_id}"
        f"/.well-known/openid-configuration"
    )
    allowed_client_ids = allowed_client_ids or [os.environ["COGNITO_CLIENT_ID"]]

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    response = client.create_agent_runtime(
        agentRuntimeName=agent_name,
        agentRuntimeArtifact={
            "containerConfiguration": {
                "containerUri": container_uri,
            }
        },
        # --- JWT Authorizer configuration -----------------------------------
        authorizerConfiguration={
            "customJWTAuthorizer": {
                "discoveryUrl": discovery_url,
                "allowedClients": allowed_client_ids,
                # Optional: restrict by audience or scopes
                # "allowedAudience": ["https://my-api.example.com"],
                # "allowedScopes": ["openid", "profile"],
            }
        },
        networkConfiguration={"networkMode": "PUBLIC"},
        roleArn=execution_role_arn,
        lifecycleConfiguration={
            "idleRuntimeSessionTimeout": 300,   # 5 minutes
            "maxLifetime": 1800,                # 30 minutes
        },
    )
    agent_arn = response["agentRuntimeArn"]
    print(f"[+] Agent runtime created: {agent_arn}")
    print(f'    export AGENT_RUNTIME_ARN="{agent_arn}"')
    return response


# ===========================================================================
# Part 3: Obtain a Cognito Bearer Token
# ===========================================================================
def get_cognito_token(
    client_id: str | None = None,
    username: str | None = None,
    password: str | None = None,
) -> str:
    """Authenticate against Cognito and return an access token (JWT).

    Uses the USER_PASSWORD_AUTH flow for simplicity in training scenarios.
    In production, prefer the Authorization Code flow with PKCE.
    """
    cognito = boto3.client("cognito-idp", region_name=REGION)
    client_id = client_id or os.environ["COGNITO_CLIENT_ID"]
    username = username or os.environ["COGNITO_USERNAME"]
    password = password or os.environ["COGNITO_PASSWORD"]

    auth_resp = cognito.initiate_auth(
        ClientId=client_id,
        AuthFlow="USER_PASSWORD_AUTH",
        AuthParameters={
            "USERNAME": username,
            "PASSWORD": password,
        },
    )
    access_token = auth_resp["AuthenticationResult"]["AccessToken"]
    print(f"[+] Obtained Cognito access token ({len(access_token)} chars)")

    # Decode (without signature verification) to inspect claims
    claims = jwt.decode(access_token, options={"verify_signature": False})
    print(f"    iss: {claims.get('iss')}")
    print(f"    sub: {claims.get('sub')}")
    print(f"    client_id: {claims.get('client_id')}")
    print(f"    exp: {claims.get('exp')}")
    return access_token


# ===========================================================================
# Part 4: Invoke the Agent with Bearer Token
# ===========================================================================
def invoke_agent_with_bearer_token(
    agent_arn: str | None = None,
    bearer_token: str | None = None,
    prompt: str = "Hello! What is 2 + 2?",
    session_id: str = "training-session-001",
) -> dict:
    """Send a request to the agent runtime using JWT Bearer authentication.

    This bypasses IAM SigV4 and instead presents the Cognito JWT in the
    Authorization header.
    """
    agent_arn = agent_arn or os.environ["AGENT_RUNTIME_ARN"]
    bearer_token = bearer_token or get_cognito_token()

    escaped_arn = urllib.parse.quote(agent_arn, safe="")
    endpoint = f"https://bedrock-agentcore.{REGION}.amazonaws.com"
    url = f"{endpoint}/runtimes/{escaped_arn}/invocations?qualifier=DEFAULT"

    headers = {
        "Authorization": f"Bearer {bearer_token}",
        "Content-Type": "application/json",
        "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": session_id,
    }
    payload = json.dumps({"prompt": prompt})

    print(f"\n[*] Invoking agent: {agent_arn}")
    print(f"    Prompt: {prompt}")
    resp = requests.post(url, headers=headers, data=payload, timeout=60)

    print(f"    Status: {resp.status_code}")
    if resp.ok:
        result = resp.json()
        print(f"    Response: {json.dumps(result, indent=2)}")
        return result
    else:
        print(f"    Error: {resp.text}")
        return {"error": resp.text, "status_code": resp.status_code}


# ===========================================================================
# Part 5: Agent-Side -- Reading the JWT Inside Agent Code
# ===========================================================================
# The code below runs INSIDE the agent container, not on the client side.
# It shows how to access the propagated JWT from the request headers.
#
# To propagate the Authorization header into the agent, deploy with:
#   --request-header-allowlist "Authorization"

AGENT_CODE_EXAMPLE = """
# --- This runs inside the agent container -----------------------------------
from bedrock_agentcore.runtime import BedrockAgentCoreApp
import jwt
import json

app = BedrockAgentCoreApp()

@app.entrypoint
def invoke(payload, context):
    \\"\\"\\"Main agent entry point. Demonstrates reading the inbound JWT.\\"\\"\\"

    # Extract the Authorization header (requires --request-header-allowlist)
    auth_header = context.request_headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return {"error": "No Bearer token found in Authorization header"}

    token = auth_header.removeprefix("Bearer ")

    # Decode without verification -- AgentCore Runtime already validated it
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.InvalidTokenError as exc:
        app.logger.error("Failed to decode JWT: %s", exc)
        return {"error": str(exc)}

    user_sub = claims.get("sub", "unknown")
    app.logger.info("Request from user: %s", user_sub)

    # Use claims for authorization decisions, memory scoping, etc.
    return {
        "message": f"Hello, user {user_sub}! Your request was authenticated.",
        "claims": claims,
        "prompt_echo": payload.get("prompt", ""),
    }

if __name__ == "__main__":
    app.run()
"""


# ===========================================================================
# Main -- Run the demo end-to-end
# ===========================================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="AgentCore Cognito Inbound Auth Demo"
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("setup-cognito", help="Create Cognito user pool and test user")
    sub.add_parser("deploy-agent", help="Deploy agent runtime with JWT authorizer")
    sub.add_parser("get-token", help="Obtain a Cognito access token")
    sub.add_parser("invoke", help="Invoke the agent with a Bearer token")
    sub.add_parser("show-agent-code", help="Print the agent-side code example")

    args = parser.parse_args()

    if args.command == "setup-cognito":
        create_cognito_resources()
    elif args.command == "deploy-agent":
        deploy_agent_with_jwt_auth()
    elif args.command == "get-token":
        get_cognito_token()
    elif args.command == "invoke":
        invoke_agent_with_bearer_token()
    elif args.command == "show-agent-code":
        print(AGENT_CODE_EXAMPLE)
    else:
        parser.print_help()
