"""
Module 11 - Code Example: Policy Analysis for Detecting Issues

This example demonstrates how to use AgentCore Policy's validation and
analysis capabilities to detect issues in Cedar policies before deployment:

  1. Overly permissive policies -- permit everything with no conditions
  2. Overly restrictive policies -- forbid everything with no exceptions
  3. Ineffective policies -- conditions that can never be satisfied
  4. Schema violations -- references to nonexistent tools or wrong types

Analysis uses automated reasoning (formal verification), not LLM-based
heuristics. It provides provable guarantees about policy behavior.

Prerequisites:
    - Python 3.10+
    - boto3 installed (pip install boto3)
    - AWS credentials configured with AgentCore permissions
    - An existing Policy Engine attached to a Gateway (schema is derived
      from the gateway's tool definitions)

Usage:
    python policy_analysis.py
"""

import boto3
import json

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = "us-west-2"
POLICY_ENGINE_ID = "your-policy-engine-id"       # Replace with your engine ID
GATEWAY_ARN = (
    "arn:aws:bedrock-agentcore:us-west-2:123456789012:gateway/your-gateway"
)

client = boto3.client("bedrock-agentcore-control", region_name=REGION)


# ===========================================================================
# Helper: Create a policy and capture validation/analysis results
# ===========================================================================
def create_policy_with_analysis(
    name: str,
    cedar_statement: str,
    description: str,
    strict: bool = True,
) -> dict:
    """
    Create a policy and observe validation/analysis results.

    When validationMode is FAIL_ON_ANY_FINDINGS, the API will reject
    policies that have validation errors or analysis findings. This is
    the recommended mode for production.

    When validationMode is IGNORE_ALL_FINDINGS, the policy is created
    regardless of findings -- useful for testing what findings would
    be raised.

    Args:
        name: Policy name
        cedar_statement: The Cedar policy
        description: Policy description
        strict: Whether to use FAIL_ON_ANY_FINDINGS (True) or
                IGNORE_ALL_FINDINGS (False)

    Returns:
        API response (success or error details)
    """
    validation_mode = "FAIL_ON_ANY_FINDINGS" if strict else "IGNORE_ALL_FINDINGS"

    print(f"Policy: '{name}' (validation: {validation_mode})")
    print(f"  Cedar: {cedar_statement}")
    print()

    try:
        response = client.create_policy(
            policyEngineId=POLICY_ENGINE_ID,
            name=name,
            validationMode=validation_mode,
            description=description,
            definition={
                "cedar": {
                    "statement": cedar_statement
                }
            },
        )

        print(f"  Result: CREATED (Policy ID: {response['policyId']})")
        print()
        return {"status": "created", "policyId": response["policyId"]}

    except client.exceptions.ValidationException as e:
        print(f"  Result: REJECTED by validation")
        print(f"  Reason: {e.response['Error']['Message']}")
        print()
        return {"status": "rejected", "reason": str(e)}

    except Exception as e:
        print(f"  Result: ERROR")
        print(f"  Error: {str(e)}")
        print()
        return {"status": "error", "reason": str(e)}


# ===========================================================================
# Example 1: Overly Permissive Policy
# ===========================================================================
def demo_overly_permissive():
    """
    Demonstrate detection of an overly permissive policy.

    This policy permits ALL principals to delete database records with
    NO conditions. The automated analysis will flag this as overly
    permissive because it grants unrestricted access to a destructive
    operation.
    """
    print("=" * 70)
    print("EXAMPLE 1: Overly Permissive Policy")
    print("=" * 70)
    print()
    print("Problem: This policy allows anyone to delete records with no")
    print("restrictions -- no role check, no parameter constraints.")
    print()

    overly_permissive = (
        f'permit('
        f'    principal,'
        f'    action == AgentCore::Action::"DatabaseTool__delete_records",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f');'
    )

    # With strict mode, this should be rejected
    result = create_policy_with_analysis(
        name="overly_permissive_delete",
        cedar_statement=overly_permissive,
        description="Permits all deletes -- should be flagged",
        strict=True,
    )

    print("  Expected: REJECTED -- analysis detects that this policy permits")
    print("  all principals to delete records with no conditions.")
    print()

    # The fix: add role-based restrictions
    print("  Fix: Add role-based restrictions to the permit policy:")
    print()

    fixed_policy = (
        f'permit('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"DatabaseTool__delete_records",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f') when {{'
        f'    principal.hasTag("role") &&'
        f'    principal.getTag("role") == "db-admin"'
        f'}};'
    )

    result = create_policy_with_analysis(
        name="restricted_delete",
        cedar_statement=fixed_policy,
        description="Permits deletes only for db-admin role",
        strict=True,
    )

    print("  Expected: CREATED -- policy has meaningful restrictions.")
    print()
    return result


# ===========================================================================
# Example 2: Overly Restrictive Policy
# ===========================================================================
def demo_overly_restrictive():
    """
    Demonstrate detection of an overly restrictive policy.

    This forbid policy blocks ALL refund processing with NO exceptions.
    Because forbid-overrides-permit, no permit policy can override this.
    The analysis will flag it as overly restrictive.
    """
    print("=" * 70)
    print("EXAMPLE 2: Overly Restrictive Policy")
    print("=" * 70)
    print()
    print("Problem: This forbid policy blocks all refund processing with no")
    print("exceptions. No permit can override it (forbid always wins).")
    print()

    overly_restrictive = (
        f'forbid('
        f'    principal,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f');'
    )

    result = create_policy_with_analysis(
        name="overly_restrictive_refund",
        cedar_statement=overly_restrictive,
        description="Forbids all refunds -- should be flagged",
        strict=True,
    )

    print("  Expected: REJECTED -- analysis detects that this forbid policy")
    print("  blocks all refund operations with no unless clause for exceptions.")
    print()

    # The fix: add an unless clause for authorized roles
    print("  Fix: Add an 'unless' clause for authorized roles:")
    print()

    fixed_policy = (
        f'forbid('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f') unless {{'
        f'    principal.hasTag("role") &&'
        f'    (principal.getTag("role") == "support-agent" || '
        f'     principal.getTag("role") == "manager")'
        f'}};'
    )

    result = create_policy_with_analysis(
        name="role_gated_refund",
        cedar_statement=fixed_policy,
        description="Forbids refunds unless support-agent or manager",
        strict=True,
    )

    print("  Expected: CREATED -- policy has meaningful exceptions.")
    print()
    return result


# ===========================================================================
# Example 3: Ineffective Policy (Contradictory Conditions)
# ===========================================================================
def demo_ineffective_policy():
    """
    Demonstrate detection of an ineffective policy.

    This policy has conditions that can never be simultaneously satisfied:
    amount must be both less than 0 AND greater than 1000. The policy
    will never permit any request.
    """
    print("=" * 70)
    print("EXAMPLE 3: Ineffective Policy (Contradictory Conditions)")
    print("=" * 70)
    print()
    print("Problem: The conditions require amount < 0 AND amount > 1000.")
    print("No value can satisfy both conditions simultaneously.")
    print()

    ineffective = (
        f'permit('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f') when {{'
        f'    context.input.amount < 0 &&'
        f'    context.input.amount > 1000'
        f'}};'
    )

    result = create_policy_with_analysis(
        name="ineffective_refund",
        cedar_statement=ineffective,
        description="Contradictory conditions -- should be flagged",
        strict=True,
    )

    print("  Expected: REJECTED -- analysis detects that the conditions are")
    print("  contradictory and the policy can never permit any request.")
    print()

    # The fix: use valid conditions
    print("  Fix: Use valid, non-contradictory conditions:")
    print()

    fixed_policy = (
        f'permit('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f') when {{'
        f'    context.input.amount > 0 &&'
        f'    context.input.amount < 1000'
        f'}};'
    )

    result = create_policy_with_analysis(
        name="valid_refund_range",
        cedar_statement=fixed_policy,
        description="Permits refunds between $0 and $1000",
        strict=True,
    )

    print("  Expected: CREATED -- conditions are satisfiable.")
    print()
    return result


# ===========================================================================
# Example 4: Schema Validation Errors
# ===========================================================================
def demo_schema_validation():
    """
    Demonstrate Cedar validation (distinct from analysis).

    Validation catches syntax errors, type mismatches, and references
    to nonexistent actions or context fields. This runs before analysis.
    """
    print("=" * 70)
    print("EXAMPLE 4: Schema Validation Errors")
    print("=" * 70)
    print()

    # --- 4a: Reference to a nonexistent tool ---
    print("4a: Referencing a tool that does not exist on the gateway")
    print()

    bad_action = (
        f'permit('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"NonExistentTool__fake_method",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f');'
    )

    result = create_policy_with_analysis(
        name="bad_action_ref",
        cedar_statement=bad_action,
        description="References nonexistent tool -- should fail validation",
        strict=True,
    )

    print("  Expected: REJECTED -- validation detects that the action")
    print("  references a tool not defined in the gateway's schema.")
    print()

    # --- 4b: Type mismatch (comparing string to integer) ---
    print("4b: Type mismatch -- comparing a numeric field to a string")
    print()

    type_mismatch = (
        f'permit('
        f'    principal is AgentCore::OAuthUser,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f') when {{'
        f'    context.input.amount == "five hundred"'
        f'}};'
    )

    result = create_policy_with_analysis(
        name="type_mismatch",
        cedar_statement=type_mismatch,
        description="Type mismatch -- should fail validation",
        strict=True,
    )

    print("  Expected: REJECTED -- validation detects that 'amount' is an")
    print("  integer field but is being compared to a string.")
    print()


# ===========================================================================
# Example 5: Auditing existing policies in an engine
# ===========================================================================
def audit_existing_policies():
    """
    List all policies in a policy engine and review their definitions.
    This is useful for periodic audits of your policy configuration.
    """
    print("=" * 70)
    print("EXAMPLE 5: Audit Existing Policies")
    print("=" * 70)
    print()

    response = client.list_policies(policyEngineId=POLICY_ENGINE_ID)

    print(f"Found {len(response['policies'])} policies in engine {POLICY_ENGINE_ID}:")
    print()

    for policy_summary in response["policies"]:
        pid = policy_summary["policyId"]
        name = policy_summary["name"]
        status = policy_summary["status"]

        # Get full details including the Cedar statement
        detail = client.get_policy(
            policyEngineId=POLICY_ENGINE_ID,
            policyId=pid,
        )

        cedar = detail["definition"]["cedar"]["statement"]

        print(f"  Policy: {name}")
        print(f"  ID:     {pid}")
        print(f"  Status: {status}")
        print(f"  Cedar:")

        # Pretty-print the Cedar statement with indentation
        for line in cedar.strip().split("\n"):
            print(f"    {line}")
        print()

        # Flag policies that might need review
        if "forbid" in cedar and "unless" not in cedar:
            print(f"  ** WARNING: This forbid policy has no 'unless' clause.")
            print(f"     It may be overly restrictive. Review and confirm intent.")
            print()

        if "permit" in cedar and "when" not in cedar:
            print(f"  ** WARNING: This permit policy has no 'when' clause.")
            print(f"     It may be overly permissive. Consider adding conditions.")
            print()


# ===========================================================================
# Example 6: Validation mode comparison
# ===========================================================================
def demo_validation_modes():
    """
    Demonstrate the difference between FAIL_ON_ANY_FINDINGS and
    IGNORE_ALL_FINDINGS validation modes.
    """
    print("=" * 70)
    print("EXAMPLE 6: Validation Mode Comparison")
    print("=" * 70)
    print()

    # A policy that analysis would flag as overly permissive
    loose_policy = (
        f'permit('
        f'    principal,'
        f'    action == AgentCore::Action::"RefundTarget__process_refund",'
        f'    resource == AgentCore::Gateway::"{GATEWAY_ARN}"'
        f');'
    )

    # With strict mode: should be rejected
    print("Attempt 1: FAIL_ON_ANY_FINDINGS (strict mode)")
    result_strict = create_policy_with_analysis(
        name="loose_policy_strict",
        cedar_statement=loose_policy,
        description="Overly permissive -- tested with strict mode",
        strict=True,
    )
    print(f"  Outcome: {result_strict['status']}")
    print()

    # With lenient mode: should be created (but with warnings)
    print("Attempt 2: IGNORE_ALL_FINDINGS (lenient mode)")
    result_lenient = create_policy_with_analysis(
        name="loose_policy_lenient",
        cedar_statement=loose_policy,
        description="Overly permissive -- tested with lenient mode",
        strict=False,
    )
    print(f"  Outcome: {result_lenient['status']}")
    print()

    print("Recommendation: Always use FAIL_ON_ANY_FINDINGS for production.")
    print("Use IGNORE_ALL_FINDINGS only during development and testing.")
    print()

    # Clean up the lenient policy if it was created
    if result_lenient.get("policyId"):
        print(f"  Cleaning up lenient policy {result_lenient['policyId']}...")
        client.delete_policy(
            policyEngineId=POLICY_ENGINE_ID,
            policyId=result_lenient["policyId"],
        )
        print("  Deleted.")
        print()


# ===========================================================================
# Main
# ===========================================================================
def main():
    print("=" * 70)
    print("AgentCore Policy: Analysis and Validation Demo")
    print("=" * 70)
    print()
    print("This demo shows how automated reasoning detects policy issues")
    print("BEFORE they reach production.")
    print()

    # Run all examples
    demo_overly_permissive()
    demo_overly_restrictive()
    demo_ineffective_policy()
    demo_schema_validation()

    # These require an existing policy engine with policies:
    # audit_existing_policies()
    # demo_validation_modes()

    print("=" * 70)
    print("Analysis demo complete.")
    print()
    print("Key takeaways:")
    print("  1. Cedar Validation catches syntax/schema errors (will it parse?)")
    print("  2. Cedar Analysis uses automated reasoning to detect logic issues")
    print("     (does it do what I intended?)")
    print("  3. Always use FAIL_ON_ANY_FINDINGS for production policies")
    print("  4. Analysis detects overly permissive, overly restrictive, and")
    print("     ineffective policies BEFORE deployment")
    print("=" * 70)


if __name__ == "__main__":
    main()
