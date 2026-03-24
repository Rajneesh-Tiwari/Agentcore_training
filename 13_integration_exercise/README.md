# Module 13: Integration Exercise

## Overview

This is the final module in the Amazon Bedrock AgentCore training series. You will build a **Team Knowledge Assistant** -- a production-style agent that ties together five core AgentCore services in a single, cohesive application. This is a focused integration exercise (target: under 1 hour), not a full capstone project.

## What This Exercise Tests

| AgentCore Service | What You Prove |
|---|---|
| **Runtime** | You can package, deploy, and run an agent on AgentCore's serverless runtime |
| **Memory** | You can wire up both short-term (conversation) and long-term (knowledge base) memory |
| **Gateway** | You can expose at least one external tool to your agent via AgentCore Gateway |
| **Policy** | You can author and attach a Cedar policy that enforces operational boundaries |
| **Observability** | You can instrument your agent with custom metadata tags and view traces |

---

## Quick-Reference Cheat Sheet (All Modules)

Use this as a rapid refresher before you start building.

| # | Module | Key Takeaway |
|---|--------|--------------|
| 01 | Introduction | AgentCore is a fully managed, framework-agnostic platform for deploying and operating AI agents at scale on AWS. |
| 02 | Architecture | Nine services (Runtime, Memory, Gateway, Identity, Code Interpreter, Browser, Observability, Evaluations, Policy) compose the platform; they are independent but designed to work together. |
| 03 | Setup & First Agent | Install the `bedrock-agentcore` SDK, configure AWS credentials, and deploy an agent with a single `deploy` command. |
| 04 | Runtime | Agents run in isolated microVM sessions with fast cold starts; supports both synchronous (HTTP) and asynchronous (up to 8-hour) workloads via code upload or container. |
| 05 | Memory | Three types: short-term (within a session), long-term (across sessions, shareable between agents), and episodic (learns from past actions and outcomes). |
| 06 | Gateway | Wraps REST APIs, Lambda functions, and MCP servers into agent-callable tools; supports OAuth, semantic tool discovery, and pre-built connectors (Slack, JIRA, Salesforce, etc.). |
| 07 | Identity | Integrates with external IdPs (Cognito, Okta, Azure Entra ID, Auth0); supports user-delegated and autonomous authentication modes. |
| 08 | Code Interpreter & Browser | Sandboxed execution of Python/JS/TS code; cloud browser automation via Playwright/BrowserUse for web interaction tasks. |
| 09 | Observability | OpenTelemetry-compatible traces; CloudWatch dashboards for token usage, latency, session duration, and error rates. |
| 10 | Evaluations | Built-in and custom evaluators score agent interactions; supports both on-demand and continuous online evaluation. |
| 11 | Policy | Natural-language rules compile to Cedar policies; intercept tool calls at the Gateway layer to enforce deterministic guardrails outside the LLM reasoning loop. |
| 12 | Multi-Agent Communication | A2A protocol for inter-agent messaging; Agent Cards for discovery; MCP for tool sharing between agents. |

---

## Recommended Approach

1. **Read `assignment.md` first.** Understand all requirements before writing code.
2. **Start from `code_examples/starter_agent.py`.** The skeleton has all the imports and structure -- just fill in the TODOs.
3. **Work incrementally.** Get Runtime working first, then add Memory, Gateway, Policy, and Observability one at a time.
4. **Test locally before deploying.** Use `agentcore dev` or run the agent as a plain Python script to validate logic.
5. **Check the solution only when stuck.** `code_examples/solution_agent.py` is the reference -- use it to unblock yourself, not as a shortcut.

## Tips

- Keep your Gateway tool simple. A read-only API (weather, Wikipedia, company wiki) is enough.
- Policies are additive -- start with a single "deny delete" rule and verify it blocks before adding more.
- For observability, tag every invocation with `team_name`, `use_case`, and `environment` metadata.
- If deployment takes too long, check your container image size; the Runtime favors lightweight images.

---

## Evaluation Criteria

Your completed agent will be evaluated on:

| Criterion | Weight | What Graders Look For |
|---|---|---|
| **Runtime deployment** | 20% | Agent is deployed and reachable on AgentCore Runtime; responds to requests |
| **Memory integration** | 25% | Short-term memory maintains conversation context; long-term memory stores and retrieves knowledge entries |
| **Gateway tool** | 20% | At least one external tool is callable via Gateway; agent uses it meaningfully in responses |
| **Policy enforcement** | 20% | Cedar policy is attached; delete operations are provably blocked; read and create operations succeed |
| **Observability** | 15% | Custom metadata tags appear in traces; you can demonstrate trace lookup in CloudWatch |

**Passing threshold:** All five services must be present and functional. Partial implementations score partial credit within each criterion.

---

## Files in This Module

| File | Purpose |
|---|---|
| `README.md` | This file -- overview, cheat sheet, tips, evaluation criteria |
| `assignment.md` | Detailed requirements and step-by-step guidance |
| `code_examples/starter_agent.py` | Skeleton code with TODOs for you to fill in |
| `code_examples/solution_agent.py` | Complete reference solution |
| `quiz.md` | Five open-ended reflection questions |
