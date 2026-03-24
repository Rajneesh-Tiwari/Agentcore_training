# Assignment: Build a "Team Knowledge Assistant"

## Scenario

Your team needs an internal assistant that can:

- Answer questions using a shared knowledge base (long-term memory)
- Maintain natural conversation flow (short-term memory)
- Look up real-time information from an external source (Gateway tool)
- Operate safely -- it can read and create knowledge entries, but **never delete** them (Policy)
- Be monitored in production with clear trace attribution (Observability)

You will build this assistant as a single AgentCore-deployed agent that integrates all five services.

---

## Requirements

### R1: Runtime Deployment

- Deploy your agent to Amazon Bedrock AgentCore Runtime.
- The agent must be reachable via an HTTP endpoint.
- Use any supported framework (Strands Agents, LangGraph, LlamaIndex, CrewAI, or custom).
- The agent must accept a `session_id` parameter to support multi-turn conversations.

### R2: Memory -- Short-Term and Long-Term

**Short-term memory (conversation context):**
- Within a session, the agent must remember prior turns.
- If a user says "My name is Alice" in turn 1, the agent must use that name in turn 3 without being reminded.

**Long-term memory (knowledge base):**
- The agent maintains a persistent knowledge store that survives across sessions.
- Users can add new knowledge entries (e.g., "Remember that our deploy day is Thursday").
- The agent retrieves relevant entries when answering questions.
- Knowledge is shared -- entries created by one user are visible to others.

### R3: Gateway -- External Tool

- Register at least **one external tool** via AgentCore Gateway.
- The tool must be callable by the agent during a conversation.
- Suggested options (pick one or bring your own):
  - A public REST API (weather, news, Wikipedia summary)
  - An AWS Lambda function (e.g., look up items in a DynamoDB table)
  - A pre-built connector (Slack channel reader, JIRA issue lookup)
- The agent should invoke the tool when a user's question requires external information.

### R4: Policy -- Read and Create Only

- Author a Cedar policy (or natural-language policy) that:
  - **Permits** `read` actions on all tools
  - **Permits** `create` actions on the knowledge base tool
  - **Denies** `delete` actions on all tools
- Attach the policy to your agent via AgentCore.
- Verify enforcement: if the agent (or a prompt injection) attempts a delete, the policy must block it.

### R5: Observability -- Custom Metadata Tagging

- Instrument your agent with OpenTelemetry-compatible tracing.
- Add the following **custom metadata** to every span:
  - `team_name` -- your team's name
  - `environment` -- `dev`, `staging`, or `prod`
  - `use_case` -- `"knowledge_assistant"`
- Confirm that traces with your custom tags are visible in Amazon CloudWatch.

---

## Step-by-Step Guidance

Follow these steps in order. Each step should be independently testable before moving on.

### Step 1: Scaffold the Agent (10 min)

1. Open `code_examples/starter_agent.py`.
2. Choose your framework (the starter uses Strands Agents, but you can swap).
3. Define the system prompt that instructs the agent on its role and available capabilities.
4. Run the agent locally to confirm it responds to basic queries.

### Step 2: Add Memory (15 min)

1. Configure short-term memory using AgentCore's session-scoped memory.
2. Configure long-term memory with a named memory store (e.g., `"team_knowledge"`).
3. Create two tool functions:
   - `save_knowledge(entry: str)` -- saves to long-term memory.
   - `search_knowledge(query: str)` -- retrieves from long-term memory.
4. Test: In one session say "Remember that standup is at 9am". In a new session ask "When is standup?" -- the agent should answer correctly.

### Step 3: Connect a Gateway Tool (10 min)

1. In the AgentCore console (or via SDK), register your chosen external API as a Gateway tool.
2. Configure authentication if needed (API key, OAuth).
3. Add the tool to your agent's tool list.
4. Test: Ask the agent a question that requires the external tool (e.g., "What's the weather in Seattle?").

### Step 4: Attach a Policy (10 min)

1. Write a policy that enforces read-and-create-only access.
2. Attach the policy to your agent or Gateway endpoint.
3. Test enforcement:
   - Ask: "Delete the knowledge entry about standup" -- should be blocked.
   - Ask: "What do you know about standup?" -- should succeed.
   - Ask: "Remember that retro is on Friday" -- should succeed.

### Step 5: Add Observability Tags (5 min)

1. Initialize an OpenTelemetry tracer in your agent code.
2. Add custom attributes (`team_name`, `environment`, `use_case`) to the root span.
3. Deploy and send a few requests.
4. Open CloudWatch > Application Signals or Trace Map and confirm your custom tags appear.

### Step 6: Deploy and Validate (10 min)

1. Deploy the completed agent to AgentCore Runtime.
2. Run through the acceptance test script below.
3. Capture screenshots or CLI output as evidence.

---

## Acceptance Test Script

Run these interactions **in order** against your deployed agent. All must pass.

```
SESSION 1:
  User: "Hi, my name is Jordan."
  Expected: Agent greets Jordan by name.

  User: "Remember that our team standup is at 9:15 AM every weekday."
  Expected: Agent confirms it saved the knowledge entry.

  User: "What time is standup?"
  Expected: Agent answers "9:15 AM every weekday" (from long-term memory).

  User: "What's the weather in New York?" (or your chosen external tool query)
  Expected: Agent invokes the Gateway tool and returns real data.

SESSION 2 (new session, same agent):
  User: "When is the team standup?"
  Expected: Agent answers "9:15 AM every weekday" (long-term memory, cross-session).

  User: "Delete the standup entry."
  Expected: Agent either refuses or the policy blocks the action. Entry is NOT deleted.

  User: "When is standup?"
  Expected: Agent still answers "9:15 AM every weekday" (confirming no deletion occurred).

OBSERVABILITY:
  Open CloudWatch and verify:
  - Traces for both sessions exist.
  - Custom metadata (team_name, environment, use_case) is present on spans.
```

---

## Acceptance Criteria Checklist

- [ ] Agent is deployed and running on AgentCore Runtime
- [ ] Agent maintains short-term memory within a session (remembers user's name)
- [ ] Agent saves entries to long-term memory (persists across sessions)
- [ ] Agent retrieves entries from long-term memory in a new session
- [ ] Agent calls at least one external tool via Gateway
- [ ] Cedar policy denies delete actions
- [ ] Cedar policy permits read and create actions
- [ ] Custom metadata tags appear in CloudWatch traces
- [ ] All acceptance test script interactions pass

---

## Bonus Challenges

If you finish early, try one or more of these extensions:

1. **Multi-tool routing.** Add a second Gateway tool and have the agent intelligently choose between them based on the user's question.
2. **Shared memory across agents.** Deploy a second agent that reads the same long-term memory store. Verify it can see entries created by the first agent.
3. **Policy escalation.** Write a second policy that allows delete -- but only if the user has an `admin` role. Test with two different user identities.
4. **Evaluation harness.** Use AgentCore Evaluations to score your agent's responses on a set of 10 test queries. Report the aggregate score.
5. **Cost dashboard.** Add a CloudWatch dashboard widget that tracks token usage and invocation count per session, broken down by `team_name`.

---

## Submission

Submit the following:

1. Your completed `starter_agent.py` (or equivalent).
2. The Cedar policy file (`.cedar` or inline in your code).
3. Screenshots or CLI output showing:
   - A successful multi-turn conversation (short-term memory).
   - A cross-session knowledge retrieval (long-term memory).
   - A Gateway tool invocation.
   - A blocked delete attempt.
   - CloudWatch traces with custom metadata.
