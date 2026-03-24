# Module 07 -- Quiz: Identity & Authentication

Test your understanding of Amazon Bedrock AgentCore Identity. Answers are at the bottom.

---

## Multiple Choice (7 questions)

### Q1. Inbound Authentication Mechanisms

An AgentCore Runtime supports which of the following inbound authentication options?

- A) IAM SigV4 only
- B) Custom JWT Authorizer only
- C) Either IAM SigV4 or Custom JWT Authorizer, but not both simultaneously
- D) Both IAM SigV4 and Custom JWT Authorizer at the same time

---

### Q2. User-Delegated vs Autonomous Mode

An HR automation agent needs to sync employee records from an HRIS system to Salesforce every night with no human in the loop. Which OAuth grant type is most appropriate?

- A) Authorization Code Grant (3LO) with `auth_flow="USER_FEDERATION"`
- B) Client Credentials Grant (2LO)
- C) Implicit Grant
- D) Device Authorization Grant

---

### Q3. Token Vault Scoping

In the AgentCore Token Vault, how are stored OAuth tokens scoped?

- A) Per AWS account -- all agents in the account share the same tokens
- B) Per agent -- all users of the same agent share the same tokens
- C) Per (agent, user) pair -- each combination has its own isolated tokens
- D) Per identity provider -- all agents using the same IdP share tokens

---

### Q4. SDK Decorator Purpose

What does the `@requires_access_token` decorator do when applied to an agent function?

- A) It validates the inbound JWT from the caller
- B) It automatically retrieves (or refreshes) an outbound OAuth token and injects it as a keyword argument
- C) It signs the outbound request with IAM SigV4
- D) It creates a new OAuth credential provider

---

### Q5. Workload Access Token

Which statement about the Workload Access Token (WAT) is correct?

- A) It is sent to external services as a Bearer token
- B) It is an AWS-signed opaque token that binds agent identity and user identity, used only for AgentCore first-party services
- C) It replaces the Cognito JWT and is passed to the caller
- D) It is only available when using IAM SigV4 inbound auth

---

### Q6. JWT Authorizer Configuration

When configuring a Custom JWT Authorizer, which of the following is required?

- A) The discovery URL and at least one of: allowed audiences, allowed clients, allowed scopes, or required custom claims
- B) Only the discovery URL -- no additional validation parameters are needed
- C) The IdP's client secret must be provided to AgentCore
- D) The agent must be deployed in a VPC to use JWT authorization

---

### Q7. Pre-Built Credential Providers

Which of the following is NOT a pre-built (vendor-specific) credential provider in AgentCore Identity?

- A) GoogleOauth2
- B) GithubOauth2
- C) SlackOauth2
- D) StripeOauth2

---

## Short Answer (3 questions)

### Q8. Identity Propagation

Explain, in 2-3 sentences, how AgentCore Identity propagates the end-user's identity from an inbound JWT all the way to an external API call made by the agent. What role does the Workload Access Token play in this chain?

---

### Q9. DIY Auth Comparison

Name two specific responsibilities that the `@requires_access_token` decorator eliminates compared to building OAuth outbound auth from scratch in a LangChain/LangGraph application.

---

### Q10. Security Best Practice

An agent accesses data from three different identity providers (Cognito, Auth0, and Okta). Two users happen to have the same `sub` claim value across different providers. What AgentCore Identity best practice prevents these users from seeing each other's cached tokens?

---

## Answers

### Q1: **C**
An AgentCore Runtime supports **either** IAM SigV4 (the default) **or** a Custom JWT Authorizer, but not both at the same time on the same runtime.

### Q2: **B**
The Client Credentials Grant (2LO) is designed for machine-to-machine authentication with no user interaction, which is exactly what a scheduled autonomous agent needs.

### Q3: **C**
Tokens in the Token Vault are scoped per **(agent, user) pair**. A token obtained by Agent-A on behalf of User-X is not accessible by Agent-B or by Agent-A acting for User-Y.

### Q4: **B**
The `@requires_access_token` decorator handles outbound OAuth: it checks the Token Vault for a valid token, refreshes expired tokens, initiates the consent flow if needed, and injects the resulting access token as the `access_token` keyword argument.

### Q5: **B**
The WAT is an AWS-signed opaque token that contains both the agent's workload identity and the user's identity. It is used internally to access AgentCore first-party services (e.g., Token Vault) and is never sent to external services.

### Q6: **A**
A Custom JWT Authorizer requires the OIDC discovery URL **and** at least one validation parameter: allowed audiences, allowed clients, allowed scopes, or required custom claims. The IdP's client secret is not needed (AgentCore only validates tokens, it does not issue them).

### Q7: **D**
`StripeOauth2` is not a pre-built credential provider. Stripe uses API keys, not OAuth, and would be accessed via `@requires_api_key` or a custom credential provider. AgentCore provides 24 pre-built OAuth providers, including Google, GitHub, Slack, Salesforce, Atlassian, Microsoft, LinkedIn, Cognito, Auth0, Okta, and others.

### Q8 (Sample Answer):
When a caller sends a JWT to the agent runtime, AgentCore validates the token and extracts the `iss` and `sub` claims to identify the end user. It then exchanges these claims for a Workload Access Token (WAT) that binds together the agent's workload identity and the user's identity. When the agent invokes an outbound credential provider (via `@requires_access_token`), it presents the WAT to the Token Vault, which uses the bound identities to retrieve or initiate an OAuth token scoped to that specific (agent, user) pair -- ensuring the external API receives a token that represents the correct end user.

### Q9 (Sample Answer):
Two responsibilities eliminated by `@requires_access_token`:
1. **Token refresh logic** -- In a DIY LangChain app, you must implement interceptors or cron jobs to detect expired tokens and call the IdP's token endpoint. The decorator handles this transparently.
2. **OAuth callback server management** -- In a DIY setup, you must run a callback server to receive authorization codes and exchange them for tokens. AgentCore's credential provider handles the callback URL and code exchange automatically.

### Q10 (Sample Answer):
Use the **provider-prefixed user ID** convention: format user IDs as `provider_id+user_id` (e.g., `cognito+abc123`, `auth0+abc123`, `okta+abc123`). This ensures that even if the `sub` claim values collide across providers, the Token Vault treats them as distinct users with separate token partitions.
