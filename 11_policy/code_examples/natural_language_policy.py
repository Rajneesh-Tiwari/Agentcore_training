"""
Module 11 - Code Example: Creating a Policy from Natural Language

This example demonstrates how to use the AgentCore Policy Authoring Service
to generate Cedar policies from plain English descriptions. The service
interprets your intent, generates valid Cedar, validates it against your
gateway's tool schema, and runs automated analysis to detect issues.

Prerequisites:
    - Python 3.10+
    - boto3 installed (pip install boto3)
    - AWS credentials configured with AgentCore permissions
    - An existing Policy Engine and Gateway (see cedar_policy.py for setup)

Usage:
    python natural_language_policy.py
"""

import boto3
import json
import time

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = "us-west-2"
POLICY_ENGINE_ID = "your-policy-engine-id"       # Replace with your engine ID
GATEWAY_ARN = (
    "arn:aws:bedrock-agentcore:us-west-2:123456789012:gateway/refund-gateway"
)  # Replace with your gateway ARN


def create_client():
    """Create the AgentCore control plane client."""
    return boto3.client("bedrock-agentcore-control", region_name=REGION)


# ---------------------------------------------------------------------------
# Step 1: Start policy generation from natural language
# ---------------------------------------------------------------------------
def start_policy_generation(client, description: str, name: str) -> dict:
    """
    Initiate AI-powered generation of a Cedar policy from a natural language
    description.

    The StartPolicyGeneration API is asynchronous -- it returns immediately
    with a generation ID that you poll until the status is GENERATED.

    Args:
        client: boto3 AgentCore control plane client
        description: Natural language description of the desired policy
        name: A short name for tracking the generation request

    Returns:
        Response dict with policyGenerationId and initial status
    """
    print(f"Starting policy generation: '{name}'")
    print(f"  Description: {description}")
    print()

    response = client.start_policy_generation(
        policyEngineId=POLICY_ENGINE_ID,
        name=name,
        content={
            "naturalLanguage": {
                "statement": description
            }
        },
        resource={
            "gateway": {
                "gatewayArn": GATEWAY_ARN
            }
        },
    )

    print(f"  Generation ID: {response['policyGenerationId']}")
    print(f"  Status: {response['status']}")
    print()

    return response


# ---------------------------------------------------------------------------
# Step 2: Poll for generation completion
# ---------------------------------------------------------------------------
def wait_for_generation(client, generation_id: str, max_wait_seconds: int = 120) -> dict:
    """
    Poll the GetPolicyGeneration API until the status is GENERATED or
    GENERATE_FAILED.

    Generated policy assets are automatically deleted after 7 days, so
    review and create them promptly.

    Args:
        client: boto3 AgentCore control plane client
        generation_id: The policyGenerationId from StartPolicyGeneration
        max_wait_seconds: Maximum time to wait before timing out

    Returns:
        Full generation response with generated Cedar policy
    """
    print(f"Waiting for generation {generation_id} to complete...")

    start_time = time.time()
    poll_interval = 5  # seconds

    while True:
        elapsed = time.time() - start_time
        if elapsed > max_wait_seconds:
            raise TimeoutError(
                f"Policy generation did not complete within {max_wait_seconds}s"
            )

        response = client.get_policy_generation(
            policyEngineId=POLICY_ENGINE_ID,
            policyGenerationId=generation_id,
        )

        status = response["status"]
        print(f"  Status: {status} (elapsed: {int(elapsed)}s)")

        if status == "GENERATED":
            print("  Generation completed successfully!")
            return response
        elif status == "GENERATE_FAILED":
            reasons = response.get("statusReasons", ["Unknown reason"])
            raise RuntimeError(
                f"Policy generation failed: {reasons}"
            )

        time.sleep(poll_interval)


# ---------------------------------------------------------------------------
# Step 3: Review the generated policy
# ---------------------------------------------------------------------------
def review_generated_policy(generation_response: dict):
    """
    Display the generated Cedar policy and any analysis findings for
    human review before creating it in the policy engine.

    Always review generated policies before deploying to production.
    Natural language is inherently ambiguous -- verify that the generated
    Cedar matches your exact intent.
    """
    print("=" * 70)
    print("GENERATED POLICY - REVIEW BEFORE DEPLOYING")
    print("=" * 70)
    print()

    # Extract the generated Cedar statement
    generated_policies = generation_response.get("generatedPolicies", [])
    if not generated_policies:
        print("  No policies were generated.")
        return None

    for i, policy in enumerate(generated_policies):
        cedar_statement = policy.get("definition", {}).get("cedar", {}).get("statement", "")
        print(f"Policy {i + 1}:")
        print("-" * 40)
        print(cedar_statement)
        print()

    # Display any analysis findings
    findings = generation_response.get("findings", "")
    if findings:
        print("ANALYSIS FINDINGS:")
        print("-" * 40)
        print(findings)
        print()
        print("WARNING: Review findings carefully before deploying this policy.")
    else:
        print("No analysis findings -- policy looks good.")

    print("=" * 70)
    print()

    return generated_policies


# ---------------------------------------------------------------------------
# Step 4: Create the reviewed policy in the engine
# ---------------------------------------------------------------------------
def create_policy_from_generation(client, cedar_statement: str, name: str) -> dict:
    """
    After reviewing the generated Cedar policy, create it in the policy
    engine using the standard create_policy API.

    Uses FAIL_ON_ANY_FINDINGS to ensure validation and analysis pass
    before the policy is accepted.

    Args:
        client: boto3 AgentCore control plane client
        cedar_statement: The Cedar policy statement to create
        name: Name for the policy

    Returns:
        Response dict with policyId
    """
    print(f"Creating policy '{name}' in engine {POLICY_ENGINE_ID}...")

    response = client.create_policy(
        policyEngineId=POLICY_ENGINE_ID,
        name=name,
        validationMode="FAIL_ON_ANY_FINDINGS",
        description=f"Generated from natural language: {name}",
        definition={
            "cedar": {
                "statement": cedar_statement
            }
        },
    )

    print(f"  Policy ID: {response['policyId']}")
    print(f"  Policy created successfully.")
    print()

    return response


# ---------------------------------------------------------------------------
# Main: End-to-end natural language policy creation
# ---------------------------------------------------------------------------
def main():
    client = create_client()

    # -------------------------------------------------------------------
    # Example 1: Refund limit policy
    # -------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("EXAMPLE 1: Refund Limit Policy")
    print("=" * 70 + "\n")

    gen_response = start_policy_generation(
        client,
        description=(
            "Allow principals with username 'refund-agent' to process refunds "
            "when the refund amount is less than $500."
        ),
        name="refund_limit_gen",
    )

    result = wait_for_generation(client, gen_response["policyGenerationId"])
    generated = review_generated_policy(result)

    if generated:
        cedar = generated[0]["definition"]["cedar"]["statement"]
        # Uncomment to actually create the policy:
        # create_policy_from_generation(client, cedar, "refund_limit_policy")

    # -------------------------------------------------------------------
    # Example 2: Role-based access restriction
    # -------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("EXAMPLE 2: Role-Based Delete Restriction")
    print("=" * 70 + "\n")

    gen_response = start_policy_generation(
        client,
        description=(
            "Block all principals from deleting database records unless "
            "the principal has the role 'db-admin' or 'senior-engineer'."
        ),
        name="delete_restriction_gen",
    )

    result = wait_for_generation(client, gen_response["policyGenerationId"])
    generated = review_generated_policy(result)

    if generated:
        cedar = generated[0]["definition"]["cedar"]["statement"]
        # Uncomment to actually create the policy:
        # create_policy_from_generation(client, cedar, "delete_restriction_policy")

    # -------------------------------------------------------------------
    # Example 3: Geographic restriction
    # -------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("EXAMPLE 3: Geographic Shipping Restriction")
    print("=" * 70 + "\n")

    gen_response = start_policy_generation(
        client,
        description=(
            "Allow principals to calculate shipping rates only when the "
            "destination country is US, CA, or MX."
        ),
        name="geo_shipping_gen",
    )

    result = wait_for_generation(client, gen_response["policyGenerationId"])
    generated = review_generated_policy(result)

    if generated:
        cedar = generated[0]["definition"]["cedar"]["statement"]
        # Uncomment to actually create the policy:
        # create_policy_from_generation(client, cedar, "geo_shipping_policy")

    print("\nAll examples completed. Review generated policies above.")
    print(
        "Generated policy assets are automatically deleted after 7 days. "
        "Create them in your policy engine before expiration."
    )


if __name__ == "__main__":
    main()
