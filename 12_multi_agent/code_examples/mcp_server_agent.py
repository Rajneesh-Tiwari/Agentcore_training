"""
Module 12 -- Multi-Agent Communication
Example: Agent Exposing Capabilities via MCP

This example demonstrates how to create an agent that exposes its capabilities
as an MCP (Model Context Protocol) server on Amazon Bedrock AgentCore. The
agent exposes:
  1. Tools   -- actions other agents can invoke (search, summarize, analyze).
  2. Resources -- read-only data endpoints (knowledge base metadata).
  3. Prompts -- reusable prompt templates for common tasks.

Prerequisites:
  pip install mcp

Deployment:
  pip install bedrock-agentcore-starter-toolkit
  agentcore configure -e mcp_server_agent.py --protocol MCP
  agentcore launch

Local testing:
  python mcp_server_agent.py
  # Then use MCP Inspector:
  npx @modelcontextprotocol/inspector
  # Enter URL: http://localhost:8000/mcp

Protocol details:
  - Port: 8000
  - Path: /mcp
  - Transport: streamable-http
  - Mode: stateless (platform manages session IDs)
"""

import json
import logging
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Create the MCP server in stateless mode (recommended default).
# For multi-turn interactions or progress notifications, use
# stateless_http=False.
mcp = FastMCP(
    name="Research Assistant MCP Server",
    host="0.0.0.0",
    port=8000,
    stateless_http=True,
)

# ---------------------------------------------------------------------------
# Simulated knowledge base (replace with real data sources in production)
# ---------------------------------------------------------------------------

KNOWLEDGE_BASE = [
    {
        "id": "doc-001",
        "title": "Amazon Bedrock AgentCore Overview",
        "content": (
            "Amazon Bedrock AgentCore is a managed platform for deploying and "
            "scaling AI agents. It provides 9 services: Runtime, Memory, "
            "Gateway, Identity, Policy, Evaluations, Observability, Code "
            "Interpreter, and Browser."
        ),
        "tags": ["aws", "agentcore", "overview"],
        "created": "2025-06-15",
    },
    {
        "id": "doc-002",
        "title": "A2A Protocol Guide",
        "content": (
            "The Agent-to-Agent (A2A) protocol enables inter-agent "
            "communication using JSON-RPC over HTTP. Agents expose Agent Cards "
            "for discovery and use a task lifecycle with states: submitted, "
            "working, input-required, completed, and failed."
        ),
        "tags": ["a2a", "protocol", "multi-agent"],
        "created": "2025-07-20",
    },
    {
        "id": "doc-003",
        "title": "MCP Server Development",
        "content": (
            "The Model Context Protocol (MCP) allows agents to expose tools, "
            "resources, and prompts through a standardized interface. MCP "
            "servers run on port 8000 and use the /mcp path."
        ),
        "tags": ["mcp", "protocol", "tools"],
        "created": "2025-08-10",
    },
    {
        "id": "doc-004",
        "title": "Multi-Agent Orchestration Patterns",
        "content": (
            "Common orchestration patterns include hub-and-spoke (centralized "
            "orchestrator), peer-to-peer (decentralized), and pipeline "
            "(sequential). Hub-and-spoke is the most common pattern for "
            "enterprise multi-agent systems."
        ),
        "tags": ["orchestration", "multi-agent", "patterns"],
        "created": "2025-09-05",
    },
]

# ---------------------------------------------------------------------------
# TOOLS -- actions other agents can invoke
# ---------------------------------------------------------------------------


@mcp.tool()
def search_knowledge_base(query: str, max_results: int = 3) -> str:
    """Search the knowledge base for documents matching the query.

    Performs a simple keyword search across document titles, content, and tags.
    Returns matching documents with their IDs, titles, and relevant excerpts.

    Args:
        query: Search query string. Keywords are matched against titles,
               content, and tags.
        max_results: Maximum number of results to return (default: 3).

    Returns:
        JSON string containing matching documents.
    """
    query_lower = query.lower()
    scored_results = []

    for doc in KNOWLEDGE_BASE:
        score = 0
        searchable = f"{doc['title']} {doc['content']} {' '.join(doc['tags'])}"
        for word in query_lower.split():
            if word in searchable.lower():
                score += 1
        if score > 0:
            scored_results.append((score, doc))

    # Sort by relevance score (descending)
    scored_results.sort(key=lambda x: x[0], reverse=True)
    top_results = [doc for _, doc in scored_results[:max_results]]

    if not top_results:
        return json.dumps({"results": [], "message": "No matching documents found."})

    return json.dumps({"results": top_results, "total_matches": len(scored_results)})


@mcp.tool()
def summarize_text(text: str, max_sentences: int = 3) -> str:
    """Summarize a block of text by extracting the most important sentences.

    This is a simplified extractive summarizer. In production, you would
    delegate to an LLM for abstractive summarization.

    Args:
        text: The text to summarize.
        max_sentences: Maximum number of sentences in the summary (default: 3).

    Returns:
        A summarized version of the input text.
    """
    sentences = [s.strip() for s in text.replace("\n", " ").split(".") if s.strip()]
    if len(sentences) <= max_sentences:
        return text

    # Simple heuristic: pick sentences by length (longer = more informative)
    scored = sorted(sentences, key=len, reverse=True)
    selected = scored[:max_sentences]

    # Restore original order
    ordered = [s for s in sentences if s in selected]
    return ". ".join(ordered) + "."


@mcp.tool()
def analyze_sentiment(text: str) -> str:
    """Analyze the sentiment of a given text.

    Uses a simple keyword-based approach. In production, use a proper NLP
    model or LLM for accurate sentiment analysis.

    Args:
        text: The text to analyze for sentiment.

    Returns:
        JSON string with sentiment label and confidence score.
    """
    positive_words = {
        "good", "great", "excellent", "amazing", "wonderful", "fantastic",
        "love", "happy", "success", "powerful", "innovative", "enables",
    }
    negative_words = {
        "bad", "terrible", "awful", "horrible", "hate", "fail", "poor",
        "broken", "error", "crash", "problem", "issue",
    }

    words = set(text.lower().split())
    pos_count = len(words & positive_words)
    neg_count = len(words & negative_words)
    total = pos_count + neg_count

    if total == 0:
        sentiment = "neutral"
        confidence = 0.5
    elif pos_count > neg_count:
        sentiment = "positive"
        confidence = pos_count / total
    elif neg_count > pos_count:
        sentiment = "negative"
        confidence = neg_count / total
    else:
        sentiment = "mixed"
        confidence = 0.5

    return json.dumps({
        "sentiment": sentiment,
        "confidence": round(confidence, 2),
        "positive_signals": pos_count,
        "negative_signals": neg_count,
    })


@mcp.tool()
def get_document_by_id(document_id: str) -> str:
    """Retrieve a specific document from the knowledge base by its ID.

    Args:
        document_id: The unique document identifier (e.g., 'doc-001').

    Returns:
        JSON string containing the full document, or an error message.
    """
    for doc in KNOWLEDGE_BASE:
        if doc["id"] == document_id:
            return json.dumps(doc)
    return json.dumps({"error": f"Document '{document_id}' not found."})


# ---------------------------------------------------------------------------
# RESOURCES -- read-only data endpoints
# ---------------------------------------------------------------------------

# Note: Resources in MCP are read-only data that clients can access without
# "calling" a tool. They are ideal for metadata, configuration, and reference
# data. The @mcp.resource() decorator exposes a function as an MCP resource.
#
# Resource URIs follow the pattern: protocol://path
# Common patterns include:
#   - config://settings
#   - data://knowledge-base/stats
#   - info://server/status


@mcp.resource("data://knowledge-base/stats")
def knowledge_base_stats() -> str:
    """Return statistics about the knowledge base.

    Provides metadata about the knowledge base including document count,
    available tags, and last update timestamp.
    """
    all_tags = set()
    for doc in KNOWLEDGE_BASE:
        all_tags.update(doc["tags"])

    stats = {
        "total_documents": len(KNOWLEDGE_BASE),
        "available_tags": sorted(all_tags),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
    return json.dumps(stats)


@mcp.resource("config://server/capabilities")
def server_capabilities() -> str:
    """Return the capabilities of this MCP server.

    Lists all available tools, resources, and prompts with brief descriptions.
    """
    capabilities = {
        "tools": [
            {"name": "search_knowledge_base", "type": "search"},
            {"name": "summarize_text", "type": "text-processing"},
            {"name": "analyze_sentiment", "type": "analysis"},
            {"name": "get_document_by_id", "type": "retrieval"},
        ],
        "resources": [
            "data://knowledge-base/stats",
            "config://server/capabilities",
        ],
        "prompts": [
            "research-query",
            "document-analysis",
        ],
    }
    return json.dumps(capabilities)


# ---------------------------------------------------------------------------
# PROMPTS -- reusable prompt templates
# ---------------------------------------------------------------------------

# Prompts are parameterized templates that clients can retrieve and fill in.
# They help standardize how agents interact with this server.


@mcp.prompt()
def research_query(topic: str, depth: str = "brief") -> str:
    """Generate a structured research query prompt.

    Args:
        topic: The research topic to investigate.
        depth: Level of detail -- 'brief', 'moderate', or 'detailed'.
    """
    depth_instructions = {
        "brief": "Provide a concise 2-3 sentence overview.",
        "moderate": "Provide a paragraph with key points and examples.",
        "detailed": (
            "Provide a comprehensive analysis with background context, "
            "key findings, examples, and implications."
        ),
    }
    instruction = depth_instructions.get(depth, depth_instructions["brief"])

    return (
        f"Research the following topic: {topic}\n\n"
        f"Instructions: {instruction}\n\n"
        f"Use the search_knowledge_base tool to find relevant documents, "
        f"then synthesize the information into a coherent response."
    )


@mcp.prompt()
def document_analysis(document_id: str) -> str:
    """Generate a prompt for analyzing a specific document.

    Args:
        document_id: The ID of the document to analyze (e.g., 'doc-001').
    """
    return (
        f"Analyze the document with ID '{document_id}':\n\n"
        f"1. Use get_document_by_id to retrieve the full document.\n"
        f"2. Use analyze_sentiment to assess the document's tone.\n"
        f"3. Use summarize_text to create a concise summary.\n\n"
        f"Provide your analysis in a structured format with sections for "
        f"Summary, Sentiment, and Key Takeaways."
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("Starting MCP server on 0.0.0.0:8000")
    logger.info("MCP endpoint: http://0.0.0.0:8000/mcp")
    logger.info("Test with MCP Inspector: npx @modelcontextprotocol/inspector")
    mcp.run(transport="streamable-http")


# ===========================================================================
# Client usage example (for testing against this MCP server)
# ===========================================================================
#
# Run this in a separate Python process after starting the server.
#
# Prerequisites:
#   pip install mcp
#
# Usage:
#   python -c "
#   import asyncio
#   from mcp_server_agent import test_mcp_client
#   asyncio.run(test_mcp_client())
#   "
# ---------------------------------------------------------------------------

async def test_mcp_client():
    """Test client that connects to this MCP server and exercises its tools."""
    import os
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    # For local testing, use localhost. For deployed agents, use the
    # AgentCore runtime URL with Bearer token authentication.
    mcp_url = os.environ.get("MCP_URL", "http://localhost:8000/mcp")
    bearer_token = os.environ.get("BEARER_TOKEN", "")

    headers = {}
    if bearer_token:
        headers["authorization"] = f"Bearer {bearer_token}"

    logger.info("Connecting to MCP server at %s", mcp_url)

    async with streamablehttp_client(
        mcp_url, headers, timeout=120, terminate_on_close=False
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # 1. List available tools
            tools = await session.list_tools()
            logger.info("Available tools:")
            for tool in tools.tools:
                logger.info("  - %s: %s", tool.name, tool.description)

            # 2. Search the knowledge base
            search_result = await session.call_tool(
                "search_knowledge_base",
                arguments={"query": "multi-agent protocol", "max_results": 2},
            )
            logger.info("Search results: %s", search_result)

            # 3. Analyze sentiment
            sentiment_result = await session.call_tool(
                "analyze_sentiment",
                arguments={
                    "text": "AgentCore is an amazing and powerful platform "
                            "that enables innovative agent development."
                },
            )
            logger.info("Sentiment: %s", sentiment_result)

            # 4. Summarize text
            summary_result = await session.call_tool(
                "summarize_text",
                arguments={
                    "text": (
                        "Amazon Bedrock AgentCore is a managed platform. "
                        "It provides nine services. The Runtime handles "
                        "execution. Memory persists context. Gateway connects "
                        "tools. Identity manages authentication. Policy "
                        "enforces guardrails. Evaluations measure quality. "
                        "Observability provides monitoring."
                    ),
                    "max_sentences": 3,
                },
            )
            logger.info("Summary: %s", summary_result)

            logger.info("All tests passed.")
