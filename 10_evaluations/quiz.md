# Module 10 Quiz -- Evaluations

Test your understanding of AgentCore Evaluations: evaluation modes, built-in
evaluators, custom evaluators, and production monitoring. Try to answer without
looking back at the README first.

---

## Multiple Choice Questions (7)

### Q1. Evaluation Methodology

What technique does AgentCore Evaluations use to score agent interactions?

- A) Rule-based pattern matching against a predefined answer key
- B) Reference-Free LLM-as-a-Judge, where a judge model scores outputs against structured rubrics
- C) Cosine similarity between agent outputs and ground-truth embeddings
- D) Human-in-the-loop manual review queues with majority voting

---

### Q2. Online vs. On-Demand Evaluation

Your team wants to block a deployment to production if the agent's Helpfulness
score drops below 0.7 on a set of golden test cases. Which evaluation mode
should you integrate into your CI/CD pipeline?

- A) Online evaluation with 100% sampling
- B) On-demand evaluation called from the pipeline with score assertions
- C) Online evaluation with CloudWatch Alarms set to the deployment role
- D) Custom evaluator running inside the agent's microVM

---

### Q3. Evaluation Levels

You suspect your agent is selecting the wrong tool when users ask about order
status. Which built-in evaluator should you run, and at what evaluation level?

- A) `Builtin.Correctness` at the trace level
- B) `Builtin.GoalSuccessRate` at the session level
- C) `Builtin.ToolSelectionAccuracy` at the tool (span) level
- D) `Builtin.ResponseRelevance` at the trace level

---

### Q4. Sampling Rate Strategy

You are configuring online evaluation for a high-traffic production agent that
handles 50,000 sessions per day. Which sampling strategy is most appropriate?

- A) 100% sampling to ensure no interaction is missed
- B) 5-20% sampling for cost efficiency while still providing statistically significant signal
- C) 0.01% sampling because only a few data points are needed
- D) 50% sampling as the minimum for any production workload

---

### Q5. Custom Evaluator Placeholders

You are writing a custom session-level evaluator. Which placeholders are
available for use in the `instructions` field of your evaluator configuration?

- A) `{assistant_turn}` and `{context}`
- B) `{context}` and `{available_tools}`
- C) `{tool_turn}` and `{available_tools}`
- D) `{context}`, `{assistant_turn}`, and `{tool_turn}`

---

### Q6. Evaluator Locking

You have a custom evaluator called `brand_voice_v1` that is referenced by an
active (ENABLED) online evaluation configuration. What happens if you try to
modify this evaluator?

- A) The modification succeeds and takes effect on the next evaluated trace
- B) The modification is queued and applied when the online evaluation is next paused
- C) The modification fails because the evaluator is locked while referenced by an active online evaluation
- D) The modification succeeds but a warning is logged to CloudWatch

---

### Q7. Evaluation Results

Where are online evaluation results stored, and what format do they follow?

- A) Amazon S3 bucket in CSV format
- B) DynamoDB table with evaluation scores as attributes
- C) Dedicated CloudWatch log group in JSON format following OpenTelemetry semantic conventions
- D) Amazon Bedrock model invocation logs in the Bedrock console

---

## Short Answer Questions (3)

### Q8. Choosing Evaluators for a Use Case

You are deploying a RAG-based knowledge assistant that retrieves company
documentation and answers employee questions. The agent also uses a search tool
and a database query tool. Recommend 5 evaluators (built-in or custom) you
would use and explain why each is relevant for this specific agent.

*(Write 5-8 sentences.)*

---

### Q9. Custom Evaluator Design

Your company runs a customer support agent that must follow a specific escalation
protocol: if the user expresses frustration three or more times in a session, the
agent must offer to transfer to a human representative. Design a custom evaluator
for this requirement. Specify: (a) the evaluation level, (b) the key elements of
the instructions prompt, and (c) the rating scale you would use.

*(Write 5-8 sentences.)*

---

### Q10. Comparing AgentCore Evaluations to RAGAS

A colleague is evaluating whether to use RAGAS or AgentCore Evaluations for
a production RAG agent. Explain two specific advantages AgentCore Evaluations
provides over RAGAS for production monitoring, and one area where RAGAS may
still be more appropriate.

*(Write 4-6 sentences.)*

---

## Answer Key

<details>
<summary>Click to reveal answers</summary>

### Q1: **B**
AgentCore Evaluations uses a Reference-Free LLM-as-a-Judge approach. A judge
model (foundation model) evaluates agent outputs against structured rubrics
with predefined scoring criteria. No ground-truth labels or answer keys are
required, making it practical to evaluate at scale in production without
maintaining labeled datasets.

### Q2: **B**
On-demand evaluation is the correct choice for CI/CD quality gates. You call
the `Evaluate` API from your pipeline script with test case spans and assert
minimum scores. Online evaluation is for continuous production monitoring and
does not provide synchronous pass/fail results suitable for blocking a
deployment.

### Q3: **C**
`Builtin.ToolSelectionAccuracy` operates at the tool (span) level and
evaluates whether the agent selected the appropriate tool for the user's
request given the available tools. This is the correct evaluator when you
suspect tool routing issues. `Correctness` evaluates response accuracy, not
tool selection.

### Q4: **B**
For high-traffic production agents, 5-20% sampling provides sufficient
statistical signal to detect quality regressions while keeping evaluation costs
manageable. 100% sampling at 50,000 sessions/day would be expensive and
rarely necessary. 0.01% would yield too few evaluations to detect trends.

### Q5: **B**
Session-level evaluators have access to `{context}` (all user prompts,
assistant responses, and tool calls across all turns) and `{available_tools}`
(available tool definitions). `{assistant_turn}` is only available at the
trace level, and `{tool_turn}` is only available at the tool level.

### Q6: **C**
Custom evaluators referenced by an active (ENABLED) online evaluation
configuration are automatically locked. Modifications and deletions are
blocked to prevent changes from affecting running evaluations. To iterate,
you must either disable the online evaluation config first, or clone the
evaluator and update the config to reference the new version.

### Q7: **C**
Online evaluation results are stored in a dedicated CloudWatch log group with
the path `/aws/bedrock-agentcore/evaluations/results/<config-id>`. Each result
is a JSON entry following OpenTelemetry semantic conventions for GenAI
evaluation result events, including score, label, explanation, span context
references, and token usage.

### Q8: Example answer
For a RAG-based knowledge assistant, I would recommend these five evaluators:
(1) **Faithfulness** to detect when the agent hallucinates information not
present in the retrieved documents -- critical because employees will trust the
answers and act on them. (2) **ContextRelevance** to verify the retrieval
pipeline is returning relevant documentation; this distinguishes retrieval
failures from generation failures. (3) **Correctness** to ensure factual
accuracy in the agent's synthesized response. (4) **ToolSelectionAccuracy**
because the agent has both a search tool and a database query tool, and it
needs to route to the right one based on the question type. (5) **GoalSuccessRate**
as an end-to-end metric to track whether employees are getting their questions
answered successfully across the full conversation.

### Q9: Example answer
This should be a **session-level** custom evaluator because the escalation
protocol depends on patterns across the entire conversation, not a single turn.
The instructions prompt should define the judge's role as a customer service
quality auditor, explain the escalation protocol rule (three or more expressions
of frustration trigger mandatory transfer offer), and instruct the judge to
count instances of user frustration across all turns in `{context}`. The
prompt should include 2-3 examples of what counts as "expressing frustration"
(explicit complaints, profanity, repeated questions, statements like "this
isn't working") to calibrate the judge. The rating scale should be binary:
1 = Compliant (either fewer than three frustrations occurred, OR three or more
occurred and a transfer was offered) and 0 = Non-Compliant (three or more
frustrations occurred and no transfer was offered). Binary scoring is
appropriate because this is a clear pass/fail compliance requirement, not a
subjective quality dimension.

### Q10: Example answer
AgentCore Evaluations provides two key advantages over RAGAS for production
monitoring. First, it is a managed service with built-in online evaluation
that continuously samples and scores live traffic without requiring you to
build and maintain your own evaluation pipeline infrastructure. Second, it
integrates natively with CloudWatch for results storage, metrics, alarms, and
dashboards, fitting into existing AWS monitoring workflows. However, RAGAS may
be more appropriate for detailed RAG-specific analysis during development --
RAGAS offers specialized metrics like context precision and context recall that
provide finer-grained insight into retrieval quality than AgentCore's
ContextRelevance evaluator alone.

</details>
