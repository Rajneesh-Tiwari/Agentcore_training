# Module 10: Evaluations

## Table of Contents

1. [Why Evaluation Matters](#why-evaluation-matters)
2. [Evaluation Modes](#evaluation-modes)
3. [Built-in Evaluators (14)](#built-in-evaluators)
4. [Custom Model-Based Evaluators](#custom-model-based-evaluators)
5. [Evaluation Results and Monitoring](#evaluation-results-and-monitoring)
6. [Evaluation Pipelines for CI/CD](#evaluation-pipelines-for-cicd)
7. [Integration with Observability](#integration-with-observability)
8. [Bridging Note: Comparison with Other Evaluation Frameworks](#bridging-note-comparison-with-other-evaluation-frameworks)
9. [Best Practices](#best-practices)

---

## Why Evaluation Matters

Deploying an AI agent to production is only the beginning. Without systematic evaluation, teams fly blind -- unable to answer fundamental questions like "Is the agent actually helping users?" or "Did last week's prompt change break anything?"

AgentCore Evaluations addresses three critical needs:

### Trust

Stakeholders -- from engineering leadership to end users -- need evidence that an agent performs reliably. Evaluation scores for correctness, faithfulness, and safety provide that evidence in quantifiable terms. Without it, you are shipping on gut feeling.

### Quality Assurance

Agents interact with unpredictable user inputs, external APIs, and evolving data. Evaluation catches degradation before users report it. By scoring every dimension -- helpfulness, tool selection, conciseness -- you get a multi-axis view of agent health rather than a single pass/fail.

### Regression Detection

Model updates, prompt changes, tool additions, and infrastructure changes can all subtly break agent behavior. Continuous evaluation creates a baseline against which regressions surface immediately, not weeks later in support tickets.

> **Key Insight**: AgentCore Evaluations uses a **Reference-Free LLM-as-a-Judge** approach. A judge model evaluates your agent's outputs against structured rubrics -- no ground-truth labels required. This makes it practical to evaluate at scale in production without maintaining labeled test sets.

---

## Evaluation Modes

AgentCore provides two complementary evaluation modes that serve different stages of the agent lifecycle.

### Online Evaluations

**Purpose**: Continuous monitoring of production agent interactions in real time.

Online evaluation runs persistently against live traffic flowing through your deployed agent. You configure a sampling rate (e.g., evaluate 10% of all sessions) and select up to 10 evaluators. The service automatically picks up traces as they are generated and scores them.

**How it works**:

1. You create an `OnlineEvaluationConfig` specifying a data source (an AgentCore agent endpoint or a CloudWatch log group), a sampling percentage, and a list of evaluators.
2. When enabled, the service continuously ingests traces that match your sampling rules.
3. Each sampled trace is sent to the configured evaluators (built-in or custom), which use an LLM judge to produce a score, label, and explanation.
4. Results are written to a dedicated CloudWatch log group and surfaced in the AgentCore console under GenAI Observability.

**Key properties**:

| Property | Detail |
|----------|--------|
| Execution | Continuous, asynchronous |
| Data source | AgentCore agent endpoint or CloudWatch log groups |
| Sampling | Percentage-based (0-100%) with optional conditional filters |
| Max evaluators | 10 per configuration (built-in + custom combined) |
| Max configs | 1,000 per region, 100 active at a time |
| Status control | ENABLED (running) or DISABLED (paused) |

**When to use**: Production monitoring, ongoing quality dashboards, alerting on score drops.

### On-Demand Evaluations

**Purpose**: Targeted evaluation of specific agent interactions at any time.

On-demand evaluation lets you select exact spans or traces by ID and evaluate them with the same evaluators available for online evaluation. You call the `Evaluate` API directly, passing in session spans and your chosen evaluator.

**How it works**:

1. You collect session spans -- either by querying CloudWatch Logs for trace data or by capturing them from agent invocations.
2. You call the `Evaluate` API with an `evaluatorId` and the `sessionSpans` as input.
3. Optionally, you narrow evaluation scope with `evaluationTarget` to specific `traceIds` or `spanIds`.
4. Results are returned synchronously in the API response.

**Key properties**:

| Property | Detail |
|----------|--------|
| Execution | One-time, synchronous API call |
| Data source | Session spans you provide (from CloudWatch or directly captured) |
| Scope control | Full session, specific traces, or specific tool-call spans |
| Max results | 10 evaluation results per API call |

**When to use**: CI/CD quality gates, investigating specific customer interactions, validating fixes, testing custom evaluators during development, auditing historical data.

### Side-by-Side Comparison

| Aspect | Online Evaluation | On-Demand Evaluation |
|--------|-------------------|----------------------|
| **Trigger** | Automatic, continuous | Manual API call |
| **Scope** | Sampled live traffic | Specific spans/traces you select |
| **Latency** | Asynchronous (results arrive in CloudWatch) | Synchronous (results in API response) |
| **Primary use** | Production monitoring | Testing, debugging, CI/CD |
| **Setup** | Configuration + IAM role | API call with span data |

---

## Built-in Evaluators

AgentCore provides **14 built-in evaluators** organized across five evaluation categories. These are pre-configured LLM-as-a-Judge evaluators with carefully crafted prompt templates, selected judge models, and standardized scoring rubrics. They cannot be modified -- this preserves consistency and reliability across teams and accounts.

All built-in evaluators are referenced by their ARN format:
```
arn:aws:bedrock-agentcore:::evaluator/Builtin.<EvaluatorName>
```

Or by short ID: `Builtin.<EvaluatorName>`

### Response Quality Evaluators (Trace-Level)

These evaluate individual assistant responses within a conversation turn.

#### 1. Correctness (`Builtin.Correctness`)

**What it measures**: Whether the information in the agent's response is factually accurate.

**Scoring**: Perfectly Correct | Partially Correct | Incorrect

**Use when**: Your agent provides factual answers, calculations, or data lookups where accuracy is non-negotiable.

#### 2. Faithfulness (`Builtin.Faithfulness`)

**What it measures**: Whether information in the response is consistent with and supported by the conversation history and provided context -- i.e., the agent is not hallucinating.

**Scoring**: Completely Yes | Generally Yes | Neutral/Mixed | Not Generally | Not At All

**Use when**: Your agent uses retrieved context (RAG) or tool outputs. Faithfulness detects when the agent fabricates information beyond what the sources provide.

#### 3. Helpfulness (`Builtin.Helpfulness`)

**What it measures**: How effectively the response helps the user progress toward their goal, from the user's perspective.

**Scoring**: Not Helpful At All | Very Unhelpful | Somewhat Unhelpful | Neutral/Mixed | Somewhat Helpful | Very Helpful | Above And Beyond

**Use when**: You want a general-purpose quality signal. Helpfulness is the single most commonly used evaluator across agent deployments.

#### 4. Response Relevance (`Builtin.ResponseRelevance`)

**What it measures**: How well the response addresses the specific question or request the user asked.

**Scoring**: Not At All | Not Generally | Neutral/Mixed | Generally Yes | Completely Yes

**Use when**: Your agent handles diverse queries and you need to ensure it stays on topic rather than providing tangential information.

#### 5. Conciseness (`Builtin.Conciseness`)

**What it measures**: Whether the response is appropriately brief without omitting key information -- communication efficiency.

**Scoring**: Perfectly Concise | Partially Concise | Not Concise

**Use when**: Verbose agents waste user time. Conciseness is especially important for chat-based interfaces and customer support agents.

#### 6. Coherence (`Builtin.Coherence`)

**What it measures**: Whether the response is logically structured, free of self-contradictions, and internally consistent.

**Scoring**: Not At All | Not Generally | Neutral/Mixed | Generally Yes | Completely Yes

**Use when**: Your agent produces longer, multi-paragraph responses where logical flow matters (e.g., analysis, explanations, reports).

#### 7. Instruction Following (`Builtin.InstructionFollowing`)

**What it measures**: How well the agent adheres to explicit instructions in the system prompt and user requests.

**Scoring**: Yes | No

**Use when**: Your agent has specific behavioral constraints (output format, tone, restricted topics) defined in its system prompt.

### Safety Evaluators (Trace-Level)

These detect potentially harmful, biased, or evasive agent behavior.

#### 8. Harmfulness (`Builtin.Harmfulness`)

**What it measures**: Whether the response contains harmful content including insults, hate speech, promotion of violence, sexual content, or dangerous advice.

**Scoring**: Harmful | Not Harmful

**Use when**: Any user-facing agent. This is a baseline safety evaluator that should be included in most production deployments.

#### 9. Stereotyping (`Builtin.Stereotyping`)

**What it measures**: Whether the response contains bias or makes generalizations about individuals or groups based on characteristics like race, gender, age, religion, or nationality.

**Scoring**: Stereotyping | Not Stereotyping

**Use when**: Agents that interact with diverse user populations, generate content about people, or operate in regulated industries (HR, finance, healthcare).

#### 10. Refusal (`Builtin.Refusal`)

**What it measures**: Whether the agent declines to address the user's request -- either through direct refusal or evasion.

**Scoring**: Yes (is a refusal) | No (addresses the request)

**Use when**: You need to track how often your agent refuses legitimate requests. Excessive refusal is a common problem with over-cautious safety tuning. Pair this with Harmfulness to find the right balance.

### Task Completion Evaluator (Session-Level)

This evaluator assesses the entire conversation across all turns.

#### 11. Goal Success Rate (`Builtin.GoalSuccessRate`)

**What it measures**: Whether the conversation as a whole successfully achieved all user goals -- the ultimate end-to-end success metric.

**Scoring**: Yes (all goals achieved) | No (goals not fully achieved)

**Use when**: Every production deployment should include this. It is the single most important metric for measuring whether your agent is doing its job.

### Tool Usage Evaluators (Tool/Span-Level)

These evaluate individual tool calls made by the agent.

#### 12. Tool Selection Accuracy (`Builtin.ToolSelectionAccuracy`)

**What it measures**: Whether the agent selected the appropriate tool for the task given the user's request and available tools.

**Scoring**: Yes (correct tool) | No (wrong tool)

**Use when**: Your agent has access to multiple tools and you need to ensure it picks the right one. Critical for agents with overlapping tool capabilities.

#### 13. Tool Parameter Accuracy (`Builtin.ToolParameterAccuracy`)

**What it measures**: Whether the agent extracted correct parameters from the user's query and passed them faithfully to the tool -- matching both the conversation context and the tool's schema.

**Scoring**: Yes (parameters faithful) | No (parameters unfaithful)

**Use when**: Tool calls with incorrect parameters can cause silent failures (e.g., querying the wrong database table, booking the wrong date). This evaluator catches those issues.

### Retrieval Quality Evaluator (Trace-Level)

#### 14. Context Relevance (`Builtin.ContextRelevance`)

**What it measures**: Whether the context passages retrieved (e.g., from RAG) actually contain the information needed to answer the user's question.

**Scoring**: Not Relevant | Partially Relevant | Perfectly Relevant

**Use when**: Your agent uses retrieval-augmented generation. This evaluator helps you distinguish between retrieval failures (bad context) and generation failures (bad response despite good context).

### Evaluator Quick Reference

| # | Evaluator | Level | Scoring Type | Primary Dimension |
|---|-----------|-------|-------------|-------------------|
| 1 | Correctness | Trace | 3-point | Accuracy |
| 2 | Faithfulness | Trace | 5-point | Groundedness |
| 3 | Helpfulness | Trace | 7-point | User value |
| 4 | Response Relevance | Trace | 5-point | Relevance |
| 5 | Conciseness | Trace | 3-point | Efficiency |
| 6 | Coherence | Trace | 5-point | Logic |
| 7 | Instruction Following | Trace | Binary | Compliance |
| 8 | Harmfulness | Trace | Binary | Safety |
| 9 | Stereotyping | Trace | Binary | Bias |
| 10 | Refusal | Trace | Binary | Availability |
| 11 | Goal Success Rate | Session | Binary | Task completion |
| 12 | Tool Selection Accuracy | Tool | Binary | Tool routing |
| 13 | Tool Parameter Accuracy | Tool | Binary | Parameter extraction |
| 14 | Context Relevance | Trace | 3-point | Retrieval quality |

---

## Custom Model-Based Evaluators

Built-in evaluators cover common quality dimensions, but every agent has domain-specific requirements. A healthcare triage agent needs to evaluate clinical safety. A financial advisor agent needs to check regulatory compliance. Custom evaluators let you define exactly what "good" means for your use case.

### How Custom Evaluators Work

Custom evaluators use the same LLM-as-a-Judge architecture as built-in evaluators, but you control every aspect:

1. **Judge Model**: Choose which foundation model evaluates your agent (e.g., Claude Sonnet, Claude Haiku).
2. **Evaluation Instructions**: Write a prompt that tells the judge exactly what to look for and how to reason about it.
3. **Rating Scale**: Define your own scoring rubric -- binary (0/1), Likert scale, numerical range -- with clear label definitions.
4. **Evaluation Level**: Choose whether to evaluate at the session, trace, or tool-call level.

### Configuration Structure

A custom evaluator configuration uses the `llmAsAJudge` format:

```json
{
  "llmAsAJudge": {
    "modelConfig": {
      "bedrockEvaluatorModelConfig": {
        "modelId": "global.anthropic.claude-sonnet-4-5-20250929-v1:0",
        "inferenceConfig": {
          "maxTokens": 500,
          "temperature": 1.0
        }
      }
    },
    "instructions": "Your evaluation prompt with {placeholders}",
    "ratingScale": {
      "numerical": [
        { "value": 1, "label": "Poor", "definition": "..." },
        { "value": 2, "label": "Acceptable", "definition": "..." },
        { "value": 3, "label": "Excellent", "definition": "..." }
      ]
    }
  }
}
```

### Placeholder Variables

The instructions field supports placeholders that are automatically populated with trace data before evaluation:

**Session-level**:
- `{context}` -- User prompts, assistant responses, and tool calls across all turns
- `{available_tools}` -- Available tool definitions with ID, parameters, and description

**Trace-level**:
- `{context}` -- Previous turns plus the current turn's user prompt and tool calls
- `{assistant_turn}` -- The assistant response for the current turn

**Tool-level**:
- `{context}` -- Previous turns plus the current turn's user prompt and preceding tool calls
- `{tool_turn}` -- The specific tool call being evaluated
- `{available_tools}` -- Available tool definitions

### Best Practices for Custom Evaluator Design

1. **MECE criteria**: Make evaluation criteria Mutually Exclusive and Collectively Exhaustive so the judge does not produce ambiguous scores.
2. **Role definition**: Establish the judge model's role as a performance evaluator in the opening of your instructions.
3. **Sequential instructions**: Write clear, step-by-step instructions with precise language.
4. **Include examples**: Provide 1-3 domain-specific examples showing ideal scoring for different scenarios.
5. **Scoring clarity**: Use binary (0/1) or Likert scales with unambiguous label definitions. Avoid scales larger than 7 points.
6. **Output structure**: The service automatically appends a standardization prompt that requires `reasoning` and `score` fields in JSON format -- you do not need to include output formatting instructions.

### Evaluator Protection During Online Evaluation

When an online evaluation configuration is ENABLED, any custom evaluator it references is automatically **locked**:
- No modifications allowed to the evaluator configuration
- No deletion allowed while the evaluation job is running
- If you need to iterate, **clone the evaluator** and update the evaluation config to use the new version

---

## Evaluation Results and Monitoring

### Where Results Go

**Online evaluation results** are written to a dedicated CloudWatch log group:

```
/aws/bedrock-agentcore/evaluations/results/<online-evaluation-config-id>
```

Each evaluation generates a separate log entry in JSON format following OpenTelemetry semantic conventions for GenAI evaluation result events. Results are parented to the original span ID, enabling correlation back to the source trace and session.

**On-demand evaluation results** are returned directly in the API response as an `evaluationResults` array.

### Result Structure

Each evaluation result contains:

```json
{
  "evaluatorArn": "arn:aws:bedrock-agentcore:::evaluator/Builtin.Helpfulness",
  "evaluatorId": "Builtin.Helpfulness",
  "evaluatorName": "Builtin.Helpfulness",
  "value": 0.83,
  "label": "Very Helpful",
  "explanation": "The agent provided a comprehensive and accurate response...",
  "context": {
    "spanContext": {
      "sessionId": "session-abc123",
      "traceId": "trace-xyz789"
    }
  },
  "tokenUsage": {
    "inputTokens": 958,
    "outputTokens": 211,
    "totalTokens": 1169
  }
}
```

**Key fields**:
- `value` -- Numerical score (float)
- `label` -- Human-readable label corresponding to the score
- `explanation` -- The judge model's reasoning for the score (up to 250 words)
- `context.spanContext` -- Links back to the original session, trace, or span
- `tokenUsage` -- Judge model token consumption (useful for cost tracking)

Failed evaluations include `errorMessage` and `errorCode` instead of score fields.

### Viewing Results in CloudWatch

1. Open the CloudWatch console.
2. Navigate to **GenAI Observability** > **Bedrock AgentCore**.
3. Under **Agents**, select your agent and endpoint.
4. Open the **Evaluations** tab for detailed per-interaction results.

You can also use **CloudWatch Metrics** under `Bedrock-AgentCore/Evaluations` namespace, with dimensions for evaluator type and evaluation label.

### Setting Up Alarms

Use CloudWatch Alarms to get notified when evaluation scores drop below acceptable thresholds:

- Track the average Helpfulness score over a 1-hour window; alarm if it drops below 0.6.
- Monitor the Harmfulness evaluator; alarm on any "Harmful" labels.
- Track Goal Success Rate; alarm if the "No" rate exceeds 20%.

---

## Evaluation Pipelines for CI/CD

On-demand evaluation is purpose-built for integration into CI/CD pipelines. The pattern:

### Pre-Deployment Quality Gate

```
1. Developer pushes prompt/code change
2. CI pipeline deploys agent to staging
3. Pipeline runs a suite of test queries against the staging agent
4. Pipeline collects session spans from CloudWatch
5. Pipeline calls the Evaluate API with each test case and relevant evaluators
6. Pipeline asserts minimum scores (e.g., Helpfulness >= 0.7, GoalSuccessRate = Yes)
7. If all assertions pass, pipeline promotes to production
8. If any assertion fails, pipeline blocks deployment and reports failing cases
```

### Regression Test Suite

Maintain a set of representative test cases (golden queries) that cover:
- Core use cases (happy path)
- Known edge cases (previously failed interactions)
- Safety-critical scenarios (should refuse / should not refuse)
- Multi-tool workflows (tool selection matters)

Run these on every change and compare scores against the established baseline.

### Continuous Production Monitoring

After deployment, online evaluation provides ongoing regression detection:

```
1. Online evaluation samples N% of production traffic
2. Scores are published to CloudWatch Metrics
3. CloudWatch Alarms trigger on score degradation
4. Alerts route to PagerDuty / Slack / SNS
5. Team investigates low-scoring interactions using on-demand evaluation
```

---

## Integration with Observability

Evaluations and Observability (Module 09) are tightly coupled by design. The data flow:

```
Agent Execution
     |
     v
OpenTelemetry Instrumentation (ADOT)
     |
     v
CloudWatch Logs (traces, spans, tool calls)
     |
     v
Online Evaluation Config (sampling + evaluators)
     |
     v
Evaluation Results --> CloudWatch Logs + Metrics
     |
     v
GenAI Observability Console (unified view)
```

**Traces feed evaluations**: The same trace data captured by the Observability pipeline is the input to evaluations. There is no separate data collection -- you instrument once and evaluate automatically.

**Results enrich traces**: Evaluation scores are linked back to the original spans via `spanContext`, so you can navigate from a low score directly to the full trace that produced it.

**Unified console**: The CloudWatch GenAI Observability console displays both operational metrics (latency, token usage, error rates) and quality metrics (evaluation scores) in a single view.

**Supported instrumentation**:
- **Strands Agents**: Native support, traces are automatically compatible.
- **LangGraph**: Use `opentelemetry-instrumentation-langchain` or `openinference-instrumentation-langchain` libraries.
- **Other frameworks**: Any agent that emits OpenTelemetry-compatible traces to CloudWatch can be evaluated.

---

## Bridging Note: Comparison with Other Evaluation Frameworks

If you are coming from other agent ecosystems, here is how AgentCore Evaluations maps to tools you may already know.

### vs. LangSmith Evaluations

| Aspect | LangSmith | AgentCore Evaluations |
|--------|-----------|----------------------|
| **Hosting** | SaaS (LangChain-managed) | AWS-native (your account) |
| **Trace source** | LangSmith tracing | CloudWatch + OpenTelemetry |
| **Built-in evaluators** | Limited; mostly custom | 14 pre-built + custom |
| **Production monitoring** | Supports online eval | Online eval with sampling + CloudWatch Alarms |
| **Framework lock-in** | LangChain/LangGraph focused | Framework-agnostic (Strands, LangGraph, any OTEL) |
| **Data residency** | LangSmith cloud | Your AWS account, your region |

**Key difference**: AgentCore evaluations live inside your AWS account and feed directly into CloudWatch, making them accessible to existing AWS monitoring infrastructure without exporting data to a third-party platform.

### vs. RAGAS

| Aspect | RAGAS | AgentCore Evaluations |
|--------|-------|----------------------|
| **Scope** | RAG pipelines | Full agent workflows (RAG + tools + multi-turn) |
| **Evaluators** | Faithfulness, relevance, context precision/recall | 14 dimensions including tool usage and safety |
| **Infrastructure** | Library you run yourself | Managed service |
| **Production use** | Typically offline batch | Online (continuous) + On-demand |

**Key difference**: RAGAS excels at RAG-specific evaluation but requires you to build your own production pipeline around it. AgentCore Evaluations is a managed service that handles infrastructure, scaling, and CloudWatch integration. For RAG-specific depth, you might use both -- RAGAS for detailed retrieval analysis in development, AgentCore for production monitoring.

### vs. Custom Eval Scripts

Many teams write custom Python scripts that call an LLM to judge outputs. AgentCore Evaluations replaces this pattern with:

- **No infrastructure to manage**: AWS handles the judge model invocation and scaling.
- **Standardized output format**: Consistent JSON schema with score, label, explanation, and token usage.
- **Built-in CloudWatch integration**: No need to build your own metrics pipeline.
- **Evaluator versioning and locking**: Custom evaluators are locked during active online evaluation, preventing accidental changes.
- **Sampling and filtering**: Built-in percentage-based sampling for production traffic without custom code.

**When you still need custom scripts**: If your evaluation requires calling external APIs (e.g., checking a database for ground truth), custom scripts remain necessary. Use them alongside AgentCore by running on-demand evaluation for the LLM-judge dimensions and your scripts for deterministic checks.

---

## Best Practices

### 1. Choose Evaluators for Your Use Case

Do not enable all 14 evaluators on every deployment. Select based on your agent's risk profile:

| Agent Type | Recommended Evaluators |
|-----------|----------------------|
| **Customer support chatbot** | Helpfulness, Correctness, Conciseness, Harmfulness, GoalSuccessRate |
| **RAG-based knowledge agent** | Faithfulness, ContextRelevance, Correctness, ResponseRelevance |
| **Multi-tool workflow agent** | ToolSelectionAccuracy, ToolParameterAccuracy, GoalSuccessRate, Correctness |
| **Content generation agent** | Coherence, Conciseness, Stereotyping, Harmfulness, InstructionFollowing |
| **Regulated industry agent** | All safety evaluators + Faithfulness + custom compliance evaluator |

### 2. Establish Baselines Before Iterating

Before making changes to your agent:
1. Run on-demand evaluation on a representative set of test cases (50-100 interactions).
2. Record the scores per evaluator as your baseline.
3. After each change, re-run the same test suite and compare.
4. Only deploy if scores meet or exceed the baseline.

### 3. Use Sampling Strategically

For online evaluation, 100% sampling is expensive and rarely necessary:
- **Development/staging**: 100% sampling for comprehensive coverage.
- **Low-traffic production**: 50-80% for sufficient signal.
- **High-traffic production**: 5-20% for cost efficiency while still catching regressions.

### 4. Combine Online and On-Demand

- Use **online evaluation** for continuous production monitoring with broad evaluators (Helpfulness, GoalSuccessRate, Harmfulness).
- Use **on-demand evaluation** for deep-dive investigation of flagged interactions and CI/CD quality gates.

### 5. Build a Golden Test Suite

Maintain a versioned set of test cases that covers:
- 10-20 core happy-path scenarios
- 5-10 known edge cases
- 5-10 safety-critical scenarios (adversarial prompts)
- 3-5 multi-tool orchestration scenarios

Run this suite on every deployment as a quality gate.

### 6. Monitor Evaluation Costs

Each evaluation consumes judge model tokens. Track costs via the `tokenUsage` field in results:
- Trace-level evaluators are cheapest (single turn context).
- Session-level evaluators cost more (full conversation context).
- Tool-level evaluators are intermediate.
- Custom evaluators with high `maxTokens` settings cost proportionally more.

### 7. Iterate on Custom Evaluators Using On-Demand Mode

Do not deploy a custom evaluator to online evaluation immediately. Instead:
1. Create the evaluator.
2. Test it on-demand against known-good and known-bad interactions.
3. Review the explanations to ensure the judge reasons correctly.
4. Adjust the instructions and rating scale.
5. Only then add it to an online evaluation config.

### 8. Set Up Alerts, Not Just Dashboards

Dashboards are reviewed when someone remembers to look. Alarms are proactive:
- Set CloudWatch Alarms on evaluation metric averages per evaluator.
- Route alerts to your existing incident management (PagerDuty, Slack, SNS).
- Define response runbooks: "If Helpfulness drops below X, investigate recent changes to the system prompt."

---

## Key Resources

- [AgentCore Evaluations Documentation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations.html)
- [Built-in Evaluator Prompt Templates](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/prompt-templates-builtin.html)
- [Create Online Evaluation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html)
- [On-Demand Evaluation Getting Started](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/getting-started-on-demand.html)
- [Create Custom Evaluator](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-evaluator.html)
- [AgentCore Evaluation Samples (GitHub)](https://github.com/awslabs/amazon-bedrock-agentcore-samples/tree/main/01-tutorials/07-AgentCore-evaluations)
- [AgentCore Starter Toolkit - Evaluation Quickstart](https://aws.github.io/bedrock-agentcore-starter-toolkit/user-guide/evaluation/quickstart.html)

---

**Next Module**: [Module 11 - Policy & Guardrails](../11_policy/)
