"""
streaming_agent.py -- AgentCore Runtime agent with streaming (SSE) responses.

This agent demonstrates how to return Server-Sent Events (SSE) from the
POST /invocations endpoint so that clients receive partial results in
real time instead of waiting for the full response.

Container requirements:
    - arm64 image
    - Listens on 0.0.0.0:8080
    - Exposes POST /invocations and GET /ping

Run locally:
    pip install fastapi uvicorn boto3
    uvicorn streaming_agent:app --host 0.0.0.0 --port 8080

Test locally:
    curl -N -X POST http://localhost:8080/invocations \
        -H "Content-Type: application/json" \
        -d '{"prompt": "Explain microVM isolation in three bullet points."}'
"""

import asyncio
import json
import time
from typing import AsyncGenerator

import boto3
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(title="Streaming Agent")

# Bedrock client -- uses the container's IAM role credentials automatically
bedrock_runtime = boto3.client("bedrock-runtime", region_name="us-west-2")

MODEL_ID = "anthropic.claude-sonnet-4-20250514"


# ---------------------------------------------------------------------------
# Health check -- required by AgentCore Runtime
# ---------------------------------------------------------------------------
@app.get("/ping")
async def ping():
    """Health check endpoint. Returns 'Healthy' when the agent is ready."""
    return {"status": "Healthy", "time_of_last_update": int(time.time())}


# ---------------------------------------------------------------------------
# Primary invocation endpoint -- streaming SSE response
# ---------------------------------------------------------------------------
@app.post("/invocations")
async def invocations(request: Request):
    """
    Accepts a JSON body with a 'prompt' field.
    If the client sends Accept: text/event-stream, returns an SSE stream.
    Otherwise, returns a single JSON response.
    """
    body = await request.json()
    prompt = body.get("prompt", "")
    accept = request.headers.get("accept", "application/json")

    if not prompt:
        return JSONResponse(
            status_code=400,
            content={"error": "Missing 'prompt' in request body."},
        )

    if "text/event-stream" in accept:
        # ---- Streaming path ----
        return StreamingResponse(
            _stream_bedrock_response(prompt),
            media_type="text/event-stream",
        )
    else:
        # ---- Non-streaming path ----
        full_response = await _invoke_bedrock(prompt)
        return JSONResponse({"response": full_response, "status": "success"})


# ---------------------------------------------------------------------------
# Bedrock interaction helpers
# ---------------------------------------------------------------------------
async def _stream_bedrock_response(prompt: str) -> AsyncGenerator[str, None]:
    """
    Calls Amazon Bedrock with streaming enabled and yields SSE events
    as each text chunk arrives.

    SSE format:
        data: {"text": "partial chunk", "done": false}\n\n
        data: {"text": "", "done": true}\n\n
    """
    try:
        response = bedrock_runtime.invoke_model_with_response_stream(
            modelId=MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(
                {
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 1024,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ),
        )

        stream = response.get("body")
        for event in stream:
            chunk = event.get("chunk")
            if chunk:
                payload = json.loads(chunk.get("bytes", b"{}"))

                # Anthropic streaming events: content_block_delta contains the text
                if payload.get("type") == "content_block_delta":
                    text = payload.get("delta", {}).get("text", "")
                    sse_data = json.dumps({"text": text, "done": False})
                    yield f"data: {sse_data}\n\n"
                    # Small delay to avoid overwhelming slow clients
                    await asyncio.sleep(0)

        # Signal completion
        yield f"data: {json.dumps({'text': '', 'done': True})}\n\n"

    except Exception as exc:
        error_data = json.dumps({"error": str(exc), "done": True})
        yield f"data: {error_data}\n\n"


async def _invoke_bedrock(prompt: str) -> str:
    """Non-streaming Bedrock invocation. Returns the full response text."""
    response = bedrock_runtime.invoke_model(
        modelId=MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "messages": [{"role": "user", "content": prompt}],
            }
        ),
    )
    result = json.loads(response["body"].read())
    return result["content"][0]["text"]


# ---------------------------------------------------------------------------
# WebSocket endpoint -- real-time bidirectional streaming
# ---------------------------------------------------------------------------
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    """
    WebSocket handler for real-time bidirectional communication.
    The client sends JSON messages with a 'prompt' field and receives
    streamed text chunks as they are generated.
    """
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            prompt = data.get("prompt", "")

            if not prompt:
                await websocket.send_text(
                    json.dumps({"error": "Missing 'prompt'."})
                )
                continue

            # Stream the Bedrock response over the WebSocket
            try:
                response = bedrock_runtime.invoke_model_with_response_stream(
                    modelId=MODEL_ID,
                    contentType="application/json",
                    accept="application/json",
                    body=json.dumps(
                        {
                            "anthropic_version": "bedrock-2023-05-31",
                            "max_tokens": 1024,
                            "messages": [{"role": "user", "content": prompt}],
                        }
                    ),
                )

                stream = response.get("body")
                for event in stream:
                    chunk = event.get("chunk")
                    if chunk:
                        payload = json.loads(chunk.get("bytes", b"{}"))
                        if payload.get("type") == "content_block_delta":
                            text = payload.get("delta", {}).get("text", "")
                            await websocket.send_text(
                                json.dumps(
                                    {
                                        "text": text,
                                        "done": False,
                                        "message_type": "agent_response",
                                    }
                                )
                            )

                await websocket.send_text(
                    json.dumps(
                        {"text": "", "done": True, "message_type": "agent_response"}
                    )
                )

            except Exception as exc:
                await websocket.send_text(
                    json.dumps({"error": str(exc), "done": True})
                )

    except WebSocketDisconnect:
        pass  # Client disconnected -- nothing to clean up


# ---------------------------------------------------------------------------
# Entry point for local development
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
