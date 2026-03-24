"""
Module 11 - Code Example: Writing Cedar Policies and Attaching to Gateway

This example demonstrates the full lifecycle of Cedar policy management:
  1. Create a Policy Engine
  2. Write Cedar policies directly (not from natural language)
  3. Create policies in the engine with validation
  4. Attach the Policy Engine to a Gateway for enforcement
  5. Test enforcement with allowed and denied requests
  6. Update and manage policies
  7. Clean up resources

Prerequisites:
    - Python 3.10+
    - boto3 installed (pip install boto3)
    - bedrock-agentcore-starter-toolkit installed
    - AWS credentials configured with AgentCore permissions
    - An existing Gateway with at least one tool target

Usage:
    python cedar_policy.py
"""

import boto3
import json
import time

# ---------------------------------------------------------------------------
# Configuration -- Replace these with your actual values
# ---------------------------------------------------------------------------
REGION = "us-west-2"
GATEWAY_ID = "your-gateway-id"
GATEWAY_ARN = (
    "arn:aws:bedrock-agentcore:us-west-2:123456789012:gateway/your-gateway"
)

# ---------------------------------------------------------------------------
# Client initialization
# ---------------------------------------------------------------------------
client = boto3.client("bedrock-agentcore-control", region_name=REGION)


# ===========================================================================
# STEP 1: Create a Policy Engine
# ===========================================================================
def create_policy_engine(name: str, description: str) -> dict:
    """
    Create a Policy Engine -- the container that stores and evaluates
    Cedar policies. One engine can be attached to multiple gateways.

    Returns:
        dict with policyEngineId and policyEngineArn
    """
    print(f"Creating Policy Engine: '{name}'...")

    response = client.create_policy_engine(
        name=name,
        description=description,
    )

    engine_id = response["policyEngineId"]
    engine_arn = response["policyEngineArn"]

    print(f"  Engine ID:  {engine_id}")
    print(f"  Engine ARN: {engine_arn}")
    print()

    return {"policyEngineId": engine_id, "policyEngineArn": engine_arn}


# ===========================================================================
# STEP 2: Write and create Cedar policies
# ===========================================================================

# --- Policy 1: Refund amount limit ---
REFUND_LIMIT_POLICY = f"""
permit(
    principal is AgentCore::OAuthUser,
    action == AgentCore::Action::"RefundTarget__process_refund",
    resource == AgentCore::Gateway::"{GATEWAY_ARN}"
) when {{
    context.input.amount < 1000
}};
""".strip()

# --- Policy 2: Role-based delete prevention ---
DELETE_PREVENTION_POLICY = f"""
forbid(
    principal is AgentCore::OAuthUser,
    action == AgentCore::Action::"DatabaseTool__delete_records",
    resource == AgentCore::Gateway::"{GATEWAY_ARN}"
) unless {{
    principal.hasTag("role") &&
    (principal.getTag("role") == "db-admin" || principal.getTag("role") == "senior-engineer")
}};
""".strip()

# --- Policy 3: Read-only access for all authenticated users ---
READ_ONLY_POLICY = f"""
permit(
    principal is AgentCore::OAuthUser,
    action in [
        AgentCore::Action::"OrderAPI__get_order",
        AgentCore::Action::"OrderAPI__list_orders",
        AgentCore::Action::"OrderAPI__get_order_status"
    ],
    resource == AgentCore::Gateway::"{GATEWAY_ARN}"
);
""".strip()

# --- Policy 4: Emergency shutdown (kept ready, not deployed) ---
EMERGENCY_SHUTDOWN_POLICY = """
forbid(
    principal,
    action,
    resource
);
""".strip()

# --- Policy 5: Block a compromised user ---
BLOCK_USER_POLICY = f"""
forbid(
    principal is AgentCore::OAuthUser,
    action,
    resource == AgentCore::Gateway::"{GATEWAY_ARN}"
) when {{
    principal.hasTag("username") &&
    principal.getTag("username") == "compromised-user"
}};
""".strip()


def create_policy(engine_id: str, name: str, description: str,
                  cedar_statement: str, strict: bool = True) -> dict:
    """
    Create a Cedar policy in the policy engine.

    Args:
        engine_id: Policy engine ID to add the policy to
        name: Short identifier for the policy
        description: Human-readable description
        cedar_statement: The Cedar policy statement
        strict: If True, use FAIL_ON_ANY_FINDINGS (recommended for production)

    Returns:
        dict with policyId
    """
    validation_mode = "FAIL_ON_ANY_FINDINGS" if strict else "IGNORE_ALL_FINDINGS"

    print(f"Creating policy: '{name}' (validation: {validation_mode})")
    print(f"  Cedar: {cedar_statement[:80]}...")

    response = client.create_policy(
        policyEngineId=engine_id,
        name=name,
        validationMode=validation_mode,
        description=description,
        definition={
            "cedar": {
                "statement": cedar_statement
            }
        },
    )

    policy_id = response["policyId"]
    print(f"  Policy ID: {policy_id}")
    print()

    return {"policyId": policy_id}


# ===========================================================================
# STEP 3: Attach Policy Engine to Gateway
# ===========================================================================
def attach_engine_to_gateway(engine_arn: str, gateway_id: str):
    """
    Attach a Policy Engine to a Gateway in ENFORCE mode. Once attached,
    every tool call through this gateway is evaluated against the engine's
    policies.

    The Gateway will return 403 Forbidden for any tool call that is denied.
    """
    print(f"Attaching Policy Engine to Gateway '{gateway_id}' in ENFORCE mode...")

    # Using the starter toolkit client for convenience
    from bedrock_agentcore_starter_toolkit.operations.gateway.client import GatewayClient

    gateway_client = GatewayClient(region_name=REGION)
    gateway_client.update_gateway_policy_engine(
        gateway_identifier=gateway_id,
        policy_engine_arn=engine_arn,
        mode="ENFORCE",
    )

    print("  Policy Engine attached and enforcing.")
    print()


# ===========================================================================
# STEP 4: Test enforcement
# ===========================================================================
def test_policy_enforcement(gateway_url: str, bearer_token: str):
    """
    Send test requests to verify policy enforcement. Demonstrates both
    allowed and denied requests.
    """
    import requests

    print("=" * 60)
    print("TESTING POLICY ENFORCEMENT")
    print("=" * 60)

    def call_tool(tool_name: str, arguments: dict, label: str):
        """Helper to call a tool and display the result."""
        print(f"\nTest: {label}")
        print(f"  Tool: {tool_name}")
        print(f"  Args: {json.dumps(arguments)}")

        response = requests.post(
            gateway_url,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {bearer_token}",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments,
                },
            },
        )

        status = response.status_code
        result = "ALLOWED" if status == 200 else "DENIED"
        print(f"  Status: {status} ({result})")

        if status != 200:
            print(f"  Response: {response.text[:200]}")
        else:
            print(f"  Response: {json.dumps(response.json(), indent=2)[:200]}")
        print()

    # --- Test 1: Refund under limit (should ALLOW) ---
    call_tool(
        "RefundTarget__process_refund",
        {"amount": 500},
        "Refund $500 (under $1000 limit) -- expect ALLOW",
    )

    # --- Test 2: Refund over limit (should DENY) ---
    call_tool(
        "RefundTarget__process_refund",
        {"amount": 2000},
        "Refund $2000 (over $1000 limit) -- expect DENY",
    )

    # --- Test 3: Read operation (should ALLOW) ---
    call_tool(
        "OrderAPI__get_order",
        {"order_id": "ORD-12345"},
        "Get order details (read-only access) -- expect ALLOW",
    )

    # --- Test 4: Delete without admin role (should DENY) ---
    call_tool(
        "DatabaseTool__delete_records",
        {"table": "customers", "record_id": "CUST-001"},
        "Delete record (non-admin user) -- expect DENY",
    )

    print("=" * 60)
    print("ENFORCEMENT TESTS COMPLETE")
    print("=" * 60)


# ===========================================================================
# STEP 5: Manage policies (list, get, update, delete)
# ===========================================================================
def list_policies(engine_id: str):
    """List all policies in a policy engine."""
    print(f"Listing policies in engine {engine_id}:")

    response = client.list_policies(policyEngineId=engine_id)

    for policy in response["policies"]:
        print(f"  - {policy['name']} (ID: {policy['policyId']}, Status: {policy['status']})")
    print()


def get_policy_details(engine_id: str, policy_id: str):
    """Get the full details of a specific policy, including its Cedar statement."""
    response = client.get_policy(
        policyEngineId=engine_id,
        policyId=policy_id,
    )

    print(f"Policy: {response['name']}")
    print(f"  ID:     {response['policyId']}")
    print(f"  Status: {response['status']}")
    print(f"  Cedar:  {response['definition']['cedar']['statement']}")
    print()


def update_policy(engine_id: str, policy_id: str, new_cedar: str):
    """
    Update an existing policy's Cedar definition. The policy engine
    re-validates and re-analyzes the updated policy.
    """
    print(f"Updating policy {policy_id}...")

    client.update_policy(
        policyId=policy_id,
        policyEngineId=engine_id,
        definition={
            "cedar": {
                "statement": new_cedar
            }
        },
    )

    # Wait for the policy to become active after update
    waiter = client.get_waiter("policy_active")
    waiter.wait(PolicyEngineId=engine_id, PolicyId=policy_id)

    print(f"  Policy {policy_id} updated and active.")
    print()


# ===========================================================================
# STEP 6: Cleanup
# ===========================================================================
def cleanup(engine_id: str, policy_ids: list):
    """
    Clean up all resources. Must delete policies before the engine,
    and detach from gateways before deleting the engine.
    """
    print("Cleaning up resources...")

    # Delete all policies first
    for pid in policy_ids:
        print(f"  Deleting policy {pid}...")
        client.delete_policy(policyEngineId=engine_id, policyId=pid)
        waiter = client.get_waiter("policy_deleted")
        waiter.wait(PolicyEngineId=engine_id, PolicyId=pid)

    # Delete the policy engine
    print(f"  Deleting policy engine {engine_id}...")
    client.delete_policy_engine(policyEngineId=engine_id)

    print("  Cleanup complete.")
    print()


# ===========================================================================
# Main
# ===========================================================================
def main():
    print("=" * 70)
    print("AgentCore Policy: Cedar Policy Lifecycle Demo")
    print("=" * 70)
    print()

    # Step 1: Create the policy engine
    engine = create_policy_engine(
        name="ProductionPolicyEngine",
        description="Policy engine for production agent guardrails",
    )
    engine_id = engine["policyEngineId"]
    engine_arn = engine["policyEngineArn"]

    # Step 2: Create policies
    policy_ids = []

    p1 = create_policy(
        engine_id,
        name="refund_limit",
        description="Allow refunds under $1000",
        cedar_statement=REFUND_LIMIT_POLICY,
    )
    policy_ids.append(p1["policyId"])

    p2 = create_policy(
        engine_id,
        name="delete_prevention",
        description="Block deletes unless db-admin or senior-engineer",
        cedar_statement=DELETE_PREVENTION_POLICY,
    )
    policy_ids.append(p2["policyId"])

    p3 = create_policy(
        engine_id,
        name="read_only_access",
        description="Allow read-only order operations for all users",
        cedar_statement=READ_ONLY_POLICY,
    )
    policy_ids.append(p3["policyId"])

    p4 = create_policy(
        engine_id,
        name="block_compromised_user",
        description="Block access for compromised-user account",
        cedar_statement=BLOCK_USER_POLICY,
    )
    policy_ids.append(p4["policyId"])

    # Step 3: List policies to verify
    list_policies(engine_id)

    # Step 4: Attach to gateway
    # Uncomment when you have a real gateway:
    # attach_engine_to_gateway(engine_arn, GATEWAY_ID)

    # Step 5: Test enforcement
    # Uncomment when you have a real gateway:
    # test_policy_enforcement(
    #     gateway_url="https://your-gateway-url.amazonaws.com",
    #     bearer_token="your-oauth-token",
    # )

    # Step 6: Update a policy (increase refund limit from $1000 to $2000)
    updated_refund_policy = REFUND_LIMIT_POLICY.replace("< 1000", "< 2000")
    # Uncomment to update:
    # update_policy(engine_id, p1["policyId"], updated_refund_policy)

    # Step 7: Cleanup
    # Uncomment to clean up:
    # cleanup(engine_id, policy_ids)

    print("Demo complete. Uncomment deployment and cleanup steps to run end-to-end.")


if __name__ == "__main__":
    main()
