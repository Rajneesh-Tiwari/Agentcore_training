#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# deploy.sh — Deploy a hello-world agent to Amazon Bedrock AgentCore Runtime
# ---------------------------------------------------------------------------
# This script performs the full manual deployment workflow:
#   1. Build a Docker image for arm64
#   2. Create an ECR repository and push the image
#   3. Create the IAM execution role for AgentCore Runtime
#   4. Create the AgentCore Runtime (which auto-creates V1 + DEFAULT endpoint)
#   5. Wait for the runtime to become READY
#   6. Invoke the deployed agent
#
# Prerequisites:
#   - AWS CLI v2 configured with appropriate permissions
#   - Docker with buildx support
#   - The AgentCore SDK installed (pip install bedrock-agentcore)
#
# Usage:
#   chmod +x deploy.sh
#   ./deploy.sh
# ---------------------------------------------------------------------------

set -euo pipefail

# ===================== CONFIGURATION =====================
# Modify these variables for your environment.

AGENT_NAME="hello-agent"
AWS_REGION="${AWS_REGION:-us-east-1}"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPO_NAME="${AGENT_NAME}"
IMAGE_TAG="latest"
ROLE_NAME="AgentCoreRuntimeExecutionRole-${AGENT_NAME}"
IMAGE_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO_NAME}:${IMAGE_TAG}"

echo "============================================="
echo "  AgentCore Deployment"
echo "  Agent:   ${AGENT_NAME}"
echo "  Region:  ${AWS_REGION}"
echo "  Account: ${AWS_ACCOUNT_ID}"
echo "============================================="

# ===================== STEP 1: BUILD DOCKER IMAGE =====================
echo ""
echo "[1/6] Building Docker image for linux/arm64..."

docker buildx build \
  --platform linux/arm64 \
  -t "${AGENT_NAME}:${IMAGE_TAG}" \
  --load \
  .

echo "      Image built: ${AGENT_NAME}:${IMAGE_TAG}"

# ===================== STEP 2: PUSH TO ECR =====================
echo ""
echo "[2/6] Pushing image to Amazon ECR..."

# Create ECR repository (ignore error if it already exists)
aws ecr create-repository \
  --repository-name "${ECR_REPO_NAME}" \
  --region "${AWS_REGION}" \
  2>/dev/null || echo "      ECR repository already exists."

# Authenticate Docker with ECR
aws ecr get-login-password --region "${AWS_REGION}" | \
  docker login --username AWS --password-stdin \
  "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

# Tag and push
docker tag "${AGENT_NAME}:${IMAGE_TAG}" "${IMAGE_URI}"
docker push "${IMAGE_URI}"

echo "      Image pushed: ${IMAGE_URI}"

# ===================== STEP 3: CREATE IAM EXECUTION ROLE =====================
echo ""
echo "[3/6] Creating IAM execution role..."

# Trust policy — allows AgentCore service to assume this role
TRUST_POLICY=$(cat <<TRUST_EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "bedrock-agentcore.amazonaws.com"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "aws:SourceAccount": "${AWS_ACCOUNT_ID}"
        },
        "ArnLike": {
          "aws:SourceArn": "arn:aws:bedrock-agentcore:${AWS_REGION}:${AWS_ACCOUNT_ID}:*"
        }
      }
    }
  ]
}
TRUST_EOF
)

aws iam create-role \
  --role-name "${ROLE_NAME}" \
  --assume-role-policy-document "${TRUST_POLICY}" \
  --tags Key=Project,Value=AgentCoreTraining \
  2>/dev/null || echo "      Role already exists."

# Inline execution policy
EXEC_POLICY=$(cat <<EXEC_EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ECRImageAccess",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchGetImage",
        "ecr:GetDownloadUrlForLayer",
        "ecr:GetAuthorizationToken"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatchLogs",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
        "logs:DescribeLogStreams",
        "logs:DescribeLogGroups"
      ],
      "Resource": [
        "arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:/aws/bedrock-agentcore/runtimes/*",
        "arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:/aws/bedrock-agentcore/runtimes/*:log-stream:*",
        "arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:*"
      ]
    },
    {
      "Sid": "XRayTracing",
      "Effect": "Allow",
      "Action": [
        "xray:PutTraceSegments",
        "xray:PutTelemetryRecords",
        "xray:GetSamplingRules",
        "xray:GetSamplingTargets"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatchMetrics",
      "Effect": "Allow",
      "Action": "cloudwatch:PutMetricData",
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "cloudwatch:namespace": "bedrock-agentcore"
        }
      }
    },
    {
      "Sid": "BedrockModelInvocation",
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/*",
        "arn:aws:bedrock:${AWS_REGION}:${AWS_ACCOUNT_ID}:*"
      ]
    }
  ]
}
EXEC_EOF
)

aws iam put-role-policy \
  --role-name "${ROLE_NAME}" \
  --policy-name "AgentCoreExecutionPolicy" \
  --policy-document "${EXEC_POLICY}"

ROLE_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:role/${ROLE_NAME}"
echo "      Role ready: ${ROLE_ARN}"

# Allow time for IAM role propagation
echo "      Waiting 10 seconds for IAM propagation..."
sleep 10

# ===================== STEP 4: CREATE AGENTCORE RUNTIME =====================
echo ""
echo "[4/6] Creating AgentCore Runtime..."

# CreateAgentRuntime automatically creates Version 1 and a DEFAULT endpoint.
CREATE_OUTPUT=$(aws bedrock-agentcore create-agent-runtime \
  --agent-runtime-name "${AGENT_NAME}" \
  --description "Hello-world agent for AgentCore training" \
  --agent-runtime-artifact "{\"containerConfiguration\": {\"containerUri\": \"${IMAGE_URI}\"}}" \
  --role-arn "${ROLE_ARN}" \
  --network-configuration "{\"networkMode\": \"PUBLIC\"}" \
  --protocol-configuration "{\"serverProtocol\": \"HTTP\"}" \
  --region "${AWS_REGION}" \
  --output json)

RUNTIME_ID=$(echo "${CREATE_OUTPUT}" | python3 -c "import sys,json; print(json.load(sys.stdin)['agentRuntimeId'])")
echo "      Runtime ID: ${RUNTIME_ID}"

# ===================== STEP 5: WAIT FOR READY STATE =====================
echo ""
echo "[5/6] Waiting for runtime to reach READY state..."

for i in $(seq 1 30); do
  STATUS=$(aws bedrock-agentcore get-agent-runtime \
    --agent-runtime-id "${RUNTIME_ID}" \
    --region "${AWS_REGION}" \
    --query "status" --output text 2>/dev/null || echo "CREATING")

  echo "      Attempt ${i}/30 — Status: ${STATUS}"

  if [ "${STATUS}" = "READY" ]; then
    echo "      Runtime is READY!"
    break
  fi

  if [ "${STATUS}" = "CREATE_FAILED" ]; then
    echo "      ERROR: Runtime creation failed. Check CloudWatch logs."
    exit 1
  fi

  sleep 10
done

# Get the DEFAULT endpoint ID
ENDPOINT_ID=$(aws bedrock-agentcore list-agent-runtime-endpoints \
  --agent-runtime-id "${RUNTIME_ID}" \
  --region "${AWS_REGION}" \
  --query "agentRuntimeEndpoints[0].agentRuntimeEndpointId" \
  --output text)

echo "      Endpoint ID: ${ENDPOINT_ID}"

# ===================== STEP 6: INVOKE THE AGENT =====================
echo ""
echo "[6/6] Invoking the deployed agent..."

RESPONSE=$(aws bedrock-agentcore invoke-agent-runtime \
  --agent-runtime-id "${RUNTIME_ID}" \
  --agent-runtime-endpoint-id "${ENDPOINT_ID}" \
  --runtime-session-id "deploy-test-$(date +%s)" \
  --payload '{"prompt": "Hello from deploy.sh!"}' \
  --region "${AWS_REGION}" \
  --output json)

echo ""
echo "============================================="
echo "  Deployment Complete!"
echo "============================================="
echo "  Runtime ID:  ${RUNTIME_ID}"
echo "  Endpoint ID: ${ENDPOINT_ID}"
echo "  Image URI:   ${IMAGE_URI}"
echo "  Region:      ${AWS_REGION}"
echo ""
echo "  Response from agent:"
echo "${RESPONSE}" | python3 -m json.tool
echo ""
echo "  To invoke again:"
echo "    aws bedrock-agentcore invoke-agent-runtime \\"
echo "      --agent-runtime-id ${RUNTIME_ID} \\"
echo "      --agent-runtime-endpoint-id ${ENDPOINT_ID} \\"
echo "      --runtime-session-id \"my-session\" \\"
echo "      --payload '{\"prompt\": \"Your message here\"}' \\"
echo "      --region ${AWS_REGION}"
echo ""
echo "  To clean up:"
echo "    aws bedrock-agentcore delete-agent-runtime-endpoint --agent-runtime-id ${RUNTIME_ID} --agent-runtime-endpoint-id ${ENDPOINT_ID} --region ${AWS_REGION}"
echo "    aws bedrock-agentcore delete-agent-runtime --agent-runtime-id ${RUNTIME_ID} --region ${AWS_REGION}"
echo "    aws iam delete-role-policy --role-name ${ROLE_NAME} --policy-name AgentCoreExecutionPolicy"
echo "    aws iam delete-role --role-name ${ROLE_NAME}"
echo "    aws ecr delete-repository --repository-name ${ECR_REPO_NAME} --force --region ${AWS_REGION}"
echo "============================================="
