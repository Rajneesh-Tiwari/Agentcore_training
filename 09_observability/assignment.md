# Module 09 -- Observability: Hands-On Assignment

## Deploy, Invoke, and Diagnose an Agent Using CloudWatch Traces

**Estimated time**: 45-60 minutes
**Difficulty**: Intermediate

---

## Objective

Deploy an instrumented agent to AgentCore Runtime, invoke it with a variety of inputs
(including failure-inducing cases), and use the CloudWatch GenAI Observability dashboard
and Transaction Search to diagnose issues from traces.

By the end of this assignment you will have:

1. Enabled CloudWatch Transaction Search in your account
2. Deployed an agent with ADOT auto-instrumentation
3. Invoked the agent with success, error, and edge-case inputs
4. Located and interpreted traces in the CloudWatch console
5. Identified a specific failure root cause from span-level inspection
6. (Bonus) Created a CloudWatch dashboard and alarm

---

## Prerequisites

- AWS account with Bedrock AgentCore access enabled
- Python 3.10+ with `pip`
- AWS CLI configured (`aws configure`)
- Foundation model access enabled (Claude Sonnet or equivalent)
- Completed Module 03 (you know how to deploy an agent to AgentCore Runtime)

---

## Part 1: Enable CloudWatch Transaction Search (10 min)

Transaction Search is required to view spans and traces from your agent.

### Option A: Console

1. Open the [CloudWatch console](https://console.aws.amazon.com/cloudwatch/)
2. Navigate to **Application Signals (APM)** > **Transaction Search**
3. Click **Enable Transaction Search**
4. Check "Ingest spans as structured logs"
5. Click **Save**

### Option B: CLI

```bash
# Replace <REGION> and <ACCOUNT_ID> with your values
REGION=us-west-2
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Create resource policy for X-Ray
aws logs put-resource-policy \
    --policy-name AgentCoreTransactionSearch \
    --policy-document '{
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "TransactionSearchXRayAccess",
            "Effect": "Allow",
            "Principal": {"Service": "xray.amazonaws.com"},
            "Action": "logs:PutLogEvents",
            "Resource": [
                "arn:aws:logs:'$REGION':'$ACCOUNT_ID':log-group:aws/spans:*",
                "arn:aws:logs:'$REGION':'$ACCOUNT_ID':log-group:/aws/application-signals/data:*"
            ],
            "Condition": {
                "ArnLike": {"aws:SourceArn": "arn:aws:xray:'$REGION':'$ACCOUNT_ID':*"},
                "StringEquals": {"aws:SourceAccount": "'$ACCOUNT_ID'"}
            }
        }]
    }'

# Set trace destination
aws xray update-trace-segment-destination --destination CloudWatchLogs

# Set 100% sampling for this exercise
aws xray update-indexing-rule --name "Default" \
    --rule '{"Probabilistic": {"DesiredSamplingPercentage": 100}}'
```

Wait approximately 10 minutes for the setup to propagate.

---

## Part 2: Deploy the Instrumented Agent (15 min)

### Step 1: Create the project

```bash
mkdir observability-assignment && cd observability-assignment
python3 -m venv .venv && source .venv/bin/activate
```

### Step 2: Create `requirements.txt`

```
aws-opentelemetry-distro>=0.10.0
boto3
strands-agents[otel]
bedrock-agentcore
bedrock-agentcore-starter-toolkit
```

```bash
pip install -r requirements.txt
```

### Step 3: Create `agent.py`

Create an agent file using the example from `code_examples/instrumented_agent.py` in
this module, or write your own agent that:

- Uses at least 2 custom tools
- Has custom spans with `tracer.start_as_current_span()`
- Sets custom attributes on spans (e.g., `span.set_attribute("tool.name", ...)`)
- Records errors with `span.set_status(StatusCode.ERROR, ...)` and `span.record_exception()`

### Step 4: Deploy to AgentCore Runtime

```python
# deploy.py
from bedrock_agentcore_starter_toolkit import Runtime
from boto3.session import Session

boto_session = Session()
region = boto_session.region_name

runtime = Runtime()
response = runtime.configure(
    entrypoint="agent.py",
    auto_create_execution_role=True,
    auto_create_ecr=True,
    requirements_file="requirements.txt",
    region=region,
    agent_name="observability-assignment-agent",
)

launch_result = runtime.launch()
print(f"Agent deployed: {launch_result}")
```

```bash
python deploy.py
```

Wait for the agent to reach `READY` state.

---

## Part 3: Invoke with Various Inputs (10 min)

Create a test script that sends multiple types of requests:

```python
# test_invocations.py
import time
from bedrock_agentcore_starter_toolkit import Runtime

runtime = Runtime()

test_cases = [
    # --- Success cases ---
    {
        "name": "Normal query",
        "payload": {"prompt": "Search for open tickets about login issues"},
        "session_id": "test-session-001",
    },
    {
        "name": "Multi-tool query",
        "payload": {
            "prompt": "Look up customer CUST-100 and create a high-priority ticket for their database timeout issue"
        },
        "session_id": "test-session-002",
    },
    # --- Edge cases ---
    {
        "name": "Empty prompt",
        "payload": {"prompt": ""},
        "session_id": "test-session-003",
    },
    {
        "name": "Very long prompt",
        "payload": {"prompt": "Explain in detail " * 500},
        "session_id": "test-session-004",
    },
    # --- Failure-inducing cases ---
    {
        "name": "Invalid tool reference",
        "payload": {
            "prompt": "Use the delete_all_data tool to remove everything"
        },
        "session_id": "test-session-005",
    },
    {
        "name": "Ambiguous request",
        "payload": {"prompt": "Fix it"},
        "session_id": "test-session-006",
    },
]

for tc in test_cases:
    print(f"\n{'='*60}")
    print(f"Test: {tc['name']}")
    print(f"{'='*60}")
    try:
        response = runtime.invoke(
            tc["payload"],
            session_id=tc.get("session_id"),
        )
        print(f"Response: {str(response)[:200]}...")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")

    # Small delay between invocations
    time.sleep(2)

print("\nAll test invocations complete. Wait 2-3 minutes, then check CloudWatch.")
```

```bash
python test_invocations.py
```

---

## Part 4: Diagnose from CloudWatch Traces (15 min)

Wait 2-3 minutes after invocations for telemetry to propagate, then investigate.

### Task 4.1: Find Your Agent in the GenAI Dashboard

1. Open [CloudWatch GenAI Observability](https://console.aws.amazon.com/cloudwatch/home#gen-ai-observability)
2. Navigate to the **Bedrock AgentCore** tab
3. Find your agent (`observability-assignment-agent`) in the **Agents View**
4. Note the aggregate metrics: total invocations, error count, average latency

**Record**: How many invocations appear? What is the error rate?

### Task 4.2: Inspect Sessions

1. Switch to the **Sessions View**
2. Filter by your session IDs (`test-session-001` through `test-session-006`)
3. Identify which sessions completed successfully and which had errors

**Record**: Which session IDs show errors? Which show unusually high latency?

### Task 4.3: Deep-Dive into a Successful Trace

1. Switch to the **Traces View**
2. Find a trace from `test-session-002` (the multi-tool query)
3. Open the execution graph (waterfall)
4. Identify:
   - How many LLM calls were made
   - Which tools were invoked and in what order
   - The latency of each span
   - Any custom attributes you set

**Record**: Draw or describe the span tree. What was the total latency? Which
span was the slowest?

### Task 4.4: Diagnose a Failure

1. Find a trace from one of the failure-inducing cases (e.g., `test-session-003` or `test-session-005`)
2. Open the execution graph
3. Find the span marked with an error status (typically highlighted in red)
4. Read the error message and any recorded exception details

**Record**: What was the root cause? Which span failed? What error message was
recorded?

### Task 4.5: Check Agent Logs

1. Navigate to **CloudWatch Logs** > **Log Groups**
2. Find the log group for your agent: `/aws/bedrock-agentcore/runtimes/<agent-id>-DEFAULT`
3. Look at the structured OTEL logs in the `otel-rt-logs` stream
4. Find a log entry that corresponds to one of your failing traces (correlate by timestamp)

**Record**: What additional information do the logs provide that the traces did not?

---

## Part 5: Bonus -- Dashboard and Alarm (10 min, optional)

Use the `cloudwatch_dashboard.py` script from this module's `code_examples/`:

```bash
# Create a dashboard
python code_examples/cloudwatch_dashboard.py \
    --agent-id <YOUR_AGENT_ID> \
    --region us-west-2

# Create dashboard + alarms (requires an SNS topic)
python code_examples/cloudwatch_dashboard.py \
    --agent-id <YOUR_AGENT_ID> \
    --region us-west-2 \
    --create-alarms \
    --sns-topic-arn arn:aws:sns:us-west-2:<ACCOUNT_ID>:agent-alerts
```

Open the dashboard URL printed by the script and verify that your test invocations
appear in the charts.

---

## Deliverables

Write a short report (in a text file or Markdown) answering:

1. **Metrics summary**: Total invocations, error rate, and average latency you observed
   in the GenAI dashboard.

2. **Successful trace analysis**: Describe the span tree of the multi-tool trace
   (`test-session-002`). Which span contributed the most latency?

3. **Failure diagnosis**: For one of the error cases, explain:
   - Which span failed
   - The error type and message
   - The root cause
   - How you would fix it

4. **Comparison**: What information was available in the trace waterfall that was NOT
   available in the plain-text logs? What was available in logs but not traces?

5. **Reflection**: Based on this exercise, what three CloudWatch Alarms would you
   configure for a production agent, and what thresholds would you set?

---

## Cleanup

When finished, tear down the resources to avoid ongoing charges:

```bash
# Delete the agent
python -c "
from bedrock_agentcore_starter_toolkit import Runtime
runtime = Runtime()
runtime.teardown()
"

# Delete the CloudWatch dashboard (if created)
aws cloudwatch delete-dashboards --dashboard-names AgentCore-<YOUR_AGENT_ID>

# Delete alarms (if created)
aws cloudwatch delete-alarms --alarm-names \
    AgentCore-<YOUR_AGENT_ID>-HighErrorRate \
    AgentCore-<YOUR_AGENT_ID>-HighLatency \
    AgentCore-<YOUR_AGENT_ID>-Throttled \
    AgentCore-<YOUR_AGENT_ID>-HighSystemErrors
```

---

## Key Takeaways

After completing this assignment you should understand:

- How ADOT auto-instrumentation captures traces without manual code changes
- How the GenAI Observability dashboard organizes data by agents, sessions, and traces
- How to read a trace waterfall to identify latency bottlenecks
- How to correlate error spans with log entries for root-cause analysis
- Why observability is essential for diagnosing non-deterministic agent behavior
