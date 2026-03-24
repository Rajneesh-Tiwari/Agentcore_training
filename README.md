# Amazon Bedrock AgentCore — Team Training

A structured, hands-on training program for ML engineers to learn Amazon Bedrock AgentCore from the ground up.

## Who Is This For?

Engineers with existing experience in AI agent frameworks (LangGraph, LangChain, CrewAI, etc.) who need to build and deploy production agents using Amazon Bedrock AgentCore.

## Prerequisites

- Python 3.10+
- AWS account with Bedrock AgentCore access enabled
- Basic familiarity with AWS services (IAM, CloudWatch, ECR)
- Experience with at least one AI agent framework

## How to Use This Repo

Work through the modules **in order** — each builds on the previous. Every module contains:

| File | Purpose |
|------|---------|
| `README.md` | Core learning material with explanations and diagrams |
| `code_examples/` | Working code snippets you can run and modify |
| `quiz.md` | Knowledge-check questions (MCQ + short answer) |
| `assignment.md` | Hands-on mini-assignment (< 1 hour) |

## Learning Path

| # | Module | What You'll Learn |
|---|--------|-------------------|
| 01 | [Introduction](./01_introduction/) | What AgentCore is, why it exists, how it compares to frameworks you already know |
| 02 | [Architecture & Core Concepts](./02_architecture/) | The 9 services, key terminology, how the pieces fit together |
| 03 | [Setup & First Agent](./03_setup_first_agent/) | SDK installation, AWS configuration, deploying your first agent |
| 04 | [Runtime Deep Dive](./04_runtime/) | Containerization, microVM sessions, protocols (HTTP/MCP/A2A), versioning |
| 05 | [Memory](./05_memory/) | Short-term, long-term, and episodic memory; persistence across sessions |
| 06 | [Gateway & Tool Connectivity](./06_gateway/) | Exposing APIs/Lambda/MCP as agent tools, OAuth, pre-built connectors |
| 07 | [Identity & Authentication](./07_identity/) | OAuth 2.0 flows, IdP integration, user-delegated vs autonomous modes |
| 08 | [Code Interpreter & Browser](./08_code_interpreter_browser/) | Sandboxed code execution, cloud browser automation |
| 09 | [Observability](./09_observability/) | OpenTelemetry, CloudWatch dashboards, debugging agent traces |
| 10 | [Evaluations](./10_evaluations/) | Built-in evaluators, custom evaluators, online vs on-demand evaluation |
| 11 | [Policy & Guardrails](./11_policy/) | Natural language → Cedar policies, deterministic tool-call enforcement |
| 12 | [Multi-Agent Communication](./12_multi_agent/) | A2A protocol, Agent Cards, MCP, inter-agent discovery |
| 13 | [Integration Exercise](./13_integration_exercise/) | Tie it all together: build a multi-tool agent using Runtime + Memory + Gateway + Policy |

## Key Resources

- [Official AWS Docs](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/)
- [AgentCore Python SDK](https://github.com/aws/bedrock-agentcore-sdk-python)
- [AgentCore Samples](https://github.com/awslabs/amazon-bedrock-agentcore-samples)
- [Starter Toolkit Docs](https://aws.github.io/bedrock-agentcore-starter-toolkit/index.html)
- [AgentCore Pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

## Estimated Time

Each module takes **1–2 hours** to study + complete the assignment. Total: ~20–25 hours spread across 1–2 weeks.
