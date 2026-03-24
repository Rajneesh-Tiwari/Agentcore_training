"""
Module 08 -- Code Interpreter Agent Example
============================================

This example demonstrates an agent that uses Amazon Bedrock AgentCore's
Code Interpreter to analyze a sales dataset and generate a chart.

The agent:
1. Uploads a CSV dataset to the Code Interpreter session
2. Asks the LLM to write analysis code
3. Executes the code in the sandboxed interpreter
4. Returns the results (summary statistics + a chart)

Prerequisites:
    pip install bedrock-agentcore boto3 strands-agents

    IAM permissions required:
    - bedrock-agentcore:CreateCodeInterpreter
    - bedrock-agentcore:StartCodeInterpreterSession
    - bedrock-agentcore:InvokeCodeInterpreter
    - bedrock-agentcore:StopCodeInterpreterSession
    - bedrock:InvokeModel (for the LLM)

Usage:
    python code_interpreter_agent.py
"""

import json
import os
import asyncio

from strands import Agent, tool
from bedrock_agentcore.tools.code_interpreter_client import code_session

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")

# ---------------------------------------------------------------------------
# Shared session -- reuse a single Code Interpreter session across tool calls
# so that state (variables, imports, files) persists between executions.
# ---------------------------------------------------------------------------
_shared_code_client = None


def get_shared_code_client():
    """Return the shared Code Interpreter client.

    The session is created once (by the run_analysis or run_direct entrypoints)
    and reused across multiple tool calls so that clearContext=False actually
    preserves state between executions.
    """
    if _shared_code_client is None:
        raise RuntimeError(
            "No shared code session is active. "
            "Call this from within a `with code_session(...)` block."
        )
    return _shared_code_client

SYSTEM_PROMPT = """You are a data analyst agent. When the user asks you to analyze
data, you MUST use the execute_python tool to write and run Python code.

Guidelines:
- Always validate your answers through actual code execution.
- Use pandas for data manipulation and matplotlib for visualizations.
- Include error handling (try/except) in your code.
- Print results clearly with descriptive labels.
- When generating charts, save them to /tmp/ and describe what the chart shows.
- Show your work: print intermediate results so the user can follow along.
"""

# ---------------------------------------------------------------------------
# Sample data -- in production this would come from S3 or an upload
# ---------------------------------------------------------------------------

SAMPLE_CSV_DATA = """\
month,region,product,units_sold,revenue
2025-01,North,Widget A,150,4500.00
2025-01,North,Widget B,200,8000.00
2025-01,South,Widget A,120,3600.00
2025-01,South,Widget B,180,7200.00
2025-02,North,Widget A,175,5250.00
2025-02,North,Widget B,220,8800.00
2025-02,South,Widget A,130,3900.00
2025-02,South,Widget B,190,7600.00
2025-03,North,Widget A,200,6000.00
2025-03,North,Widget B,250,10000.00
2025-03,South,Widget A,160,4800.00
2025-03,South,Widget B,210,8400.00
2025-04,North,Widget A,180,5400.00
2025-04,North,Widget B,230,9200.00
2025-04,South,Widget A,145,4350.00
2025-04,South,Widget B,200,8000.00
"""

# ---------------------------------------------------------------------------
# Code Interpreter tool definition
# ---------------------------------------------------------------------------


@tool
def execute_python(code: str, description: str = "") -> str:
    """Execute Python code in a secure, sandboxed Code Interpreter session.

    Use this tool to run Python code for data analysis, math, chart generation,
    or any computation. The code runs in an isolated container with pandas,
    numpy, matplotlib, and other common libraries pre-installed.

    The session is shared across tool calls so that variables, imports, and
    files persist between executions (clearContext=False).

    Args:
        code: The Python code to execute.
        description: Optional description of what the code does (added as a
            comment at the top for traceability).

    Returns:
        JSON string containing stdout, stderr, and exit code from the execution.
    """
    if description:
        code = f"# {description}\n{code}"

    print(f"\n--- Executing Code ---\n{code}\n--- End Code ---\n")

    code_client = get_shared_code_client()
    response = code_client.invoke(
        "executeCode",
        {
            "code": code,
            "language": "python",
            "clearContext": False,  # Maintain state between executions
        },
    )

    results = []
    for event in response["stream"]:
        result = event.get("result", {})
        results.append(result)

        # Print structured output for visibility
        structured = result.get("structuredContent", {})
        if structured.get("stdout"):
            print(f"[stdout] {structured['stdout']}")
        if structured.get("stderr"):
            print(f"[stderr] {structured['stderr']}")
        if structured.get("exitCode") is not None:
            print(f"[exit code] {structured['exitCode']}")

    return json.dumps(results, indent=2)


# ---------------------------------------------------------------------------
# Upload helper -- loads sample data into the interpreter session
# ---------------------------------------------------------------------------


@tool
def upload_sample_data() -> str:
    """Upload the sample sales CSV data to the Code Interpreter session.

    This writes the sample data to /tmp/sales_data.csv inside the interpreter
    so that analysis code can read it.

    Returns:
        Confirmation message with the file path.
    """
    upload_code = f'''
import os

csv_data = """{SAMPLE_CSV_DATA}"""

filepath = "/tmp/sales_data.csv"
with open(filepath, "w") as f:
    f.write(csv_data)

print(f"Data written to {{filepath}}")
print(f"File size: {{os.path.getsize(filepath)}} bytes")
'''

    code_client = get_shared_code_client()
    response = code_client.invoke(
        "executeCode",
        {
            "code": upload_code,
            "language": "python",
            "clearContext": False,
        },
    )

    for event in response["stream"]:
        result = event.get("result", {})
        structured = result.get("structuredContent", {})
        if structured.get("stdout"):
            return structured["stdout"]

    return "Data uploaded to /tmp/sales_data.csv"


# ---------------------------------------------------------------------------
# Agent setup and execution
# ---------------------------------------------------------------------------


def create_agent() -> Agent:
    """Create and configure the data analysis agent."""
    return Agent(
        tools=[execute_python, upload_sample_data],
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
    )


async def run_analysis():
    """Run an end-to-end data analysis workflow.

    Creates a single Code Interpreter session that is shared across all
    tool calls so that state (variables, imports, files) persists.
    """
    global _shared_code_client

    print("=" * 70)
    print("DATA ANALYSIS AGENT -- Code Interpreter Demo")
    print("=" * 70)

    with code_session(AWS_REGION) as shared_client:
        _shared_code_client = shared_client
        try:
            agent = create_agent()

            # Step 1: Upload data
            print("\n[Step 1] Uploading sample sales data...")
            response1 = agent(
                "Upload the sample sales data so we can analyze it."
            )
            print(f"\nAgent response: {response1}\n")

            # Step 2: Exploratory analysis
            print("\n[Step 2] Running exploratory analysis...")
            response2 = agent(
                "Load the CSV from /tmp/sales_data.csv and give me a summary: "
                "total revenue by region, total units sold by product, and the "
                "month with the highest overall revenue."
            )
            print(f"\nAgent response: {response2}\n")

            # Step 3: Generate chart
            print("\n[Step 3] Generating visualization...")
            response3 = agent(
                "Create a grouped bar chart showing monthly revenue by region. "
                "Save it to /tmp/revenue_chart.png. Use a clean style with a title "
                "and axis labels."
            )
            print(f"\nAgent response: {response3}\n")

            print("=" * 70)
            print("Analysis complete. Chart saved to /tmp/revenue_chart.png")
            print("=" * 70)
        finally:
            _shared_code_client = None


# ---------------------------------------------------------------------------
# Alternative: LangChain integration
# ---------------------------------------------------------------------------


def run_with_langchain():
    """Demonstrate the same workflow using LangChain instead of Strands.

    This shows how to wrap the Code Interpreter as a LangChain tool,
    making it easy to migrate existing LangChain agents.

    Prerequisites:
        pip install langchain langchain_aws bedrock-agentcore
    """
    from langchain.agents import create_tool_calling_agent, AgentExecutor
    from langchain_aws import ChatBedrockConverse
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain.agents import tool as langchain_tool

    @langchain_tool
    def execute_python_lc(code: str, description: str = "") -> str:
        """Execute Python code in a secure Code Interpreter sandbox."""
        if description:
            code = f"# {description}\n{code}"

        with code_session(AWS_REGION) as code_client:
            response = code_client.invoke(
                "executeCode",
                {
                    "code": code,
                    "language": "python",
                    "clearContext": False,
                },
            )

            for event in response["stream"]:
                return json.dumps(event.get("result", {}))

    # Initialize the LLM
    llm = ChatBedrockConverse(
        model_id="anthropic.claude-sonnet-4-20250514",
        region_name=AWS_REGION,
    )

    # Create the agent
    tools = [execute_python_lc]
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("user", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )

    agent = create_tool_calling_agent(llm, tools, prompt)
    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

    # Run a query
    response = agent_executor.invoke(
        {"input": "Calculate the first 20 Fibonacci numbers and their sum."}
    )
    print(response["output"])


# ---------------------------------------------------------------------------
# Direct usage (no agent framework)
# ---------------------------------------------------------------------------


def run_direct():
    """Use Code Interpreter directly without an agent framework.

    This is the simplest integration pattern -- useful for scripted
    workflows where you know exactly what code to execute.
    """
    print("=" * 70)
    print("DIRECT CODE INTERPRETER USAGE (no agent framework)")
    print("=" * 70)

    with code_session(AWS_REGION) as code_client:
        # Step 1: Write data
        code_client.invoke(
            "executeCode",
            {
                "code": f'csv_data = """{SAMPLE_CSV_DATA}"""\n'
                        'with open("/tmp/data.csv", "w") as f:\n'
                        '    f.write(csv_data)\n'
                        'print("Data written.")',
                "language": "python",
                "clearContext": False,
            },
        )

        # Step 2: Analyze (state persists from step 1)
        response = code_client.invoke(
            "executeCode",
            {
                "code": (
                    "import pandas as pd\n"
                    "df = pd.read_csv('/tmp/data.csv')\n"
                    "print('=== Summary Statistics ===')\n"
                    "print(f'Total revenue: ${df[\"revenue\"].sum():,.2f}')\n"
                    "print(f'Total units sold: {df[\"units_sold\"].sum():,}')\n"
                    "print(f'Unique regions: {df[\"region\"].nunique()}')\n"
                    "print(f'Unique products: {df[\"product\"].nunique()}')\n"
                    "print()\n"
                    "print('=== Revenue by Region ===')\n"
                    "print(df.groupby('region')['revenue'].sum().to_string())\n"
                ),
                "language": "python",
                "clearContext": False,
            },
        )

        for event in response["stream"]:
            result = event.get("result", {})
            structured = result.get("structuredContent", {})
            if structured.get("stdout"):
                print(structured["stdout"])

        # Step 3: Generate chart
        chart_response = code_client.invoke(
            "executeCode",
            {
                "code": (
                    "import matplotlib\n"
                    "matplotlib.use('Agg')\n"
                    "import matplotlib.pyplot as plt\n"
                    "\n"
                    "pivot = df.pivot_table(\n"
                    "    values='revenue', index='month',\n"
                    "    columns='region', aggfunc='sum'\n"
                    ")\n"
                    "pivot.plot(kind='bar', figsize=(10, 6))\n"
                    "plt.title('Monthly Revenue by Region')\n"
                    "plt.xlabel('Month')\n"
                    "plt.ylabel('Revenue ($)')\n"
                    "plt.tight_layout()\n"
                    "plt.savefig('/tmp/revenue_chart.png', dpi=150)\n"
                    "print('Chart saved to /tmp/revenue_chart.png')\n"
                ),
                "language": "python",
                "clearContext": False,
            },
        )

        for event in chart_response["stream"]:
            result = event.get("result", {})
            structured = result.get("structuredContent", {})
            if structured.get("stdout"):
                print(structured["stdout"])


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--langchain":
        run_with_langchain()
    elif len(sys.argv) > 1 and sys.argv[1] == "--direct":
        run_direct()
    else:
        # Default: run the Strands agent
        asyncio.run(run_analysis())
