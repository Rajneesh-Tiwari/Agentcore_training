# Module 11 Assignment -- Restrict Destructive Operations with Policy

**Estimated time**: 45-60 minutes

---

## Scenario

You are the platform engineer for **TechCorp**, which has deployed an AI
agent that helps internal employees manage cloud infrastructure. The agent
has access to these tools through an AgentCore Gateway:

| Tool | Action | Description |
|------|--------|-------------|
| `InfraAPI__list_instances` | Read | List all EC2-like instances |
| `InfraAPI__get_instance` | Read | Get details of a specific instance |
| `InfraAPI__start_instance` | Write | Start a stopped instance |
| `InfraAPI__stop_instance` | Write | Stop a running instance |
| `InfraAPI__terminate_instance` | Destructive | Permanently delete an instance |
| `InfraAPI__delete_snapshot` | Destructive | Delete a backup snapshot |
| `InfraAPI__modify_security_group` | Sensitive | Change firewall rules |

After a recent incident where the agent (prompted by a confused user)
terminated three production instances, management has asked you to implement
strict policy controls.

---

## What to Deliver

Create a file `11_policy/my_policies.py` (or `11_policy/my_policies.md`)
containing:

1. **Cedar policies** (6 total) implementing the requirements below
2. **Test plan** describing how you would verify each policy
3. **Brief analysis** of what findings the automated reasoning would detect
   if you made specific mistakes

---

## Requirements

### Requirement 1: Read Access for All Authenticated Users

All authenticated employees should be able to list and view instance details
without restrictions.

**Deliver**: One `permit` policy covering both read actions.

---

### Requirement 2: Write Operations Require "operator" or "admin" Role

Starting and stopping instances should only be allowed for users with the
`operator` or `admin` role (from their OAuth token).

**Deliver**: One `forbid...unless` policy gating both write actions by role.

**Plus**: A `permit` policy for the write actions (remember: default deny
means you need an explicit permit as well as the role-based forbid).

---

### Requirement 3: Destructive Operations -- Admin Only

Terminating instances and deleting snapshots should only be allowed for
users with the `admin` role. No other role, not even `operator`, should
be able to perform these actions.

**Deliver**: One `forbid...unless` policy for destructive actions, requiring
the `admin` role specifically.

**Plus**: A `permit` policy for the destructive actions (with the admin-only
condition in the forbid).

---

### Requirement 4: Security Group Modifications Blocked Entirely

After a security audit, management has decided that no agent should be able
to modify security groups through this tool. This must be enforced regardless
of user role.

**Deliver**: One `forbid` policy with no `unless` clause.

---

### Requirement 5: Emergency Shutdown Policy (Pre-Written)

Write an emergency shutdown policy that, if deployed, would immediately
block ALL tool calls through the gateway. Do NOT create this policy in the
engine -- just write it and document it as a "break glass" procedure.

**Deliver**: The Cedar statement plus a 2-3 sentence description of when
and how to deploy it.

---

## Test Plan

For each policy, describe at least two test cases:

| Policy | Test Case | Expected Result |
|--------|-----------|-----------------|
| Read access | Authenticated user calls `list_instances` | ALLOW |
| Read access | Authenticated user calls `get_instance` | ALLOW |
| Write gating | User with role "viewer" calls `stop_instance` | DENY |
| Write gating | User with role "operator" calls `stop_instance` | ALLOW |
| ... | ... | ... |

Complete the table for all policies, including edge cases:
- What happens if a user has no role tag at all?
- What happens if an admin tries to modify a security group?
- What happens if you deploy the emergency shutdown -- does it override
  the admin's destructive permissions?

---

## Analysis Exercise

For each of the following intentional mistakes, explain what finding Cedar
analysis would produce and why:

### Mistake A
You write the destructive operations forbid policy but forget the `unless`
clause:
```cedar
forbid(principal, action in [...destructive actions...], resource);
```
**Question**: What finding does analysis produce? Can any permit policy
override this?

### Mistake B
You write a permit for `terminate_instance` with a contradictory condition:
```cedar
permit(...) when { context.input.instance_count < 0 && context.input.instance_count > 100 };
```
**Question**: What finding does analysis produce?

### Mistake C
You write a permit for `modify_security_group` with no conditions:
```cedar
permit(principal, action == AgentCore::Action::"InfraAPI__modify_security_group", resource);
```
But you also have the unconditional forbid from Requirement 4. **Question**:
What is the net effect and why?

---

## Submission

Add your completed policies and analysis as:

```
11_policy/my_policies.py
```
(Python file with Cedar statements as strings, similar to `code_examples/cedar_policy.py`)

or:

```
11_policy/my_policies.md
```
(Markdown file with Cedar code blocks and written explanations)

---

## Evaluation Criteria

| Criterion | What We Are Looking For |
|-----------|------------------------|
| **Correctness** | Policies enforce the stated requirements accurately |
| **Cedar syntax** | Valid Cedar with correct use of permit/forbid, when/unless, principals, actions, resources |
| **Completeness** | All 6 policies present; test plan covers ALLOW and DENY cases |
| **Defense in depth** | Proper layering of permit + forbid policies for role-gated actions |
| **Analysis understanding** | Correct identification of overly permissive, overly restrictive, and forbid-overrides-permit behaviors |

---

## Hints

- Remember: default deny means you need explicit `permit` policies for any
  action you want to allow. A `forbid...unless` alone is not sufficient --
  you still need a `permit` somewhere.
- Use `action in [...]` to group multiple actions in one policy.
- The `forbid` with no `unless` for security groups is the strongest
  possible restriction. Think about why even an admin-role permit cannot
  override it.
- For the test plan, consider the case where the OAuth token has no `role`
  tag at all. What does `principal.hasTag("role")` return?
