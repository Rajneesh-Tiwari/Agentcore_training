# ---------------------------------------------------------------------------
# Dockerfile for Amazon Bedrock AgentCore Runtime
# ---------------------------------------------------------------------------
# AgentCore Runtime runs containers on arm64 (AWS Graviton) architecture.
# This Dockerfile targets linux/arm64 to match the production environment.
#
# Build:
#   docker buildx build --platform linux/arm64 -t hello-agent:latest .
#
# Run locally:
#   docker run -p 8080:8080 hello-agent:latest
#
# Test:
#   curl -X POST http://localhost:8080/invoke \
#     -H "Content-Type: application/json" \
#     -d '{"prompt": "Hello!"}'
# ---------------------------------------------------------------------------

# --- Stage 1: Base image (arm64) ---
FROM --platform=linux/arm64 python:3.12-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered output
# so that logs appear immediately in CloudWatch.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# --- Stage 2: Install dependencies ---
# Copy requirements first for better Docker layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# --- Stage 3: Copy application code ---
COPY . .

# --- Expose the port AgentCore Runtime expects ---
# AgentCore routes traffic to port 8080 inside the container.
EXPOSE 8080

# --- Health check ---
# AgentCore Runtime probes /ping to determine container readiness.
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/ping')" || exit 1

# --- Start the agent ---
CMD ["python3", "hello_agent.py"]
