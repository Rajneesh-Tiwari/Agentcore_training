# Module 09 -- Observability

> **Goal**: Understand why observability is non-negotiable for AI agents, how Amazon
> Bedrock AgentCore provides native OTEL-compatible tracing and monitoring powered by
> CloudWatch, and how to instrument, debug, and continuously evaluate your agents in
> production. By the end of this module you should be able to add custom
> instrumentation to an agent, read a trace waterfall, and set up alerting on key
> metrics.

---

## Table of Contents

1. [Why Observability Is Critical for AI Agents](#1-why-observability-is-critical-for-ai-agents)
2. [AgentCore Observability -- Feature Overview](#2-agentcore-observability--feature-overview)
3. [Telemetry Model: Sessions, Traces, and Spans](#3-telemetry-model-sessions-traces-and-spans)
4. [CloudWatch Integration](#4-cloudwatch-integration)
5. [Instrumenting Your Agent](#5-instrumenting-your-agent)
6. [Trace Inspection and Debugging](#6-trace-inspection-and-debugging)
7. [Sensitive Data Filtering](#7-sensitive-data-filtering)
8. [Integration with Evaluations](#8-integration-with-evaluations)
9. [Bridging Note: AgentCore Observability vs. LangSmith](#9-bridging-note-agentcore-observability-vs-langsmith)
10. [Best Practices](#10-best-practices)
11. [Summary Cheat Sheet](#11-summary-cheat-sheet)

---

## 1. Why Observability Is Critical for AI Agents

Traditional software is deterministic -- the same input always produces the same output.
AI agents are fundamentally different:

| Challenge | Why It Makes Observability Hard |
|-----------|-------------------------------|
| **Non-deterministic behavior** | The same prompt can produce different tool-call sequences, reasoning paths, and final answers across invocations. You cannot rely on unit tests alone to guarantee correctness. |
| **Complex tool chains** | An agent may chain 5-10 tool calls in a single turn. A failure in step 3 may manifest as a wrong answer in step 7. Without end-to-end traces, root-cause analysis is guesswork. |
| **Multi-turn state** | Agents accumulate context across turns. A subtle memory corruption in turn 2 can cause a catastrophic failure in turn 15. You need session-level visibility. |
| **Token economics** | LLM calls are metered by token. A verbose system prompt or a retry loop can silently inflate costs. Token-level metrics are essential for budgeting. |
| **Latency variability** | Tool calls to external APIs, model inference, and memory retrieval all introduce variable latency. Without span-level timing, you cannot identify bottlenecks. |
| **Safety and compliance** | Agents acting autonomously (booking flights, creating tickets, sending emails) require an auditable record of every decision and action taken. |
| **Quality drift** | Model updates, prompt changes, or new tool integrations can degrade quality silently. Continuous monitoring catches regressions before users do. |

**Bottom line**: If you cannot see what your agent is doing, you cannot trust it in
production. Observability is not a nice-to-have -- it is the foundation of production
readiness for agentic systems.

---

## 2. AgentCore Observability -- Feature Overview

AgentCore Observability is a dedicated service that gives developers complete visibility
into agent workflows. It is not a bolt-on -- telemetry collection points are embedded
throughout every AgentCore service.

### 2.1 Core Capabilities

```
+------------------------------------------------------------------+
|                 AGENTCORE OBSERVABILITY                           |
|                                                                  |
|  +--------------+  +----------------+  +---------------------+   |
|  |  TELEMETRY   |  |  DASHBOARDS    |  |  TRACE INSPECTION   |   |
|  |  Collection  |  |  (CloudWatch)  |  |  (step-by-step)     |   |
|  |              |  |                |  |                     |   |
|  | - Metrics    |  | - Token usage  |  | - Execution paths   |   |
|  | - Traces     |  | - Latency      |  | - Tool call args    |   |
|  | - Spans      |  | - Error rates  |  | - LLM responses     |   |
|  | - Logs       |  | - Session count|  | - Error details     |   |
|  +--------------+  +----------------+  +---------------------+   |
|                                                                  |
|  +--------------+  +----------------+  +---------------------+   |
|  |  METADATA    |  |  SENSITIVE     |  |  EVALUATIONS        |   |
|  |  TAGGING     |  |  DATA FILTER   |  |  INTEGRATION        |   |
|  |              |  |                |  |                     |   |
|  | - Session ID |  | - PII masking  |  | - Online scoring    |   |
|  | - Custom     |  | - Payload      |  | - LLM-as-judge     |   |
|  |   attributes |  |   filtering    |  | - Custom evaluators |   |
|  | - Baggage    |  | - Attribute    |  | - Quality signals   |   |
|  |   propagation|  |   redaction    |  |   in dashboard      |   |
|  +--------------+  +----------------+  +---------------------+   |
+------------------------------------------------------------------+
        |                    |                     |
        v                    v                     v
   OpenTelemetry       Amazon CloudWatch      Any OTEL-compatible
   (OTEL format)       (native storage)       monitoring stack
```

### 2.2 Feature Matrix

| Feature | Description |
|---------|-------------|
| **OTEL-compatible telemetry** | All telemetry is emitted in standardized OpenTelemetry format. Works with any OTEL-compatible backend (Datadog, Grafana, Splunk, etc.) in addition to CloudWatch. |
| **Step-by-step trajectory visualization** | The CloudWatch GenAI Observability dashboard renders the full execution graph of a trace: every LLM call, tool invocation, memory read/write, and policy check as a visual waterfall. |
| **Metadata tagging** | Attach custom attributes to spans and traces (user ID, experiment variant, deployment version). Propagate context across services via W3C `traceparent`, X-Ray `X-Amzn-Trace-Id`, and OTEL `baggage` headers. |
| **Custom scoring** | Evaluations service applies LLM-as-judge scoring to traces in real time (online) or in batch (on-demand). Scores surface in the Observability dashboard alongside the raw traces. |
| **Debugging filters** | Filter traces by service name, error type, session ID, latency range, or custom attributes in CloudWatch Transaction Search. |
| **Sensitive data filtering** | Prevent exposure of PII and confidential data by filtering sensitive information from observability attributes and payloads before they reach storage. |
| **Built-in metrics** | AgentCore automatically emits key metrics (invocations, latency, errors, throttles, session count, CPU/memory usage) without any code changes. Token usage requires framework-level OTEL instrumentation (e.g., Strands with `[otel]`). |
| **Custom instrumentation** | Add your own spans, metrics, and logs via ADOT (AWS Distro for OpenTelemetry) SDK for framework-specific or business-specific telemetry. |

### 2.3 Telemetry Collection Points

Every AgentCore service emits telemetry. Here is what each service contributes:

| Service | Metrics Emitted | Spans / Logs |
|---------|----------------|-------------|
| **Runtime** | Invocations, Latency, Errors (system/user), Throttles, Session Count, CPU/Memory usage | Application logs (stdout/stderr), OTEL structured logs, invocation spans |
| **Gateway** | Invocations, Latency, Errors, Throttles | Tool-call spans with request/response payloads |
| **Memory** | Read/write operation metrics | Spans and logs for memory operations (optional, enable per resource) |
| **Code Interpreter** | Invocations, Latency, Errors, Session Duration, CPU/Memory | Spans per operation (Start/Invoke/Stop), application logs with payloads |
| **Browser** | Invocations, Latency, Errors, Session Duration, Takeover metrics | Spans per operation (Start/Stop/Connect), session logs |
| **Identity** | Invocations, Latency, Errors | Spans for token operations (GetWorkloadAccessToken, etc.) |
| **Policy** | Policy evaluation metrics | Decision audit logs |
| **Agent Code** | Custom metrics via ADOT | Custom spans, traces, and logs defined in your code |

---

## 3. Telemetry Model: Sessions, Traces, and Spans

AgentCore's telemetry follows the OpenTelemetry data model with three hierarchical
layers:

```
SESSION (complete user-agent interaction)
  |
  +-- TRACE 1 (single request-response cycle)
  |     |
  |     +-- Span: "process user query"          (root span)
  |     |     |
  |     |     +-- Span: "retrieve memory"        (child span)
  |     |     +-- Span: "invoke LLM"             (child span)
  |     |     |     |
  |     |     |     +-- Span: "model inference"   (grandchild)
  |     |     |
  |     |     +-- Span: "tool: search_jira"       (child span)
  |     |     |     |
  |     |     |     +-- Span: "policy check"      (grandchild)
  |     |     |     +-- Span: "gateway call"      (grandchild)
  |     |     |
  |     |     +-- Span: "invoke LLM" (2nd call)   (child span)
  |     |     +-- Span: "format response"          (child span)
  |     |
  |     +-- Latency: 2,340 ms
  |     +-- Token usage: 1,247 input / 312 output
  |
  +-- TRACE 2 (next turn in the conversation)
  |     |
  |     +-- ...
  |
  +-- Session duration: 4m 23s
  +-- Total traces: 5
```

### 3.1 Sessions

A session represents the complete interaction context between a user and an agent.

- Identified by a unique `session.id` (passed via `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id` header or OTEL baggage)
- Encapsulates conversation history, state, and resource allocation
- Enables grouping all traces from a single conversation

### 3.2 Traces

A trace is a detailed record of a single request-response cycle.

- Begins when the agent receives an invocation and ends when the final response is returned
- Contains all processing steps, tool invocations, LLM calls, and error information
- Key attributes: `aws.operation.name`, `aws.resource.arn`, `aws.request_id`, `session.id`, `latency_ms`, `error_type`

### 3.3 Spans

A span is the smallest measurable unit of work within an agent's execution.

Every span carries:

| Attribute | Description |
|-----------|-------------|
| **Operation name** | The function or process being executed |
| **Start/end timestamps** | Exact timing of the operation |
| **Parent-child relationships** | How operations nest hierarchically |
| **Tags and attributes** | Contextual metadata (custom key-value pairs) |
| **Events** | Significant occurrences during the span |
| **Status** | Success, failure, or completion state |
| **Resource utilization** | Processing time, token counts |

---

## 4. CloudWatch Integration

All observability data flows into Amazon CloudWatch. This provides a single pane of
glass for monitoring agents alongside the rest of your AWS infrastructure.

### 4.1 Where Data Lives in CloudWatch

| Data Type | CloudWatch Location | Description |
|-----------|-------------------|-------------|
| **Application logs** | `/aws/bedrock-agentcore/runtimes/<agent_id>-<endpoint>/[runtime-logs]` | Agent stdout/stderr, runtime errors |
| **OTEL structured logs** | `/aws/bedrock-agentcore/runtimes/<agent_id>-<endpoint>/otel-rt-logs` | Structured execution logs with trace correlation |
| **Spans / Traces** | `aws/spans` (default) | Trace and span data viewable in Transaction Search |
| **Metrics** | `bedrock-agentcore` namespace | All built-in and custom metrics |
| **Vended logs** | `/aws/vendedlogs/bedrock-agentcore/<resource-id>` | Resource usage logs (1-second granularity) |

### 4.2 Key Metrics in the CloudWatch Namespace

All runtime metrics are **batched at 1-minute intervals**.

#### Invocation and Performance Metrics

| Metric | Unit | What It Tells You |
|--------|------|------------------|
| **Invocations** | Count | Total API requests to the agent. Track throughput trends. |
| **Latency** | Milliseconds | End-to-end time from request receipt to final response token. Key SLA metric. |
| **Session Count** | Count | Total active sessions. Use for capacity planning and engagement monitoring. |

#### Error and Throttling Metrics

| Metric | Unit | What It Tells You |
|--------|------|------------------|
| **System Errors** | Count | Server-side failures (HTTP 500). Sustained high values indicate infrastructure issues. |
| **User Errors** | Count | Client-side errors (HTTP 400-409). Indicates bad requests needing caller-side fixes. |
| **Total Errors** | Percentage | Combined error rate as % of invocations. Primary health indicator. |
| **Throttles** | Count | Requests rejected due to TPS/quota limits (HTTP 429). Indicates need for quota increase. |

#### Resource Usage Metrics (Vended)

| Metric | Unit | Dimensions |
|--------|------|-----------|
| **CPUUsed-vCPUHours** | vCPU-Hours | Per agent, per account |
| **MemoryUsed-GBHours** | GB-Hours | Per agent, per account |

#### Error Type Codes

| Code | HTTP Status | Meaning |
|------|------------|---------|
| `InvocationError.Validation` | 400 | Invalid request payload |
| `InvocationError.AccessDenied` | 403 | Missing permissions |
| `InvocationError.ResourceNotFound` | 404 | Agent or endpoint not found |
| `InvocationError.Conflict` | 409 | Resource state conflict |
| `InvocationError.Throttling` | 429 | Rate limit exceeded |
| `InvocationError.Internal` | 500 | AgentCore internal error |
| `InvocationError.ServiceQuota` | 402 | Service quota exceeded |

### 4.3 The GenAI Observability Dashboard

The CloudWatch console provides a purpose-built **GenAI Observability Dashboard**
accessible at:

```
https://console.aws.amazon.com/cloudwatch/home#gen-ai-observability
```

The dashboard has three main views:

1. **Agents View** -- All agents with aggregate runtime metrics (invocations, latency,
   errors, sessions)
2. **Sessions View** -- All sessions across agents, filterable by session ID, agent,
   or time range
3. **Traces View** -- Individual trace details with full span waterfall, tool call
   arguments, LLM inputs/outputs, and error details

The dashboard also includes:
- Trace visualizations (execution graph)
- Graphs for custom span metrics
- Error breakdowns by type
- Latency distribution charts

### 4.4 Log Delivery Destinations

By default, logs go to CloudWatch Logs. You can also configure delivery to:

- **Amazon S3** -- for long-term archival and batch analytics
- **Amazon Data Firehose** -- for streaming to third-party analytics platforms

---

## 5. Instrumenting Your Agent

AgentCore provides two levels of instrumentation:

1. **Built-in (zero-code)** -- AgentCore automatically emits metrics and basic spans for
   all managed resources
2. **Custom (ADOT SDK)** -- You instrument your agent code with the AWS Distro for
   OpenTelemetry to add custom spans, attributes, and metrics

### 5.1 Prerequisites

- **CloudWatch Transaction Search** must be enabled (one-time account setup)
- **ADOT SDK** installed: `pip install aws-opentelemetry-distro>=0.10.0`
- **Framework OTEL support**: Strands (`strands-agents[otel]`), LangChain
  (`opentelemetry-instrumentation-langchain`), or any OpenInference-compatible library

### 5.2 Enabling ADOT for AgentCore-Hosted Agents

**Step 1**: Add ADOT to `requirements.txt`:

```
aws-opentelemetry-distro>=0.10.0
boto3
strands-agents[otel]
```

**Step 2**: Wrap your entrypoint with auto-instrumentation:

```bash
# In your Dockerfile CMD or startup script
opentelemetry-instrument python my_agent.py
```

Or in a Dockerfile:

```dockerfile
CMD ["opentelemetry-instrument", "python", "main.py"]
```

That is it for agents running on AgentCore Runtime. ADOT auto-discovers the framework
instrumentation libraries and starts emitting traces, spans, and metrics to CloudWatch.

### 5.3 Enabling ADOT for Agents Outside AgentCore

If your agent runs on EC2, ECS, or your own infrastructure but you want to send
telemetry to AgentCore Observability, set these environment variables:

```bash
# AWS credentials
export AWS_ACCOUNT_ID=<account_id>
export AWS_REGION=<region>

# Enable AgentCore observability
export AGENT_OBSERVABILITY_ENABLED=true

# ADOT configuration
export OTEL_PYTHON_DISTRO=aws_distro
export OTEL_PYTHON_CONFIGURATOR=aws_configurator
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_TRACES_EXPORTER=otlp

# Resource attributes (identify your agent)
export OTEL_RESOURCE_ATTRIBUTES="service.name=my-agent,aws.log.group.names=/aws/bedrock-agentcore/runtimes/my-agent-id,cloud.resource_id=arn:aws:bedrock-agentcore:us-west-2:123456789012:runtime/my-agent"

# Log routing
export OTEL_EXPORTER_OTLP_LOGS_HEADERS="x-aws-log-group=/aws/bedrock-agentcore/runtimes/my-agent-id,x-aws-log-stream=runtime-logs,x-aws-metric-namespace=bedrock-agentcore"
```

Then launch with auto-instrumentation:

```bash
opentelemetry-instrument python my_agent.py
```

### 5.4 Adding Custom Spans and Metadata

Beyond auto-instrumentation, you can add domain-specific telemetry:

```python
from opentelemetry import trace, baggage, context
from opentelemetry.trace import StatusCode

tracer = trace.get_tracer("my-agent.custom")

def process_order(order_id: str, session_id: str):
    # Propagate session ID via baggage
    ctx = baggage.set_baggage("session.id", session_id)
    token = context.attach(ctx)

    try:
        with tracer.start_as_current_span("process_order") as span:
            # Add custom attributes for filtering and debugging
            span.set_attribute("order.id", order_id)
            span.set_attribute("order.type", "premium")
            span.set_attribute("deployment.version", "v2.3.1")

            # Child span for a specific step
            with tracer.start_as_current_span("validate_inventory") as child:
                child.set_attribute("warehouse.region", "us-west-2")
                result = check_inventory(order_id)
                child.set_attribute("inventory.available", result.available)

                if not result.available:
                    child.set_status(StatusCode.ERROR, "Out of stock")
                    child.add_event("inventory_check_failed", {
                        "order_id": order_id,
                        "requested_quantity": result.requested,
                    })
    finally:
        context.detach(token)
```

### 5.5 Distributed Trace Propagation Headers

When invoking an AgentCore agent, you can pass these headers to correlate traces
across services:

| Header | Format | Purpose |
|--------|--------|---------|
| `X-Amzn-Trace-Id` | `Root=1-...;Parent=...;Sampled=1` | AWS X-Ray distributed tracing |
| `traceparent` | `00-<trace-id>-<parent-id>-<flags>` | W3C standard trace propagation |
| `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id` | UUID | Session correlation in dashboards |
| `mcp-session-id` | UUID | MCP ecosystem trace correlation |
| `tracestate` | `vendor=value,...` | Vendor-specific tracing metadata |
| `baggage` | `key=value,...` | User-defined context propagation |

### 5.6 Using Third-Party Observability Platforms

If you prefer Datadog, Grafana, Langfuse, or another platform over CloudWatch, disable
ADOT's default CloudWatch export:

```bash
export DISABLE_ADOT_OBSERVABILITY=true
```

This unsets AgentCore's default ADOT environment variables, allowing you to configure
your own OTEL exporter endpoints. AgentCore's OTEL-compatible telemetry will flow to
your chosen backend instead.

**Supported third-party instrumentation libraries**:
- [OpenInference](https://github.com/Arize-ai/openinference) (Arize / Phoenix)
- [Openllmetry](https://github.com/traceloop/openllmetry) (Traceloop)
- [OpenLit](https://github.com/openlit/openlit)

---

## 6. Trace Inspection and Debugging

### 6.1 Viewing Traces in CloudWatch

1. Open the **CloudWatch console**
2. Navigate to **Transaction Search** (left panel)
3. Traces are stored in `aws/spans/default`
4. Filter by:
   - **Service name** (your agent's `service.name`)
   - **Error type** (`throttle`, `system`, `user`)
   - **Session ID**
   - **Time range**
   - **Latency threshold**
   - **Custom attributes** (any tags you added to spans)

5. Select a trace to view the **execution graph** -- a waterfall visualization showing
   every span, its duration, parent-child relationships, and status.

### 6.2 What a Trace Reveals

When you open a trace, you can inspect:

```
TRACE: abc-123-def-456
|
|-- InvokeAgentRuntime [2,340ms]
|   |-- parse_input [12ms]
|   |-- retrieve_memory [89ms]              <-- slow? check memory store latency
|   |-- invoke_llm [1,102ms]                <-- biggest contributor to latency
|   |   |-- model: claude-3-sonnet
|   |   |-- tokens_in: 847, tokens_out: 231
|   |-- tool: search_jira [634ms]           <-- external API call
|   |   |-- policy_check [8ms] --> ALLOW
|   |   |-- gateway_call [621ms]
|   |   |   |-- request: {"project": "PROJ-A", "query": "open bugs"}
|   |   |   |-- response: {"issues": [...]}
|   |-- invoke_llm [412ms]                  <-- 2nd LLM call to synthesize
|   |-- format_response [18ms]
|
Total latency: 2,340ms
Errors: 0
```

### 6.3 Common Debugging Patterns

| Symptom | Where to Look | What to Check |
|---------|--------------|---------------|
| **High latency** | Trace waterfall | Which span is the bottleneck? LLM inference? External tool call? Memory retrieval? |
| **Wrong answer** | LLM spans | What was the prompt? What context was retrieved from memory? Did the right tool get called? |
| **Tool call failure** | Gateway spans | What error did the external API return? Was the policy check ALLOW or DENY? Were credentials valid? |
| **Unexpected tool choice** | LLM spans | What tools were available in the prompt? Was the tool description ambiguous? |
| **Session corruption** | Session-level trace view | Did traces within the session show divergent context? Is memory returning stale data? |
| **Cost spike** | Token usage metrics | Which agents/sessions are consuming the most tokens? Are there retry loops? |
| **Throttling** | Throttle metrics + spans | Which API is being throttled? AgentCore? External service? Need quota increase? |

### 6.4 Enabling Tracing for Specific Resources

Tracing is not enabled by default for all resource types. Here is how to enable it:

| Resource | How to Enable |
|----------|--------------|
| **Runtime agents** | Console: Agents Runtime page > select agent > Tracing pane > Edit > Enable |
| **Memory** | Console: Memory page > select resource > Tracing pane > Edit > Enable |
| **Built-in tools** | Console: Built-in tools page > select tool > Tracing pane > Edit > Enable |
| **Identity** | Console: Runtime/Gateway page > Identity tab > select resource > Tracing pane > Edit > Enable |

**Prerequisite**: CloudWatch Transaction Search must be enabled first (see Section 5.2).

---

## 7. Sensitive Data Filtering

Agents often process personal and confidential information (names, emails, SSNs, API
keys). You should prevent this data from leaking into your observability pipeline.

### 7.1 Best Practices for PII Protection

1. **Filter at the source** -- Configure your OTEL instrumentation to redact sensitive
   attributes before they are exported. Use OpenTelemetry span processors to strip or
   mask PII fields.

2. **Payload filtering** -- When logging request/response payloads, apply regex-based
   or ML-based PII detection to mask sensitive fields (emails, phone numbers, SSNs).

3. **Attribute redaction** -- Do not set span attributes that contain PII. Instead, use
   opaque identifiers (hashed user IDs, session tokens) that can be correlated in a
   secure backend.

4. **CloudWatch log protection** -- Use CloudWatch Logs data protection policies to
   automatically detect and mask sensitive data patterns in log groups.

5. **Access control** -- Restrict who can view observability data using IAM policies on
   CloudWatch log groups and the GenAI Observability dashboard.

### 7.2 Example: Custom Span Processor for PII Masking

```python
import re
from opentelemetry.sdk.trace import SpanProcessor

class PIIMaskingProcessor(SpanProcessor):
    """Masks PII patterns in span attributes before export."""

    PII_PATTERNS = {
        "email": re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'),
        "ssn": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
        "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
    }

    def on_end(self, span):
        for key, value in span.attributes.items():
            if isinstance(value, str):
                for pattern_name, pattern in self.PII_PATTERNS.items():
                    if pattern.search(value):
                        span._attributes[key] = pattern.sub(
                            f"[REDACTED-{pattern_name.upper()}]", value
                        )
```

---

## 8. Integration with Evaluations

AgentCore Observability and the Evaluations service form a closed loop: Observability
captures the raw traces, Evaluations scores them, and the results flow back into the
Observability dashboard.

### 8.1 How It Works

```
Agent executes
    |
    v
Traces captured via OTEL instrumentation
    |
    v
Traces stored in CloudWatch (Observability)
    |
    v
Evaluations service consumes traces
    |
    +---> Online evaluation: samples live traffic, scores in real time
    |     (detects quality degradation as it happens)
    |
    +---> On-demand evaluation: batch-processes collected traces
          (pre-deployment testing, regression analysis)
    |
    v
Scores stored alongside traces in Observability dashboard
    |
    v
Dashboards show quality signals: helpfulness, correctness, safety, goal success
```

### 8.2 Online Evaluations

Online evaluations monitor live production traffic continuously:

1. Traces are automatically captured during agent execution
2. A sampling mechanism selects traces for evaluation
3. Traces are converted to a unified format
4. **LLM-as-judge** scoring evaluates quality dimensions (helpfulness, correctness,
   safety, goal success rate)
5. Scores appear in the GenAI Observability dashboard

### 8.3 Evaluator Types

| Type | Scope | Example |
|------|-------|---------|
| **Built-in** | Public, maintained by AWS | `Builtin.Helpfulness` -- scores how helpful the agent's response was |
| **Custom** | Account-specific, IAM-controlled | Domain-specific criteria (e.g., "Did the agent follow the refund policy?") |

### 8.4 Supported Frameworks

Evaluations require OTEL or OpenInference instrumentation. Currently supported:
- **Strands Agents** (native OTEL support)
- **LangGraph** (via `opentelemetry-instrumentation-langchain`)
- Any framework instrumented with **OpenTelemetry** or **OpenInference**

> **Note**: Evaluations is currently in **preview**. See Module 10 for a deep dive.

---

## 9. Bridging Note: AgentCore Observability vs. LangSmith

If you have used **LangSmith** for observability with LangChain/LangGraph agents, here
is how AgentCore Observability compares:

| Dimension | LangSmith | AgentCore Observability |
|-----------|-----------|------------------------|
| **Hosting** | SaaS (LangChain-hosted) or self-hosted | Native AWS -- data stays in your CloudWatch account |
| **Data residency** | LangChain's cloud or your infra | Your AWS account, your region, your encryption keys |
| **Framework support** | LangChain/LangGraph (deep), others (limited) | Any OTEL-compatible framework (Strands, LangGraph, CrewAI, LlamaIndex, Google ADK, OpenAI Agents SDK) |
| **Trace format** | Proprietary LangSmith format | OpenTelemetry standard -- portable to any OTEL backend |
| **Dashboards** | LangSmith UI | CloudWatch GenAI Observability dashboard + custom CloudWatch dashboards |
| **Evaluations** | LangSmith evaluators (offline) | Online (real-time) + on-demand (batch) LLM-as-judge with built-in and custom evaluators |
| **Integration depth** | Deep for LangChain internals | Deep for all AgentCore services (Runtime, Gateway, Memory, Identity, Policy) |
| **Alerting** | Webhooks, limited built-in alerting | CloudWatch Alarms -- full AWS alerting ecosystem (SNS, Lambda, PagerDuty) |
| **Cost model** | Per-trace pricing | CloudWatch pricing (logs, metrics, traces) -- no separate observability fee |
| **IAM / access control** | LangSmith RBAC | AWS IAM -- granular permissions on log groups, metrics, dashboards |
| **Infrastructure monitoring** | Agent traces only | Agent traces + AWS infrastructure metrics (CPU, memory, network) in one place |

**The takeaway**: LangSmith excels at deep LangChain-specific introspection. AgentCore
Observability excels at **production operations** -- it is natively integrated with AWS
monitoring, supports any framework via OTEL, and combines agent traces with
infrastructure metrics in a single pane. If you are deploying on AgentCore, its
observability is the natural choice. If you need LangSmith-specific features alongside
AgentCore, you can disable ADOT and export to LangSmith (or run both in parallel).

---

## 10. Best Practices

### 10.1 What to Monitor

| Priority | Metric / Signal | Why |
|----------|----------------|-----|
| **P0 (critical)** | Error rate (Total Errors / Invocations) | Direct indicator of agent health. Alert if > 5%. |
| **P0** | Latency (p50, p95, p99) | User experience. Alert if p95 > your SLA threshold. |
| **P0** | Throttle rate | Indicates capacity issues. Alert on any sustained throttling. |
| **P1 (important)** | Token usage per session | Cost control. Alert on sessions exceeding budget thresholds. |
| **P1** | Session count trends | Capacity planning. Sudden spikes may indicate abuse or viral adoption. |
| **P1** | Evaluation scores (online) | Quality drift detection. Alert if helpfulness score drops below baseline. |
| **P2 (useful)** | Tool call success rate | Individual tool reliability. Track per-tool to find flaky integrations. |
| **P2** | Memory read/write latency | Context retrieval performance. Slow memory degrades agent quality. |
| **P2** | CPU/Memory resource usage | Right-sizing agents. Over-provisioning wastes money; under-provisioning causes OOMs. |

### 10.2 Alerting Recommendations

```
CloudWatch Alarm: "AgentErrorRateHigh"
  Metric: TotalErrors / Invocations (as percentage)
  Threshold: > 5% for 3 consecutive 1-minute periods
  Action: SNS --> PagerDuty / Slack

CloudWatch Alarm: "AgentLatencyHigh"
  Metric: Latency (p95)
  Threshold: > 10,000 ms for 5 consecutive 1-minute periods
  Action: SNS --> engineering channel

CloudWatch Alarm: "AgentThrottled"
  Metric: Throttles
  Threshold: > 0 for 3 consecutive 1-minute periods
  Action: SNS --> on-call + auto-create quota increase ticket
```

### 10.3 Debugging Workflow

When an issue is reported, follow this systematic workflow:

```
1. CHECK DASHBOARDS
   CloudWatch GenAI Observability --> Agents View
   - Is error rate elevated? Which agent?
   - Is latency spiked? When did it start?

2. NARROW TO SESSIONS
   Sessions View --> filter by time range + error status
   - Which sessions are affected?
   - Is it all users or specific ones?

3. INSPECT TRACES
   Traces View --> select a failing trace
   - Open the execution graph (waterfall)
   - Find the red (error) span
   - Read the error message and stack trace

4. DRILL INTO SPANS
   - What were the LLM inputs? Was the prompt malformed?
   - What did the tool return? Did the external API fail?
   - Was a policy DENY involved?
   - Was memory retrieval returning stale/wrong context?

5. CHECK LOGS
   CloudWatch Logs --> agent log group
   - Look for Python exceptions, timeouts, OOM errors
   - Correlate via trace_id and span_id

6. FIX AND VERIFY
   - Deploy fix --> monitor error rate drop
   - Run on-demand evaluation on new traces
   - Compare evaluation scores before and after
```

### 10.4 Naming Conventions

Establish consistent naming for clean dashboards:

| Resource | Convention | Example |
|----------|-----------|---------|
| Service name | `<team>-<agent-name>` | `support-ticket-agent` |
| Custom spans | `<domain>.<operation>` | `order.validate_inventory` |
| Custom attributes | `<domain>.<field>` | `order.id`, `customer.tier` |
| Log groups | Use AgentCore defaults | `/aws/bedrock-agentcore/runtimes/<agent-id>` |

### 10.5 Cost Management

- CloudWatch charges for log ingestion, storage, metrics, and trace queries
- Use **sampling** for high-throughput agents (configure via X-Ray indexing rules)
- Set **log retention policies** to avoid unbounded storage costs
- Use **metric filters** instead of querying raw logs for recurring analysis

---

## 11. Summary Cheat Sheet

| Topic | Key Takeaway |
|-------|-------------|
| **Telemetry format** | OpenTelemetry (OTEL) standard -- portable to any backend |
| **Storage** | Amazon CloudWatch (metrics, traces, logs) |
| **Instrumentation** | ADOT SDK (`aws-opentelemetry-distro`) + auto-instrumentation via `opentelemetry-instrument` |
| **Dashboard** | CloudWatch GenAI Observability -- Agents, Sessions, Traces views |
| **Key metrics** | Built-in: Invocations, Latency, Errors, Throttles, Session Count, CPU/Memory. Token usage requires framework instrumentation (e.g., Strands with OTEL). |
| **Trace propagation** | W3C `traceparent`, X-Ray `X-Amzn-Trace-Id`, OTEL `baggage`, session ID header |
| **PII protection** | Filter sensitive data from attributes/payloads; use CloudWatch data protection |
| **Evaluations** | Online (real-time) + on-demand (batch) scoring feeds back into dashboard |
| **Third-party** | Set `DISABLE_ADOT_OBSERVABILITY=true` to use Datadog, Grafana, Langfuse, etc. |
| **Alerting** | CloudWatch Alarms on error rate, latency, throttles --> SNS / PagerDuty |

---

## What's Next

In **Module 10 -- Evaluations**, you will dive deep into the Evaluations service:
building custom evaluators, running online vs. on-demand evaluation jobs, and using
evaluation scores to drive continuous improvement of your agents.

---

## References

- [AgentCore Observability Overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability.html)
- [Add Observability to AgentCore Resources](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html)
- [Get Started with AgentCore Observability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-get-started.html)
- [View Observability Data](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-view.html)
- [Understand Observability Telemetry](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-telemetry.html)
- [Runtime Metrics Reference](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-runtime-metrics.html)
- [Tool Metrics Reference](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-tool-metrics.html)
- [CloudWatch GenAI Observability Console](https://console.aws.amazon.com/cloudwatch/home#gen-ai-observability)
- [AgentCore Observability with Langfuse (Blog)](https://aws.amazon.com/blogs/machine-learning/amazon-bedrock-agentcore-observability-with-langfuse/)
- [Build Trustworthy AI Agents with AgentCore Observability (Blog)](https://aws.amazon.com/blogs/machine-learning/build-trustworthy-ai-agents-with-amazon-bedrock-agentcore-observability/)
