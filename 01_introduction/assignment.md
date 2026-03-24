# Module 01 Assignment: Documentation Exploration

**Estimated time**: 45-60 minutes
**Prerequisites**: Web browser, GitHub account (free tier is fine)
**Deliverable**: A single document (Markdown, Google Doc, or plain text) with your answers to all tasks below

---

## Objective

Before we write any code in later modules, this assignment builds your navigation skills across the AgentCore documentation, SDK, and sample repositories. You will explore the official sources and answer targeted questions to build a mental map of the ecosystem.

---

## Part 1: Official Documentation Deep Dive (20 minutes)

Open the [Amazon Bedrock AgentCore Developer Guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) and answer the following:

### Task 1.1 -- Regional Availability

List all AWS regions where AgentCore is currently available. Which region would you choose for a production deployment serving users primarily in Western Europe, and why?

### Task 1.2 -- Runtime Service Contract

Navigate to the [Runtime Service Contract](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-service-contract.html) documentation page.

- What port must your agent container listen on?
- What is the maximum session lifetime?
- What happens when a session is idle for 15 minutes?
- What HTTP endpoint does AgentCore use to health-check your container?

### Task 1.3 -- Gateway Supported Targets

Navigate to the [Gateway Supported Targets](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-supported-targets.html) documentation page.

- List all supported target types for a Gateway.
- For an OpenAPI target, what authentication methods are supported for outbound calls to the underlying API?
- Can a single Gateway have multiple targets of different types? Cite the documentation to support your answer.

### Task 1.4 -- Memory Concepts

Find the Memory documentation section and answer:

- What is the difference between short-term memory and long-term memory in AgentCore?
- What is a "memory store" and can multiple agents share one?
- How does the `actor_id` parameter relate to memory organization?

---

## Part 2: SDK and Samples Exploration (15 minutes)

### Task 2.1 -- AgentCore Python SDK

Find the `bedrock-agentcore` Python SDK (hint: check PyPI or the official documentation for installation instructions).

- What is the `pip install` command to install it?
- What are the main modules/subpackages available in the SDK?
- Find the `BedrockAgentCoreApp` class. What decorator does it provide for defining your agent's entry point?

### Task 2.2 -- AgentCore Samples Repository

Visit the [Amazon Bedrock AgentCore Samples](https://github.com/awslabs/amazon-bedrock-agentcore-samples/) repository on GitHub.

- How is the repository organized (list the top-level directories and their purposes)?
- Find one example that deploys a LangGraph agent to AgentCore Runtime. What files are included and what does each do?
- Find one example that uses AgentCore Gateway. What type of target does it configure?

### Task 2.3 -- Strands Agents SDK

Visit the [Strands Agents GitHub organization](https://github.com/strands-agents).

- How many repositories are in the organization? List the main ones.
- Look at the `sdk-python` repository. How do you create a minimal agent in Strands? Write the code snippet (3-5 lines).
- Does the Strands SDK have built-in support for AgentCore Memory? Find evidence in the documentation or code to support your answer.

---

## Part 3: Comparative Analysis (10 minutes)

### Task 3.1 -- Framework Integration Patterns

Navigate to [Using Any Agent Framework](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/using-any-agent-framework.html) in the documentation.

Compare the integration patterns for **two** of the following frameworks:
- LangGraph
- CrewAI
- OpenAI Agents SDK

For each framework, answer:
- How many lines of AgentCore-specific code are needed?
- Is the integration synchronous or asynchronous?
- What stays exactly the same as a non-AgentCore deployment?

Write a brief (3-5 sentence) summary of what the two frameworks have in common when integrating with AgentCore.

### Task 3.2 -- AgentCore vs. Your Current Stack

Think about an agent you have built (or would build) using LangGraph or LangChain. Answer:

- Which of the 9 AgentCore services would provide the most value for that agent, and why?
- Which capabilities in your current setup (e.g., LangSmith, custom memory, manual deployment) would AgentCore replace?
- Is there anything in your current stack that AgentCore does NOT cover? What would you still need to handle yourself?

---

## Part 4: Architecture Sketch (10 minutes)

### Task 4.1 -- System Diagram

Sketch (on paper, whiteboard, or any diagramming tool) an architecture for the following scenario:

> You are building a customer support agent that:
> - Uses Claude as the foundation model
> - Is built with LangGraph
> - Needs to access a CRM API (Salesforce) and an internal knowledge base
> - Must authenticate users via your company's Okta instance
> - Needs conversation memory that persists across sessions
> - Must be monitored in production

Label each component with the AgentCore service that provides it. Identify which parts are your code vs. managed by AgentCore.

You do not need to submit the actual diagram -- instead, write a numbered list of the components and which AgentCore service (or non-AgentCore component) handles each responsibility.

---

## Submission Checklist

Before submitting, verify you have answered:

- [ ] Task 1.1 -- Regions and region selection
- [ ] Task 1.2 -- Runtime service contract details (4 sub-questions)
- [ ] Task 1.3 -- Gateway targets (3 sub-questions)
- [ ] Task 1.4 -- Memory concepts (3 sub-questions)
- [ ] Task 2.1 -- SDK installation and structure
- [ ] Task 2.2 -- Samples repo exploration (3 sub-questions)
- [ ] Task 2.3 -- Strands SDK exploration (3 sub-questions)
- [ ] Task 3.1 -- Framework integration comparison
- [ ] Task 3.2 -- Personal stack comparison
- [ ] Task 4.1 -- Architecture component list

---

## Grading Rubric

| Criteria | Points |
|---|---|
| Accuracy of documentation-sourced answers (Parts 1-2) | 40 |
| Depth of comparative analysis (Part 3) | 30 |
| Completeness and correctness of architecture mapping (Part 4) | 20 |
| Clarity and organization of writing | 10 |
| **Total** | **100** |
