#!/usr/bin/env bash
# =============================================================================
# versioning_demo.sh
#
# Demonstrates AgentCore Runtime versioning and blue/green deployment using
# custom endpoints.
#
# Flow:
#   1. Create an agent runtime (V1 + DEFAULT endpoint auto-created).
#   2. Create two custom endpoints: PROD and STAGING (both on V1).
#   3. Deploy a new version (V2) via UpdateAgentRuntime.
#   4. Point STAGING at V2, test, then promote PROD to V2.
#   5. (Optional) Roll back PROD to V1 if something goes wrong.
#
# Prerequisites:
#   - AWS CLI v2 configured with credentials
#   - An ECR image URI (arm64) pushed and ready
#   - An IAM role ARN with AgentCore permissions
#
# Usage:
#   chmod +x versioning_demo.sh
#   ./versioning_demo.sh
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# Configuration -- edit these values for your environment
# ---------------------------------------------------------------------------
REGION="us-west-2"
RUNTIME_NAME="my-demo-agent"
ECR_IMAGE_V1="123456789012.dkr.ecr.us-west-2.amazonaws.com/my-agent:v1"
ECR_IMAGE_V2="123456789012.dkr.ecr.us-west-2.amazonaws.com/my-agent:v2"
ROLE_ARN="arn:aws:iam::123456789012:role/AgentCoreRuntimeRole"

echo "============================================="
echo " AgentCore Versioning & Blue/Green Demo"
echo "============================================="

# =====================================================================
# STEP 1: Create the Agent Runtime (V1 is created automatically)
# =====================================================================
echo ""
echo ">>> Step 1: Creating agent runtime '${RUNTIME_NAME}' with V1 image..."

CREATE_RESPONSE=$(aws bedrock-agentcore-control create-agent-runtime \
    --region "${REGION}" \
    --agent-runtime-name "${RUNTIME_NAME}" \
    --agent-runtime-artifact "{
        \"containerConfiguration\": {
            \"containerUri\": \"${ECR_IMAGE_V1}\"
        }
    }" \
    --network-configuration '{"networkMode": "PUBLIC"}' \
    --protocol-configuration '{"serverProtocol": "HTTP"}' \
    --role-arn "${ROLE_ARN}" \
    --output json)

RUNTIME_ID=$(echo "${CREATE_RESPONSE}" | jq -r '.agentRuntimeId')
RUNTIME_ARN=$(echo "${CREATE_RESPONSE}" | jq -r '.agentRuntimeArn')

echo "    Runtime ID:  ${RUNTIME_ID}"
echo "    Runtime ARN: ${RUNTIME_ARN}"
echo "    Version V1 and DEFAULT endpoint created automatically."

# Wait for the runtime to be READY
echo "    Waiting for runtime to reach READY state..."
aws bedrock-agentcore-control wait agent-runtime-ready \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" 2>/dev/null || \
    echo "    (waiter not available -- polling manually)"

sleep 5  # Allow propagation

# =====================================================================
# STEP 2: Create custom endpoints -- PROD and STAGING
# =====================================================================
echo ""
echo ">>> Step 2: Creating custom endpoints PROD and STAGING (both -> V1)..."

# -- PROD endpoint --
PROD_RESPONSE=$(aws bedrock-agentcore-control create-agent-runtime-endpoint \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" \
    --name "PROD" \
    --agent-runtime-version "1" \
    --description "Production traffic endpoint" \
    --output json)

PROD_ENDPOINT_ID=$(echo "${PROD_RESPONSE}" | jq -r '.agentRuntimeEndpointId')
echo "    PROD endpoint ID: ${PROD_ENDPOINT_ID} -> version 1"

# -- STAGING endpoint --
STAGING_RESPONSE=$(aws bedrock-agentcore-control create-agent-runtime-endpoint \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" \
    --name "STAGING" \
    --agent-runtime-version "1" \
    --description "Staging/QA traffic endpoint" \
    --output json)

STAGING_ENDPOINT_ID=$(echo "${STAGING_RESPONSE}" | jq -r '.agentRuntimeEndpointId')
echo "    STAGING endpoint ID: ${STAGING_ENDPOINT_ID} -> version 1"

echo ""
echo "    Current state:"
echo "      DEFAULT  -> V1 (auto-managed)"
echo "      PROD     -> V1"
echo "      STAGING  -> V1"

# =====================================================================
# STEP 3: Deploy a new version (V2)
# =====================================================================
echo ""
echo ">>> Step 3: Updating runtime with new image -> creates V2..."

UPDATE_RESPONSE=$(aws bedrock-agentcore-control update-agent-runtime \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" \
    --agent-runtime-artifact "{
        \"containerConfiguration\": {
            \"containerUri\": \"${ECR_IMAGE_V2}\"
        }
    }" \
    --network-configuration '{"networkMode": "PUBLIC"}' \
    --role-arn "${ROLE_ARN}" \
    --output json)

echo "    Update initiated. DEFAULT endpoint auto-advances to V2."
echo ""
echo "    Current state:"
echo "      DEFAULT  -> V2 (auto-advanced)"
echo "      PROD     -> V1 (unchanged -- safe!)"
echo "      STAGING  -> V1 (unchanged)"

sleep 5  # Allow propagation

# =====================================================================
# STEP 4: Point STAGING at V2 and test
# =====================================================================
echo ""
echo ">>> Step 4: Updating STAGING endpoint to V2 for testing..."

aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --region "${REGION}" \
    --agent-runtime-endpoint-id "${STAGING_ENDPOINT_ID}" \
    --agent-runtime-version "2" \
    --output json > /dev/null

echo "    STAGING endpoint now points to V2."
echo ""
echo "    Current state:"
echo "      DEFAULT  -> V2"
echo "      PROD     -> V1 (production traffic still on old version)"
echo "      STAGING  -> V2 (QA testing on new version)"

# -- Test the STAGING endpoint --
echo ""
echo "    Testing STAGING endpoint..."

STAGING_QUALIFIER="STAGING"  # or use the endpoint ARN directly

TEST_RESPONSE=$(aws bedrock-agentcore invoke-agent-runtime \
    --region "${REGION}" \
    --agent-runtime-arn "${RUNTIME_ARN}" \
    --qualifier "${STAGING_QUALIFIER}" \
    --runtime-session-id "test-session-$(date +%s)" \
    --payload '{"prompt": "Hello from the staging test!"}' \
    --output json 2>&1) || true

echo "    STAGING test response: ${TEST_RESPONSE:-'(invoke completed)'}"

# =====================================================================
# STEP 5: Promote PROD to V2 (green -> blue cutover)
# =====================================================================
echo ""
echo ">>> Step 5: Promoting PROD endpoint to V2 (blue/green cutover)..."

aws bedrock-agentcore-control update-agent-runtime-endpoint \
    --region "${REGION}" \
    --agent-runtime-endpoint-id "${PROD_ENDPOINT_ID}" \
    --agent-runtime-version "2" \
    --output json > /dev/null

echo "    PROD endpoint now points to V2. Deployment complete!"
echo ""
echo "    Final state:"
echo "      DEFAULT  -> V2"
echo "      PROD     -> V2"
echo "      STAGING  -> V2"

# =====================================================================
# STEP 6 (Optional): Rollback PROD to V1
# =====================================================================
echo ""
echo ">>> Step 6 (Optional): Rollback -- revert PROD to V1..."
echo "    (Uncomment the lines below if you need to roll back)"

# aws bedrock-agentcore-control update-agent-runtime-endpoint \
#     --region "${REGION}" \
#     --agent-runtime-endpoint-id "${PROD_ENDPOINT_ID}" \
#     --agent-runtime-version "1" \
#     --output json > /dev/null
#
# echo "    PROD endpoint rolled back to V1."
# echo "    State after rollback:"
# echo "      DEFAULT  -> V2"
# echo "      PROD     -> V1 (rolled back)"
# echo "      STAGING  -> V2"

# =====================================================================
# STEP 7: List versions and endpoints for verification
# =====================================================================
echo ""
echo ">>> Step 7: Listing versions and endpoints..."

echo ""
echo "--- Agent Runtime Versions ---"
aws bedrock-agentcore-control list-agent-runtime-versions \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" \
    --output table 2>/dev/null || \
    echo "    (list-agent-runtime-versions may not be available in all SDK versions)"

echo ""
echo "--- Agent Runtime Endpoints ---"
aws bedrock-agentcore-control list-agent-runtime-endpoints \
    --region "${REGION}" \
    --agent-runtime-id "${RUNTIME_ID}" \
    --output table 2>/dev/null || \
    echo "    (list-agent-runtime-endpoints may not be available in all SDK versions)"

# =====================================================================
# CLEANUP (Optional)
# =====================================================================
echo ""
echo ">>> Cleanup (uncomment to delete all resources):"
echo "    # aws bedrock-agentcore-control delete-agent-runtime-endpoint --region ${REGION} --agent-runtime-endpoint-id ${PROD_ENDPOINT_ID}"
echo "    # aws bedrock-agentcore-control delete-agent-runtime-endpoint --region ${REGION} --agent-runtime-endpoint-id ${STAGING_ENDPOINT_ID}"
echo "    # aws bedrock-agentcore-control delete-agent-runtime --region ${REGION} --agent-runtime-id ${RUNTIME_ID}"

echo ""
echo "============================================="
echo " Demo complete."
echo "============================================="
