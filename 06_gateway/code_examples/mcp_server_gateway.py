"""
Module 06 — Code Example: Connect an Existing MCP Server Through Gateway

This example demonstrates how to:
1. Register an already-running MCP server as a Gateway Target.
2. Benefit from Gateway's authentication, tool indexing, and composition
   on top of your existing MCP server.
3. Combine an MCP server target with other target types (REST API, Lambda)
   in a single Gateway for unified agent access.
4. Invoke the combined tool catalog from an agent.

Use case:
  You have an internal MCP server that wraps your knowledge base (e.g., a
  RAG pipeline). You want to expose it alongside your REST APIs and Lambda
  tools through a single Gateway endpoint with unified auth and discovery.

Prerequisites:
  - boto3 installed:  pip install boto3
  - AWS credentials configured
  - An MCP server running and reachable from AWS (Streamable HTTP or SSE)
"""

import json
import time
import boto3

# ---------------------------------------------------------------------------
# Configuration — replace with your actual values
# ---------------------------------------------------------------------------
REGION = "us-east-1"

GATEWAY_NAME = "unified-tools-gateway"
GATEWAY_DESCRIPTION = (
    "Unified gateway combining knowledge base (MCP), order API (REST), "
    "and analytics (Lambda) into a single agent endpoint."
)

# Your existing MCP server details
MCP_SERVER_NAME = "knowledge-base-mcp"
MCP_SERVER_DESCRIPTION = (
    "Internal knowledge base MCP server. Provides tools for searching "
    "company documentation, retrieving FAQ answers, and querying the "
    "product catalog. Powered by a RAG pipeline with embeddings."
)
MCP_SERVER_URL = "https://mcp.internal.example.com/sse"

# If your MCP server requires authentication
MCP_SERVER_AUTH_TOKEN_URL = "https://auth.internal.example.com/oauth/token"
MCP_SERVER_CLIENT_ID = "mcp-gateway-client"
MCP_SERVER_CLIENT_SECRET_ARN = (
    "arn:aws:secretsmanager:us-east-1:123456789012:secret:mcp-server-client-secret"
)


# ---------------------------------------------------------------------------
# Step 1: Create the Gateway
# ---------------------------------------------------------------------------
def create_gateway(client):
    """Create a Gateway that will host multiple target types."""
    print("[1/5] Creating Gateway...")
    response = client.create_gateway(
        name=GATEWAY_NAME,
        description=GATEWAY_DESCRIPTION,
        protocolType="MCP",
    )
    gateway_id = response["gatewayId"]
    print(f"       Gateway created: {gateway_id}")
    return gateway_id


# ---------------------------------------------------------------------------
# Step 2: Register the MCP Server as a Gateway Target
# ---------------------------------------------------------------------------
def create_mcp_server_target(client, gateway_id):
    """
    Register an existing MCP server as a Gateway Target.

    Why route through Gateway instead of connecting directly?
    - Unified authentication: Gateway adds IAM/OAuth inbound auth.
    - Tool indexing: The MCP server's tools are indexed for semantic search
      alongside tools from all other targets.
    - Composition: Agents access everything through one endpoint.
    - Policy enforcement: Tool calls pass through the Policy engine.
    - Observability: All calls are logged and metered centrally.
    """
    print("[2/5] Registering MCP server target...")

    response = client.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name=MCP_SERVER_NAME,
        description=MCP_SERVER_DESCRIPTION,
        targetConfiguration={
            "mcpServer": {
                "mcpServerUrl": MCP_SERVER_URL,
                # Transport type: "SSE" or "STREAMABLE_HTTP"
                "transportType": "SSE",
            }
        },
        # Outbound auth to reach the MCP server
        credentialProviderConfigurations=[
            {
                "credentialProviderType": "OAUTH",
                "oauthCredentialProvider": {
                    "tokenUrl": MCP_SERVER_AUTH_TOKEN_URL,
                    "clientId": MCP_SERVER_CLIENT_ID,
                    "clientSecretArn": MCP_SERVER_CLIENT_SECRET_ARN,
                    "scopes": ["mcp:read", "mcp:tools"],
                },
            }
        ],
    )
    target_id = response["targetId"]
    print(f"       MCP server target created: {target_id}")
    return target_id


# ---------------------------------------------------------------------------
# Step 2b (Optional): Register an MCP server WITHOUT outbound auth
# ---------------------------------------------------------------------------
def create_mcp_server_target_no_auth(client, gateway_id):
    """
    If your MCP server is in a VPC and does not require authentication
    (e.g., it is only reachable via VPC endpoint), you can omit the
    credential configuration.
    """
    print("[2b] Registering MCP server (no outbound auth)...")

    response = client.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name="internal-mcp-server",
        description="VPC-internal MCP server with no auth required",
        targetConfiguration={
            "mcpServer": {
                "mcpServerUrl": "http://mcp-server.internal:8080/mcp",
                "transportType": "STREAMABLE_HTTP",
            }
        },
        # No credentialProviderConfigurations needed
    )
    print(f"       Target created: {response['targetId']}")
    return response["targetId"]


# ---------------------------------------------------------------------------
# Step 3: Add additional targets to demonstrate composition
# ---------------------------------------------------------------------------
def add_rest_api_target(client, gateway_id):
    """Register a REST API alongside the MCP server in the same Gateway."""
    print("[3/5] Adding REST API target for composition...")

    response = client.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name="order-api",
        description="REST API for customer order management",
        targetConfiguration={
            "openApi": {
                "openApiSchema": {
                    "s3Uri": "s3://my-specs/order-api-openapi.json"
                },
                "endpointUrl": "https://api.example.com/v1",
            }
        },
        credentialProviderConfigurations=[
            {
                "credentialProviderType": "API_KEY",
                "apiKeyCredentialProvider": {
                    "apiKeySecretArn": (
                        "arn:aws:secretsmanager:us-east-1:123456789012"
                        ":secret:order-api-key"
                    ),
                    "headerName": "X-API-Key",
                },
            }
        ],
    )
    print(f"       REST API target created: {response['targetId']}")
    return response["targetId"]


# ---------------------------------------------------------------------------
# Step 4: Synchronize all targets
# ---------------------------------------------------------------------------
def synchronize_and_wait(client, gateway_id):
    """
    Synchronize all targets. After this completes, the Gateway has:
    - Discovered tools from the MCP server (by calling tools/list)
    - Parsed the OpenAPI spec from the REST API target
    - Indexed all tools from all targets for semantic search
    """
    print("[4/5] Synchronizing all Gateway Targets...")
    client.synchronize_gateway_targets(gatewayIdentifier=gateway_id)

    while True:
        response = client.get_gateway(gatewayIdentifier=gateway_id)
        status = response["status"]
        print(f"       Status: {status}")
        if status == "ACTIVE":
            break
        elif status == "FAILED":
            raise RuntimeError(
                f"Sync failed: {response.get('failureReason', 'unknown')}"
            )
        time.sleep(5)

    # List all tools to see what was discovered
    print("\n       Discovered tools from all targets:")
    results = client.search_tools(
        gatewayIdentifier=gateway_id,
        query="*",  # broad search
        maxResults=50,
    )
    for tool in results["tools"]:
        source = tool.get("targetName", "unknown")
        print(f"         [{source}] {tool['name']}: {tool['description']}")

    print(f"\n       Total tools available: {len(results['tools'])}")


# ---------------------------------------------------------------------------
# Step 5: Use the unified Gateway from an agent
# ---------------------------------------------------------------------------
def invoke_from_agent(gateway_id):
    """
    The agent connects to ONE Gateway endpoint and gets access to tools
    from the MCP server, REST API, and any other registered targets.
    It does not need to know which target backs which tool.
    """
    print("[5/5] Using unified Gateway from an agent...")

    try:
        from strands import Agent
        from strands.tools.mcp import MCPClient
        from mcp.client.streamable_http import StreamableHttpTransport

        gateway_endpoint = (
            f"https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
            f"/gateways/{gateway_id}/mcp"
        )

        transport = StreamableHttpTransport(url=gateway_endpoint)
        mcp_client = MCPClient(transport)

        with mcp_client:
            # List available tools — these come from ALL registered targets
            tools = mcp_client.list_tools()
            print(f"       Agent sees {len(tools)} tools from the Gateway\n")

            agent = Agent(tools=[mcp_client])

            # This query will use tools from BOTH the MCP server (knowledge
            # base search) and the REST API (order lookup):
            response = agent(
                "A customer is asking about the return policy for order "
                "ORD-2025-55123. First, look up the order details. Then "
                "search our knowledge base for the return policy that "
                "applies to this type of product."
            )
            print(f"       Agent response: {response}")

    except ImportError:
        print(
            "       [Skipped] strands-agents SDK not installed.\n"
            "       Install: pip install strands-agents strands-agents-tools-mcp\n"
            "\n"
            "       The agent would connect to a single MCP endpoint:\n"
            f"       https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
            f"/gateways/{gateway_id}/mcp\n"
            "\n"
            "       Through this one endpoint, it accesses tools from:\n"
            "         - knowledge-base-mcp (MCP server): search_docs, get_faq, ...\n"
            "         - order-api (REST API): get_order, create_return, ...\n"
        )


# ---------------------------------------------------------------------------
# Advanced: Dynamic MCP server registration
# ---------------------------------------------------------------------------
def register_mcp_servers_from_config(client, gateway_id, config_path):
    """
    In a real enterprise, you might have many MCP servers.
    This helper reads a JSON config file and registers them all.

    Expected config format:
    [
        {
            "name": "knowledge-base",
            "description": "Company knowledge base search",
            "url": "https://kb-mcp.internal.example.com/sse",
            "auth": {
                "tokenUrl": "https://auth.example.com/token",
                "clientId": "kb-client",
                "secretArn": "arn:aws:secretsmanager:...:kb-secret"
            }
        },
        ...
    ]
    """
    with open(config_path) as f:
        servers = json.load(f)

    target_ids = []
    for server in servers:
        cred_config = []
        if "auth" in server:
            cred_config = [
                {
                    "credentialProviderType": "OAUTH",
                    "oauthCredentialProvider": {
                        "tokenUrl": server["auth"]["tokenUrl"],
                        "clientId": server["auth"]["clientId"],
                        "clientSecretArn": server["auth"]["secretArn"],
                        "scopes": server["auth"].get("scopes", []),
                    },
                }
            ]

        response = client.create_gateway_target(
            gatewayIdentifier=gateway_id,
            name=server["name"],
            description=server["description"],
            targetConfiguration={
                "mcpServer": {
                    "mcpServerUrl": server["url"],
                    "transportType": server.get("transport", "SSE"),
                }
            },
            credentialProviderConfigurations=cred_config,
        )
        target_ids.append(response["targetId"])
        print(f"  Registered MCP server: {server['name']} -> {response['targetId']}")

    # Synchronize after registering all servers
    client.synchronize_gateway_targets(gatewayIdentifier=gateway_id)
    print(f"  Synchronizing {len(target_ids)} MCP server targets...")

    return target_ids


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    """
    End-to-end: register an MCP server and a REST API in a single Gateway,
    then use the unified endpoint from an agent.
    """
    client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    gateway_id = create_gateway(client)
    mcp_target_id = create_mcp_server_target(client, gateway_id)
    rest_target_id = add_rest_api_target(client, gateway_id)
    synchronize_and_wait(client, gateway_id)
    invoke_from_agent(gateway_id)

    print(f"\nDone! Unified Gateway: {gateway_id}")
    print(f"  MCP server target:  {mcp_target_id}")
    print(f"  REST API target:    {rest_target_id}")
    print(
        f"  Endpoint: https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
        f"/gateways/{gateway_id}/mcp"
    )


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------
def cleanup(gateway_id):
    """Delete all targets and the Gateway."""
    client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    # List and delete all targets
    targets = client.list_gateway_targets(gatewayIdentifier=gateway_id)
    for target in targets.get("gatewayTargets", []):
        print(f"Deleting target: {target['name']}...")
        client.delete_gateway_target(
            gatewayIdentifier=gateway_id,
            targetIdentifier=target["targetId"],
        )

    print(f"Deleting gateway: {gateway_id}...")
    client.delete_gateway(gatewayIdentifier=gateway_id)
    print("Cleanup complete.")


if __name__ == "__main__":
    main()
