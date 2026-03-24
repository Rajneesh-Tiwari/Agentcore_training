# Module 07 -- Identity & Authentication

## Overview

Production AI agents do not operate in isolation. They receive requests from end-users, call
external APIs, read and write data in enterprise SaaS tools, and collaborate with other agents.
Every one of those interactions crosses a trust boundary. Without a purpose-built identity layer,
teams end up weaving together ad-hoc token management, secret rotation scripts, and brittle
OAuth callback servers -- all of which become the weakest link in an otherwise well-architected
system.

**Amazon Bedrock AgentCore Identity** is an identity and credential management service designed
specifically for AI agents and automated workloads. It provides:

- Centralized agent identity management via a **Workload Identity Directory**
- Secure credential storage in a **Token Vault** (encrypted at rest with AWS KMS)
- Built-in **OAuth 2.0** flow orchestration (2-legged and 3-legged)
- Declarative SDK annotations that eliminate boilerplate auth code
- Comprehensive audit trails for every credential access

---

## Table of Contents

1. [Why Identity Management Is Critical for Production AI Agents](#1-why-identity-management-is-critical)
2. [Inbound Auth vs Outbound Auth](#2-inbound-auth-vs-outbound-auth)
3. [User-Delegated Mode vs Autonomous Mode](#3-user-delegated-mode-vs-autonomous-mode)
4. [Supported Identity Providers](#4-supported-identity-providers)
5. [OAuth 2.0 Flows in the AgentCore Context](#5-oauth-20-flows-in-the-agentcore-context)
6. [Token Management: Automatic Refresh and Credential Vault](#6-token-management)
7. [IAM SigV4 Authentication](#7-iam-sigv4-authentication)
8. [Integration with Gateway and Memory](#8-integration-with-gateway-and-memory)
9. [Bridging Note -- Comparison with DIY Auth in LangChain / LangGraph](#9-bridging-note)
10. [Security Best Practices](#10-security-best-practices)
11. [Key Terminology Reference](#11-key-terminology-reference)

---

## 1. Why Identity Management Is Critical

Traditional software authenticates *humans*. Agentic AI systems must also authenticate
*software that acts on behalf of humans* -- and, increasingly, software that acts
autonomously with no human in the loop at all. This creates several challenges that do
not exist in conventional web applications:

| Challenge | Why It Is Harder for Agents |
|---|---|
| **Credential sprawl** | A single agent may call 5-10 external APIs, each with its own OAuth client, API key, or service account. |
| **Token lifetime mismatch** | An agent workflow can run for minutes or hours, outliving short-lived access tokens. |
| **User-context propagation** | When an agent calls a downstream API *on behalf of* a user, the downstream service must be able to verify the user's identity -- not just the agent's. |
| **Least-privilege enforcement** | An agent should only receive the scopes and permissions it actually needs for the current task, not a superset of everything it could ever need. |
| **Auditability** | Regulators and security teams need a clear trail: *which agent*, acting for *which user*, accessed *which resource*, at *what time*. |

AgentCore Identity addresses all of the above with a unified service that plugs into the
AgentCore Runtime, Gateway, and Memory services.

---

## 2. Inbound Auth vs Outbound Auth

AgentCore Identity divides the authentication problem into two directions:

```
                       +-----------------+
  End-User / Caller -->| INBOUND AUTH    |
  (JWT or SigV4)       |                 |
                       |   Agent Code    |
                       |                 |
  External Service <-- | OUTBOUND AUTH   |
  (OAuth / API key)    +-----------------+
```

### 2.1 Inbound Authentication (User/Caller --> Agent)

Inbound auth answers the question: **"Who is calling my agent, and are they allowed to?"**

AgentCore supports two mutually exclusive inbound mechanisms per runtime:

| Mechanism | When to Use |
|---|---|
| **IAM SigV4** (default) | The caller is another AWS service, an IAM principal, or an internal system that already has AWS credentials. |
| **Custom JWT Authorizer** | The caller is an external application, a web front-end, or a mobile app that authenticates via an OAuth 2.0 identity provider. |

When you configure a **Custom JWT Authorizer**, AgentCore validates the incoming JWT against
the provider's OIDC discovery endpoint (`/.well-known/openid-configuration`). You configure:

- **Discovery URL** -- must match `^.+/\.well-known/openid-configuration$`
- **Allowed audiences** -- validated against the `aud` claim
- **Allowed clients** -- validated against the `client_id` claim
- **Allowed scopes** -- at least one incoming scope must match a configured value
- **Required custom claims** -- fine-grained rules (e.g., `Group EQUALS Developer`)

The authorizer is **IdP-agnostic**: it works with *any* OIDC-compliant provider.

### 2.2 Outbound Authentication (Agent --> External Service)

Outbound auth answers the question: **"How does my agent prove its identity (or the user's
delegated identity) to an external API?"**

AgentCore supports several outbound credential types. The two most common are:

| Type | Mechanism |
|---|---|
| **OAuth 2.0 tokens** | Managed via a **Resource Credential Provider** that orchestrates the full OAuth flow and stores tokens in the Token Vault. |
| **API keys** | Stored securely in the Token Vault and injected into the agent at runtime. |

AgentCore Identity also supports client certificates, SAML assertions, and custom
authentication tokens for specialized integration scenarios.

The SDK provides **declarative annotations** to request credentials:

```python
from bedrock_agentcore.identity.auth import requires_access_token, requires_api_key

@requires_access_token(
    provider_name="google-provider",
    scopes=["https://www.googleapis.com/auth/drive.metadata.readonly"],
    auth_flow="USER_FEDERATION",
)
async def list_google_drive_files(*, access_token: str):
    # access_token is automatically injected
    ...

@requires_api_key(provider_name="stripe-api-key")
async def charge_customer(*, api_key: str):
    # api_key is automatically injected
    ...
```

---

## 3. User-Delegated Mode vs Autonomous Mode

These two modes describe *whose identity* the agent presents when accessing downstream
resources.

### 3.1 User-Delegated Mode (3-Legged OAuth / 3LO)

The agent acts **on behalf of a specific user**. The user explicitly consents to the agent
accessing their data. This uses the **OAuth 2.0 Authorization Code Grant**:

1. Agent requests access to a resource on behalf of the user.
2. AgentCore Identity generates an authorization URL.
3. The user opens the URL in a browser, logs in, and grants consent.
4. The identity provider redirects to AgentCore's callback URL with an authorization code.
5. AgentCore exchanges the code for access and refresh tokens.
6. Tokens are stored in the Token Vault, scoped to the specific (agent, user) pair.
7. Future requests reuse the cached token (automatically refreshed when expired).

**Example use cases:**
- A personal assistant agent reading a user's Google Calendar
- A customer-service agent accessing a user's order history in Salesforce
- A research agent saving files to a user's Google Drive

In code, you select this mode with `auth_flow="USER_FEDERATION"`:

```python
@requires_access_token(
    provider_name="google-provider",
    scopes=["https://www.googleapis.com/auth/calendar.readonly"],
    auth_flow="USER_FEDERATION",
    on_auth_url=lambda url: print(f"Please authorize: {url}"),
)
async def get_calendar_events(*, access_token: str):
    ...
```

### 3.2 Autonomous Mode (2-Legged OAuth / 2LO)

The agent acts **as itself**, using its own service account credentials. No user interaction
is required. This uses the **OAuth 2.0 Client Credentials Grant**:

1. Agent requests access using pre-configured client credentials.
2. AgentCore Identity exchanges client_id + client_secret for an access token.
3. Token is cached and refreshed automatically.

**Example use cases:**
- An HR automation agent syncing employee records from an HRIS to Salesforce
- A DevOps agent monitoring metrics and creating Jira tickets
- A data pipeline agent pulling analytics from multiple payment processors

In code, the client credentials flow is configured at the credential provider level.

### Comparison Table

| Aspect | User-Delegated (3LO) | Autonomous (2LO) |
|---|---|---|
| OAuth grant type | Authorization Code | Client Credentials |
| User interaction | Required (consent screen) | None |
| Token scoping | Per (agent, user) pair | Per agent |
| Typical use | Access user-specific data | System-to-system automation |
| `auth_flow` value | `"USER_FEDERATION"` | N/A (configured on provider) |

---

## 4. Supported Identity Providers

### 4.1 Inbound (JWT Authorizer)

The custom JWT authorizer works with **any OIDC-compliant provider**, including:

| Provider | Discovery URL Pattern |
|---|---|
| **Amazon Cognito** | `https://cognito-idp.{region}.amazonaws.com/{poolId}/.well-known/openid-configuration` |
| **Okta** | `https://{domain}.okta.com/.well-known/openid-configuration` |
| **Azure Entra ID** | `https://login.microsoftonline.com/{tenantId}/v2.0/.well-known/openid-configuration` |
| **Auth0** | `https://{domain}.auth0.com/.well-known/openid-configuration` |
| **Google** | `https://accounts.google.com/.well-known/openid-configuration` |
| Any OIDC provider | Any URL matching the required pattern |

### 4.2 Outbound (Credential Providers)

AgentCore provides **pre-built credential providers** for popular services and supports
custom OAuth 2.0 providers. As of 2025, there are **22+ managed providers** maintained by
the AgentCore Identity team. A representative subset:

| Provider | Vendor Enum | OAuth Flow |
|---|---|---|
| **Google** (Drive, Calendar, Gmail) | `GoogleOauth2` | 3LO / 2LO |
| **GitHub** | `GithubOauth2` | 3LO |
| **Slack** | `SlackOauth2` | 3LO |
| **Salesforce** | `SalesforceOauth2` | 3LO / 2LO |
| **Atlassian** (Jira, Confluence) | `AtlassianOauth2` | 3LO |
| **Microsoft** (Office 365, Entra ID) | `MicrosoftOauth2` | 3LO / 2LO |
| **LinkedIn** | `LinkedInOauth2` | 3LO |
| **Amazon Cognito** | `CognitoOauth2` | 3LO / 2LO |
| **Custom OAuth 2.0** | `CustomOauth2` | 3LO / 2LO |

Additional managed providers include: Auth0, CyberArk, Dropbox, Facebook, FusionAuth,
HubSpot, Notion, Okta, OneLogin, Ping Identity, Reddit, Spotify, Twitch, X, Yandex,
and Zoom. See the
[official provider list](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-idps.html)
for the complete and up-to-date catalog.

Pre-built providers come with pre-configured authorization endpoints and provider-specific
parameters, reducing setup to just supplying your `client_id` and `client_secret`.

---

## 5. OAuth 2.0 Flows in the AgentCore Context

### 5.1 The Full Inbound + Outbound Flow

Here is the end-to-end sequence when a user calls a JWT-authorized agent that needs to
access an external service on the user's behalf:

```
User                   AgentCore Runtime           Agent Code           AgentCore Identity        External IdP
 |                           |                         |                       |                      |
 |-- POST /invoke ---------->|                         |                       |                      |
 |   (Bearer: JWT)           |                         |                       |                      |
 |                           |-- validate JWT -------->|                       |                      |
 |                           |   (iss, aud, exp, sig)  |                       |                      |
 |                           |                         |                       |                      |
 |                           |-- GetWorkloadAccess  -->|                       |                      |
 |                           |   TokenForJWT           |                       |                      |
 |                           |                         |                       |                      |
 |                           |<- WorkloadAccessToken --|                       |                      |
 |                           |                         |                       |                      |
 |                           |-- invoke(payload, ctx)->|                       |                      |
 |                           |   (WAT in header)       |                       |                      |
 |                           |                         |                       |                      |
 |                           |                         |-- @requires_access -->|                      |
 |                           |                         |   _token              |                      |
 |                           |                         |                       |-- exchange code ----->|
 |                           |                         |                       |<- access_token -------|
 |                           |                         |<- access_token -------|                      |
 |                           |                         |                       |                      |
 |                           |                         |-- call external API --|--------------------->|
 |                           |                         |   (Bearer: token)     |                      |
 |<--- streaming response ---|<------------------------|                       |                      |
```

### 5.2 Workload Access Token

The **Workload Access Token (WAT)** is an AWS-signed opaque token that binds together:

- The **agent's workload identity** (who the agent is)
- The **end-user's identity** (who the agent is acting for)

This token is used internally to access AgentCore first-party services such as the
Token Vault. It is *not* sent to external services.

Two retrieval patterns:

```python
from bedrock_agentcore.services.identity import IdentityClient

identity_client = IdentityClient("us-east-1")

# Pattern 1: JWT-based (recommended when you have the user's JWT)
wat = identity_client.get_workload_access_token(
    workload_name="my-agent",
    user_token="<jwt-string>"
)

# Pattern 2: User-ID-based (when JWT is unavailable)
wat = identity_client.get_workload_access_token(
    workload_name="my-agent",
    user_id="cognito+user123"
)
```

> **Tip:** When an agent is deployed to AgentCore Runtime, the Workload Access Token is
> provided automatically in the invocation context -- you do not need to retrieve it
> manually.

---

## 6. Token Management

### 6.1 Token Vault

The **Token Vault** is a secure, per-account storage system for:

- OAuth 2.0 access tokens
- OAuth 2.0 refresh tokens
- OAuth client credentials
- API keys

Key properties:

| Property | Detail |
|---|---|
| **Encryption** | At rest via AWS KMS (customer-managed or service-managed keys); in transit via TLS |
| **Access scoping** | Credentials are accessible only by the specific (agent, user) pair that obtained them |
| **Isolation** | Even within the same trust domain, every access request is independently validated |
| **Automatic refresh** | When an access token expires, AgentCore uses the stored refresh token to obtain a new one transparently |

### 6.2 Automatic Token Refresh

When your agent calls `@requires_access_token`, AgentCore Identity:

1. Checks the Token Vault for a valid, non-expired access token for the (agent, user, provider, scopes) tuple.
2. If the token has expired but a refresh token exists, it performs a token refresh against the IdP.
3. If no token exists at all, it initiates the OAuth consent flow (3LO) or client credentials flow (2LO).
4. Returns the valid access token to your agent code.

Your agent code never sees refresh tokens and never manages expiration logic.

### 6.3 Error Handling

The SDK automatically handles common error scenarios:

- **Token expiration** -- triggers refresh (see above)
- **User consent required** -- raises an auth URL via `on_auth_url` callback
- **Invalid/revoked token** -- triggers re-authentication
- **Network errors** -- retries with exponential backoff

---

## 7. IAM SigV4 Authentication

IAM SigV4 is the **default** inbound authentication mechanism for AgentCore Runtime. When
enabled (i.e., when no custom JWT authorizer is configured):

- Callers must sign requests using AWS Signature Version 4
- The caller must be an IAM principal with the appropriate AgentCore permissions
- Useful for service-to-service calls, internal systems, and multi-agent communication

Key IAM actions for identity operations:

| IAM Action | Purpose |
|---|---|
| `bedrock-agentcore:InvokeAgentRuntime` | Invoke an agent runtime (SigV4) |
| `bedrock-agentcore:InvokeAgentRuntimeForUser` | Invoke on behalf of a specific user |
| `bedrock-agentcore:GetWorkloadAccessToken` | Retrieve a workload access token |
| `bedrock-agentcore:GetWorkloadAccessTokenForJWT` | Exchange a JWT for a WAT |
| `bedrock-agentcore:GetWorkloadAccessTokenForUserId` | Exchange a user ID for a WAT |
| `bedrock-agentcore:GetResourceOauth2Token` | Retrieve an OAuth token from Token Vault |

The execution role attached to the agent runtime must include the permissions the agent
needs. Apply **least privilege**: only grant the actions and resources the agent actually
requires.

---

## 8. Integration with Gateway and Memory

### 8.1 Gateway Integration

AgentCore Gateway and AgentCore Identity share the same **Custom JWT Authorizer** configuration
structure. This means:

- You can protect gateway-exposed tools with the same IdP that protects your agent runtime.
- The `CreateGateway` API accepts the same `authorizerConfiguration` block as `CreateAgentRuntime`.
- When an agent calls a gateway-protected tool, the Workload Access Token propagates the
  user's identity, enabling the tool to make authorization decisions.

### 8.2 Memory Integration

AgentCore Memory stores conversation history and long-term knowledge. Identity integration
ensures:

- Memory namespaces can be scoped per user, preventing cross-user data leakage.
- The user identity extracted from the inbound JWT (or SigV4 principal) determines which
  memory partition the agent reads from and writes to.
- Audit logs record which user's memory was accessed and by which agent.

---

## 9. Bridging Note

### How Does This Compare to DIY Auth in LangChain / LangGraph?

If you have built production agents with LangChain, LangGraph, or CrewAI, you have likely
encountered the auth problem firsthand. Here is how AgentCore Identity compares:

| Concern | DIY (LangChain / LangGraph) | AgentCore Identity |
|---|---|---|
| **Inbound auth** | You deploy behind an API gateway (e.g., AWS API Gateway, Kong) and configure JWT validation yourself, or add middleware to FastAPI / Flask. | Built into the Runtime. Configure one JSON block with the OIDC discovery URL and allowed clients. |
| **Outbound OAuth** | You write a callback server, manage authorization codes, store tokens in a database or Secrets Manager, and implement refresh logic. | Declare `@requires_access_token` with provider name and scopes. AgentCore handles the rest. |
| **Token storage** | You choose a storage backend (DynamoDB, Redis, Secrets Manager), design the schema, and handle encryption. | Token Vault is built in, KMS-encrypted, and scoped per (agent, user) pair. |
| **Token refresh** | You write cron jobs or interceptors that check expiry and call the IdP's token endpoint. | Automatic. The SDK intercepts expired tokens and refreshes them transparently. |
| **Multi-provider** | You implement separate OAuth integrations for each external service. | 22+ pre-built credential providers (Google, GitHub, Slack, Salesforce, Atlassian, Microsoft, Cognito, and many more) -- plus custom providers. |
| **User-context propagation** | You thread user identity through the LangGraph state graph manually, often via `RunnableConfig` or custom metadata. | Workload Access Token automatically binds agent + user identity and propagates through Gateway and Memory. |
| **Audit trail** | You instrument logging in each auth step yourself. | Built-in audit logging for every credential access in CloudWatch. |

**Bottom line:** AgentCore Identity replaces hundreds of lines of bespoke auth
infrastructure with a declarative, SDK-native experience. If you are migrating a
LangChain/LangGraph agent to AgentCore, the identity layer is typically the component
that sees the largest reduction in custom code.

---

## 10. Security Best Practices

1. **Never hardcode credentials** in agent code. Use credential providers or Secrets Manager.

2. **Apply least-privilege IAM policies.** Only grant the specific `bedrock-agentcore:*`
   actions and resource ARNs your agent requires.

3. **Scope OAuth tokens narrowly.** Request only the scopes the agent needs for the current
   task, not a superset.

4. **Use user-delegated mode (3LO) for user-specific data.** Do not use a shared service
   account to access data that belongs to individual users.

5. **Rotate client secrets regularly.** Update your credential provider configuration when
   secrets are rotated.

6. **Enable KMS customer-managed keys** for Token Vault encryption in production workloads
   to maintain key control.

7. **Validate the `X-Amzn-Bedrock-AgentCore-Runtime-User-Id` header carefully.** Only
   trusted IAM principals with `InvokeAgentRuntimeForUser` permission should set this
   header. Derive user IDs from authenticated context, not arbitrary input.

8. **Partition user IDs by provider** when multiple IdPs feed into the same agent. Use the
   format `provider_id+user_id` (e.g., `cognito+user123`, `auth0+user456`) to avoid
   collisions.

9. **Monitor CloudWatch audit logs** for anomalous credential access patterns.

10. **Test token expiration handling** explicitly. Simulate expired tokens in your integration
    tests to verify that automatic refresh works end to end.

---

## 11. Key Terminology Reference

| Term | Definition |
|---|---|
| **Workload Identity** | A unique identity for an AI agent, implemented in the Workload Identity Directory with agent-specific attributes. ARN format: `arn:aws:bedrock-agentcore:{region}:{account}:workload-identity/directory/default/workload-identity/{name}` |
| **Workload Identity Directory** | Centralized registry managing agent identities, metadata, and access policies. |
| **Workload Access Token (WAT)** | AWS-signed opaque token binding agent identity + user identity, used to access AgentCore first-party services. |
| **Token Vault** | Secure storage for OAuth tokens, client credentials, and API keys, with per-(agent, user) access scoping. |
| **Resource Credential Provider** | Component managing connections to external IdPs, handling OAuth flows, and storing credentials in the Token Vault. |
| **Inbound Auth** | Authentication of callers invoking the agent (JWT or SigV4). |
| **Outbound Auth** | Authentication of the agent to external services (OAuth or API key). |
| **2LO (2-Legged OAuth)** | Client credentials grant; machine-to-machine, no user interaction. |
| **3LO (3-Legged OAuth)** | Authorization code grant; user-delegated, requires consent. |
| **Identity Propagation** | Maintaining and passing identity context through a chain of service calls. |

---

## Next Steps

- **Hands-on:** Work through the [code examples](./code_examples/) in this module.
- **Quiz:** Test your understanding with the [quiz](./quiz.md).
- **Assignment:** Complete the [hands-on assignment](./assignment.md) to configure an agent
  with Cognito-based inbound auth.
- **Next module:** [Module 08 -- Code Interpreter & Browser](../08_code_interpreter_browser/)
