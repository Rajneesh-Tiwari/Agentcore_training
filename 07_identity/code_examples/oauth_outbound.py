"""
Module 07 -- Code Example: Outbound OAuth Authentication
=========================================================

This example demonstrates how an AgentCore agent authenticates to external
APIs using outbound OAuth credential providers. It covers:

  1. Creating an OAuth 2.0 credential provider (Google example).
  2. Using the @requires_access_token decorator for user-delegated (3LO) access.
  3. Using @requires_api_key for API-key-based outbound auth.
  4. Manual token retrieval via the IdentityClient SDK.
  5. Creating a credential provider for a custom OAuth 2.0 service.

Prerequisites:
  pip install bedrock-agentcore boto3 strands-agents requests aiohttp

Environment variables:
  AWS_REGION                  -- AWS region (default: us-east-1)
  GOOGLE_CLIENT_ID            -- Google OAuth client ID
  GOOGLE_CLIENT_SECRET        -- Google OAuth client secret
  CUSTOM_OAUTH_DISCOVERY_URL  -- OIDC discovery URL for custom provider
  CUSTOM_OAUTH_CLIENT_ID      -- Client ID for custom provider
  CUSTOM_OAUTH_CLIENT_SECRET  -- Client secret for custom provider
"""

import asyncio
import json
import os
from typing import Any

import boto3
import requests


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = os.environ.get("AWS_REGION", "us-east-1")


# ===========================================================================
# Part 1: Create an OAuth 2.0 Credential Provider
# ===========================================================================

def create_google_credential_provider(
    provider_name: str = "google-drive-provider",
    client_id: str | None = None,
    client_secret: str | None = None,
) -> dict:
    """Register a Google OAuth 2.0 credential provider with AgentCore Identity.

    AgentCore comes with a pre-built Google provider that has authorization
    endpoints pre-configured. You only need to supply your OAuth client
    credentials from the Google Cloud Console.

    After creation, you must register the returned callback URL in your Google
    Cloud Console under "Authorized redirect URIs".
    """
    client_id = client_id or os.environ["GOOGLE_CLIENT_ID"]
    client_secret = client_secret or os.environ["GOOGLE_CLIENT_SECRET"]

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    response = client.create_oauth2_credential_provider(
        name=provider_name,
        credentialProviderVendor="GoogleOauth2",
        oauth2ProviderConfigInput={
            "googleOauth2ProviderConfig": {
                "clientId": client_id,
                "clientSecret": client_secret,
            }
        },
    )

    callback_url = response.get("callbackUrl", "N/A")
    print(f"[+] Created Google credential provider: {provider_name}")
    print(f"    Callback URL: {callback_url}")
    print()
    print("    ACTION REQUIRED: Add this callback URL to your Google Cloud Console")
    print("    under APIs & Services > Credentials > OAuth 2.0 Client IDs")
    print("    > Authorized redirect URIs.")
    return response


def create_custom_credential_provider(
    provider_name: str = "custom-oauth-provider",
    discovery_url: str | None = None,
    client_id: str | None = None,
    client_secret: str | None = None,
) -> dict:
    """Register a custom OAuth 2.0 credential provider.

    Use this for any OAuth 2.0-compatible service that is not covered by the
    pre-built providers (Google, GitHub, Slack, Salesforce, Atlassian,
    Microsoft, LinkedIn).
    """
    discovery_url = discovery_url or os.environ["CUSTOM_OAUTH_DISCOVERY_URL"]
    client_id = client_id or os.environ["CUSTOM_OAUTH_CLIENT_ID"]
    client_secret = client_secret or os.environ["CUSTOM_OAUTH_CLIENT_SECRET"]

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    response = client.create_oauth2_credential_provider(
        name=provider_name,
        credentialProviderVendor="CustomOauth2",
        oauth2ProviderConfigInput={
            "customOauth2ProviderConfig": {
                "oauthDiscovery": {
                    "discoveryUrl": discovery_url,
                },
                "clientId": client_id,
                "clientSecret": client_secret,
            }
        },
    )

    callback_url = response.get("callbackUrl", "N/A")
    print(f"[+] Created custom credential provider: {provider_name}")
    print(f"    Callback URL: {callback_url}")
    return response


def create_github_credential_provider(
    provider_name: str = "github-provider",
    client_id: str | None = None,
    client_secret: str | None = None,
) -> dict:
    """Register a GitHub OAuth 2.0 credential provider.

    Create a GitHub OAuth App at:
    https://github.com/settings/developers
    """
    client_id = client_id or os.environ["GITHUB_CLIENT_ID"]
    client_secret = client_secret or os.environ["GITHUB_CLIENT_SECRET"]

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    response = client.create_oauth2_credential_provider(
        name=provider_name,
        credentialProviderVendor="GithubOauth2",
        oauth2ProviderConfigInput={
            "githubOauth2ProviderConfig": {
                "clientId": client_id,
                "clientSecret": client_secret,
            }
        },
    )

    callback_url = response.get("callbackUrl", "N/A")
    print(f"[+] Created GitHub credential provider: {provider_name}")
    print(f"    Callback URL: {callback_url}")
    print("    ACTION REQUIRED: Set this as the Authorization callback URL")
    print("    in your GitHub OAuth App settings.")
    return response


# ===========================================================================
# Part 2: Agent Code -- User-Delegated Outbound Auth (3LO)
# ===========================================================================

# The following functions run INSIDE the agent container.
# They use the @requires_access_token decorator, which:
#   - Checks the Token Vault for a valid token
#   - Refreshes expired tokens automatically
#   - Initiates the OAuth consent flow if no token exists
#   - Injects the token as the `access_token` keyword argument

from bedrock_agentcore.identity.auth import requires_access_token, requires_api_key


@requires_access_token(
    provider_name="google-drive-provider",
    scopes=["https://www.googleapis.com/auth/drive.metadata.readonly"],
    auth_flow="USER_FEDERATION",  # 3-legged OAuth (user-delegated)
    on_auth_url=lambda url: print(
        f"\n[AUTH] Please open this URL in your browser to grant access:\n{url}\n"
    ),
    force_authentication=False,  # Reuse cached token if valid
)
async def list_google_drive_files(*, access_token: str) -> dict[str, Any]:
    """List files from the authenticated user's Google Drive.

    The access_token parameter is injected automatically by the decorator.
    You never need to manage token retrieval or refresh yourself.
    """
    print(f"[+] Calling Google Drive API (token length: {len(access_token)})")

    response = requests.get(
        "https://www.googleapis.com/drive/v3/files",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"pageSize": 10, "fields": "files(id, name, mimeType)"},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    files = data.get("files", [])
    print(f"[+] Found {len(files)} files:")
    for f in files:
        print(f"    - {f['name']} ({f['mimeType']})")
    return data


@requires_access_token(
    provider_name="github-provider",
    scopes=["repo", "read:user"],
    auth_flow="USER_FEDERATION",
    on_auth_url=lambda url: print(
        f"\n[AUTH] Please open this URL to authorize GitHub access:\n{url}\n"
    ),
)
async def list_github_repos(*, access_token: str) -> list[dict]:
    """List the authenticated user's GitHub repositories.

    Demonstrates outbound OAuth to GitHub using the pre-built provider.
    """
    print(f"[+] Calling GitHub API (token length: {len(access_token)})")

    response = requests.get(
        "https://api.github.com/user/repos",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
        },
        params={"sort": "updated", "per_page": 10},
        timeout=30,
    )
    response.raise_for_status()
    repos = response.json()

    print(f"[+] Found {len(repos)} repositories:")
    for repo in repos:
        print(f"    - {repo['full_name']} ({'private' if repo['private'] else 'public'})")
    return repos


# ===========================================================================
# Part 3: Agent Code -- API Key Outbound Auth
# ===========================================================================

@requires_api_key(
    provider_name="stripe-api-key",
    on_auth_url=lambda url: print(f"[AUTH] Authorization URL: {url}"),
)
async def list_stripe_customers(*, api_key: str) -> dict:
    """List customers from Stripe using an API key.

    The api_key is stored in AWS Secrets Manager and injected by
    the @requires_api_key decorator. The agent code never sees
    the raw secret value until runtime.
    """
    print(f"[+] Calling Stripe API (key length: {len(api_key)})")

    response = requests.get(
        "https://api.stripe.com/v1/customers",
        headers={"Authorization": f"Bearer {api_key}"},
        params={"limit": 5},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    customers = data.get("data", [])
    print(f"[+] Found {len(customers)} customers")
    return data


# ===========================================================================
# Part 4: Manual Token Retrieval via IdentityClient
# ===========================================================================

def manual_token_retrieval_example():
    """Demonstrate manual Workload Access Token retrieval.

    In most cases you should prefer the @requires_access_token decorator.
    Manual retrieval is useful when you need lower-level control, such as
    when integrating with a framework that does not support decorators.
    """
    from bedrock_agentcore.services.identity import IdentityClient

    identity_client = IdentityClient(REGION)

    # --- Pattern 1: JWT-based (recommended) ---------------------------------
    # Use when the calling user's JWT is available (e.g., from inbound auth).
    user_jwt = "<user-jwt-from-inbound-auth>"
    workload_access_token = identity_client.get_workload_access_token(
        workload_name="my-agent",
        user_token=user_jwt,
    )
    print(f"[+] WAT (JWT-based): {workload_access_token[:40]}...")

    # --- Pattern 2: User-ID-based -------------------------------------------
    # Use when no JWT is available (e.g., agent triggered by a cron job with
    # a known user context).
    workload_access_token = identity_client.get_workload_access_token(
        workload_name="my-agent",
        user_id="cognito+user123",
    )
    print(f"[+] WAT (user-ID-based): {workload_access_token[:40]}...")


# ===========================================================================
# Part 5: Full Agent -- Combining Inbound + Outbound Auth
# ===========================================================================

FULL_AGENT_EXAMPLE = """
# --- Full agent combining inbound JWT auth with outbound OAuth --------------
# Deploy with:
#   agentcore configure -e agent.py \\
#     --authorizer-config '{"customJWTAuthorizer":{
#         "discoveryUrl":"<cognito-discovery-url>",
#         "allowedClients":["<client-id>"]}}' \\
#     --request-header-allowlist "Authorization"
#   agentcore launch

import asyncio
import json
import jwt
import requests

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from bedrock_agentcore.identity.auth import requires_access_token

app = BedrockAgentCoreApp()


@requires_access_token(
    provider_name="google-drive-provider",
    scopes=["https://www.googleapis.com/auth/drive.metadata.readonly"],
    auth_flow="USER_FEDERATION",
    on_auth_url=lambda url: print(f"Auth URL: {url}"),
)
async def fetch_drive_files(*, access_token: str):
    \\"\\"\\"Fetch Google Drive files using the delegated user's token.\\"\\"\\"
    resp = requests.get(
        "https://www.googleapis.com/drive/v3/files",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"pageSize": 5, "fields": "files(id,name)"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("files", [])


@app.entrypoint
async def invoke(payload, context):
    \\"\\"\\"
    Agent entry point.
    - Inbound auth: Cognito JWT (validated by AgentCore Runtime)
    - Outbound auth: Google Drive via @requires_access_token
    \\"\\"\\"
    # Read inbound JWT claims (already validated by the Runtime)
    auth_header = context.request_headers.get("Authorization", "")
    token = auth_header.removeprefix("Bearer ")
    claims = jwt.decode(token, options={"verify_signature": False})
    user = claims.get("sub", "unknown")

    app.logger.info("Authenticated user: %s", user)

    # Call external API with outbound OAuth
    files = await fetch_drive_files()

    yield {
        "user": user,
        "drive_files": files,
        "file_count": len(files),
    }


if __name__ == "__main__":
    app.run()
"""


# ===========================================================================
# Main -- Run individual examples
# ===========================================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="AgentCore Outbound OAuth Demo"
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser(
        "create-google-provider",
        help="Create a Google OAuth 2.0 credential provider",
    )
    sub.add_parser(
        "create-github-provider",
        help="Create a GitHub OAuth 2.0 credential provider",
    )
    sub.add_parser(
        "create-custom-provider",
        help="Create a custom OAuth 2.0 credential provider",
    )
    sub.add_parser(
        "list-drive-files",
        help="List Google Drive files (runs inside agent context)",
    )
    sub.add_parser(
        "list-github-repos",
        help="List GitHub repos (runs inside agent context)",
    )
    sub.add_parser(
        "manual-token",
        help="Demonstrate manual Workload Access Token retrieval",
    )
    sub.add_parser(
        "show-full-agent",
        help="Print a full agent example combining inbound + outbound auth",
    )

    args = parser.parse_args()

    if args.command == "create-google-provider":
        create_google_credential_provider()
    elif args.command == "create-github-provider":
        create_github_credential_provider()
    elif args.command == "create-custom-provider":
        create_custom_credential_provider()
    elif args.command == "list-drive-files":
        asyncio.run(list_google_drive_files(access_token=""))
    elif args.command == "list-github-repos":
        asyncio.run(list_github_repos(access_token=""))
    elif args.command == "manual-token":
        manual_token_retrieval_example()
    elif args.command == "show-full-agent":
        print(FULL_AGENT_EXAMPLE)
    else:
        parser.print_help()
