"""
Module 06 — Code Example: Expose a Lambda Function as an Agent Tool via Gateway

This example demonstrates how to:
1. Create (or reference) a Lambda function that performs a specific task.
2. Register the Lambda as a Gateway Target with a tool schema.
3. Synchronize the Gateway so the Lambda becomes an MCP-compatible tool.
4. Invoke the Lambda tool from an agent through the Gateway.

Prerequisites:
  - boto3 installed:  pip install boto3
  - AWS credentials configured with permissions for:
      - bedrock-agentcore-gateway (Gateway management)
      - lambda (to create the Lambda, if desired)
      - iam (to create the execution role, if desired)
  - A deployed Lambda function (or use the helper below to create one)
"""

import json
import time
import boto3

# ---------------------------------------------------------------------------
# Configuration — replace these with your actual values
# ---------------------------------------------------------------------------
REGION = "us-east-1"
ACCOUNT_ID = "123456789012"  # Replace with your AWS account ID

GATEWAY_NAME = "analytics-gateway"
GATEWAY_DESCRIPTION = "Gateway for analytics and data-processing agent tools"

LAMBDA_FUNCTION_NAME = "sentiment-analyzer"
LAMBDA_FUNCTION_ARN = (
    f"arn:aws:lambda:{REGION}:{ACCOUNT_ID}:function:{LAMBDA_FUNCTION_NAME}"
)

# IAM role that the Lambda function runs as (must already exist for Step 0)
LAMBDA_EXECUTION_ROLE_ARN = (
    f"arn:aws:iam::{ACCOUNT_ID}:role/lambda-sentiment-analyzer-role"
)

# IAM role that Gateway assumes to invoke the Lambda
GATEWAY_LAMBDA_INVOKE_ROLE_ARN = (
    f"arn:aws:iam::{ACCOUNT_ID}:role/gateway-lambda-invoke-role"
)


# ---------------------------------------------------------------------------
# Step 0 (Optional): Create the Lambda function
# ---------------------------------------------------------------------------
LAMBDA_CODE = """
import json

def lambda_handler(event, context):
    \"\"\"
    Analyze the sentiment of the provided text.

    Input:
        {
            "text": "I love this product! It works great.",
            "language": "en"  // optional, defaults to "en"
        }

    Output:
        {
            "sentiment": "POSITIVE",
            "confidence": 0.97,
            "scores": {
                "positive": 0.97,
                "negative": 0.01,
                "neutral": 0.02,
                "mixed": 0.00
            }
        }
    \"\"\"
    text = event.get("text", "")
    language = event.get("language", "en")

    if not text:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "The 'text' field is required."})
        }

    # In a real implementation, call Amazon Comprehend or a custom model.
    # This is a simplified placeholder for demonstration.
    comprehend = __import__("boto3").client("comprehend", region_name="us-east-1")
    response = comprehend.detect_sentiment(Text=text, LanguageCode=language)

    return {
        "statusCode": 200,
        "body": json.dumps({
            "sentiment": response["Sentiment"],
            "confidence": response["SentimentScore"][response["Sentiment"].capitalize()],
            "scores": {
                "positive": response["SentimentScore"]["Positive"],
                "negative": response["SentimentScore"]["Negative"],
                "neutral": response["SentimentScore"]["Neutral"],
                "mixed": response["SentimentScore"]["Mixed"],
            }
        })
    }
"""


def create_lambda_function():
    """
    Create the sentiment-analyzer Lambda function.
    Skip this if you already have a Lambda function deployed.
    """
    import zipfile
    import io

    print("[0/4] Creating Lambda function...")

    # Package the code into a zip
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("lambda_function.py", LAMBDA_CODE)
    zip_buffer.seek(0)

    lambda_client = boto3.client("lambda", region_name=REGION)

    try:
        response = lambda_client.create_function(
            FunctionName=LAMBDA_FUNCTION_NAME,
            Runtime="python3.12",
            Role=LAMBDA_EXECUTION_ROLE_ARN,
            Handler="lambda_function.lambda_handler",
            Code={"ZipFile": zip_buffer.read()},
            Description="Analyzes text sentiment using Amazon Comprehend",
            Timeout=30,
            MemorySize=256,
        )
        print(f"       Lambda created: {response['FunctionArn']}")
        return response["FunctionArn"]
    except lambda_client.exceptions.ResourceConflictException:
        print(f"       Lambda '{LAMBDA_FUNCTION_NAME}' already exists. Using it.")
        return LAMBDA_FUNCTION_ARN


# ---------------------------------------------------------------------------
# Step 1: Create the Gateway
# ---------------------------------------------------------------------------
def create_gateway(client):
    """Create a new Gateway resource (or reuse an existing one)."""
    print("[1/4] Creating Gateway...")
    response = client.create_gateway(
        name=GATEWAY_NAME,
        description=GATEWAY_DESCRIPTION,
        protocolType="MCP",
    )
    gateway_id = response["gatewayId"]
    print(f"       Gateway created: {gateway_id}")
    return gateway_id


# ---------------------------------------------------------------------------
# Step 2: Register the Lambda as a Gateway Target
# ---------------------------------------------------------------------------
def create_lambda_target(client, gateway_id):
    """
    Register the Lambda function as a Gateway Target.

    Key elements:
    - targetConfiguration.lambda.lambdaArn — the Lambda to invoke.
    - toolSchema — JSON Schema describing the tool's input parameters.
      This schema is what the agent sees when deciding how to call the tool.
    - credentialProviderConfigurations — for Lambda, Gateway uses IAM (SigV4).
      You provide a role ARN that Gateway assumes to invoke the function.
    """
    print("[2/4] Creating Lambda Gateway Target...")

    # Define the tool schema — this describes the Lambda's input to the agent
    tool_schema = {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": (
                    "The text to analyze for sentiment. Can be a customer review, "
                    "support ticket, social media post, or any natural language text."
                ),
            },
            "language": {
                "type": "string",
                "description": "ISO 639-1 language code (e.g., 'en', 'es', 'fr'). Defaults to 'en'.",
                "default": "en",
                "enum": ["en", "es", "fr", "de", "it", "pt", "ar", "hi", "ja", "ko", "zh"],
            },
        },
        "required": ["text"],
    }

    response = client.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name="sentiment-analyzer",
        description=(
            "Analyzes the sentiment of text and returns a classification "
            "(POSITIVE, NEGATIVE, NEUTRAL, MIXED) with confidence scores. "
            "Useful for understanding customer feedback, reviews, and support tickets."
        ),
        targetConfiguration={
            "lambda": {
                "lambdaArn": LAMBDA_FUNCTION_ARN,
                "toolSchema": json.dumps(tool_schema),
            }
        },
        # For Lambda targets, Gateway uses IAM to invoke the function
        credentialProviderConfigurations=[
            {
                "credentialProviderType": "IAM",
                "iamCredentialProvider": {
                    "roleArn": GATEWAY_LAMBDA_INVOKE_ROLE_ARN,
                },
            }
        ],
    )
    target_id = response["targetId"]
    print(f"       Lambda target created: {target_id}")
    return target_id


# ---------------------------------------------------------------------------
# Step 3: Synchronize Gateway Targets
# ---------------------------------------------------------------------------
def synchronize_and_wait(client, gateway_id):
    """Synchronize targets and wait for the Gateway to become ACTIVE."""
    print("[3/4] Synchronizing Gateway Targets...")
    client.synchronize_gateway_targets(gatewayIdentifier=gateway_id)

    while True:
        response = client.get_gateway(gatewayIdentifier=gateway_id)
        status = response["status"]
        print(f"       Status: {status}")
        if status == "ACTIVE":
            break
        elif status == "FAILED":
            raise RuntimeError(
                f"Sync failed: {response.get('failureReason', 'unknown')}"
            )
        time.sleep(5)

    print("       Gateway is active and Lambda tool is ready.")


# ---------------------------------------------------------------------------
# Step 4: Invoke the Lambda Tool from an Agent
# ---------------------------------------------------------------------------
def invoke_from_agent(gateway_id):
    """
    Show how an agent invokes the Lambda tool through Gateway.
    The agent sees it as a standard MCP tool — it has no idea it is
    backed by a Lambda function.
    """
    print("[4/4] Invoking Lambda tool from an agent via MCP...")

    try:
        from strands import Agent
        from strands.tools.mcp import MCPClient
        from mcp.client.streamable_http import StreamableHttpTransport

        gateway_endpoint = (
            f"https://gateway.bedrock-agentcore.{REGION}.amazonaws.com"
            f"/gateways/{gateway_id}/mcp"
        )

        transport = StreamableHttpTransport(url=gateway_endpoint)
        mcp_client = MCPClient(transport)

        with mcp_client:
            agent = Agent(tools=[mcp_client])

            # The agent decides which tool to call based on the task
            response = agent(
                "A customer left this review: 'The delivery was late and the "
                "packaging was damaged, but the product itself works perfectly.' "
                "Analyze the sentiment of this review and summarize the findings."
            )
            print(f"       Agent response: {response}")

    except ImportError:
        print(
            "       [Skipped] strands-agents SDK not installed.\n"
            "       Install with: pip install strands-agents strands-agents-tools-mcp\n"
            "\n"
            "       Direct MCP tool call equivalent (what the agent sends):\n"
        )
        # Show what the MCP tool call looks like
        tool_call = {
            "method": "tools/call",
            "params": {
                "name": "sentiment-analyzer__analyze_sentiment",
                "arguments": {
                    "text": (
                        "The delivery was late and the packaging was damaged, "
                        "but the product itself works perfectly."
                    ),
                    "language": "en",
                },
            },
        }
        print(f"       {json.dumps(tool_call, indent=2)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    """End-to-end: deploy Lambda, register in Gateway, sync, invoke."""
    gw_client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    # Optionally create the Lambda function (uncomment if needed)
    # create_lambda_function()

    gateway_id = create_gateway(gw_client)
    create_lambda_target(gw_client, gateway_id)
    synchronize_and_wait(gw_client, gateway_id)
    invoke_from_agent(gateway_id)

    print(f"\nDone! Lambda tool is available via Gateway {gateway_id}.")


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------
def cleanup(gateway_id, target_id=None):
    """Remove Gateway resources. Optionally delete the Lambda too."""
    gw_client = boto3.client("bedrock-agentcore-gateway", region_name=REGION)

    if target_id:
        print(f"Deleting target {target_id}...")
        gw_client.delete_gateway_target(
            gatewayIdentifier=gateway_id,
            targetIdentifier=target_id,
        )

    print(f"Deleting gateway {gateway_id}...")
    gw_client.delete_gateway(gatewayIdentifier=gateway_id)

    # Uncomment to also delete the Lambda function:
    # lambda_client = boto3.client("lambda", region_name=REGION)
    # lambda_client.delete_function(FunctionName=LAMBDA_FUNCTION_NAME)

    print("Cleanup complete.")


if __name__ == "__main__":
    main()
