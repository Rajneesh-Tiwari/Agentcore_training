# Module 06 — Gateway & Tool Connectivity

## Learning Objectives

By the end of this module you will be able to:

1. Explain what Amazon Bedrock AgentCore Gateway is and why it exists.
2. Describe the five Gateway Target types and when to use each.
3. Create a Gateway, register targets, and synchronize tools.
4. Configure inbound and outbound authentication (IAM + OAuth).
5. Use pre-built connectors for SaaS applications.
6. Leverage tool indexing and semantic search for large tool catalogs.
7. Integrate Gateway with AgentCore Policy for deterministic guardrails.

---

## 1. What Is Gateway and Why It Matters

**Amazon Bedrock AgentCore Gateway** is a fully managed service that turns your existing enterprise resources — REST APIs, Amazon API Gateway endpoints, AWS Lambda functions, MCP servers, and Smithy-modeled services — into **Model Context Protocol (MCP)-compatible tools** that any AI agent can discover and invoke through a single secure endpoint.

### The Problem It Solves

Building tool-equipped agents in production requires solving three hard problems simultaneously:

| Problem | Without Gateway | With Gateway |
|---------|----------------|--------------|
| **Protocol translation** | You write custom adapters per API/function | Gateway auto-converts every target to MCP |
| **Authentication** | You manage OAuth tokens, refresh flows, credential storage per tool | Gateway handles inbound auth (who is calling?) and outbound auth (how do we reach the tool?) |
| **Discovery at scale** | Agent prompts grow linearly with tool count, increasing latency and cost | Semantic tool indexing lets agents search thousands of tools at query time |

In short, Gateway eliminates weeks of custom development, infrastructure provisioning, and security implementation that would otherwise be needed to connect agents to enterprise tools.

### Core Capabilities

```
                         +--------------------------+
                         |   AgentCore Gateway      |
  Agent  ---- MCP -----> |                          |
  (any framework)        |  1. Security Guard       |
                         |  2. Protocol Translation |
                         |  3. Tool Composition     |
                         |  4. Credential Exchange  |
                         |  5. Semantic Search      |
                         |  6. Infrastructure Mgmt  |
                         +--------------------------+
                              |        |        |
                         REST API  Lambda   MCP Server  API Gateway
                         (OpenAPI) function  (existing)  (Amazon)
```

1. **Security Guard** — Manages IAM-based inbound authentication and OAuth-based outbound authorization. Ensures only valid users and agents access tools.
2. **Protocol Translation** — Converts agent requests (MCP) into the native protocol of each target (HTTP REST calls, Lambda invocations, etc.). You never manage protocol versions yourself.
3. **Tool Composition** — Combines multiple APIs, functions, and MCP servers into a single MCP endpoint for streamlined agent access.
4. **Secure Credential Exchange** — Handles per-tool credential injection, OAuth token refresh, and secure credential storage for third-party services.
5. **Semantic Tool Selection** — Built-in semantic search across all registered tools. Agents find the right tool by describing what they need, not by name.
6. **Infrastructure Manager** — Fully serverless with automatic scaling, built-in observability, and auditing. Zero infrastructure management overhead.

---

## 2. Gateway Target Types

A **Gateway Target** is a resource you register with Gateway so that it can be exposed as one or more MCP-compatible tools. Gateway supports five target types.

### 2.1 REST API (OpenAPI Schema)

Register any REST API by providing its **OpenAPI 3.0 specification**. Gateway parses the spec and creates one MCP tool per API operation. In the API, this is the `openApiSchema` member of `McpTargetConfiguration`.

| Setting | Description |
|---------|-------------|
| `name` | Logical name for this target |
| `description` | What the API does (used in semantic search) |
| `targetConfiguration.mcp.openApiSchema` | An `ApiSchemaConfiguration` object: inline OpenAPI 3.0 JSON or S3 URI pointing to the spec |
| `credentialProviderConfigurations` | Outbound auth (API key, OAuth client credentials, etc.) |

**Example use case**: Expose a company's internal order-management REST API so an agent can look up orders, create returns, and check inventory.

### 2.2 AWS Lambda

Expose a Lambda function as a tool. Gateway invokes the function on behalf of the agent and translates the request/response. In the API, this is the `lambda` member of `McpTargetConfiguration` (type: `McpLambdaTargetConfiguration`).

| Setting | Description |
|---------|-------------|
| `name` | Logical name |
| `description` | What the function does |
| `targetConfiguration.mcp.lambda` | An `McpLambdaTargetConfiguration` object containing the Lambda ARN and tool schema |
| `credentialProviderConfigurations` | Typically `GATEWAY_IAM_ROLE` so Gateway can invoke the function |

**Example use case**: A sentiment-analysis Lambda that the agent calls when processing customer feedback.

### 2.3 MCP Server

Connect an **already-running MCP server** through Gateway. This is useful when you have existing MCP-based tooling and want to add Gateway's authentication layer, tool indexing, and composition on top. In the API, this is the `mcpServer` member of `McpTargetConfiguration` (type: `McpServerTargetConfiguration`).

| Setting | Description |
|---------|-------------|
| `name` | Logical name |
| `description` | What the MCP server provides |
| `targetConfiguration.mcp.mcpServer` | An `McpServerTargetConfiguration` object containing the MCP server URL and transport type |
| `credentialProviderConfigurations` | Outbound auth for the MCP server if required |

**Example use case**: You already have an MCP server wrapping your internal knowledge base. Register it in Gateway to unify access with other tools.

### 2.4 Smithy Model

Register AWS services or any API defined with an **AWS Smithy model**. Gateway uses the Smithy definition to generate MCP tool descriptors. In the API, this is the `smithyModel` member of `McpTargetConfiguration` (type: `ApiSchemaConfiguration`, same type as `openApiSchema`).

| Setting | Description |
|---------|-------------|
| `name` | Logical name |
| `description` | What the service provides |
| `targetConfiguration.mcp.smithyModel` | An `ApiSchemaConfiguration` object containing the Smithy model definition |
| `credentialProviderConfigurations` | Outbound auth if required |

**Example use case**: Expose an internal Smithy-modeled microservice (e.g., a billing service built with the AWS SDK) as agent tools without writing an OpenAPI spec.

### 2.5 Amazon API Gateway

Register an Amazon API Gateway endpoint as a target. In the API, this is the `apiGateway` member of `McpTargetConfiguration` (type: `ApiGatewayTargetConfiguration`).

| Setting | Description |
|---------|-------------|
| `name` | Logical name |
| `description` | What the API Gateway exposes |
| `targetConfiguration.mcp.apiGateway` | An `ApiGatewayTargetConfiguration` object |
| `credentialProviderConfigurations` | Outbound auth if required |

**Example use case**: Expose an existing Amazon API Gateway REST or HTTP API as agent-callable tools without needing to maintain a separate OpenAPI spec file.

---

## 3. How Gateway Converts Everything to MCP-Compatible Tools

Regardless of the target type, Gateway follows the same conversion pipeline:

```
  Target Registration           Synchronization              Agent Invocation
  ==================           ===============              ================

  You provide:                 Gateway:                     Agent sends MCP
  - Target config              - Parses spec/schema           tool_call request
  - Schema (OpenAPI,           - Creates MCP tool          --> Gateway translates
    Smithy, JSON Schema)         descriptors                   to native protocol
  - Endpoint + auth            - Indexes tools for          <-- Response converted
                                 semantic search               back to MCP result
```

**Key point**: After registration and synchronization, every tool — whether it originated from a REST API, Lambda, MCP server, or Smithy model — is accessible through a **uniform MCP interface**. The agent never needs to know the underlying protocol.

### Tool Descriptor Generation

For each operation/function/tool, Gateway generates an MCP tool descriptor containing:

- **name** — A unique tool name (e.g., `orders_api__get_order_by_id`)
- **description** — Human-readable description (from OpenAPI summary, Lambda description, etc.)
- **inputSchema** — JSON Schema of the tool's input parameters
- **annotations** — Metadata for discovery and policy enforcement

---

## 4. Tool Discovery and Synchronization (SynchronizeGatewayTargets)

### Creating a Gateway

Before registering targets, you create a Gateway resource:

```python
import boto3

client = boto3.client("bedrock-agentcore-gateway")

# Step 1: Create a Gateway
response = client.create_gateway(
    name="my-enterprise-gateway",
    description="Central tool gateway for all customer-service agents",
    protocolType="MCP",
)
gateway_id = response["gatewayId"]
```

### Registering Targets

```python
# Step 2: Create a Gateway Target (REST API example)
client.create_gateway_target(
    gatewayIdentifier=gateway_id,
    name="order-management-api",
    description="REST API for order lookups, returns, and inventory checks",
    targetConfiguration={
        "openApi": {
            "openApiSchema": {
                "s3Uri": "s3://my-bucket/order-api-openapi.json"
            },
            "endpointUrl": "https://api.example.com/v1",
        }
    },
    credentialProviderConfigurations=[
        {
            "credentialProviderType": "OAUTH",
            "oauthCredentialProvider": {
                "tokenUrl": "https://auth.example.com/oauth/token",
                "clientId": "agent-client-id",
                "clientSecretArn": "arn:aws:secretsmanager:us-east-1:123456789012:secret:api-client-secret",
                "scopes": ["orders:read", "orders:write"],
            },
        }
    ],
)
```

### The SynchronizeGatewayTargets API

After creating or updating targets, you call **`SynchronizeGatewayTargets`** to trigger Gateway to:

1. **Parse** all target schemas (OpenAPI specs, Lambda tool schemas, Smithy models).
2. **Generate** MCP tool descriptors for every operation/function discovered.
3. **Index** the tools for semantic search.
4. **Validate** authentication configurations.

```python
# Step 3: Synchronize — Gateway processes all targets and builds the tool catalog
client.synchronize_gateway_targets(
    gatewayIdentifier=gateway_id
)
```

> **Important**: You must call `SynchronizeGatewayTargets` after any change to targets (create, update, or delete). Until synchronization completes, agents will not see the updated tool catalog.

### Checking Synchronization Status

```python
response = client.get_gateway(gatewayIdentifier=gateway_id)
print(response["status"])  # "CREATING" | "ACTIVE" | "UPDATING" | "FAILED"
```

---

## 5. Authentication: Inbound and Outbound

Gateway is the **only fully managed service that handles both ingress (inbound) and egress (outbound) authentication** in a single layer.

### 5.1 Inbound Authentication (Who Is Calling the Gateway?)

Inbound auth verifies the identity of the agent or application calling the Gateway endpoint.

| Method | Description |
|--------|-------------|
| **IAM (SigV4)** | Default. The caller signs requests with AWS credentials. Use IAM policies to control which principals can invoke which Gateway. |
| **OAuth 2.0 / OIDC** | Gateway can validate JWT bearer tokens from external identity providers. Useful when agents run outside AWS or when you want user-delegated access. |

```python
# IAM inbound auth — the boto3 client handles SigV4 automatically
# Just ensure the caller's IAM role has:
#   bedrock-agentcore-gateway:InvokeGateway permission

# OAuth inbound auth — configure when creating the Gateway:
client.create_gateway(
    name="oauth-protected-gateway",
    description="Gateway that accepts OAuth tokens from Okta",
    protocolType="MCP",
    authorizationConfiguration={
        "oAuth": {
            "issuerUrl": "https://mycompany.okta.com/oauth2/default",
            "audiences": ["https://gateway.mycompany.com"],
            "allowedScopes": ["agent:invoke"],
        }
    },
)
```

### 5.2 Outbound Authentication (How Does Gateway Reach the Tool?)

Outbound auth provides the credentials Gateway needs to call each target on behalf of the agent.

| Method | Description |
|--------|-------------|
| **OAuth 2.0 Client Credentials** | Gateway obtains and refreshes tokens automatically. You provide `tokenUrl`, `clientId`, and a Secrets Manager ARN for the client secret. |
| **OAuth 2.0 Authorization Code** | For user-delegated access. Gateway manages the token lifecycle including refresh. |
| **API Key** | Gateway injects a static API key header. Key stored in Secrets Manager. |
| **IAM (SigV4)** | For Lambda and other AWS service targets. Gateway assumes a role to invoke the target. |
| **Custom Header** | Inject arbitrary headers (e.g., `X-Custom-Token`). Values stored in Secrets Manager. |

```python
# Outbound OAuth — specified per target
credentialProviderConfigurations=[
    {
        "credentialProviderType": "OAUTH",
        "oauthCredentialProvider": {
            "tokenUrl": "https://login.salesforce.com/services/oauth2/token",
            "clientId": "3MVG9...",
            "clientSecretArn": "arn:aws:secretsmanager:...:sf-client-secret",
            "scopes": ["api", "refresh_token"],
        },
    }
]

# Outbound API Key
credentialProviderConfigurations=[
    {
        "credentialProviderType": "API_KEY",
        "apiKeyCredentialProvider": {
            "apiKeySecretArn": "arn:aws:secretsmanager:...:weather-api-key",
            "headerName": "X-API-Key",
        },
    }
]
```

### Credential Lifecycle

Gateway fully manages the credential lifecycle:

1. **Storage** — Secrets are stored in AWS Secrets Manager (you provide the ARN).
2. **Token acquisition** — Gateway obtains tokens at first use.
3. **Token refresh** — Gateway automatically refreshes OAuth tokens before expiration.
4. **Rotation** — When you rotate secrets in Secrets Manager, Gateway picks up the new values.

---

## 6. Pre-Built Connectors

Gateway provides **one-click integrations** with popular enterprise SaaS applications. These are pre-configured Gateway Targets with built-in OAuth flows and tool schemas.

| Connector | Tools Exposed | Auth Type |
|-----------|--------------|-----------|
| **Salesforce** | Query records, create/update opportunities, manage contacts, run SOQL | OAuth 2.0 (Authorization Code) |
| **Zoom** | Create meetings, list recordings, manage users | OAuth 2.0 (Authorization Code) |
| **JIRA** | Create/update issues, search with JQL, manage sprints, add comments | OAuth 2.0 (Authorization Code) |
| **Slack** | Post messages, list channels, search messages, upload files | OAuth 2.0 (Bot Token) |
| **GitHub** | Create issues, list PRs, search repos, manage branches | OAuth 2.0 (App Installation) |
| **Asana** | Create tasks, list projects, update assignees | OAuth 2.0 (Authorization Code) |
| **Zendesk** | Create/update tickets, search knowledge base, manage users | OAuth 2.0 (Authorization Code) |

### Using a Pre-Built Connector

```python
# Register the Salesforce connector
client.create_gateway_target(
    gatewayIdentifier=gateway_id,
    name="salesforce-connector",
    description="Salesforce CRM integration for customer data",
    targetConfiguration={
        "preBuiltConnector": {
            "connectorType": "SALESFORCE",
            "instanceUrl": "https://mycompany.my.salesforce.com",
        }
    },
    credentialProviderConfigurations=[
        {
            "credentialProviderType": "OAUTH",
            "oauthCredentialProvider": {
                "tokenUrl": "https://login.salesforce.com/services/oauth2/token",
                "clientId": "3MVG9...",
                "clientSecretArn": "arn:aws:secretsmanager:...:sf-secret",
                "scopes": ["api", "refresh_token"],
            },
        }
    ],
)

# Synchronize to activate
client.synchronize_gateway_targets(gatewayIdentifier=gateway_id)
```

The pre-built connectors save significant effort because Gateway already knows the OpenAPI spec, pagination patterns, error handling, and rate-limiting behavior for each SaaS product.

---

## 7. Tool Indexing and Search for Large Catalogs

When an enterprise registers hundreds or thousands of tools, you cannot send the entire catalog in the agent's system prompt — it would explode token usage, increase latency, and confuse the model.

### How Tool Indexing Works

1. **Automatic indexing** — During synchronization, Gateway indexes every tool's name, description, and input schema using vector embeddings.
2. **Semantic search at query time** — The agent (or orchestrator) calls the Gateway's `SearchTools` API with a natural-language query describing the task.
3. **Ranked results** — Gateway returns the most relevant tools, ranked by semantic similarity.

```python
# Search for tools relevant to a specific task
results = client.search_tools(
    gatewayIdentifier=gateway_id,
    query="find customer order history and process refund",
    maxResults=5,
)

for tool in results["tools"]:
    print(f"  {tool['name']}: {tool['description']}")
```

### Why This Matters

| Approach | Tools in Prompt | Latency | Accuracy |
|----------|----------------|---------|----------|
| All tools in system prompt | 500 | High (large prompt) | Low (model confused) |
| Manual tool selection | 5-10 (hardcoded) | Low | Medium (inflexible) |
| **Gateway semantic search** | **5-10 (dynamic)** | **Low** | **High (context-aware)** |

This is the key enabler for building agents that can leverage **thousands of enterprise tools** while keeping prompt sizes small and response times fast.

---

## 8. Gateway + Policy Integration

AgentCore **Policy** intercepts every tool call that flows through Gateway before it is executed. This gives you deterministic, auditable control over agent behavior.

```
  Agent  ---> Gateway ---> Policy Engine ---> Tool Execution
                               |
                          Cedar policy
                          evaluation
                               |
                          ALLOW / DENY
```

### How It Works

1. Agent sends an MCP `tool_call` to Gateway.
2. Gateway checks with the Policy service before forwarding the call.
3. Policy evaluates the call against your **Cedar policies** (or natural-language policies that have been compiled to Cedar).
4. If allowed, Gateway proceeds with the tool invocation. If denied, Gateway returns an error to the agent.

### Example Policy (Cedar)

```cedar
// Agents can read orders but cannot delete them
permit(
    principal,
    action == Action::"tool_call",
    resource == Tool::"orders_api__get_order_by_id"
);

forbid(
    principal,
    action == Action::"tool_call",
    resource == Tool::"orders_api__delete_order"
);
```

### Example Policy (Natural Language)

When creating policies via the AgentCore Policy API, you can express rules in natural language and they are automatically compiled to Cedar:

> "Allow agents to read and update orders, but never allow deletion of orders or modification of payment records."

Policy integration is covered in depth in [Module 11 — Policy & Guardrails](../11_policy/).

---

## 9. Bridging Note: Gateway vs. LangChain Tools

If you are coming from LangChain, LangGraph, CrewAI, or similar frameworks, you are accustomed to defining tools with decorators:

```python
# LangChain approach
from langchain.tools import tool

@tool
def get_order(order_id: str) -> dict:
    """Look up an order by ID."""
    response = requests.get(
        f"https://api.example.com/orders/{order_id}",
        headers={"Authorization": f"Bearer {get_token()}"}
    )
    return response.json()
```

This works for prototyping, but in production you face several challenges:

| Concern | LangChain `@tool` | AgentCore Gateway |
|---------|-------------------|-------------------|
| **Auth management** | You write token acquisition, refresh, and storage yourself | Gateway manages the full OAuth lifecycle |
| **Protocol translation** | You write HTTP client code inside the tool function | Gateway auto-translates from MCP to REST/Lambda/etc. |
| **Tool discovery** | You manually list tools in the agent config | Semantic search finds tools dynamically |
| **Scaling** | You manage the tool's infrastructure | Fully serverless, auto-scales |
| **Auditing** | You add logging yourself | Built-in observability and policy enforcement |
| **Multi-agent sharing** | Each agent reimplements tools | All agents share a single Gateway catalog |
| **Schema maintenance** | You maintain docstrings and type hints | Gateway reads OpenAPI / Smithy specs as the source of truth |

### Using Gateway Tools in LangChain / LangGraph

Gateway is **framework-agnostic**. Since it exposes tools over the MCP protocol, any framework with an MCP client can use them:

```python
# Using Gateway tools in a Strands agent (or any MCP-compatible framework)
from strands import Agent
from strands.tools.mcp import MCPClient
from mcp.client.streamable_http import StreamableHttpTransport

# Point the MCP client at your Gateway endpoint
transport = StreamableHttpTransport(
    url=f"https://gateway.bedrock-agentcore.{region}.amazonaws.com/gateways/{gateway_id}/mcp",
    headers={"Authorization": f"Bearer {token}"},
)

mcp_client = MCPClient(transport)

with mcp_client:
    agent = Agent(tools=[mcp_client])
    agent("Look up order #12345 and check if it's eligible for a refund")
```

---

## 10. Best Practices

### Target Registration

- **Use descriptive names and descriptions** — These feed into semantic search. A tool named `proc_ord` with no description will be harder to discover than `process_customer_order` with a clear description.
- **Prefer OpenAPI specs as source of truth** — Keep your OpenAPI spec in version control and reference it via S3 URI rather than inlining it.
- **Group related tools under one target** — If your API has 20 endpoints related to order management, register the whole API as one target rather than 20 separate targets.

### Authentication

- **Store all secrets in AWS Secrets Manager** — Never hardcode credentials.
- **Use least-privilege scopes** — Request only the OAuth scopes the agent actually needs.
- **Prefer OAuth over API keys** — OAuth provides token rotation, expiration, and scope-based access control.
- **Enable inbound OAuth** when agents run outside your AWS account to avoid exposing IAM credentials.

### Scaling

- **Use semantic search for catalogs with more than 20 tools** — Do not send all tool definitions in the system prompt.
- **Call `SynchronizeGatewayTargets` after every change** — Forgetting this is the most common source of "my new tool doesn't show up" issues.
- **Monitor synchronization status** — Check that status is `ACTIVE` after sync before expecting agents to see changes.

### Security

- **Combine Gateway with Policy** — Gateway provides the connectivity; Policy provides the guardrails. Use both.
- **Audit tool calls via CloudWatch** — Gateway emits logs and metrics for every tool invocation.
- **Rotate credentials on a schedule** — Use Secrets Manager automatic rotation for OAuth client secrets and API keys.

### Performance

- **Set appropriate Lambda timeouts** — If a Lambda tool takes too long, the agent will time out. Keep Lambda tools fast (< 15 seconds).
- **Use regional endpoints** — Deploy your Gateway in the same region as your agents and tools to minimize latency.
- **Cache tool search results** when the same agent makes repeated queries in a single session.

---

## Summary

| Concept | Key Takeaway |
|---------|-------------|
| **Gateway** | Fully managed service that converts APIs, Lambda, MCP servers, and Smithy services into MCP-compatible tools |
| **Target types** | REST API (OpenAPI), Lambda, MCP Server, Smithy |
| **SynchronizeGatewayTargets** | Must be called after any target change to rebuild the tool catalog |
| **Inbound auth** | IAM (SigV4) or OAuth/OIDC — verifies the caller |
| **Outbound auth** | OAuth, API key, IAM, custom headers — authenticates to the tool |
| **Pre-built connectors** | One-click integrations: Salesforce, Zoom, JIRA, Slack, GitHub, Asana, Zendesk |
| **Tool indexing** | Automatic semantic search over all registered tools |
| **Policy integration** | Every tool call passes through Cedar-based policy evaluation |
| **Framework compatibility** | Works with LangGraph, CrewAI, LlamaIndex, Strands, and any MCP client |

---

## Next Steps

- **Hands-on**: Complete the [Assignment](./assignment.md) to register a REST API and build an agent that uses it.
- **Quiz**: Test your knowledge with the [Quiz](./quiz.md).
- **Code examples**: Explore the [code_examples/](./code_examples/) directory.
- **Next module**: [Module 07 — Identity & Authentication](../07_identity/) goes deeper into OAuth flows and identity provider integration.
