# Module 08 -- Code Interpreter & Browser

> **Goal**: Understand how Amazon Bedrock AgentCore's Code Interpreter and Browser
> tools give agents the ability to execute code in sandboxed environments and
> interact with live websites. By the end of this module you should be able to
> integrate both tools into an agent, articulate their security models, and choose
> the right tool for a given task.

---

## Table of Contents

1. [Code Interpreter](#1-code-interpreter)
2. [Browser](#2-browser)
3. [When to Use Code Interpreter vs Browser vs Both](#3-when-to-use-code-interpreter-vs-browser-vs-both)
4. [Bridging Note: AgentCore vs. DIY Tooling](#4-bridging-note-agentcore-vs-diy-tooling)
5. [Security Considerations](#5-security-considerations)
6. [Summary Cheat Sheet](#6-summary-cheat-sheet)

---

## 1. Code Interpreter

### 1.1 What It Is

The AgentCore Code Interpreter provides an **isolated, containerized sandbox** where
agents can write, execute, and iteratively debug code. The agent sends code to the
interpreter, receives structured output (stdout, stderr, exit code, execution time),
and can maintain state across multiple invocations within the same session.

```
+--------------------+        executeCode        +----------------------------+
|                    | ------------------------> |   CODE INTERPRETER         |
|   AGENT (Runtime)  |                           |   (containerized sandbox)  |
|                    | <------------------------ |   - Python 3.x             |
|   "Analyze this    |    stream: stdout/stderr   |   - JavaScript / Node.js   |
|    CSV and plot    |    exit code, files        |   - TypeScript              |
|    a chart."       |                           |   - Pre-installed libs     |
+--------------------+                           +----------------------------+
```

### 1.2 Supported Languages

| Language   | Runtime         | Typical Use Cases                          |
|------------|----------------|--------------------------------------------|
| **Python** | Python 3.x     | Data analysis (pandas, numpy), chart generation (matplotlib), math, ML inference |
| **JavaScript** | Node.js    | JSON transformation, API response processing, string manipulation |
| **TypeScript** | Node.js + TS | Type-safe data processing, structured output generation |

Python is the most commonly used language due to its rich ecosystem of data science
and visualization libraries.

### 1.3 Key Use Cases

1. **Data Analysis** -- Load CSVs, Excel files, or JSON datasets; clean, filter,
   aggregate, and summarize data using pandas/numpy.

2. **Chart & Visualization Generation** -- Create plots with matplotlib, seaborn,
   or plotly; return image files or base64-encoded output.

3. **Mathematical Computations** -- Precise calculations that LLMs struggle with:
   statistics, linear algebra, symbolic math (sympy), financial modeling.

4. **File Processing** -- Parse PDFs, transform Excel spreadsheets, generate
   reports, convert between formats.

5. **Code Validation** -- Write and run unit tests, validate algorithms, prove
   correctness through execution rather than reasoning.

6. **Iterative Debugging** -- If code fails, the agent reads stderr, fixes the
   code, and re-executes -- all within the same session context.

### 1.4 Resource Model and Configuration

**Resource types**:

| Type | ID | Description |
|------|----|-------------|
| **System (default)** | `aws.codeinterpreter.v1` | Pre-configured, most restrictive settings, ready immediately |
| **Custom** | User-defined | Configurable network mode, execution role, custom settings |

**Creating a Code Interpreter** (Boto3):

```python
import boto3

client = boto3.client(
    "bedrock-agentcore-control",
    region_name="us-west-2",
    endpoint_url="https://bedrock-agentcore-control.us-west-2.amazonaws.com"
)

response = client.create_code_interpreter(
    name="data-analysis-interpreter",
    description="Code Interpreter for data analysis tasks",
    executionRoleArn="arn:aws:iam::123456789012:role/CodeInterpreterRole",
    networkConfiguration={
        "networkMode": "PUBLIC"  # or "SANDBOX"
    }
)

code_interpreter_id = response["codeInterpreterId"]
```

**Network modes**:

| Mode | External Access | Use Case |
|------|----------------|----------|
| **SANDBOX** | S3 + DNS only | Maximum isolation; suitable when code only needs local data |
| **PUBLIC** | Full internet | Install packages, call APIs, fetch remote data |

### 1.5 Executing Code in a Session

The `bedrock-agentcore` SDK provides a `code_session` context manager that handles
session lifecycle automatically:

```python
from bedrock_agentcore.tools.code_interpreter_client import code_session
import json

with code_session("us-west-2") as code_client:
    response = code_client.invoke("executeCode", {
        "code": "import pandas as pd; print(pd.__version__)",
        "language": "python",
        "clearContext": False   # maintain state between executions
    })

    for event in response["stream"]:
        result = json.dumps(event["result"])
        print(result)
```

**Response structure**:

| Field | Description |
|-------|-------------|
| `sessionId` | Identifies the Code Interpreter session |
| `id` | Unique request ID |
| `isError` | Boolean indicating whether execution failed |
| `content` | Array of content objects |
| `structuredContent.stdout` | Standard output |
| `structuredContent.stderr` | Error output |
| `structuredContent.exitCode` | Process exit code (0 = success) |
| `structuredContent.executionTime` | Duration of execution |

**State persistence**: When `clearContext` is set to `False`, variables, imports,
and file system changes persist across multiple `executeCode` calls within the same
session. This enables multi-step workflows where each step builds on the previous
one.

### 1.6 File Handling

| Method | Max Size | How It Works |
|--------|----------|--------------|
| **Inline upload** | 100 MB | Pass file content directly in the API call |
| **S3 upload** | 5 GB | Upload to S3, then access from the interpreter via terminal commands |

Supported formats include CSV, Excel (.xlsx), JSON, Parquet, images, PDFs, and
any other format that the installed libraries can parse.

### 1.7 Session Limits and Timeouts

| Parameter | Default | Maximum |
|-----------|---------|---------|
| **Session duration** | 15 minutes | 8 hours |
| **File size (inline)** | -- | 100 MB |
| **File size (S3)** | -- | 5 GB |

### 1.8 Pricing Model

Code Interpreter uses **active resource consumption-based pricing** with
**per-second billing**:

- **CPU cost** = active processing time x vCPU count x hourly rate
- **Memory cost** = total duration x GB x hourly rate
- **Minimum billing**: 1 second
- **Minimum memory**: 128 MB
- **I/O wait and idle time are free** -- you are not charged while the interpreter
  waits for the agent's next instruction

This is significant for agentic workloads, which typically spend **30-70% of time
in I/O wait** (waiting for LLM responses, tool calls, or database queries).

New AWS customers receive **up to $200 in Free Tier credits** for AgentCore.

### 1.9 Limitations

- Code executes in a containerized environment -- no access to the agent's own
  filesystem or host resources.
- Pre-installed library set is fixed for the system interpreter; use PUBLIC network
  mode to `pip install` additional packages at runtime.
- Sessions are ephemeral -- all data is lost when the session terminates.
- Execution results are returned as streams; large outputs may be truncated.
- No GPU access -- compute-intensive ML training is not suitable; inference with
  small models is fine.

---

## 2. Browser

### 2.1 What It Is

The AgentCore Browser provides **managed, cloud-based Chromium instances** that
agents can control to interact with websites. Each session runs in a dedicated
microVM with isolated CPU, memory, and filesystem resources.

```
+--------------------+      CDP (WebSocket)      +----------------------------+
|                    | ------------------------> |   BROWSER SESSION          |
|   AGENT (Runtime)  |                           |   (managed Chromium in     |
|                    | <------------------------ |    dedicated microVM)      |
|   "Go to the       |     screenshots,          |                            |
|    pricing page     |     page content,         |   - Playwright compatible  |
|    and extract      |     DOM data              |   - Nova Act compatible    |
|    the table."      |                           |   - Strands compatible     |
+--------------------+                           +----------------------------+
        |                                                     |
        |    Live View (WebSocket)                            |
        +-----------------------------------> [Human Observer]
```

### 2.2 Core Capabilities

**Navigation and interaction**:

| Action | Description |
|--------|-------------|
| **Navigate** | Go to any URL, follow redirects, handle page loads |
| **Click** | Click buttons, links, menu items, and interactive elements |
| **Fill forms** | Type text into input fields, select dropdowns, check boxes |
| **Parse content** | Extract text, tables, structured data from rendered pages |
| **Take screenshots** | Capture visual state for LLM understanding or debugging |
| **Handle dynamic content** | Wait for JavaScript-rendered elements, SPAs, AJAX loads |

### 2.3 Compatibility with Browser Automation Libraries

AgentCore Browser exposes a **Chrome DevTools Protocol (CDP)** endpoint via
WebSocket. Any library that supports CDP can connect:

| Library/Framework | Type | Description |
|-------------------|------|-------------|
| **Playwright** | Browser automation | Microsoft's modern browser automation library; full CDP support for navigation, clicking, form filling, screenshots |
| **Amazon Nova Act** | AI agentic framework | AWS's agent framework specialized for browser automation with AI-driven action planning |
| **Strands Agents** | Agent framework | AWS agent framework with built-in browser tool support |

> **Note**: Any library that supports the Chrome DevTools Protocol (CDP) can connect
> to AgentCore Browser. Community frameworks such as Browser Use are also compatible
> via CDP, though they are not listed in the official AWS documentation.

**Connecting via Playwright** (the most common pattern):

```python
from playwright.async_api import async_playwright
from bedrock_agentcore.tools.browser_client import browser_session

async def browse():
    with browser_session("us-west-2") as client:
        ws_url, headers = client.generate_ws_headers()

        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp(
                ws_url, headers=headers
            )
            context = browser.contexts[0]
            page = context.pages[0]

            await page.goto("https://example.com")
            title = await page.title()
            print(f"Page title: {title}")

            await page.close()
            await browser.close()
```

### 2.4 Live View

Live View provides **real-time monitoring** of browser sessions. A human operator
can watch exactly what the agent is doing in the browser and even interact with it
directly.

**How it works**:

1. When a session starts, AgentCore provides two WebSocket endpoints:
   - **Automation endpoint** -- the agent connects here to control the browser
   - **Live View endpoint** -- humans connect here to observe and interact

2. The `BrowserViewerServer` helper class serves a local web page that streams the
   browser session:

```python
from bedrock_agentcore.tools.browser_client import browser_session
from browser_viewer import BrowserViewerServer

with browser_session("us-west-2") as client:
    ws_url, headers = client.generate_ws_headers()

    viewer = BrowserViewerServer(client, port=8005)
    viewer_url = viewer.start(open_browser=True)
    # Opens http://localhost:8005 with a live stream of the browser session
```

3. Live View is also available in the **AWS Console** -- navigate to the AgentCore
   Browser section and select an active session.

### 2.5 Session Recording and Replay

When enabled on a **custom browser**, session recording captures everything that
happens during a browser session and stores it in S3 for later analysis.

**What is captured**:

| Data Type | Description |
|-----------|-------------|
| **DOM changes and mutations** | Full DOM structure tracking over time |
| **User actions** | Clicks, scrolls, form interactions with timestamps |
| **Console logs and errors** | Browser console output |
| **CDP events** | Chrome DevTools Protocol events with parameters |
| **Network events** | HTTP requests/responses, status codes, timing |

**Enabling recording** (Boto3):

```python
import boto3
import uuid

client = boto3.client("bedrock-agentcore-control", region_name="us-west-2")

response = client.create_browser(
    name="recording-browser",
    description="Browser with session recording enabled",
    networkConfiguration={"networkMode": "PUBLIC"},
    executionRoleArn="arn:aws:iam::123456789012:role/BrowserRecordingRole",
    clientToken=str(uuid.uuid4()),
    recording={
        "enabled": True,
        "s3Location": {
            "bucket": "my-recording-bucket",
            "prefix": "browser-recordings"
        }
    }
)
```

**S3 storage structure**:

```
s3://my-recording-bucket/browser-recordings/
  +-- session-abc123/
  |     +-- batch_1.ndjson.gz
  |     +-- batch_2.ndjson.gz
  |     +-- batch_3.ndjson.gz
  +-- session-def456/
        +-- batch_1.ndjson.gz
```

**Replay features** (available in AWS Console):

- Interactive video player with timeline scrubber
- Page navigation panel showing all visited URLs with time ranges
- User action timeline with clickable entries
- DOM inspector per page
- Console log viewer
- CDP event browser
- Network event viewer with request/response details

### 2.6 Scaling

| Parameter | Value |
|-----------|-------|
| **Max concurrent sessions per browser tool** | 500 |
| **Session isolation** | Each session runs in a dedicated microVM with isolated CPU, memory, and filesystem |
| **Memory sanitization** | On termination, the entire microVM is destroyed and memory is sanitized -- no cross-session data leakage |

To scale to **thousands** of concurrent browser sessions, create multiple browser
tools and distribute sessions across them. Each tool supports up to 500 concurrent
sessions independently.

### 2.7 Session Management

| Parameter | Default | Maximum |
|-----------|---------|---------|
| **Session timeout** | 900 seconds (15 min) | 8 hours |
| **Data retention (TTL)** | 30 days | -- |
| **Automatic termination** | After timeout expires | -- |

**Browser resource types**:

| Type | ID | Description |
|------|----|-------------|
| **System (default)** | `aws.browser.v1` | Pre-configured, most restrictive, no recording |
| **Custom** | User-defined | Configurable network, recording, execution role, security settings |

### 2.8 Pricing Model

Browser uses the same **active resource consumption-based pricing** as Code
Interpreter:

- Per-second billing based on CPU and memory consumption
- I/O wait and idle time are free
- 1-second minimum billing, 128 MB minimum memory
- Standard EC2 data transfer rates apply for network traffic
- Browser Profiles require S3 storage (standard S3 rates)
- **$200 Free Tier credits** for new AWS customers

---

## 3. When to Use Code Interpreter vs Browser vs Both

| Scenario | Tool | Why |
|----------|------|-----|
| Analyze a CSV file and compute statistics | **Code Interpreter** | Data manipulation with pandas in a sandbox is fast and precise |
| Generate a bar chart from sales data | **Code Interpreter** | matplotlib/seaborn are available in the sandbox |
| Scrape product prices from an e-commerce site | **Browser** | Requires navigating a live website with JavaScript rendering |
| Fill out a web form on a legacy portal | **Browser** | Direct DOM interaction needed; no API available |
| Download a report from a dashboard, then analyze it | **Both** | Browser downloads the file; Code Interpreter processes it |
| Solve a complex math problem | **Code Interpreter** | Symbolic/numerical computation is more reliable than LLM reasoning |
| Monitor a website for changes | **Browser** | Navigate, screenshot, compare over time |
| Process and transform a JSON API response | **Code Interpreter** | Pure data transformation; no browser needed |
| Log into a web app and extract data from a table | **Browser** | Requires authentication flow and DOM parsing |
| Run a Python script that calls a REST API | **Code Interpreter** | With PUBLIC network mode, the interpreter can make HTTP requests |

**Combined workflow example**:

```
1. BROWSER: Navigate to internal dashboard, authenticate, download CSV report
2. CODE INTERPRETER: Load CSV, clean data, compute aggregates, generate chart
3. AGENT: Summarize findings and present chart to user
```

---

## 4. Bridging Note: AgentCore vs. DIY Tooling

If you have built agents with LangChain or custom frameworks, you have likely used
similar tools in a self-managed way. Here is how AgentCore's managed tools compare:

### 4.1 Code Interpreter vs. LangChain PythonREPL

| Aspect | LangChain PythonREPL | AgentCore Code Interpreter |
|--------|---------------------|---------------------------|
| **Isolation** | Runs in the same Python process as your agent -- **no sandbox**. Malicious code can access host filesystem, environment variables, and network. | Runs in a **dedicated container**, fully isolated from the agent's runtime. Cannot access host resources. |
| **Security** | You must implement your own sandboxing (Docker, gVisor, etc.) or accept the risk. | Security is built in. Containerized execution with automatic cleanup. |
| **State management** | Shares Python globals; state persists by default but cleanup is manual. | Explicit session lifecycle with `clearContext` flag. Sessions auto-terminate. |
| **File handling** | Files live on the same filesystem as the agent. | Inline upload (100 MB) or S3 (5 GB). Isolated filesystem destroyed on session end. |
| **Language support** | Python only. | Python, JavaScript, TypeScript. |
| **Scaling** | Scales with your agent's host -- no independent scaling. | Scales independently. Per-second billing means you pay only for compute time. |
| **Observability** | You must instrument logging yourself. | CloudTrail logging, CloudWatch metrics built in. |

**Migration path**: Replace `PythonREPLTool` in your LangChain agent with a custom
tool that calls `code_session.invoke("executeCode", ...)`. The LangChain framework
integration is shown in `code_examples/code_interpreter_agent.py`.

### 4.2 Browser vs. Custom Selenium/Playwright Integrations

| Aspect | Self-Managed Selenium/Playwright | AgentCore Browser |
|--------|--------------------------------|-------------------|
| **Infrastructure** | You provision and manage headless Chrome instances (Docker, EC2, Fargate). Handle crashes, memory leaks, zombie processes. | **Fully managed** Chromium in dedicated microVMs. AWS handles provisioning, patching, and lifecycle. |
| **Scaling** | You build auto-scaling yourself (ECS tasks, Kubernetes pods). | 500 concurrent sessions per browser tool. Create multiple tools to scale further. |
| **Session isolation** | Shared Chrome instance or manual container-per-session orchestration. | Hardware-level microVM isolation. Memory sanitized on termination. |
| **Observability** | You build logging, screenshot capture, and video recording. | Built-in Live View, session recording (DOM + network + console), CloudWatch metrics. |
| **CDP compatibility** | You manage the CDP endpoint yourself. | Standard CDP over WebSocket -- drop-in replacement for any CDP-compatible library. |
| **Cost model** | Fixed infrastructure cost regardless of utilization. | Per-second billing. Idle time is free. |
| **Security** | You manage browser security settings, network policies, and credential handling. | Session isolation via dedicated microVMs, IAM integration, ephemeral sessions. |

**Migration path**: Replace your `chromium.launch()` with
`chromium.connect_over_cdp(ws_url, headers=headers)` where `ws_url` comes from
`browser_session.generate_ws_headers()`. The rest of your Playwright code remains
unchanged.

---

## 5. Security Considerations

### 5.1 Code Interpreter Security

| Concern | How AgentCore Addresses It |
|---------|---------------------------|
| **Malicious code execution** | Code runs in an isolated container separate from the agent's microVM. Cannot access host resources. |
| **Data exfiltration** | SANDBOX network mode restricts outbound access to S3 and DNS only. PUBLIC mode allows internet access -- use SANDBOX when data sensitivity requires it. |
| **Resource exhaustion** | Session timeouts (default 15 min, max 8 hours) prevent runaway processes. Per-second billing creates a natural cost boundary. |
| **Cross-session leakage** | Each session gets a fresh container. On termination, the container is destroyed and all data is wiped. |
| **Audit trail** | All operations are logged via CloudTrail. CloudWatch metrics provide real-time visibility. |

**Best practices**:

1. Use **SANDBOX** network mode unless your code genuinely needs internet access.
2. Set **explicit session timeouts** appropriate to your task complexity.
3. Include **try/except** blocks in generated code to handle errors gracefully.
4. **Clean up temporary files** and close sessions to release resources.
5. Use IAM execution roles with **least-privilege permissions** -- grant only the
   S3 buckets and resources the interpreter actually needs.

### 5.2 Browser Security

| Concern | How AgentCore Addresses It |
|---------|---------------------------|
| **Session isolation** | Each session runs in a dedicated microVM. No shared state between sessions. |
| **Memory sanitization** | On session termination, the microVM is destroyed and memory is sanitized. |
| **Credential exposure** | Browser sessions are ephemeral -- cookies and auth tokens are destroyed with the session. |
| **Network control** | Public network mode for accessing external sites. Use Cedar policies via the Policy Engine to restrict which URLs the browser may visit. |
| **Human oversight** | Live View allows real-time monitoring of agent browser actions. Session recording provides post-hoc audit. |
| **Audit trail** | CloudTrail logging for all API operations. CloudWatch metrics for session monitoring. |

**Best practices**:

1. **Enable session recording** for any browser task that handles sensitive data --
   this provides a complete audit trail.
2. Use **Live View** during development and testing to verify agent behavior.
3. Set **appropriate session timeouts** -- do not leave sessions open longer than
   necessary.
4. For sensitive applications, use **Cedar policies** via the Policy Engine to restrict
   which URLs the browser agent is allowed to visit.
5. Implement **Cedar policies** via the AgentCore Policy service to restrict which
   URLs the browser agent is allowed to visit.
6. Consider using the **Policy Engine** to intercept and validate browser tool calls
   before they execute.

---

## 6. Summary Cheat Sheet

| Feature | Code Interpreter | Browser |
|---------|-----------------|---------|
| **Purpose** | Execute code in a sandbox | Interact with websites |
| **Engine** | Python/JS/TS runtime | Managed Chromium |
| **Isolation** | Containerized sandbox | Dedicated microVM |
| **Session default timeout** | 15 minutes | 15 minutes |
| **Session max duration** | 8 hours | 8 hours |
| **Pricing** | Per-second (CPU + memory) | Per-second (CPU + memory) |
| **Idle time cost** | Free | Free |
| **File upload** | 100 MB inline, 5 GB via S3 | N/A |
| **Max concurrent sessions** | -- | 500 per browser tool |
| **CDP compatible** | N/A | Yes |
| **Live View** | N/A | Yes |
| **Session recording** | N/A | Yes (custom browser) |
| **Network modes** | SANDBOX / PUBLIC | PUBLIC |
| **Framework support** | Strands, LangChain, direct SDK | Playwright, Nova Act, Strands |

---

## What's Next

In **Module 09 -- Observability**, you will learn how to instrument your agents with
OpenTelemetry, set up CloudWatch dashboards, and debug agent traces in production.

---

## References

- [Code Interpreter Tool](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html)
- [Creating a Code Interpreter](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-create.html)
- [Code Interpreter Getting Started](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-getting-started.html)
- [Running Code from Agents](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-building-agents.html)
- [Browser Tool](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-tool.html)
- [Browser with Playwright](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-quickstart-playwright.html)
- [Browser Session Recording](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-session-recording.html)
- [Browser Resource Management](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-resource-session-management.html)
- [AgentCore Pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
- [AgentCore FAQs](https://aws.amazon.com/bedrock/agentcore/faqs/)
