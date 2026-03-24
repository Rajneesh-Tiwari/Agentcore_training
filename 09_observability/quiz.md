# Module 09 -- Observability: Quiz

Test your understanding of AgentCore Observability concepts. Answers are at the bottom.

---

## Multiple Choice Questions

### Q1. What telemetry format does AgentCore Observability use to emit data?

A. AWS X-Ray proprietary format only
B. OpenTelemetry (OTEL)-compatible format
C. CloudWatch Embedded Metric Format (EMF) only
D. Prometheus exposition format

---

### Q2. Which SDK does AgentCore use for custom instrumentation of agent code?

A. AWS X-Ray SDK
B. Datadog APM SDK
C. AWS Distro for OpenTelemetry (ADOT)
D. CloudWatch Agent SDK

---

### Q3. Where are AgentCore traces and spans stored by default?

A. Amazon S3
B. Amazon DynamoDB
C. Amazon CloudWatch (log group `aws/spans`)
D. AWS X-Ray standalone storage

---

### Q4. Which of the following is NOT a built-in runtime metric emitted by AgentCore?

A. Invocations
B. Latency
C. Token usage per model
D. Throttles

---

### Q5. You want to correlate all traces from a single user conversation. Which mechanism should you use?

A. Set a unique `trace_id` on every request manually
B. Pass a `session.id` via the `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id` header or OTEL baggage
C. Use the same IAM role for all requests
D. Tag all spans with the user's email address

---

### Q6. An agent running outside of AgentCore Runtime wants to send telemetry to the AgentCore Observability dashboard. What environment variable must be set to `true`?

A. `OTEL_TRACES_ENABLED`
B. `CLOUDWATCH_AGENT_ENABLED`
C. `AGENT_OBSERVABILITY_ENABLED`
D. `ADOT_AUTO_INSTRUMENT`

---

### Q7. You want to use Datadog instead of CloudWatch as your observability backend while still running on AgentCore Runtime. What should you do?

A. This is not possible; AgentCore only supports CloudWatch
B. Set `DISABLE_ADOT_OBSERVABILITY=true` and configure your own OTEL exporter
C. Uninstall the `aws-opentelemetry-distro` package
D. Set `OTEL_EXPORTER=datadog` in the agent environment

---

## Short Answer Questions

### Q8. Explain the hierarchical relationship between sessions, traces, and spans in AgentCore's telemetry model. Give a concrete example of what each would represent during a single user interaction with a support agent.

---

### Q9. An agent is producing correct answers but p95 latency has spiked from 2 seconds to 12 seconds. Describe the step-by-step debugging workflow you would follow using AgentCore Observability and CloudWatch to identify the bottleneck.

---

### Q10. Why is it important to filter sensitive data from observability telemetry, and describe two techniques you can use within the AgentCore/OTEL instrumentation pipeline to prevent PII from reaching your telemetry backend.

---

---

## Answers

### Q1: **B**
AgentCore emits all telemetry in standardized OpenTelemetry (OTEL)-compatible format. This makes it portable to any OTEL-compatible backend (CloudWatch, Datadog, Grafana, Splunk, etc.), not just AWS-proprietary formats.

### Q2: **C**
AgentCore uses ADOT (AWS Distro for OpenTelemetry) -- `aws-opentelemetry-distro` -- for instrumentation. You install it via pip and launch your agent with `opentelemetry-instrument python my_agent.py` for auto-instrumentation.

### Q3: **C**
All metrics, spans, and logs are stored in Amazon CloudWatch. Spans and traces are stored in the `aws/spans` log group and are viewable via CloudWatch Transaction Search. Metrics are in the `bedrock-agentcore` namespace.

### Q4: **C**
Token usage per model is not a built-in runtime metric emitted automatically by AgentCore. The built-in runtime metrics are: Invocations, Latency, SystemErrors, UserErrors, TotalErrors, Throttles, SessionCount, CPUUsed-vCPUHours, and MemoryUsed-GBHours. Token usage can be captured by instrumenting your agent code with custom spans and ADOT, and frameworks like Strands emit it automatically when OTEL is enabled.

### Q5: **B**
The correct mechanism is to pass a `session.id` via the `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id` request header (for Runtime-hosted agents) or via OTEL baggage (`baggage.set_baggage("session.id", value)` for agents outside AgentCore). This groups all traces from the same conversation in the Sessions View of the GenAI Observability dashboard. Option D is wrong because setting PII (email) as span attributes is a security anti-pattern.

### Q6: **C**
The `AGENT_OBSERVABILITY_ENABLED=true` environment variable must be set for agents hosted outside AgentCore Runtime. This, combined with ADOT configuration (`OTEL_PYTHON_DISTRO=aws_distro`, `OTEL_PYTHON_CONFIGURATOR=aws_configurator`, etc.), enables the agent to export telemetry to the AgentCore Observability dashboard in CloudWatch.

### Q7: **B**
Set the environment variable `DISABLE_ADOT_OBSERVABILITY=true` to unset AgentCore's default ADOT environment variables. Then configure your own OTEL exporter endpoints pointing to Datadog (or any other platform). AgentCore's OTEL-compatible telemetry will flow to your chosen backend. Option A is incorrect because AgentCore explicitly supports third-party observability platforms.

### Q8: Sample answer

**Sessions** represent the complete interaction context between a user and an agent -- the entire conversation. Example: A user opens a chat to report a login issue, exchanges 4 messages, and closes the chat. That entire conversation is one session, identified by a `session.id`.

**Traces** represent a single request-response cycle within a session. Example: The user's second message ("Can you check if there is an existing ticket for this?") triggers one trace that captures the full processing of that message -- from receiving the request to returning the response.

**Spans** are discrete units of work within a trace. Example: Within that trace, there would be spans for: "parse input" (5ms), "retrieve memory" (80ms), "invoke LLM" (900ms), "tool: search_tickets" (500ms, with child spans for "policy check" and "gateway call"), "invoke LLM again" (400ms), and "format response" (10ms). Each span has start/end timestamps, parent-child relationships, and attributes.

The hierarchy is: Session contains multiple Traces, and each Trace contains multiple Spans in a tree structure.

### Q9: Sample answer

1. **Check the GenAI Observability dashboard** (Agents View): Confirm the latency spike timing and see if error rates also increased. Note whether all agents or just one is affected.

2. **Filter to affected sessions** (Sessions View): Narrow to the time window of the spike. Check if latency is elevated across all sessions or specific ones (e.g., specific users or request types).

3. **Open a slow trace** (Traces View): Select a trace with high latency. Open the execution graph (waterfall visualization) to see the span breakdown.

4. **Identify the bottleneck span**: Look at the duration of each span. Common culprits:
   - LLM inference spans (model overloaded or prompt too large)
   - External tool call spans (API latency from Jira, Slack, etc.)
   - Memory retrieval spans (memory store performance degradation)

5. **Drill into the bottleneck**: If it is an LLM span, check input token count -- a ballooning context window causes increasing latency. If it is a tool span, check the gateway call details and the external service response time. If it is memory, check read latency metrics.

6. **Check agent logs** in CloudWatch Logs for the same time window: Look for timeout warnings, retry loops, or exception stack traces that correlate with the slow spans.

7. **Verify and fix**: Based on findings (e.g., reduce prompt size, add caching, fix retry logic, increase external API timeout), deploy a fix and monitor the p95 latency in the dashboard to confirm it returns to baseline.

### Q10: Sample answer

**Why it is important**: Agent observability telemetry (spans, logs, metrics) is often stored in shared systems (CloudWatch, Datadog) accessible to operations teams. If agent request/response payloads contain PII (names, emails, SSNs, credit card numbers), this PII gets persisted in logs and traces, creating a compliance risk (GDPR, HIPAA, PCI-DSS) and an expanded attack surface. A breach of your monitoring system would also be a breach of customer data.

**Technique 1: Custom OTEL Span Processor for PII masking** -- Implement a `SpanProcessor` that intercepts spans before export and applies regex-based pattern matching to redact PII. For example, replace email patterns with `[REDACTED-EMAIL]` and SSN patterns with `[REDACTED-SSN]` in all string span attributes. This runs in-process before data leaves the agent.

**Technique 2: Use opaque identifiers instead of PII as span attributes** -- Instead of setting `span.set_attribute("customer.email", "jane@example.com")`, use a hashed or opaque ID like `span.set_attribute("customer.id", "cust-abc123")`. The mapping from opaque ID to real PII lives only in your secure customer database, never in telemetry. Additionally, use CloudWatch Logs data protection policies to automatically detect and mask sensitive data patterns in log groups as a defense-in-depth measure.
