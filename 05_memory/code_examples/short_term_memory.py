"""
Module 05 -- Short-Term Memory with Amazon Bedrock AgentCore

This example demonstrates an agent that maintains multi-turn conversation
context within a single session using AgentCore short-term memory.

Short-term memory stores raw turn-by-turn events. It survives container
restarts and scaling events because events are persisted server-side, not
in-process memory.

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
MEMORY_NAME = "ShortTermMemoryDemo"
MEMORY_DESCRIPTION = "Demonstrates multi-turn conversation within a session"
EVENT_EXPIRY_DAYS = 30  # Raw events expire after 30 days


# ---------------------------------------------------------------------------
# Step 1: Create a short-term-only memory store (no long-term strategies)
# ---------------------------------------------------------------------------
def create_memory_store(control_client: boto3.client) -> str:
    """Create a basic memory store for short-term event storage."""
    response = control_client.create_memory(
        name=MEMORY_NAME,
        description=MEMORY_DESCRIPTION,
        eventExpiryDuration=EVENT_EXPIRY_DAYS,
    )
    memory_id = response["memory"]["id"]
    print(f"[+] Created memory store: {memory_id}")

    # Poll until ACTIVE
    while True:
        status_resp = control_client.get_memory(memoryId=memory_id)
        status = status_resp.get("memory", {}).get("status")
        if status == "ACTIVE":
            print(f"[+] Memory store is ACTIVE")
            break
        print(f"    Status: {status} -- waiting...")
        time.sleep(5)

    return memory_id


# ---------------------------------------------------------------------------
# Step 2: Record conversation events
# ---------------------------------------------------------------------------
def record_conversation_turn(
    data_client: boto3.client,
    memory_id: str,
    actor_id: str,
    session_id: str,
    user_message: str,
    assistant_message: str,
    metadata: dict = None,
) -> str:
    """Write a single user/assistant exchange as an event."""
    payload = [
        {
            "conversational": {
                "role": "USER",
                "content": {"text": user_message},
            }
        },
        {
            "conversational": {
                "role": "ASSISTANT",
                "content": {"text": assistant_message},
            }
        },
    ]

    kwargs = dict(
        memoryId=memory_id,
        actorId=actor_id,
        sessionId=session_id,
        eventTimestamp=datetime.now(),
        payload=payload,
    )
    if metadata:
        kwargs["metadata"] = metadata

    response = data_client.create_event(**kwargs)
    event_id = response["event"]["eventId"]
    print(f"    Recorded event {event_id}")
    return event_id


# ---------------------------------------------------------------------------
# Step 3: Retrieve conversation history (short-term recall)
# ---------------------------------------------------------------------------
def retrieve_conversation_history(
    data_client: boto3.client,
    memory_id: str,
    actor_id: str,
    session_id: str,
    max_results: int = 50,
) -> list:
    """List all events in a session -- this is the short-term memory."""
    response = data_client.list_events(
        memoryId=memory_id,
        actorId=actor_id,
        sessionId=session_id,
        maxResults=max_results,
    )

    turns = []
    for event in response.get("events", []):
        for item in event.get("payload", []):
            conv = item.get("conversational", {})
            role = conv.get("role", "UNKNOWN")
            text = conv.get("content", {}).get("text", "")
            turns.append({"role": role, "text": text})

    return turns


# ---------------------------------------------------------------------------
# Step 4: Simulate a multi-turn conversation
# ---------------------------------------------------------------------------
def simulate_customer_support_session(
    data_client: boto3.client,
    memory_id: str,
):
    """Simulate a customer support conversation with multiple turns."""
    actor_id = "customer-jane-42"
    session_id = f"support-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    print(f"\n{'='*60}")
    print(f"Starting session: {session_id}")
    print(f"Actor: {actor_id}")
    print(f"{'='*60}\n")

    # -- Turn 1 --
    print("[Turn 1]")
    record_conversation_turn(
        data_client,
        memory_id,
        actor_id,
        session_id,
        user_message="Hi, I ordered a laptop last week and haven't received it yet.",
        assistant_message=(
            "I'm sorry to hear that, Jane. Let me look up your recent orders. "
            "Could you share the order number?"
        ),
        metadata={"topic": {"stringValue": "order-tracking"}},
    )

    # -- Turn 2 --
    print("[Turn 2]")
    record_conversation_turn(
        data_client,
        memory_id,
        actor_id,
        session_id,
        user_message="The order number is ORD-98765.",
        assistant_message=(
            "Thank you. I found order ORD-98765 -- a 15-inch laptop shipped on "
            "March 18. It is currently in transit and expected to arrive by March 26. "
            "Would you like me to set up a delivery notification?"
        ),
        metadata={
            "topic": {"stringValue": "order-tracking"},
            "orderId": {"stringValue": "ORD-98765"},
        },
    )

    # -- Turn 3 --
    print("[Turn 3]")
    record_conversation_turn(
        data_client,
        memory_id,
        actor_id,
        session_id,
        user_message="Yes, please set up the notification. Also, can I change the delivery address?",
        assistant_message=(
            "I've set up a delivery notification for you. Regarding the address "
            "change -- since the package is already in transit, I'll need to contact "
            "the carrier. What's the new delivery address?"
        ),
        metadata={
            "topic": {"stringValue": "delivery-change"},
            "orderId": {"stringValue": "ORD-98765"},
        },
    )

    # -- Turn 4 --
    print("[Turn 4]")
    record_conversation_turn(
        data_client,
        memory_id,
        actor_id,
        session_id,
        user_message="Please change it to 456 Oak Avenue, Suite 200, Portland, OR 97201.",
        assistant_message=(
            "Got it. I've submitted a delivery redirect request to 456 Oak Avenue, "
            "Suite 200, Portland, OR 97201. You'll receive a confirmation email "
            "within the next 2 hours. Is there anything else I can help with?"
        ),
        metadata={
            "topic": {"stringValue": "delivery-change"},
            "orderId": {"stringValue": "ORD-98765"},
        },
    )

    # -----------------------------------------------------------------------
    # Now retrieve the full conversation history from memory
    # -----------------------------------------------------------------------
    print(f"\n{'='*60}")
    print("Retrieving full conversation history from short-term memory:")
    print(f"{'='*60}\n")

    history = retrieve_conversation_history(
        data_client, memory_id, actor_id, session_id
    )

    for turn in history:
        role_label = "Customer" if turn["role"] == "USER" else "Agent"
        print(f"  [{role_label}] {turn['text']}")
        print()

    print(f"Total turns retrieved: {len(history)}")

    # -----------------------------------------------------------------------
    # Demonstrate listing sessions for the actor
    # -----------------------------------------------------------------------
    print(f"\n{'='*60}")
    print(f"All sessions for actor '{actor_id}':")
    print(f"{'='*60}\n")

    sessions_resp = data_client.list_sessions(
        memoryId=memory_id,
        actorId=actor_id,
    )
    for session in sessions_resp.get("sessions", []):
        print(f"  Session: {session.get('sessionId')}")

    return session_id


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Amazon Bedrock AgentCore -- Short-Term Memory Demo")
    print("=" * 60)

    # Initialize AWS clients
    control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    data_client = boto3.client("bedrock-agentcore", region_name=REGION)

    # Create a memory store
    memory_id = create_memory_store(control_client)

    # Run a multi-turn conversation
    simulate_customer_support_session(data_client, memory_id)

    print("\nDone. Short-term memory persists server-side and survives restarts.")
    print(f"Memory store ID: {memory_id}")


if __name__ == "__main__":
    main()
