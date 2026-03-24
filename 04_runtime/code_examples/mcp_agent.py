"""
mcp_agent.py -- AgentCore Runtime agent running in MCP protocol mode.

This example demonstrates how to build an MCP (Model Context Protocol) server
that exposes tools which any MCP-compatible client can discover and invoke.
The server runs on port 8000 at /mcp, as required by AgentCore Runtime's MCP
protocol contract.

MCP container requirements:
    - arm64 image
    - MCP server listening on 0.0.0.0:8000/mcp
    - Stateless or stateful streamable-HTTP transport

Install dependencies:
    pip install "mcp[cli]" boto3 httpx

Run locally:
    python mcp_agent.py

Test with MCP Inspector:
    npx @modelcontextprotocol/inspector
    # Then connect to http://localhost:8000/mcp

Test with the included client (at the bottom of this file):
    python mcp_agent.py --client

Deploy to AgentCore:
    agentcore configure -e mcp_agent.py --protocol MCP
    agentcore launch
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone

import boto3
from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# MCP Server definition
# ---------------------------------------------------------------------------
# stateless_http=True is recommended for simple tool servers.
# Set to False if you need multi-turn state, LLM sampling, or progress
# notifications within a single MCP session.
mcp = FastMCP(
    name="AgentCore MCP Demo Server",
    host="0.0.0.0",
    port=8000,
    stateless_http=True,
)


# ---------------------------------------------------------------------------
# Tool: Summarize text using Amazon Bedrock
# ---------------------------------------------------------------------------
@mcp.tool()
def summarize_text(text: str, max_sentences: int = 3) -> str:
    """Summarize the provided text into the requested number of sentences
    using Amazon Bedrock (Claude)."""

    bedrock = boto3.client("bedrock-runtime", region_name="us-west-2")
    prompt = (
        f"Summarize the following text in at most {max_sentences} sentences. "
        f"Return only the summary, no preamble.\n\n{text}"
    )

    response = bedrock.invoke_model(
        modelId="anthropic.claude-sonnet-4-20250514",
        contentType="application/json",
        accept="application/json",
        body=json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 512,
                "messages": [{"role": "user", "content": prompt}],
            }
        ),
    )
    result = json.loads(response["body"].read())
    return result["content"][0]["text"]


# ---------------------------------------------------------------------------
# Tool: Simple calculator
# ---------------------------------------------------------------------------
@mcp.tool()
def calculate(expression: str) -> str:
    """Evaluate a mathematical expression safely. Supports basic arithmetic
    operators: +, -, *, /, **, %, and parentheses.

    Examples:
        calculate("2 + 3")        -> "5"
        calculate("(10 - 2) * 4") -> "32"
    """
    # Restrict to safe characters to avoid code injection
    allowed = set("0123456789+-*/.%() ")
    if not all(ch in allowed for ch in expression):
        return "Error: expression contains disallowed characters."

    try:
        result = eval(expression, {"__builtins__": {}})  # noqa: S307
        return str(result)
    except Exception as exc:
        return f"Error: {exc}"


# ---------------------------------------------------------------------------
# Tool: Get current UTC time
# ---------------------------------------------------------------------------
@mcp.tool()
def current_utc_time() -> str:
    """Return the current date and time in UTC as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Tool: Look up an item in a mock product catalog
# ---------------------------------------------------------------------------
_CATALOG = {
    "SKU-001": {"name": "Wireless Mouse", "price": 29.99, "stock": 142},
    "SKU-002": {"name": "Mechanical Keyboard", "price": 89.95, "stock": 67},
    "SKU-003": {"name": "USB-C Hub", "price": 45.00, "stock": 0},
    "SKU-004": {"name": "27-inch Monitor", "price": 349.99, "stock": 23},
}


@mcp.tool()
def lookup_product(sku: str) -> str:
    """Look up a product by SKU in the catalog. Returns product details
    as a JSON string, or an error if the SKU is not found.

    Available SKUs: SKU-001, SKU-002, SKU-003, SKU-004
    """
    product = _CATALOG.get(sku.upper())
    if product is None:
        return json.dumps({"error": f"SKU '{sku}' not found in catalog."})
    return json.dumps({"sku": sku.upper(), **product})


# ---------------------------------------------------------------------------
# MCP Client -- for testing against a running server
# ---------------------------------------------------------------------------
async def _run_client(server_url: str = "http://localhost:8000/mcp"):
    """Connect to the MCP server, list tools, and call each one."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    logger.info("Connecting to MCP server at %s", server_url)

    async with streamablehttp_client(
        server_url, headers={}, timeout=120, terminate_on_close=False
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # List available tools
            tools_result = await session.list_tools()
            logger.info("Available tools:")
            for tool in tools_result.tools:
                logger.info("  - %s: %s", tool.name, tool.description)

            # Call the calculator tool
            logger.info("\n--- Calling calculate('(7 + 3) * 5') ---")
            calc_result = await session.call_tool(
                "calculate", {"expression": "(7 + 3) * 5"}
            )
            logger.info("Result: %s", calc_result.content[0].text)

            # Call the time tool
            logger.info("\n--- Calling current_utc_time() ---")
            time_result = await session.call_tool("current_utc_time", {})
            logger.info("Result: %s", time_result.content[0].text)

            # Call the product lookup tool
            logger.info("\n--- Calling lookup_product('SKU-002') ---")
            product_result = await session.call_tool(
                "lookup_product", {"sku": "SKU-002"}
            )
            logger.info("Result: %s", product_result.content[0].text)

    logger.info("Client session complete.")


# ---------------------------------------------------------------------------
# Remote client -- for invoking the MCP server deployed on AgentCore
# ---------------------------------------------------------------------------
async def _run_remote_client():
    """Connect to the MCP server deployed on AgentCore Runtime."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    agent_arn = os.environ.get("AGENT_ARN")
    bearer_token = os.environ.get("BEARER_TOKEN")

    if not agent_arn or not bearer_token:
        logger.error("Set AGENT_ARN and BEARER_TOKEN environment variables.")
        sys.exit(1)

    # URL-encode the ARN for use in the path
    encoded_arn = agent_arn.replace(":", "%3A").replace("/", "%2F")
    mcp_url = (
        f"https://bedrock-agentcore.us-west-2.amazonaws.com"
        f"/runtimes/{encoded_arn}/invocations?qualifier=DEFAULT"
    )

    headers = {
        "authorization": f"Bearer {bearer_token}",
        "Content-Type": "application/json",
    }

    logger.info("Connecting to remote MCP server at %s", mcp_url)

    async with streamablehttp_client(
        mcp_url, headers=headers, timeout=120, terminate_on_close=False
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            tools_result = await session.list_tools()
            logger.info("Remote tools available:")
            for tool in tools_result.tools:
                logger.info("  - %s: %s", tool.name, tool.description)

            # Example call
            result = await session.call_tool(
                "calculate", {"expression": "2 ** 10"}
            )
            logger.info("calculate('2 ** 10') = %s", result.content[0].text)

    logger.info("Remote client session complete.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if "--client" in sys.argv:
        import asyncio

        asyncio.run(_run_client())
    elif "--remote-client" in sys.argv:
        import asyncio

        asyncio.run(_run_remote_client())
    else:
        # Start the MCP server
        logger.info("Starting MCP server on 0.0.0.0:8000/mcp ...")
        mcp.run(transport="streamable-http")
