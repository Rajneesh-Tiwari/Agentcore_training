# Module 05: Memory -- Knowledge Check

## Multiple Choice Questions

---

**Q1.** What is the primary role of short-term memory in Amazon Bedrock AgentCore?

A) Extracting user preferences from conversations automatically
B) Storing raw turn-by-turn interactions within a single session
C) Providing semantic search across past sessions
D) Summarizing conversations for future retrieval

<details>
<summary>Answer</summary>

**B)** Short-term memory captures the raw, chronological conversation events (user messages, assistant responses, tool calls) within a single session. It maintains immediate context so the agent can resolve references and continue the conversation without losing state.

</details>

---

**Q2.** How is long-term memory generated in AgentCore?

A) The developer must manually call a summarization API after each session
B) It is generated synchronously during the `CreateEvent` call
C) It is extracted asynchronously in the background after `CreateEvent` operations
D) The LLM generates it as part of its response and the developer stores it

<details>
<summary>Answer</summary>

**C)** Long-term memory extraction happens asynchronously in the background after you write events with `CreateEvent`. AgentCore automatically runs the configured memory strategies (summary, user preference, semantic) to extract structured insights. This typically takes 30-60 seconds.

</details>

---

**Q3.** Which of the following are valid memory strategies when creating a memory store? (Select all that apply)

A) `summaryMemoryStrategy`
B) `userPreferenceMemoryStrategy`
C) `episodicMemoryStrategy`
D) `semanticMemoryStrategy`

<details>
<summary>Answer</summary>

**A, B, D.** The three built-in strategies are `summaryMemoryStrategy` (extracts session summaries), `userPreferenceMemoryStrategy` (extracts user likes/dislikes/preferences), and `semanticMemoryStrategy` (extracts key facts and knowledge). There is no built-in `episodicMemoryStrategy` -- episodic memory is implemented using the semantic strategy with structured episode payloads.

</details>

---

**Q4.** What does the `actorId` parameter control in AgentCore Memory?

A) It selects which LLM model to use for memory extraction
B) It serves as the primary partitioning key -- isolating memories per entity
C) It determines the memory store's AWS region
D) It sets the expiration time for events

<details>
<summary>Answer</summary>

**B)** The `actorId` is the primary partitioning key for memory. All events, sessions, and long-term memory records are organized under the actor. Namespace templates use `{actorId}` to ensure one user's preferences never leak into another user's namespace.

</details>

---

**Q5.** In the LangGraph integration, what does `AgentCoreMemorySaver` replace?

A) LangChain's `ConversationBufferMemory`
B) LangGraph's built-in `MemorySaver` (in-memory checkpointing)
C) LangChain's `VectorStoreRetrieverMemory`
D) LangGraph's `StateGraph` class

<details>
<summary>Answer</summary>

**B)** `AgentCoreMemorySaver` is a drop-in replacement for LangGraph's native `MemorySaver` or `SqliteSaver`. It persists checkpoint state (messages, graph execution state, metadata) in AgentCore's managed service, making it durable across container restarts and scaling events.

</details>

---

**Q6.** What is the purpose of the `branch` parameter on the `CreateEvent` API?

A) It creates a new memory store with different strategies
B) It organizes events into parallel conversation threads that diverge from a common point
C) It moves events from short-term to long-term memory
D) It duplicates an event across multiple actor IDs

<details>
<summary>Answer</summary>

**B)** The `branch` parameter supports parallel conversation branches within a session. Each branch has a `name` and a `rootEventId` (the event where the branch diverges). This is useful for exploratory agents that try multiple approaches simultaneously or for what-if analysis.

</details>

---

**Q7.** Which API operation performs semantic search against long-term memory records?

A) `ListEvents`
B) `GetMemoryRecord`
C) `RetrieveMemoryRecords`
D) `SearchMemory`

<details>
<summary>Answer</summary>

**C)** `RetrieveMemoryRecords` performs semantic search. You pass a `namespace` and a `searchQuery` in natural language, and it returns relevant memory records ranked by semantic similarity. `ListEvents` retrieves raw short-term events. `GetMemoryRecord` fetches a specific record by ID.

</details>

---

## Short Answer Questions

---

**Q8.** Explain the difference between `bedrock-agentcore-control` and `bedrock-agentcore` clients in boto3. When would you use each?

<details>
<summary>Answer</summary>

The **`bedrock-agentcore-control`** client handles **control plane** (lifecycle) operations: creating, updating, deleting, and listing memory stores. It is typically used during setup or by administrators.

The **`bedrock-agentcore`** client handles **data plane** operations: creating events, listing events, listing sessions, and retrieving memory records. It is used at runtime by the agent during conversations.

**Example:** You use `bedrock-agentcore-control` once to call `create_memory(...)`, then use `bedrock-agentcore` repeatedly to call `create_event(...)` and `retrieve_memory_records(...)` during every conversation.

</details>

---

**Q9.** A travel booking agent serves thousands of users. Each user has preferences (seat type, airline, meal choice) that should persist across sessions. Describe how you would design the memory namespace schema and explain which memory strategy or strategies you would configure.

<details>
<summary>Answer</summary>

**Namespace schema:**
- `/users/{actorId}/preferences/` -- Stores extracted travel preferences per user (seat type, airline, meal choice). The `{actorId}` template variable ensures each user's preferences are isolated.
- `/summaries/{actorId}/{sessionId}/` -- Stores session summaries so the agent can quickly recall what happened in a previous booking session.

**Memory strategies:**
1. `userPreferenceMemoryStrategy` with namespace `/users/{actorId}/preferences/` -- This automatically extracts stated preferences ("I always want an aisle seat", "I prefer Delta") from conversations.
2. `summaryMemoryStrategy` with namespace `/summaries/{actorId}/{sessionId}/` -- This creates concise summaries of each booking session for quick context retrieval.

**At runtime:** When a returning user starts a new session, the agent queries `/users/{user-id}/preferences/` with a semantic search like "What are this traveler's booking preferences?" before making recommendations.

The `actorId` would be set to the user's unique identifier (e.g., `user-12345`) so memories are partitioned per user and never leak across users.

</details>

---

**Q10.** You are migrating an existing LangGraph agent that uses `MemorySaver` (in-memory) and `ConversationSummaryMemory` (LangChain) to AgentCore Memory. Describe the steps and the specific AgentCore components that replace each piece.

<details>
<summary>Answer</summary>

**Step 1: Replace `MemorySaver` with `AgentCoreMemorySaver`**

```python
# Before:
from langgraph.checkpoint.memory import MemorySaver
checkpointer = MemorySaver()

# After:
from langgraph_checkpoint_aws import AgentCoreMemorySaver
checkpointer = AgentCoreMemorySaver(memory_id="YOUR_MEMORY_ID", region_name="us-west-2")
```

This gives you durable, distributed short-term memory that survives container restarts.

**Step 2: Replace `ConversationSummaryMemory` with `AgentCoreMemoryStore`**

```python
# Before:
from langchain.memory import ConversationSummaryMemory
memory = ConversationSummaryMemory(llm=my_llm)

# After:
from langgraph_checkpoint_aws import AgentCoreMemoryStore
store = AgentCoreMemoryStore(memory_id="YOUR_MEMORY_ID", region_name="us-west-2")
```

This replaces your manual summarization prompt with AgentCore's built-in `summaryMemoryStrategy`, which runs automatically in the background. You also gain `userPreferenceMemoryStrategy` and `semanticMemoryStrategy` for free.

**Step 3: Create the memory store with strategies** (one-time setup using `bedrock-agentcore-control`).

**Step 4: Update `create_react_agent` to use both components:**

```python
graph = create_react_agent(
    model=llm,
    tools=tools,
    checkpointer=checkpointer,  # Short-term (replaces MemorySaver)
    store=store,                 # Long-term (replaces ConversationSummaryMemory)
)
```

**Step 5: Update invocation config** to include `actor_id` and `thread_id` in `configurable`.

The key benefit: you no longer manage summarization prompts, vector databases, or checkpoint storage infrastructure. AgentCore handles all of it as a managed service.

</details>
