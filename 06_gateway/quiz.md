# Module 06 — Quiz: Gateway & Tool Connectivity

Test your understanding of Amazon Bedrock AgentCore Gateway. Answers are at the bottom.

---

## Multiple Choice (7 Questions)

### Q1. What protocol does Gateway expose all registered tools through, regardless of the original target type?

A) REST (HTTP/JSON)
B) gRPC
C) Model Context Protocol (MCP)
D) GraphQL

---

### Q2. Which of the following is NOT a supported Gateway Target type?

A) REST API (OpenAPI)
B) AWS Lambda function
C) Amazon SQS queue
D) MCP server

---

### Q3. After creating or updating a Gateway Target, what must you do before agents can see the new tools?

A) Restart the Gateway
B) Call `SynchronizeGatewayTargets`
C) Redeploy the agent
D) Manually update the agent's system prompt

---

### Q4. How does Gateway handle outbound authentication to a third-party REST API that uses OAuth?

A) The agent must obtain and pass OAuth tokens in every request
B) Gateway stores client credentials in Secrets Manager and manages the token lifecycle (acquisition, refresh, rotation) automatically
C) You must write a custom Lambda authorizer
D) OAuth is not supported for outbound authentication

---

### Q5. When an enterprise registers 500+ tools in a Gateway, what feature prevents the agent's prompt from becoming too large?

A) Tool pagination — agents fetch tools in pages of 10
B) Semantic tool indexing — agents search for relevant tools by natural-language query
C) Tool compression — Gateway compresses tool definitions
D) Automatic tool pruning — Gateway removes rarely used tools

---

### Q6. Which of the following is a valid inbound authentication method for Gateway?

A) API key in a custom header
B) IAM (SigV4) or OAuth 2.0 / OIDC bearer tokens
C) mTLS (mutual TLS) only
D) SAML assertions

---

### Q7. How does Gateway integrate with AgentCore Policy?

A) Policy runs inside the Gateway as a plugin
B) Every tool call passes through the Policy engine for Cedar-based allow/deny evaluation before Gateway executes it
C) Policy only applies to tools that are not registered in Gateway
D) You must manually call the Policy API from your agent code

---

## Short Answer (3 Questions)

### Q8. Compare Gateway to LangChain's `@tool` decorator approach.

Name **three** specific problems that Gateway solves that the `@tool` decorator approach does not address natively.

---

### Q9. Explain the difference between inbound and outbound authentication in Gateway.

For each, give one example of when you would use OAuth instead of the default (IAM for inbound, API key for outbound).

---

### Q10. You have an existing MCP server and a REST API. Describe the steps (in order) to make both accessible to an agent through a single Gateway endpoint.

---

---

## Answers

### Q1: **C** — Model Context Protocol (MCP)
Gateway converts all target types (REST APIs, Lambda functions, Smithy models) into MCP-compatible tools. Agents interact with everything through a uniform MCP interface.

### Q2: **C** — Amazon SQS queue
The four supported target types are REST API (OpenAPI), AWS Lambda, MCP server, and Smithy model. SQS is not a target type (though a Lambda that reads from SQS could be registered).

### Q3: **B** — Call `SynchronizeGatewayTargets`
This API triggers Gateway to parse all target schemas, generate MCP tool descriptors, and rebuild the semantic search index. Without it, changes are not visible to agents.

### Q4: **B** — Gateway stores client credentials in Secrets Manager and manages the token lifecycle automatically
You provide a `tokenUrl`, `clientId`, and a Secrets Manager ARN for the client secret. Gateway obtains tokens, refreshes them before expiration, and injects them into outbound requests.

### Q5: **B** — Semantic tool indexing
Gateway indexes every tool with vector embeddings during synchronization. At query time, agents use the `SearchTools` API with a natural-language description to find only the most relevant tools, keeping prompt sizes small.

### Q6: **B** — IAM (SigV4) or OAuth 2.0 / OIDC bearer tokens
Inbound auth verifies the identity of the caller. IAM is the default (the boto3 client handles SigV4 automatically). OAuth/OIDC is used when agents run outside AWS or when you want user-delegated access via an external identity provider.

### Q7: **B** — Every tool call passes through the Policy engine for Cedar-based allow/deny evaluation before Gateway executes it
Gateway and Policy are integrated so that each tool call is evaluated against Cedar policies. This provides deterministic, auditable guardrails without any code changes in the agent.

### Q8: Sample answer — Three problems Gateway solves that `@tool` does not:

1. **Authentication management** — Gateway handles the full OAuth lifecycle (token acquisition, refresh, rotation) and secure credential storage via Secrets Manager. With `@tool`, you write and maintain token management code yourself.
2. **Protocol translation** — Gateway automatically converts MCP requests to REST API calls or Lambda invocations. With `@tool`, you write HTTP client code, handle errors, parse responses, and manage retries inside each tool function.
3. **Tool discovery at scale** — Gateway provides semantic search over all registered tools so agents can dynamically find the right tool. With `@tool`, you must manually list every tool in the agent configuration, which does not scale beyond a few dozen tools.

Other valid answers include: multi-agent tool sharing, centralized observability/auditing, policy-based guardrails, serverless infrastructure management.

### Q9: Sample answer:

- **Inbound authentication** verifies *who is calling the Gateway* (the agent or application). Default is IAM (SigV4). Use **OAuth/OIDC inbound** when your agents run outside your AWS account (e.g., a partner's agents) or when you need user-delegated access — the agent presents a JWT from your corporate identity provider (Okta, Azure AD) so Gateway can enforce per-user permissions.

- **Outbound authentication** provides *credentials for Gateway to call the target tool*. Default for Lambda targets is IAM. Use **OAuth outbound** when connecting to a third-party SaaS API (e.g., Salesforce, Jira) that requires OAuth 2.0 client credentials or authorization code flow — Gateway obtains and refreshes tokens automatically so the agent never handles raw credentials.

### Q10: Sample answer — Steps in order:

1. **Create a Gateway** — `create_gateway(name=..., protocolType="MCP")`.
2. **Register the MCP server as a target** — `create_gateway_target(targetConfiguration={"mcpServer": {"mcpServerUrl": "...", "transportType": "SSE"}})`.
3. **Register the REST API as a target** — `create_gateway_target(targetConfiguration={"openApi": {"openApiSchema": {"s3Uri": "..."}, "endpointUrl": "..."}})` with appropriate outbound credential config.
4. **Call `SynchronizeGatewayTargets`** — This parses the OpenAPI spec, discovers tools from the MCP server (via `tools/list`), generates unified MCP descriptors, and indexes everything for search.
5. **Wait for status `ACTIVE`** — Poll `get_gateway` until synchronization completes.
6. **Connect the agent** — Point any MCP client at the Gateway's MCP endpoint (`/gateways/{id}/mcp`). The agent now sees tools from both the MCP server and the REST API through a single unified endpoint.
