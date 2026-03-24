# Module 02 Assignment -- Trace the Request Flow

**Estimated time**: 30-45 minutes

---

## Scenario

A company has deployed a **customer support agent** on AgentCore. The agent is built
with LangGraph and uses Claude as its LLM. A customer (Alice) sends this message
through the company's web app:

> "Create a JIRA ticket for the login bug I reported last week. Assign it to the
> backend team and set priority to High."

Your task is to trace this request through the AgentCore architecture, identifying
every service involved and what it does at each step.

---

## What to Deliver

Create a **request flow diagram** (text-based or hand-drawn) AND a **written
explanation** that covers every step below. You can use paper, a whiteboard, a
drawing tool, or ASCII art -- whatever works for you.

---

## Steps to Trace

For each step, identify **which AgentCore service** is involved and **what it does**.

### Step 1: Authentication
- How does AgentCore verify that Alice is who she claims to be?
- Which service handles this? What protocol is used?
- What happens if her token is expired?

### Step 2: Routing to the Runtime
- How does the request reach the correct agent code?
- What is the role of the Endpoint and Version in this step?
- Is this a new session or an existing one? What happens in each case?

### Step 3: Memory Lookup
- The agent needs to know about "the login bug Alice reported last week."
- Which memory type(s) would contain this information?
- How does the namespace/Actor ID ensure the agent sees Alice's memories and not
  Bob's?

### Step 4: LLM Reasoning
- The LLM (Claude) processes Alice's request along with her memory context.
- What does the LLM decide to do? (Which tool to call, with what parameters?)
- Note: This step happens inside the microVM.

### Step 5: Policy Check
- Before the JIRA tool is called, what happens?
- Write an example Cedar policy (or describe one in plain English) that would:
  - Allow `Jira.createTicket` for the `SUPPORT` project
  - Deny `Jira.createTicket` for the `INFRA` project
  - Allow setting priority to High only for tickets in `SUPPORT`

### Step 6: Gateway -- Tool Execution
- How does Gateway translate the agent's MCP tool call into a JIRA API request?
- How are Alice's (or the agent's) JIRA credentials handled?
- Is this user-delegated or autonomous authentication? Why?

### Step 7: Response Flow
- The JIRA API returns a ticket ID (e.g., SUPPORT-4521).
- Trace the response back: JIRA --> Gateway --> Runtime --> User.
- What does Memory do at this point?
- What does Observability record?

### Step 8: Evaluation (Bonus)
- If online evaluations are enabled, what happens after the response is sent?
- What might a `Builtin.Helpfulness` evaluator score about this interaction?

---

## Diagram Template

If you want a starting point for your ASCII diagram, fill in the blanks:

```
Alice (browser)
   |
   | 1. HTTP POST with bearer token
   v
+------------------+
| ____________     |   2. Validates token via ____________
| (service: ___)   |
+------------------+
   |
   v
+------------------+
| ____________     |   3. Resolves to Version ___, routes to microVM
| (service: ___)   |
+------------------+
   |
   v
+------------------+
| ____________     |   4. Retrieves "login bug" context for actorId=alice
| (service: ___)   |      Namespace: /strategies/___/actors/___/
+------------------+
   |
   v
+------------------+
| Agent Logic      |   5. Claude decides: call Jira.createTicket(
| (inside microVM) |      project=SUPPORT, summary="Login bug",
|                  |      assignee=backend-team, priority=High)
+------------------+
   |
   v
+------------------+
| ____________     |   6. Cedar policy check: ALLOW / DENY
| (service: ___)   |      Rule: ________________________________
+------------------+
   |
   v
+------------------+
| ____________     |   7. Translates MCP --> JIRA REST API
| (service: ___)   |      Injects credentials via ____________
+------------------+
   |
   v
+------------------+
| JIRA Cloud       |   8. Creates ticket SUPPORT-4521
+------------------+
   |
   | Response: { "ticketId": "SUPPORT-4521", "url": "..." }
   v
+------------------+
| Runtime          |   9. Agent formats response for Alice
| + Memory         |      Memory writes new event (short-term)
| + Observability  |      Trace span completed, metrics emitted
+------------------+
   |
   v
Alice receives: "Done! Created SUPPORT-4521 and assigned to backend team."
```

---

## Evaluation Criteria

| Criterion | What We're Looking For |
|-----------|----------------------|
| **Completeness** | All 9 services mentioned where relevant (not all will be involved -- identify which are and which are not) |
| **Accuracy** | Correct description of what each service does at each step |
| **Policy example** | A reasonable Cedar policy or natural-language policy description for the JIRA scenario |
| **Memory understanding** | Correct identification of memory type and namespace scoping |
| **Authentication clarity** | Distinction between inbound auth (Identity) and outbound auth (Identity via Gateway) |

---

## Submission

Add your completed diagram and explanation as a new file:

```
02_architecture/my_request_flow.md
```

Or take a photo of your whiteboard/paper drawing and save it as:

```
02_architecture/my_request_flow.png
```
