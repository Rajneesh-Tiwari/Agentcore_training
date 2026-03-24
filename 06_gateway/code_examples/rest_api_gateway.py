"""
Module 06 — Code Example: Register a REST API as a Gateway Target

This example demonstrates how to:
1. Create a Gateway resource.
2. Register a REST API (with an OpenAPI spec) as a Gateway Target.
3. Synchronize the targets so Gateway builds MCP tool descriptors.
4. Search the tool catalog to verify the tools were indexed.
5. Invoke the Gateway from an agent via MCP to call the REST API.

Prerequisites:
  - boto3 installed:  pip install boto3
  - AWS credentials configured with permissions for bedrock-agentcore-gateway
  - An OpenAPI 3.0 spec file uploaded to S3 (or provided inline)
  - The REST API must be reachable from AWS (public endpoint or VPC-connected)
"""

import json
import time
import boto3

# ---------------------------------------------------------------------------
# Configuration — replace these with your actual values
# ---------------------------------------------------------------------------
REGION = "us-east-1"
GATEWAY_NAME = "customer-service-gateway"
GATEWAY_DESCRIPTION = "Central gateway for customer-service agent tools"

TARGET_NAME = "order-management-api"
TARGET_DESCRIPTION = (
    "REST API for managing customer orders: lookup, create returns, "
    "check inventory, and track shipments."
)

# Option A: S3 URI pointing to your OpenAPI 3.0 JSON spec
OPENAPI_SPEC_S3_URI = "s3://my-tool-specs-bucket/order-api-openapi.json"

# Option B: Inline OpenAPI spec (uncomment and use instead of S3 URI)
# OPENAPI_SPEC_INLINE = json.dumps({
#     "openapi": "3.0.0",
#     "info": {"title": "Order Management API", "version": "1.0.0"},
#     "servers": [{"url": "https://api.example.com/v1"}],
#     "paths": {
#         "/orders/{orderId}": {
#             "get": {
#                 "operationId": "getOrderById",
#                 "summary": "Retrieve a specific order by its ID",
#                 "parameters": [
#                     {
#                         "name": "orderId",
#                         "in": "path",
#                         "required": True,
#                         "schema": {"type": "string"},
#                         "description": "The unique order identifier"
#                     }
#                 ],
#                 "responses": {
#                     "200": {
#                         "description": "Order details",
#                         "content": {
#                             "application/json": {
#                                 "schema": {
#                                     "type": "object",
#                                     "properties": {
#                                         "orderId": {"type": "string"},
#                                         "status": {"type": "string"},
#                                         "total": {"type": "number"},
#                                         "items": {
#                                             "type": "array",
#                                             "items": {
#                                                 "type": "object",
#                                                 "properties": {
#                                                     "sku": {"type": "string"},
#                                                     "quantity": {"type": "integer"},
#                                                     "price": {"type": "number"}
#                                                 }
#                                             }
#                                         }
#                                     }
#                                 }
#                             }
#                         }
#                     }
#                 }
#             }
#         },
#         "/orders/{orderId}/return": {
#             "post": {
#                 "operationId": "createReturn",
#                 "summary": "Initiate a return for an order",
#                 "parameters": [
#                     {
#                         "name": "orderId",
#                         "in": "path",
#                         "required": True,
#                         "schema": {"type": "string"}
#                     }
#                 ],
#                 "requestBody": {
#                     "required": True,
#                     "content": {
#                         "application/json": {
#                             "schema": {
#                                 "type": "object",
#                                 "properties": {
#                                     "reason": {"type": "string"},
#                                     "itemSkus": {
#                                         "type": "array",
#                                         "items": {"type": "string"}
#                                     }
#                                 },
#                                 "required": ["reason", "itemSkus"]
#                             }
#                         }
#                     }
#                 },
#                 "responses": {
#                     "201": {"description": "Return initiated successfully"}
#                 }
#             }
#         }
#     }
# })

REST_API_ENDPOINT = "https://api.example.com/v1"

# OAuth credentials for outbound auth to the REST API
OAUTH_TOKEN_URL = "https://auth.example.com/oauth/token"
OAUTH_CLIENT_ID = "agent-client-id"
OAUTH_CLIENT_SECRET_ARN = (
    "arn:aws:secretsmanager:us-east-1:123456789012:secret:order-api-client-secret"
)
OAUTH_SCOPES = ["orders:read", "orders:write"]


# ---------------------------------------------------------------------------
# Step 1: Create the Gateway
# ---------------------------------------------------------------------------
def create_gateway(client):
    """Create a new Gateway resource."""
    print("[1/5] Creating Gateway...")
    response = client.create_gateway(
        name=GATEWAY_NAME,
        description=GATEWAY_DESCRIPTION,
        protocolType="MCP",
    )
    gateway_id = response["gatewayId"]
    print(f"       Gateway created: {gateway_id}")
    print(f"       Status: {response['status']}")
    return gateway_id


# ---------------------------------------------------------------------------
# Step 2: Register the REST API as a Gateway Target
# ---------------------------------------------------------------------------
def create_rest_api_target(client, gateway_id):
    """Register a REST API target using its OpenAPI spec."""
    print("[2/5] Creating REST API Gateway Target...")
    response = client.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name=TARGET_NAME,
        description=TARGET_DESCRIPTION,
        targetConfiguration={
            "openApi": {
                "openApiSchema": {
                    # Use S3 URI for the spec:
                    "s3Uri": OPENAPI_SPEC_S3_URI
                    # Or use inline spec:
                    # "inlineSchema": OPENAPI_SPEC_INLINE
                },
                "endpointUrl": REST_API_ENDPOINT,
            }
        },
        credentialProviderConfigurations=[
            {
                "credentialProviderType": "OAUTH",
                "oauthCredentialProvider": {
                    "tokenUrl": OAUTH_TOKEN_URL,
                    "clientId": OAUTH_CLIENT_ID,
                    "clientSecretArn": OAUTH_CLIENT_SECRET_ARN,
                    "scopes": OAUTH_SCOPES,
                },
            }
        ],
    )
    target_id = response["targetId"]
    print(f"       Target created: {target_id}")
    return target_id


# ---------------------------------------------------------------------------
# Step 3: Synchronize Gateway Targets
# ---------------------------------------------------------------------------
def synchronize_targets(client, gateway_id):
    """
    Trigger synchronization so Gateway parses all target schemas,
    generates MCP tool descriptors, and indexes them for search.
    """
    print("[3/5] Synchronizing Gateway Targets...")
    client.synchronize_gateway_targets(gatewayIdentifier=gateway_id)

    # Poll until synchronization is complete
    while True:
        response = client.get_gateway(gatewayIdentifier=gateway_id)
        status = response["status"]
        print(f"       Synchronization status: {status}")
        if status == "ACTIVE":
            print("       Synchronization complete.")
            break
        elif status == "FAILED":
            raise RuntimeError(
                f"Synchronization failed: {response.get('failureReason', 'unknown')}"
            )
        time.sleep(5)


# ---------------------------------------------------------------------------
# Step 4: Search the Tool Catalog
# ---------------------------------------------------------------------------
def search_tools(client, gateway_id):
    """Verify tools were indexed by performing a semantic search."""
    print("[4/5] Searching tool catalog...")
    results = client.search_tools(
        gatewayIdentifier=gateway_id,
        query="look up customer order and process a return",
        maxResults=10,
    )
    print(f"       Found {len(results['tools'])} tools:")
    for tool in results["tools"]:
        print(f"         - {tool['name']}: {tool['description']}")
    return results["tools"]


# ---------------------------------------------------------------------------
# Step 5: Use the Gateway from an Agent (via MCP)
# ---------------------------------------------------------------------------
def invoke_from_agent(gateway_id):
    """
    Demonstrate how an agent framework connects to Gateway via MCP.

    This uses the Strands Agents SDK as an example, but any MCP-compatible
    framework (LangGraph, CrewAI, LlamaIndex) can connect the same way.
    """
    print("[5/5] Invoking Gateway tools from an agent...")

    # NOTE: This section requires the strands-agents SDK:
    #   pip install strands-agents strands-agents-tools-mcp
    try:
        from strands import Agent
        from strands.tools.mcp import MCPClient
        from mcp.client.streamable_http import StreamableHttpTransport

        gateway_endpoint = (
            f"https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
            f"/gateways/{gateway_id}/mcp"
        )

        # Create an MCP transport pointing at the Gateway endpoint
        # SigV4 auth is handled automatically if using AWS credentials
        transport = StreamableHttpTransport(url=gateway_endpoint)
        mcp_client = MCPClient(transport)

        with mcp_client:
            # Create an agent with all tools from the Gateway
            agent = Agent(tools=[mcp_client])

            # The agent can now use any tool registered in the Gateway
            response = agent(
                "Look up order ORD-2025-78432 and tell me its current status. "
                "If it has been delivered, check if it is eligible for a return."
            )
            print(f"       Agent response: {response}")

    except ImportError:
        print(
            "       [Skipped] strands-agents SDK not installed.\n"
            "       Install with: pip install strands-agents strands-agents-tools-mcp\n"
            "       The Gateway endpoint for MCP access would be:\n"
            f"       https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
            f"/gateways/{gateway_id}/mcp"
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    """End-to-end: create Gateway, register REST API, sync, search, invoke."""
    client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    # Create resources
    gateway_id = create_gateway(client)
    create_rest_api_target(client, gateway_id)

    # Synchronize and verify
    synchronize_targets(client, gateway_id)
    search_tools(client, gateway_id)

    # Use from an agent
    invoke_from_agent(gateway_id)

    print("\nDone! Gateway is active and serving tools via MCP.")
    print(f"Gateway ID: {gateway_id}")
    print(
        f"MCP Endpoint: https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
        f"/gateways/{gateway_id}/mcp"
    )


# ---------------------------------------------------------------------------
# Cleanup helper (call manually when you want to tear down resources)
# ---------------------------------------------------------------------------
def cleanup(gateway_id, target_id=None):
    """Delete the Gateway Target and Gateway."""
    client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    if target_id:
        print(f"Deleting target {target_id}...")
        client.delete_gateway_target(
            gatewayIdentifier=gateway_id,
            targetIdentifier=target_id,
        )

    print(f"Deleting gateway {gateway_id}...")
    client.delete_gateway(gatewayIdentifier=gateway_id)
    print("Cleanup complete.")


if __name__ == "__main__":
    main()
