"""
Module 05 -- Long-Term Memory with Amazon Bedrock AgentCore

This example demonstrates an agent that stores and retrieves user preferences
across multiple sessions. Long-term memory strategies automatically extract
preferences, summaries, and facts from raw conversation events in the
background.

The key idea: Session 1 captures the user's preferences. Session 2 (hours
or days later) retrieves those preferences via semantic search -- without
replaying the original conversation.

Prerequisites:
    pip install boto3 bedrock-agentcore

    - An AWS account with Bedrock AgentCore access enabled.
    - AWS credentials configured (e.g., via aws configure or environment variables).
"""

import boto3
import time
from datetime import datetime


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
REGION = "us-east-1"
MEMORY_NAME = "LongTermMemoryDemo"
MEMORY_DESCRIPTION = (
    "Demonstrates cross-session preference storage and semantic retrieval"
)
EVENT_EXPIRY_DAYS = 90


# ---------------------------------------------------------------------------
# Step 1: Create a memory store with long-term strategies
# ---------------------------------------------------------------------------
def create_memory_store_with_strategies(control_client: boto3.client) -> str:
    """
    Create a memory store configured with three long-term extraction
    strategies: session summaries, user preferences, and semantic facts.
    """
    response = control_client.create_memory(
        name=MEMORY_NAME,
        description=MEMORY_DESCRIPTION,
        eventExpiryDuration=EVENT_EXPIRY_DAYS,
        memoryStrategies=[
            {
                "summaryMemoryStrategy": {
                    "name": "SessionSummarizer",
                    "namespaceTemplates": [
                        "/summaries/{actorId}/{sessionId}/"
                    ],
                }
            },
            {
                "userPreferenceMemoryStrategy": {
                    "name": "PreferenceLearner",
                    "namespaceTemplates": [
                        "/users/{actorId}/preferences/"
                    ],
                }
            },
            {
                "semanticMemoryStrategy": {
                    "name": "FactExtractor",
                    "namespaceTemplates": [
                        "/facts/{actorId}/"
                    ],
                }
            },
        ],
    )
    memory_id = response["memory"]["id"]
    print(f"[+] Created memory store: {memory_id}")

    # Wait for the store to become ACTIVE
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
# Step 2: Session 1 -- User shares preferences in a natural conversation
# ---------------------------------------------------------------------------
def session_1_capture_preferences(
    data_client: boto3.client,
    memory_id: str,
    actor_id: str,
) -> str:
    """
    Simulate a first session where the user reveals multiple preferences
    through natural conversation. The long-term extraction strategies will
    automatically distill these into structured preference records.
    """
    session_id = "meal-planning-session-1"

    print(f"\n{'='*60}")
    print(f"SESSION 1: Capturing user preferences")
    print(f"  Actor:   {actor_id}")
    print(f"  Session: {session_id}")
    print(f"{'='*60}\n")

    # Turn 1 -- Food preferences
    data_client.create_event(
        memoryId=memory_id,
        actorId=actor_id,
        sessionId=session_id,
        eventTimestamp=datetime.now(),
        payload=[
            {
                "conversational": {
                    "role": "USER",
                    "content": {
                        "text": (
                            "I'm looking for dinner ideas. I absolutely love "
                            "sushi, especially with tuna. Seafood is my favorite "
                            "cuisine overall."
                        )
                    },
                }
            },
            {
                "conversational": {
                    "role": "ASSISTANT",
                    "content": {
                        "text": (
                            "Great taste! Tuna sushi is delicious. I can suggest "
                            "several seafood-based dinner options. Do you have any "
                            "dietary restrictions I should know about?"
                        )
                    },
                }
            },
        ],
    )
    print("  [+] Turn 1 recorded: food preferences (sushi, tuna, seafood)")

    # Turn 2 -- Dietary restrictions and cooking style
    data_client.create_event(
        memoryId=memory_id,
        actorId=actor_id,
        sessionId=session_id,
        eventTimestamp=datetime.now(),
        payload=[
            {
                "conversational": {
                    "role": "USER",
                    "content": {
                        "text": (
                            "I'm allergic to shellfish, so no shrimp or crab. "
                            "I also prefer cooking methods that take under 30 "
                            "minutes. I'm usually cooking for two people."
                        )
                    },
                }
            },
            {
                "conversational": {
                    "role": "ASSISTANT",
                    "content": {
                        "text": (
                            "Understood -- no shellfish, quick recipes under 30 "
                            "minutes, and portions for two. How about pan-seared "
                            "tuna steaks with a sesame crust? It takes about 20 "
                            "minutes and is packed with flavor."
                        )
                    },
                }
            },
        ],
    )
    print("  [+] Turn 2 recorded: allergies, cooking time, servings")

    # Turn 3 -- Spice preference and budget
    data_client.create_event(
        memoryId=memory_id,
        actorId=actor_id,
        sessionId=session_id,
        eventTimestamp=datetime.now(),
        payload=[
            {
                "conversational": {
                    "role": "USER",
                    "content": {
                        "text": (
                            "That sounds great! I love spicy food -- the spicier "
                            "the better. Also, I try to keep grocery spending "
                            "under $50 per week. Oh, and I shop at Whole Foods "
                            "every Saturday."
                        )
                    },
                }
            },
            {
                "conversational": {
                    "role": "ASSISTANT",
                    "content": {
                        "text": (
                            "Perfect! I'll add some sriracha glaze to the tuna "
                            "recipe suggestion. For your $50 weekly budget at "
                            "Whole Foods, I can plan a full week of meals. Would "
                            "you like me to create a shopping list?"
                        )
                    },
                }
            },
        ],
    )
    print("  [+] Turn 3 recorded: spice preference, budget, shopping habits")

    print(f"\n  Session 1 complete. Events stored. Long-term extraction will")
    print(f"  run asynchronously in the background (30-60 seconds).")

    return session_id


# ---------------------------------------------------------------------------
# Step 3: Wait for long-term extraction
# ---------------------------------------------------------------------------
def wait_for_extraction(seconds: int = 65):
    """Wait for the asynchronous long-term memory extraction to complete."""
    print(f"\n[*] Waiting {seconds}s for background extraction to finish...")
    for remaining in range(seconds, 0, -10):
        print(f"    {remaining}s remaining...")
        time.sleep(min(10, remaining))
    print(f"    Extraction should be complete.\n")


# ---------------------------------------------------------------------------
# Step 4: Session 2 -- Retrieve preferences in a new session
# ---------------------------------------------------------------------------
def session_2_retrieve_preferences(
    data_client: boto3.client,
    memory_id: str,
    actor_id: str,
):
    """
    Simulate a second session (hours or days later). The agent retrieves
    the user's stored preferences via semantic search and uses them to
    personalize the response.
    """
    session_id = "meal-planning-session-2"

    print(f"{'='*60}")
    print(f"SESSION 2: Retrieving preferences from long-term memory")
    print(f"  Actor:   {actor_id}")
    print(f"  Session: {session_id}")
    print(f"{'='*60}\n")

    # -----------------------------------------------------------------------
    # Query 1: What does the user like to eat?
    # -----------------------------------------------------------------------
    print("  Query 1: 'What does the user like to eat?'")
    food_prefs = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=f"/users/{actor_id}/preferences/",
        searchCriteria={
            "searchQuery": "What does the user like to eat?"
        },
    )
    print(f"  Results:")
    for record in food_prefs.get("memoryRecordSummaries", []):
        print(f"    - {record}")
    print()

    # -----------------------------------------------------------------------
    # Query 2: Does the user have any food allergies?
    # -----------------------------------------------------------------------
    print("  Query 2: 'Does the user have any food allergies?'")
    allergy_prefs = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=f"/users/{actor_id}/preferences/",
        searchCriteria={
            "searchQuery": "Does the user have any food allergies or dietary restrictions?"
        },
    )
    print(f"  Results:")
    for record in allergy_prefs.get("memoryRecordSummaries", []):
        print(f"    - {record}")
    print()

    # -----------------------------------------------------------------------
    # Query 3: What is the user's grocery budget?
    # -----------------------------------------------------------------------
    print("  Query 3: 'What is the user grocery budget and shopping habits?'")
    budget_prefs = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=f"/users/{actor_id}/preferences/",
        searchCriteria={
            "searchQuery": "What is the user's grocery budget and where do they shop?"
        },
    )
    print(f"  Results:")
    for record in budget_prefs.get("memoryRecordSummaries", []):
        print(f"    - {record}")
    print()

    # -----------------------------------------------------------------------
    # Query 4: Retrieve the session summary from Session 1
    # -----------------------------------------------------------------------
    print("  Query 4: Session 1 summary (from summaryMemoryStrategy)")
    summary = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=f"/summaries/{actor_id}/meal-planning-session-1/",
        searchCriteria={
            "searchQuery": "What was discussed in the meal planning session?"
        },
    )
    print(f"  Results:")
    for record in summary.get("memoryRecordSummaries", []):
        print(f"    - {record}")
    print()

    # -----------------------------------------------------------------------
    # Query 5: Retrieve extracted facts
    # -----------------------------------------------------------------------
    print("  Query 5: Extracted facts (from semanticMemoryStrategy)")
    facts = data_client.retrieve_memory_records(
        memoryId=memory_id,
        namespace=f"/facts/{actor_id}/",
        searchCriteria={
            "searchQuery": "cooking preferences and habits"
        },
    )
    print(f"  Results:")
    for record in facts.get("memoryRecordSummaries", []):
        print(f"    - {record}")
    print()

    # -----------------------------------------------------------------------
    # Demonstrate how the agent would use these preferences
    # -----------------------------------------------------------------------
    print(f"{'='*60}")
    print("How the agent uses retrieved preferences in Session 2:")
    print(f"{'='*60}\n")
    print(
        "  The agent now knows (without asking again):\n"
        "    - User loves sushi, tuna, and seafood\n"
        "    - User is allergic to shellfish\n"
        "    - User prefers spicy food\n"
        "    - User cooks for two, under 30 minutes\n"
        "    - User's budget is $50/week at Whole Foods (Saturdays)\n"
        "\n"
        "  Agent response: 'Welcome back! Based on your preferences, here's\n"
        "  a spicy tuna poke bowl recipe for two that takes 15 minutes.\n"
        "  All ingredients are available at Whole Foods and the total\n"
        "  cost is about $18.'"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Amazon Bedrock AgentCore -- Long-Term Memory Demo")
    print("=" * 60)

    # Initialize AWS clients
    control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    data_client = boto3.client("bedrock-agentcore", region_name=REGION)

    # Step 1: Create memory store with long-term strategies
    memory_id = create_memory_store_with_strategies(control_client)

    # Step 2: Session 1 -- user shares preferences
    actor_id = "user-alex-007"
    session_1_capture_preferences(data_client, memory_id, actor_id)

    # Step 3: Wait for background extraction
    wait_for_extraction(seconds=65)

    # Step 4: Session 2 -- retrieve preferences via semantic search
    session_2_retrieve_preferences(data_client, memory_id, actor_id)

    print(f"\nDone. Memory store ID: {memory_id}")
    print(
        "Long-term memories persist indefinitely (independent of event expiry)."
    )


if __name__ == "__main__":
    main()
