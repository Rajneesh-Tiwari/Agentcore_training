# Module 05: Memory in Amazon Bedrock AgentCore

## Table of Contents

1. [Why Managed Memory Matters for Production Agents](#why-managed-memory-matters-for-production-agents)
2. [Three Types of Memory](#three-types-of-memory)
   - [Short-Term Memory](#1-short-term-memory)
   - [Long-Term Memory](#2-long-term-memory)
   - [Episodic Memory](#3-episodic-memory)
3. [Memory Partitioning by Actor ID](#memory-partitioning-by-actor-id)
4. [Memory Branching](#memory-branching)
5. [Memory Store API](#memory-store-api)
6. [Bridging from LangGraph and LangChain](#bridging-from-langgraph-and-langchain)
7. [Best Practices](#best-practices)
8. [Key Resources](#key-resources)

---

## Why Managed Memory Matters for Production Agents

LLMs are inherently **stateless**. Each invocation starts from scratch with no recollection of previous interactions. In a prototype this is tolerable -- you stuff the chat history into the prompt and move on. In production, this approach hits several walls:

| Production challenge | What goes wrong without managed memory |
|---|---|
| **Container restarts & scaling** | In-memory chat history is lost whenever a container is replaced, auto-scaled, or the process crashes. |
| **Multi-session continuity** | A user who returns tomorrow expects the agent to remember their preferences, but local state is gone. |
| **Multi-agent collaboration** | Agent A collects information that Agent B needs. Without a shared memory layer there is no clean hand-off. |
| **Context window limits** | Naively appending every message eventually exceeds the model's context window. You need intelligent summarization and retrieval. |
| **Compliance & auditability** | Regulated workloads require durable, searchable records of every interaction. |

Amazon Bedrock AgentCore Memory is a **fully managed, server-side memory service** that solves all of the above. You do not provision databases, manage embedding pipelines, or write your own summarization logic. You call an API, and AgentCore handles persistence, extraction, consolidation, and semantic retrieval behind the scenes.

---

## Three Types of Memory

AgentCore Memory officially provides **two** built-in memory types: **short-term** and **long-term**. In this module we also cover **episodic memory** -- a powerful design pattern that you implement on top of the existing APIs (using the semantic memory strategy with structured payloads). Think of the three as layers that build on each other:

```
                    +--------------------------+
                    |    Episodic Memory       |  <-- Learns from past experiences
                    |  (context + reasoning +  |      (actions, outcomes, strategies)
                    |   actions + outcomes)    |
                    +--------------------------+
                    |    Long-Term Memory      |  <-- Persists across sessions
                    |  (preferences, facts,    |      (semantic retrieval)
                    |   summaries, knowledge)  |
                    +--------------------------+
                    |    Short-Term Memory     |  <-- Within a single session
                    |  (turn-by-turn events    |      (immediate conversation context)
                    |   in chronological order)|
                    +--------------------------+
```

### 1. Short-Term Memory

**What it is:** The raw, turn-by-turn conversation history within a single session. Every user message, assistant response, and tool call is recorded as an **event**.

**Why it matters:** Without short-term memory, an agent cannot resolve pronouns ("What about *that* order?"), maintain context across tool calls, or recover from a mid-conversation container restart.

**Key characteristics:**

- Events are stored chronologically under a `(memoryId, actorId, sessionId)` triple.
- Each event can contain up to **100 payload items** (user messages, assistant responses, tool outputs).
- Events support **metadata** -- up to 15 key-value pairs for filtering and tagging.
- Events have a configurable **expiry duration** (`eventExpiryDuration` in days).
- Short-term memory survives container restarts, auto-scaling, and process crashes because it is stored server-side.

**API operations for short-term memory:**

| Operation | Purpose |
|---|---|
| `CreateEvent` | Write a new conversational exchange (one or more turns) |
| `GetEvent` | Retrieve a specific event by ID |
| `ListEvents` | List events for a given actor + session, with optional metadata filters |
| `ListSessions` | List all sessions for a given actor |

**Example -- capturing a multi-turn exchange:**

```python
data_client.create_event(
    memoryId=memory_id,
    actorId="user-sarah-123",
    sessionId="support-session-1",
    eventTimestamp=datetime.now(),
    payload=[
        {
            'conversational': {
                'role': 'USER',
                'content': {'text': "Hi, my order #ABC-456 is delayed."}
            }
        },
        {
            'conversational': {
                'role': 'ASSISTANT',
                'content': {'text': "I'm sorry to hear that. Let me check the status."}
            }
        }
    ],
    metadata={
        'topic': {'stringValue': 'order-tracking'},
        'orderId': {'stringValue': 'ABC-456'}
    }
)
```

### 2. Long-Term Memory

**What it is:** Structured information that is **automatically extracted** from raw short-term events and persisted across sessions. This includes user preferences, factual knowledge, and session summaries.

**Why it matters:** When a customer calls back a week later, the agent should already know their preferred shipping carrier, dietary restrictions, or that their last order was damaged -- without replaying every past conversation.

**Key characteristics:**

- Long-term memory is generated **asynchronously in the background** after `CreateEvent` calls.
- Extraction is driven by **memory strategies** that you configure when creating the memory store.
- Results are organized into **namespaces** using template variables like `{actorId}` and `{sessionId}`.
- Retrieval is **semantic** -- you pass a natural-language query and get back relevant memory records.

**Three built-in memory strategies:**

| Strategy | Configuration key | What it extracts | Typical namespace |
|---|---|---|---|
| **Summary** | `summaryMemoryStrategy` | Concise session summaries | `/summaries/{actorId}/{sessionId}/` |
| **User Preference** | `userPreferenceMemoryStrategy` | Likes, dislikes, stated preferences | `/preferences/{actorId}/` or `/users/{actorId}/preferences/` |
| **Semantic / Fact** | `semanticMemoryStrategy` | Key facts and knowledge | `/facts/{actorId}/` |

**API operations for long-term memory:**

| Operation | Purpose |
|---|---|
| `GetMemoryRecord` | Retrieve a specific memory record by ID |
| `ListMemoryRecords` | List memory records in a given namespace |
| `RetrieveMemoryRecords` | **Semantic search** -- find relevant records by natural-language query |

**Example -- semantic retrieval of preferences:**

```python
response = data_client.retrieve_memory_records(
    memoryId=memory_id,
    namespace="/users/user-sarah-123/preferences/",
    searchCriteria={
        "searchQuery": "Does the user have a preferred shipping carrier?"
    }
)

for record in response.get('memoryRecordSummaries', []):
    print(f"Preference: {record}")
```

### 3. Episodic Memory (Design Pattern)

> **Note:** Episodic memory is not a separate built-in memory type in AgentCore. It is a **design pattern** you implement using the existing short-term event storage and the `semanticMemoryStrategy`. We include it here because it is a high-value pattern for production agents.

**What it is:** A higher-order memory that captures **complete episodes** -- the context that led to a decision, the reasoning the agent applied, the actions it took, and the outcomes that resulted. Episodic memory enables agents to **learn from past experiences**.

**Why it matters:** Consider a customer support agent that tried a particular resolution strategy and it failed. With episodic memory, the agent can recall that episode and choose a different approach next time. This is the foundation for agents that improve over time without retraining.

**Key characteristics:**

- Episodes encode a richer structure than simple preferences or summaries: **context + reasoning + actions + outcomes**.
- Agents can query episodic memory to find similar past situations and review what worked (or did not).
- Episodic memory is shared across agents, allowing one agent to benefit from another agent's experience.
- Retrieval uses the same semantic search interface (`RetrieveMemoryRecords`) but targets episode-specific namespaces.

**Conceptual structure of an episode:**

```
Episode:
  context:   "Customer reported damaged package for order #ABC-456"
  reasoning: "Checked shipping carrier logs, identified rough handling"
  actions:   ["Issued full refund", "Filed carrier complaint", "Sent replacement"]
  outcome:   "Customer satisfied, rated 5 stars"
  metadata:  {category: "damaged-goods", carrier: "UPS", resolution_time: "12min"}
```

**How to implement episodic memory with AgentCore:**

You can store episodes using the same `CreateEvent` API with a structured payload, and retrieve them semantically. A practical pattern is to use a dedicated namespace like `/episodes/{actorId}/` and store episodes as events with rich metadata:

```python
# Store an episode after completing a task
data_client.create_event(
    memoryId=memory_id,
    actorId="support-agent-1",
    sessionId="episode-log",
    eventTimestamp=datetime.now(),
    payload=[
        {
            'conversational': {
                'role': 'ASSISTANT',
                'content': {'text': json.dumps({
                    'episode_type': 'resolution',
                    'context': 'Customer reported damaged package for order #ABC-456',
                    'reasoning': 'Shipping logs showed rough handling by carrier',
                    'actions': ['Issued full refund', 'Filed carrier complaint', 'Sent replacement'],
                    'outcome': 'Customer satisfied, 5-star rating',
                    'success': True
                })}
            }
        }
    ],
    metadata={
        'episode_type': {'stringValue': 'resolution'},
        'category': {'stringValue': 'damaged-goods'},
        'success': {'stringValue': 'true'}
    }
)
```

Then retrieve relevant episodes before making decisions:

```python
# Before handling a new damaged-goods case, retrieve past episodes
response = data_client.retrieve_memory_records(
    memoryId=memory_id,
    namespace="/episodes/support-agent-1/",
    searchCriteria={
        "searchQuery": "How were damaged package cases resolved successfully?"
    }
)
```

---

## Memory Partitioning by Actor ID

Every memory operation requires an **`actorId`** -- a string that identifies the entity participating in the conversation. This is the primary partitioning key for memory.

```
Memory Store (memoryId)
 |
 +-- Actor: "user-sarah-123"
 |    +-- Session: "support-session-1"  --> events (short-term)
 |    +-- Session: "support-session-2"  --> events (short-term)
 |    +-- /preferences/user-sarah-123/  --> long-term records
 |    +-- /summaries/user-sarah-123/    --> long-term records
 |
 +-- Actor: "user-james-456"
 |    +-- Session: "booking-session-1"  --> events (short-term)
 |    +-- /preferences/user-james-456/  --> long-term records
 |
 +-- Actor: "support-agent-1"
      +-- /episodes/support-agent-1/    --> episodic records
```

**Key design decisions:**

- **Per-user partitioning:** Use the end-user's ID as the `actorId`. Each user's memories are isolated. Long-term memory strategies use `{actorId}` in namespace templates, so preferences for Sarah never leak into James's namespace.
- **Per-agent partitioning:** Use the agent's ID as the `actorId` when storing agent-level knowledge (such as episodic memory about resolution strategies).
- **Cross-agent sharing:** Multiple agents can read from the same memory store and namespace. If Agent A stores a preference under `/preferences/user-sarah-123/`, Agent B can retrieve it. This enables seamless hand-offs in multi-agent systems.

**Actor ID constraints:**
- Min: 1 character, Max: 255 characters
- Pattern: `[a-zA-Z0-9][a-zA-Z0-9-_/]*(?::[a-zA-Z0-9-_/]+)*[a-zA-Z0-9-_/]*`

---

## Memory Branching

AgentCore supports **branching** within a session -- parallel conversation threads that diverge from a common point. This is useful for:

- **Exploratory agents** that try multiple approaches simultaneously.
- **What-if analysis** where the agent pursues different reasoning paths.
- **Multi-step workflows** where sub-tasks run in parallel branches before merging.

Each branch is defined by a `branch` object on the `CreateEvent` call:

```python
data_client.create_event(
    memoryId=memory_id,
    actorId="user-sarah-123",
    sessionId="planning-session",
    branch={
        'name': 'option-a-budget-hotel',
        'rootEventId': 'evt-12345'       # The event where the branch diverges
    },
    eventTimestamp=datetime.now(),
    payload=[
        {
            'conversational': {
                'role': 'ASSISTANT',
                'content': {'text': 'Exploring budget hotel options near downtown...'}
            }
        }
    ]
)

# Parallel branch
data_client.create_event(
    memoryId=memory_id,
    actorId="user-sarah-123",
    sessionId="planning-session",
    branch={
        'name': 'option-b-luxury-hotel',
        'rootEventId': 'evt-12345'       # Same root -- parallel branch
    },
    eventTimestamp=datetime.now(),
    payload=[
        {
            'conversational': {
                'role': 'ASSISTANT',
                'content': {'text': 'Exploring luxury hotel options near downtown...'}
            }
        }
    ]
)
```

Branches share the same `sessionId` and `actorId` but are distinguished by `branch.name`. The `rootEventId` marks the point in the conversation where the branch diverges, allowing you to reconstruct the full tree of exploration paths.

---

## Memory Store API

### Control Plane: Managing Memory Stores

Use the `bedrock-agentcore-control` client for lifecycle operations:

```python
import boto3

control_client = boto3.client('bedrock-agentcore-control', region_name='us-east-1')
```

**Create a memory store (short-term only):**

```python
response = control_client.create_memory(
    name="BasicMemory",
    description="Short-term event storage for a support agent",
    eventExpiryDuration=90    # Events expire after 90 days
)
memory_id = response['memory']['id']
```

**Create a memory store with long-term strategies:**

```python
response = control_client.create_memory(
    name="ComprehensiveMemory",
    description="Full memory with summaries, preferences, and facts",
    eventExpiryDuration=90,
    memoryStrategies=[
        {
            'summaryMemoryStrategy': {
                'name': 'SessionSummarizer',
                'namespaceTemplates': ['/summaries/{actorId}/{sessionId}/']
            }
        },
        {
            'userPreferenceMemoryStrategy': {
                'name': 'PreferenceLearner',
                'namespaceTemplates': ['/users/{actorId}/preferences/']
            }
        },
        {
            'semanticMemoryStrategy': {
                'name': 'FactExtractor',
                'namespaceTemplates': ['/facts/{actorId}/']
            }
        }
    ]
)
memory_id = response['memory']['id']

# Poll until the memory store becomes ACTIVE
import time
while True:
    status_resp = control_client.get_memory(memoryId=memory_id)
    status = status_resp.get('memory', {}).get('status')
    if status == 'ACTIVE':
        print(f"Memory store {memory_id} is ACTIVE")
        break
    print(f"Status: {status} -- waiting...")
    time.sleep(10)
```

### Data Plane: Reading and Writing Events

Use the `bedrock-agentcore` client for data operations:

```python
data_client = boto3.client('bedrock-agentcore', region_name='us-east-1')
```

**Write events:**

```python
event_response = data_client.create_event(
    memoryId=memory_id,
    actorId="user-sarah-123",
    sessionId="session-001",
    eventTimestamp=datetime.now(),
    payload=[
        {
            'conversational': {
                'role': 'USER',
                'content': {'text': 'I need to book a flight to Tokyo.'}
            }
        },
        {
            'conversational': {
                'role': 'ASSISTANT',
                'content': {'text': 'I can help with that! When would you like to travel?'}
            }
        }
    ]
)

event_id = event_response['event']['eventId']
```

**Read events (short-term retrieval):**

```python
# List all events in a session
events = data_client.list_events(
    memoryId=memory_id,
    actorId="user-sarah-123",
    sessionId="session-001",
    maxResults=50
)

for event in events.get('events', []):
    for item in event.get('payload', []):
        conv = item.get('conversational', {})
        role = conv.get('role', '')
        text = conv.get('content', {}).get('text', '')
        print(f"[{role}] {text}")
```

**Retrieve long-term memories (semantic search):**

```python
# Semantic search for user preferences
response = data_client.retrieve_memory_records(
    memoryId=memory_id,
    namespace="/users/user-sarah-123/preferences/",
    searchCriteria={
        "searchQuery": "What are the user's travel preferences?"
    }
)

for record in response.get('memoryRecordSummaries', []):
    print(f"Memory: {record}")
```

### Using the AgentCore SDK (Higher-Level)

The `bedrock-agentcore` Python SDK provides a simpler interface:

```python
from bedrock_agentcore.memory import MemoryClient

client = MemoryClient(region_name="us-east-1")

# Create memory with strategies
memory = client.create_memory_and_wait(
    name="MyAgentMemory",
    strategies=[{
        "summaryMemoryStrategy": {
            "name": "SessionSummarizer",
            "namespaceTemplates": ["/summaries/{actorId}/{sessionId}/"]
        }
    }]
)

# Write events using a simpler messages format
client.create_event(
    memory_id=memory.get("id"),
    actor_id="User84",
    session_id="OrderSupportSession1",
    messages=[
        ("Hi, I'm having trouble with my order #12345", "USER"),
        ("I'm sorry to hear that. Let me look up your order.", "ASSISTANT"),
    ]
)

# Retrieve long-term memories
memories = client.retrieve_memories(
    memory_id=memory.get("id"),
    namespace="/summaries/User84/OrderSupportSession1/",
    query="Summarize the support issue"
)
```

---

## Bridging from LangGraph and LangChain

If you already use LangGraph or LangChain, AgentCore Memory integrates directly through two adapters in the `langgraph-checkpoint-aws` package. This section explains what they replace and what they add.

### Installation

```bash
pip install langgraph-checkpoint-aws
```

### AgentCoreMemorySaver -- Replacing LangGraph Checkpointing

**What it replaces:** LangGraph's built-in `MemorySaver` (in-memory) or `SqliteSaver` (local file).

**What it adds:**
- Durable, distributed persistence in AWS (survives container exits, crashes, scaling events).
- Built-in partitioning by `actor_id` and `thread_id`.
- No infrastructure to manage -- no SQLite files, no Redis instances, no Postgres.

```python
from langgraph_checkpoint_aws import AgentCoreMemorySaver

# Before (LangGraph native -- in-memory, lost on restart):
# from langgraph.checkpoint.memory import MemorySaver
# checkpointer = MemorySaver()

# After (AgentCore -- persistent, distributed):
checkpointer = AgentCoreMemorySaver(
    memory_id="YOUR_MEMORY_ID",
    region_name="us-west-2"
)

# Use it exactly where you used MemorySaver:
graph = create_react_agent(
    model=llm,
    tools=tools,
    checkpointer=checkpointer
)
```

### AgentCoreMemoryStore -- Replacing LangChain ConversationBufferMemory

**What it replaces:** LangChain's `ConversationBufferMemory`, `ConversationSummaryMemory`, `VectorStoreRetrieverMemory`, and similar classes.

**What it adds:**
- **Automatic background extraction** of summaries, preferences, and facts (you do not write summarization prompts).
- **Semantic retrieval** across sessions -- query by meaning, not just by key.
- **Cross-session persistence** -- memories survive across completely separate conversations.
- **Shared across agents** -- multiple agents can read and write to the same store.

```python
from langgraph_checkpoint_aws import AgentCoreMemoryStore

# Before (LangChain native -- manual, single-session):
# from langchain.memory import ConversationBufferMemory
# memory = ConversationBufferMemory()

# After (AgentCore -- automatic extraction, cross-session):
store = AgentCoreMemoryStore(
    memory_id="YOUR_MEMORY_ID",
    region_name="us-west-2"
)
```

### Putting It Together: Full LangGraph Agent with AgentCore Memory

```python
from langchain.chat_models import init_chat_model
from langgraph.prebuilt import create_react_agent
from langgraph_checkpoint_aws import AgentCoreMemorySaver, AgentCoreMemoryStore
from langchain_core.messages import HumanMessage
import uuid

REGION = "us-west-2"
MEMORY_ID = "YOUR_MEMORY_ID"
MODEL_ID = "us.anthropic.claude-3-7-sonnet-20250219-v1:0"

# Initialize LLM
llm = init_chat_model(
    MODEL_ID,
    model_provider="bedrock_converse",
    region_name=REGION
)

# Initialize memory components
checkpointer = AgentCoreMemorySaver(MEMORY_ID, region_name=REGION)
store = AgentCoreMemoryStore(MEMORY_ID, region_name=REGION)


def pre_model_hook(state, config, *, store):
    """Save the latest user message to the long-term memory store."""
    actor_id = config["configurable"]["actor_id"]
    thread_id = config["configurable"]["thread_id"]
    namespace = (actor_id, thread_id)

    messages = state.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            store.put(namespace, str(uuid.uuid4()), {"message": msg})
            break

    return {"llm_input_messages": messages}


# Build the agent
graph = create_react_agent(
    model=llm,
    tools=[],                          # Add your tools here
    checkpointer=checkpointer,         # Short-term (checkpoint) persistence
    store=store,                        # Long-term memory store
    pre_model_hook=pre_model_hook,      # Save messages before LLM call
)

# Invoke -- same session (short-term memory kicks in)
config = {
    "configurable": {
        "thread_id": "session-1",       # Maps to AgentCore sessionId
        "actor_id": "react-agent-1",    # Maps to AgentCore actorId
    }
}

response = graph.invoke(
    {"messages": [("human", "I like sushi with tuna. Seafood is great.")]},
    config=config
)

# Second turn in same session -- agent remembers the first turn
response = graph.invoke(
    {"messages": [("human", "What did I just say?")]},
    config=config
)

# New session -- long-term memory provides cross-session continuity
config_new = {
    "configurable": {
        "thread_id": "session-2",       # Different session
        "actor_id": "react-agent-1",    # Same actor
    }
}

response = graph.invoke(
    {"messages": [("human", "What should I cook tonight?")]},
    config=config_new
)
# Agent retrieves long-term memories about food preferences from session-1
```

### Comparison Table

| Capability | LangGraph MemorySaver | LangChain ConversationBufferMemory | AgentCore Memory |
|---|---|---|---|
| Short-term (within session) | In-memory checkpoints | Buffer in memory | Server-side events via `CreateEvent` |
| Survives restart | No (unless SqliteSaver) | No | Yes (fully managed) |
| Cross-session persistence | No | No | Yes (long-term strategies) |
| Automatic summarization | No | Only with `ConversationSummaryMemory` + your prompt | Yes (built-in `summaryMemoryStrategy`) |
| Preference extraction | No | No | Yes (built-in `userPreferenceMemoryStrategy`) |
| Semantic retrieval | No | Only with `VectorStoreRetrieverMemory` + your vector DB | Yes (built-in `RetrieveMemoryRecords`) |
| Multi-agent sharing | No | No | Yes (shared memory store + namespaces) |
| Branching | LangGraph supports branching in graph structure | No | Yes (`branch` parameter on events) |
| Infrastructure to manage | None (in-memory) or SQLite/Postgres | None or vector DB | None (fully managed) |

---

## Best Practices

### 1. Design Your Namespace Schema Up Front

Namespace templates determine how long-term memories are organized. Plan them before writing code:

```
/summaries/{actorId}/{sessionId}/    # Per-session summaries
/users/{actorId}/preferences/        # User preferences (shared across sessions)
/facts/{actorId}/                    # Extracted facts
/episodes/{actorId}/                 # Episodic memory (agent learnings)
```

### 2. Use Meaningful Actor IDs

The `actorId` is the primary partitioning key. Use identifiers that are stable across sessions:

- **Good:** `user-sarah-123`, `agent-support-v2`, `team-backend-lead`
- **Bad:** `session-temp-xyz`, `anonymous`, randomly generated UUIDs per session

### 3. Attach Metadata to Events

Metadata enables efficient filtering without semantic search. Tag events with structured information:

```python
metadata={
    'topic': {'stringValue': 'billing'},
    'priority': {'stringValue': 'high'},
    'orderId': {'stringValue': 'ORD-789'}
}
```

### 4. Set Appropriate Event Expiry

Use `eventExpiryDuration` to auto-clean raw events. Long-term memories (summaries, preferences) persist independently, so you can safely expire raw conversation events after 30-90 days.

### 5. Wait for Long-Term Extraction

Long-term memory extraction is **asynchronous**. After a `CreateEvent` call, extraction happens in the background (typically 30-60 seconds). Do not query long-term memories immediately after writing events in the same request. Instead:

- In real-time conversations, long-term memory from *previous* sessions is what you query.
- For testing, add a wait (e.g., `time.sleep(60)`) before retrieving extracted memories.

### 6. Scope Semantic Searches with Namespaces

Always pass a namespace when calling `RetrieveMemoryRecords`. Searching a narrow namespace (e.g., `/users/user-sarah-123/preferences/`) is faster and more relevant than searching the entire store.

### 7. Use Branching for Exploratory Workflows

When your agent explores multiple approaches in parallel, use the `branch` parameter rather than creating separate sessions. This preserves the shared context before the divergence point.

### 8. Leverage the AgentCore SDK for Simpler Code

The `bedrock-agentcore` SDK (`MemoryClient`) provides a higher-level interface than raw `boto3`. Use it when you want cleaner code:

```python
# boto3 (lower-level)
data_client.create_event(memoryId=..., actorId=..., sessionId=..., payload=[...])

# AgentCore SDK (higher-level)
client.create_event(memory_id=..., actor_id=..., session_id=..., messages=[...])
```

### 9. Use IAM Least-Privilege Permissions

Grant only the permissions your agent needs:

| Permission | When needed |
|---|---|
| `bedrock-agentcore:CreateEvent` | Writing conversation events |
| `bedrock-agentcore:ListEvents` | Reading short-term conversation history |
| `bedrock-agentcore:RetrieveMemories` / `RetrieveMemoryRecords` | Querying long-term memory |
| `bedrock-agentcore-control:CreateMemory` | Creating memory stores (typically admin only) |

### 10. Test Memory in Isolation

Write unit tests that exercise memory operations independently from the LLM. Verify that events are stored, extracted, and retrieved correctly before integrating with your full agent pipeline.

---

## Key Resources

| Resource | Link |
|---|---|
| Official Memory Documentation | [docs.aws.amazon.com/.../memory.html](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html) |
| Memory Types Reference | [docs.aws.amazon.com/.../memory-types.html](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-types.html) |
| LangGraph Integration Guide | [docs.aws.amazon.com/.../memory-integrate-lang.html](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-integrate-lang.html) |
| AgentCore Python SDK | [github.com/aws/bedrock-agentcore-sdk-python](https://github.com/aws/bedrock-agentcore-sdk-python) |
| LangGraph Checkpoint AWS (PyPI) | [pypi.org/project/langgraph-checkpoint-aws](https://pypi.org/project/langgraph-checkpoint-aws/) |
| LangChain AWS GitHub | [github.com/langchain-ai/langchain-aws](https://github.com/langchain-ai/langchain-aws) |
| boto3 bedrock-agentcore | [boto3 reference](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/bedrock-agentcore.html) |
| boto3 bedrock-agentcore-control | [boto3 reference](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/bedrock-agentcore-control.html) |
| CreateEvent API Reference | [docs.aws.amazon.com/.../API_CreateEvent.html](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_CreateEvent.html) |

---

**Next module:** [06 - Gateway & Tool Connectivity](../06_gateway/)
