# Module 08 -- Quiz: Code Interpreter & Browser

> 7 multiple-choice questions + 3 short-answer questions.
> Answers are at the bottom of the file.

---

## Multiple Choice

**Q1.** Which programming languages does the AgentCore Code Interpreter support?

A. Python only
B. Python and JavaScript
C. Python, JavaScript, and TypeScript
D. Python, JavaScript, TypeScript, and Go

---

**Q2.** What is the default session timeout for both Code Interpreter and Browser sessions?

A. 5 minutes
B. 15 minutes
C. 1 hour
D. 8 hours

---

**Q3.** Which network mode should you choose for a Code Interpreter that needs to process sensitive internal data with NO outbound internet access?

A. PUBLIC
B. VPC
C. SANDBOX
D. PRIVATE

---

**Q4.** How does an agent connect to a managed AgentCore Browser instance?

A. By launching a local Chromium binary and attaching to a remote debugger
B. By calling a REST API that returns rendered HTML
C. By connecting over Chrome DevTools Protocol (CDP) via a WebSocket URL with authentication headers
D. By SSH-ing into the microVM that hosts the Chromium instance

---

**Q5.** What is the maximum number of concurrent browser sessions supported per browser tool?

A. 10
B. 100
C. 500
D. Unlimited

---

**Q6.** Which of the following is NOT captured by AgentCore Browser session recording?

A. DOM changes and mutations
B. Console logs and error messages
C. The LLM's internal reasoning trace
D. Network events and HTTP requests

---

**Q7.** What is the key security difference between LangChain's PythonREPL and AgentCore Code Interpreter?

A. PythonREPL supports more languages
B. AgentCore Code Interpreter runs code in the same process as the agent for better performance
C. AgentCore Code Interpreter runs code in an isolated container, while PythonREPL executes in the agent's own Python process
D. There is no meaningful security difference; both run in sandboxed environments

---

## Short Answer

**Q8.** An agent needs to (a) download a monthly PDF report from an internal dashboard that requires login, and then (b) parse the PDF and compute summary statistics. Which AgentCore tools would you use for each step, and why?

---

**Q9.** Explain why AgentCore's per-second billing model with free I/O wait time is particularly advantageous for agentic workloads compared to fixed-instance pricing.

---

**Q10.** You are building a browser automation agent that handles personally identifiable information (PII) on an internal HR portal. List three specific security measures you would implement using AgentCore's capabilities.

---

---

## Answers

**Q1.** C -- Python, JavaScript, and TypeScript.

**Q2.** B -- 15 minutes (900 seconds). Both tools default to 15 minutes but can be extended up to 8 hours.

**Q3.** C -- SANDBOX. This mode restricts outbound access to only S3 and DNS, providing maximum isolation for sensitive data. The Code Interpreter supports two network modes: SANDBOX and PUBLIC. PUBLIC mode allows full internet access and would be inappropriate for sensitive data that must not leave the sandbox.

**Q4.** C -- The agent connects over Chrome DevTools Protocol (CDP) via a WebSocket URL and authentication headers obtained from `browser_session.generate_ws_headers()`. This is the standard CDP-over-WebSocket pattern that any CDP-compatible library (Playwright, Puppeteer, etc.) can use.

**Q5.** C -- 500. To scale beyond 500 concurrent sessions, create multiple browser tools and distribute sessions across them.

**Q6.** C -- The LLM's internal reasoning trace is not captured by browser session recording. Session recording captures DOM changes, user actions, console logs, CDP events, and network events -- all browser-side data. The LLM's reasoning exists in the agent runtime, not in the browser session.

**Q7.** C -- AgentCore Code Interpreter runs code in an isolated container, fully separated from the agent's runtime. LangChain's PythonREPL runs code in the same Python process, meaning malicious or buggy code can access the host filesystem, environment variables, and network.

**Q8.** Step (a): Use **Browser** to navigate to the internal dashboard, authenticate through the login form, navigate to the reports section, and download the PDF. The Browser tool is necessary because the dashboard requires interactive login and likely has JavaScript-rendered content with no direct API. Step (b): Use **Code Interpreter** to parse the PDF (using libraries like PyPDF2 or pdfplumber), extract the data, and compute summary statistics with pandas. The Code Interpreter provides a sandboxed Python environment with the necessary data science libraries.

**Q9.** Agentic workloads typically spend 30-70% of their time in I/O wait -- the agent sends a tool call or LLM request and then waits for a response. With fixed-instance pricing (e.g., an EC2 instance running Selenium), you pay for the full duration including all idle time. With AgentCore's model, CPU charges only accrue during active processing, and I/O wait is free. This means you only pay for the 30-70% of time that involves actual computation, resulting in significant cost savings. The per-second granularity (with 1-second minimum) further avoids over-billing for short bursts of activity.

**Q10.** Three security measures for a PII-handling browser agent on an internal HR portal:

1. **Session recording to a secured S3 bucket**: Enable session recording on a custom browser for complete audit trails of every action the agent takes, storing recordings in an encrypted S3 bucket with restricted access policies. This supports compliance requirements and incident investigation.

2. **Cedar policies via the Policy Engine**: Define Cedar policies that restrict the browser agent to only the specific HR portal URLs it needs, prevent navigation to external sites, and limit the types of actions the agent can perform (e.g., read-only access to certain pages). These policies are enforced deterministically at the Gateway layer and cannot be bypassed by prompt injection.

3. **Live View for human oversight**: Enable Live View during sensitive operations so a human operator can monitor and intervene in real time if the agent attempts an unauthorized action on the HR portal. Combine this with short session timeouts to minimize exposure windows.

Additional measures worth mentioning: leveraging microVM isolation (which is automatic) to ensure no cross-session PII leakage, and applying least-privilege IAM execution roles to the custom browser resource.
