"""
Module 05 -- Episodic Memory with Amazon Bedrock AgentCore

This example demonstrates an agent that learns from past interactions by
recording complete episodes (context, reasoning, actions, outcomes) and
retrieving them to inform future decisions.

Episodic memory goes beyond preferences and summaries. It captures the
full decision-making trajectory so the agent can answer: "In the past,
when I encountered a similar situation, what did I do and how did it
turn out?"

Prerequisites:
    pip install boto3 bedrock-agentcore

    - An AWS account with Bedrock AgentCore access enabled.
    - AWS credentials configured (e.g., via aws configure or environment variables).
"""

import boto3
import json
import time
from datetime import datetime


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = "us-east-1"
MEMORY_NAME = "EpisodicMemoryDemo"
MEMORY_DESCRIPTION = (
    "Demonstrates episodic memory: agents learning from past experiences"
)
EVENT_EXPIRY_DAYS = 365  # Keep episodes for a full year


# ---------------------------------------------------------------------------
# Helper: Episode schema
# ---------------------------------------------------------------------------
def build_episode(
    episode_type: str,
    context: str,
    reasoning: str,
    actions: list,
    outcome: str,
    success: bool,
    extra_metadata: dict = None,
) -> dict:
    """
    Build a structured episode record.

    An episode captures the full decision cycle:
        context   -> What was the situation?
        reasoning -> Why did the agent choose this approach?
        actions   -> What concrete steps were taken?
        outcome   -> What happened as a result?
        success   -> Was the outcome positive?
    """
    episode = {
        "episode_type": episode_type,
        "context": context,
        "reasoning": reasoning,
        "actions": actions,
        "outcome": outcome,
        "success": success,
        "timestamp": datetime.now().isoformat(),
    }
    if extra_metadata:
        episode["extra"] = extra_metadata
    return episode


# ---------------------------------------------------------------------------
# Step 1: Create memory store for episodic memory
# ---------------------------------------------------------------------------
def create_episodic_memory_store(control_client: boto3.client) -> str:
    """
    Create a memory store configured with a semantic strategy to support
    episodic memory retrieval. Episodes are stored as events and extracted
    into semantic memory for natural-language retrieval.
    """
    response = control_client.create_memory(
        name=MEMORY_NAME,
        description=MEMORY_DESCRIPTION,
        eventExpiryDuration=EVENT_EXPIRY_DAYS,
        memoryStrategies=[
            {
                "semanticMemoryStrategy": {
                    "name": "EpisodeExtractor",
                    "namespaceTemplates": [
                        "/episodes/{actorId}/",
                    ],
                }
            },
            {
                "summaryMemoryStrategy": {
                    "name": "EpisodeSummarizer",
                    "namespaceTemplates": [
                        "/episode-summaries/{actorId}/{sessionId}/",
                    ],
                }
            },
        ],
    )
    memory_id = response["memory"]["id"]
    print(f"[+] Created episodic memory store: {memory_id}")

    # Wait for ACTIVE
    while True:
        status_resp = control_client.get_memory(memoryId=memory_id)
        status = status_resp.get("memory", {}).get("status")
        if status == "ACTIVE":
            print(f"[+] Memory store is ACTIVE")
            break
        print(f"    Status: {status} -- waiting...")
        time.sleep(10)

    return memory_id


# ---------------------------------------------------------------------------
# Step 2: Record episodes from past interactions
# ---------------------------------------------------------------------------
def store_episode(
    data_client: boto3.client,
    memory_id: str,
    agent_id: str,
    session_id: str,
    episode: dict,
):
    """Store a single episode as a conversational event with metadata."""
    data_client.create_event(
        memoryId=memory_id,
        actorId=agent_id,
        sessionId=session_id,
        eventTimestamp=datetime.now(),
        payload=[
            {
                "conversational": {
                    "role": "ASSISTANT",
                    "content": {"text": json.dumps(episode, indent=2)},
                }
            }
        ],
        metadata={
            "episode_type": {"stringValue": episode["episode_type"]},
            "success": {"stringValue": str(episode["success"]).lower()},
        },
    )
    outcome_label = "SUCCESS" if episode["success"] else "FAILURE"
    print(
        f"  [+] Stored episode: {episode['episode_type']} "
        f"({outcome_label})"
    )


def record_historical_episodes(
    data_client: boto3.client,
    memory_id: str,
    agent_id: str,
):
    """
    Simulate recording several past episodes that the agent has experienced.
    In production, you would record these at the end of each real interaction.
    """
    print(f"\n{'='*60}")
    print("Recording historical episodes for agent learning")
    print(f"{'='*60}\n")

    # Episode 1: Successful refund for damaged goods
    store_episode(
        data_client,
        memory_id,
        agent_id,
        "episode-batch-1",
        build_episode(
            episode_type="customer-resolution",
            context=(
                "Customer reported a laptop arrived with a cracked screen. "
                "Order was 3 days old. Customer was upset and threatened to "
                "leave a negative review."
            ),
            reasoning=(
                "Damage was clearly shipping-related (photo evidence). "
                "Order within return window. Customer is a long-term account "
                "(5+ years). Decided on immediate full refund plus express "
                "replacement to retain loyalty."
            ),
            actions=[
                "Issued immediate full refund ($1,299)",
                "Ordered express replacement with next-day delivery",
                "Filed damage claim with carrier (FedEx)",
                "Sent apology email with 15% discount code for next order",
            ],
            outcome=(
                "Customer received replacement next day. Updated review to "
                "5 stars. Used discount code within a week. Retained as "
                "active customer."
            ),
            success=True,
            extra_metadata={
                "category": "damaged-goods",
                "product": "laptop",
                "customer_tenure": "5+ years",
                "resolution_time_minutes": 8,
            },
        ),
    )

    # Episode 2: Failed approach -- slow escalation
    store_episode(
        data_client,
        memory_id,
        agent_id,
        "episode-batch-1",
        build_episode(
            episode_type="customer-resolution",
            context=(
                "Customer reported a defective headset (no sound in left ear). "
                "Product was 10 days old. Customer needed it for daily work "
                "calls."
            ),
            reasoning=(
                "Followed standard procedure: asked customer to try "
                "troubleshooting steps first, then escalated to technical "
                "support team. Estimated 48-hour response time."
            ),
            actions=[
                "Sent troubleshooting guide to customer",
                "Waited for customer to try troubleshooting (24 hours)",
                "Escalated to Level 2 technical support",
                "Technical support responded after 48 hours",
                "Issued replacement after 72 hours total",
            ],
            outcome=(
                "Customer received replacement after 5 days total. Left "
                "2-star review citing slow resolution. Customer has not "
                "ordered since."
            ),
            success=False,
            extra_metadata={
                "category": "defective-product",
                "product": "headset",
                "resolution_time_minutes": 7200,
            },
        ),
    )

    # Episode 3: Successful proactive approach
    store_episode(
        data_client,
        memory_id,
        agent_id,
        "episode-batch-1",
        build_episode(
            episode_type="customer-resolution",
            context=(
                "Customer reported a smartwatch that stopped charging after "
                "2 weeks. Customer mentioned they needed it for an upcoming "
                "marathon in 4 days."
            ),
            reasoning=(
                "Time-sensitive situation (marathon in 4 days). Standard "
                "RMA process would take too long. Learned from Episode 2 "
                "that slow escalations lead to bad outcomes. Decided on "
                "proactive same-day replacement."
            ),
            actions=[
                "Immediately authorized same-day replacement",
                "Located nearest store with inventory (12 miles from customer)",
                "Arranged same-day courier pickup and delivery",
                "Sent prepaid return label for defective unit",
            ],
            outcome=(
                "Customer received replacement same day, in time for "
                "marathon training. Left 5-star review specifically "
                "praising the speed. Became a repeat customer."
            ),
            success=True,
            extra_metadata={
                "category": "defective-product",
                "product": "smartwatch",
                "resolution_time_minutes": 180,
            },
        ),
    )

    # Episode 4: Billing dispute resolution
    store_episode(
        data_client,
        memory_id,
        agent_id,
        "episode-batch-1",
        build_episode(
            episode_type="billing-dispute",
            context=(
                "Customer was double-charged for a subscription renewal. "
                "Both charges appeared on different days. Customer was "
                "frustrated because this happened once before."
            ),
            reasoning=(
                "Clear billing error -- duplicate charge confirmed in "
                "payment system. Repeat issue for this customer means "
                "trust is already damaged. Need to go beyond just fixing "
                "the immediate problem."
            ),
            actions=[
                "Immediately refunded the duplicate charge",
                "Investigated root cause (race condition in payment retry logic)",
                "Added customer to protected billing list to prevent recurrence",
                "Credited one free month as goodwill gesture",
                "Escalated bug report to engineering team",
            ],
            outcome=(
                "Customer appreciated the fast resolution and free month. "
                "No further billing issues reported. Customer upgraded to "
                "premium tier 2 months later."
            ),
            success=True,
            extra_metadata={
                "category": "billing",
                "issue_type": "double-charge",
                "resolution_time_minutes": 12,
            },
        ),
    )

    print(f"\n  Total episodes stored: 4")


# ---------------------------------------------------------------------------
# Step 3: Retrieve episodes to inform new decisions
# ---------------------------------------------------------------------------
def retrieve_relevant_episodes(
    data_client: boto3.client,
    memory_id: str,
    agent_id: str,
    query: str,
    namespace_suffix: str = "",
) -> list:
    """Search episodic memory for relevant past experiences."""
    namespace = f"/episodes/{agent_id}/"
    if namespace_suffix:
        namespace += namespace_suffix

    response = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=namespace,
        searchCriteria={"searchQuery": query},
    )
    return response.get("memoryRecordSummaries", [])


def demonstrate_episodic_retrieval(
    data_client: boto3.client,
    memory_id: str,
    agent_id: str,
):
    """
    Show how the agent uses episodic memory to make better decisions
    when handling new customer cases.
    """
    print(f"\n{'='*60}")
    print("Using episodic memory to inform new decisions")
    print(f"{'='*60}")

    # -----------------------------------------------------------------------
    # Scenario A: New damaged product case
    # -----------------------------------------------------------------------
    print(f"\n--- Scenario A: New damaged product case ---\n")
    print("  Incoming: Customer reports a tablet arrived with a cracked screen.")
    print("  Agent queries episodic memory...\n")

    episodes = retrieve_relevant_episodes(
        data_client,
        memory_id,
        agent_id,
        query="How should I handle a damaged product that arrived broken?",
    )

    print(f"  Found {len(episodes)} relevant episodes:")
    for i, ep in enumerate(episodes, 1):
        print(f"    Episode {i}: {ep}")
    print()

    print("  Agent decision (informed by episodes):")
    print("    -> Episode 1 shows that immediate refund + express replacement")
    print("       for damaged goods leads to retained customers and 5-star reviews.")
    print("    -> Episode 2 shows that slow escalation for defective products")
    print("       leads to negative reviews and customer loss.")
    print("    -> DECISION: Issue immediate refund and express replacement.")
    print("       Do NOT follow the slow troubleshooting escalation path.")

    # -----------------------------------------------------------------------
    # Scenario B: Time-sensitive defective product
    # -----------------------------------------------------------------------
    print(f"\n--- Scenario B: Time-sensitive defective product ---\n")
    print("  Incoming: Customer's Bluetooth speaker broke 1 week before a party.")
    print("  Agent queries episodic memory...\n")

    episodes = retrieve_relevant_episodes(
        data_client,
        memory_id,
        agent_id,
        query=(
            "Customer has a defective product and needs a replacement "
            "urgently before an important event"
        ),
    )

    print(f"  Found {len(episodes)} relevant episodes:")
    for i, ep in enumerate(episodes, 1):
        print(f"    Episode {i}: {ep}")
    print()

    print("  Agent decision (informed by episodes):")
    print("    -> Episode 3 (smartwatch/marathon) demonstrates that proactive")
    print("       same-day replacement for time-sensitive cases results in")
    print("       exceptional customer satisfaction and repeat business.")
    print("    -> DECISION: Arrange same-day replacement delivery, skip")
    print("       standard RMA process. Time is the critical factor here.")

    # -----------------------------------------------------------------------
    # Scenario C: Repeated billing issue
    # -----------------------------------------------------------------------
    print(f"\n--- Scenario C: Customer with recurring billing problem ---\n")
    print("  Incoming: Customer charged twice for an annual plan renewal.")
    print("  Agent queries episodic memory...\n")

    episodes = retrieve_relevant_episodes(
        data_client,
        memory_id,
        agent_id,
        query=(
            "Customer was double charged for a subscription. "
            "How to resolve a billing dispute effectively?"
        ),
    )

    print(f"  Found {len(episodes)} relevant episodes:")
    for i, ep in enumerate(episodes, 1):
        print(f"    Episode {i}: {ep}")
    print()

    print("  Agent decision (informed by episodes):")
    print("    -> Episode 4 shows the effective pattern: immediate refund,")
    print("       root-cause investigation, protective measures, and a")
    print("       goodwill credit. This led to a customer upgrade.")
    print("    -> DECISION: Refund immediately, add to protected billing")
    print("       list, credit one free month, and file a bug report.")


# ---------------------------------------------------------------------------
# Step 4: Record a new episode after handling a case
# ---------------------------------------------------------------------------
def record_new_episode_after_resolution(
    data_client: boto3.client,
    memory_id: str,
    agent_id: str,
):
    """
    After handling a new case, record the episode so future interactions
    can learn from it. This creates a continuous learning loop.
    """
    print(f"\n{'='*60}")
    print("Recording a new episode (continuous learning loop)")
    print(f"{'='*60}\n")

    store_episode(
        data_client,
        memory_id,
        agent_id,
        "episode-batch-2",
        build_episode(
            episode_type="customer-resolution",
            context=(
                "Customer reported a tablet arrived with a cracked screen. "
                "Order was 2 days old. Premium customer account."
            ),
            reasoning=(
                "Retrieved episodic memory: Episode 1 showed that immediate "
                "refund + express replacement for damaged goods yields best "
                "outcomes. Episode 2 warned against slow escalation. Applied "
                "the proactive pattern from successful episodes."
            ),
            actions=[
                "Issued immediate full refund ($699)",
                "Ordered express replacement with next-day delivery",
                "Filed damage claim with carrier (UPS)",
                "Sent apology email with 10% discount code",
            ],
            outcome=(
                "Customer received replacement next day. Sent a thank-you "
                "email. No negative review. Ordered a case accessory using "
                "the discount code."
            ),
            success=True,
            extra_metadata={
                "category": "damaged-goods",
                "product": "tablet",
                "informed_by_episodes": ["episode-1-laptop", "episode-2-headset"],
                "resolution_time_minutes": 10,
            },
        ),
    )

    print(
        "\n  This new episode is now part of the agent's memory.\n"
        "  Future cases will benefit from this experience too,\n"
        "  creating a continuous improvement loop:\n"
        "\n"
        "    Experience -> Record Episode -> Retrieve in Future -> Better Decision\n"
        "         ^                                                       |\n"
        "         +-------------------------------------------------------+\n"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Amazon Bedrock AgentCore -- Episodic Memory Demo")
    print("=" * 60)

    # Initialize AWS clients
    control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    data_client = boto3.client("bedrock-agentcore", region_name=REGION)

    # Step 1: Create memory store for episodic memory
    memory_id = create_episodic_memory_store(control_client)

    # Step 2: Record historical episodes
    agent_id = "support-agent-v2"
    record_historical_episodes(data_client, memory_id, agent_id)

    # Step 3: Wait for extraction
    print(f"\n[*] Waiting 65s for background extraction of episodes...")
    for remaining in range(65, 0, -10):
        print(f"    {remaining}s remaining...")
        time.sleep(min(10, remaining))
    print()

    # Step 4: Use episodes to inform new decisions
    demonstrate_episodic_retrieval(data_client, memory_id, agent_id)

    # Step 5: Record a new episode (continuous learning)
    record_new_episode_after_resolution(data_client, memory_id, agent_id)

    print(f"Done. Memory store ID: {memory_id}")


if __name__ == "__main__":
    main()
