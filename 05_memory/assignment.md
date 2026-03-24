# Module 05: Memory -- Hands-On Assignment

## Build an Agent That Remembers User Preferences Across Sessions

**Estimated time:** 45-60 minutes

---

## Objective

Build a meal-planning agent that collects food preferences during one session and uses those preferences to make personalized recommendations in a later session -- without the user repeating any information.

By the end of this assignment, you will have:

1. Created an AgentCore memory store with long-term extraction strategies.
2. Captured user preferences through natural multi-turn conversation.
3. Retrieved those preferences in a completely separate session via semantic search.
4. (Bonus) Integrated the memory with a LangGraph agent.

---

## Prerequisites

- AWS account with Bedrock AgentCore access enabled.
- AWS credentials configured (`aws configure` or environment variables).
- Python 3.10+ with the following packages:

```bash
pip install boto3 bedrock-agentcore
# For the bonus task:
pip install langgraph-checkpoint-aws langchain-aws langchain
```

---

## Part 1: Create the Memory Store (10 min)

Write a Python script (`assignment_memory.py`) that creates a memory store with the following configuration:

| Setting | Value |
|---|---|
| Name | `MealPlannerMemory` |
| Description | `Memory for a meal planning assistant` |
| Event expiry | 60 days |
| Strategy 1 | `userPreferenceMemoryStrategy` with namespace `/users/{actorId}/preferences/` |
| Strategy 2 | `summaryMemoryStrategy` with namespace `/summaries/{actorId}/{sessionId}/` |

**Checkpoint:** Your script should print the memory store ID and confirm the status is `ACTIVE`.

---

## Part 2: Session 1 -- Collect Preferences (15 min)

In the same script, simulate a first conversation where the user shares the following preferences naturally (spread across at least 3 conversation turns):

- **Favorite cuisines:** Italian and Japanese
- **Dietary restriction:** Vegetarian
- **Cooking skill:** Intermediate
- **Time constraint:** Prefers meals under 45 minutes
- **Household size:** Cooks for a family of 4
- **Dislikes:** Mushrooms and eggplant
- **Shopping day:** Sundays at a local farmers market

Use the `create_event` API to record each turn. Attach at least one metadata tag per event.

**Checkpoint:** Print each event ID as it is created.

---

## Part 3: Retrieve Preferences in a New Session (15 min)

After waiting for extraction (use `time.sleep(65)` in your script), simulate Session 2 with a **different `sessionId`** but the **same `actorId`**.

Write retrieval queries for each of the following and print the results:

1. "What are the user's favorite types of food?"
2. "Does the user have any dietary restrictions?"
3. "How many people does the user typically cook for?"
4. "What ingredients does the user dislike?"
5. "What is the summary of the previous meal planning conversation?"

For query 5, use the summary namespace instead of the preferences namespace.

**Checkpoint:** Each query should return at least one relevant memory record. Print the records clearly.

---

## Part 4: Use Preferences to Generate a Recommendation (5 min)

Based on the retrieved preferences, write a function that constructs a prompt incorporating the known preferences. The function should:

1. Retrieve preferences from memory.
2. Format them into a system message (e.g., "The user is vegetarian, dislikes mushrooms and eggplant, cooks for 4, prefers Italian and Japanese cuisine...").
3. Print the constructed prompt.

You do not need to call an LLM for this part -- just demonstrate that you can build a preference-aware prompt from memory.

**Checkpoint:** The printed prompt should include all key preferences retrieved from memory.

---

## Bonus: LangGraph Integration (15 min)

If you have time, extend your solution to use the LangGraph integration:

1. Initialize `AgentCoreMemorySaver` and `AgentCoreMemoryStore` using the memory store you created.
2. Build a `create_react_agent` with both components.
3. Write a `pre_model_hook` that saves user messages to the store.
4. Invoke the agent in Session 1 with a food preference message.
5. Invoke the agent in Session 2 (different `thread_id`, same `actor_id`) with a request for dinner ideas.

```python
from langgraph_checkpoint_aws import AgentCoreMemorySaver, AgentCoreMemoryStore
from langgraph.prebuilt import create_react_agent
from langchain.chat_models import init_chat_model

# Your code here...
```

**Checkpoint:** The agent's response in Session 2 should reflect preferences from Session 1.

---

## Deliverables

| File | Contents |
|---|---|
| `assignment_memory.py` | Complete script covering Parts 1-4 |
| Terminal output | Copy-paste or screenshot showing: memory store creation, event IDs, retrieved preferences, and the constructed prompt |

---

## Evaluation Criteria

| Criterion | Points |
|---|---|
| Memory store created with correct strategies and namespaces | 20 |
| At least 3 conversation turns recorded with metadata | 20 |
| All 5 retrieval queries return relevant results | 30 |
| Preference-aware prompt is correctly constructed from memory | 20 |
| Code is clean, commented, and follows the patterns from the module | 10 |
| **Bonus:** LangGraph integration works end-to-end | +15 |

**Total: 100 points (+15 bonus)**

---

## Hints

- Use `create_memory_and_wait` from the `bedrock-agentcore` SDK if you want a simpler interface than polling with `boto3`.
- The `retrieve_memory_records` call requires a `namespace` and a `searchCriteria` dict with a `searchQuery` key.
- If retrieval returns empty results, increase your sleep time -- extraction can sometimes take longer than 60 seconds.
- Remember to use the same `actorId` across both sessions. The `sessionId` should be different.
- Review `code_examples/long_term_memory.py` from this module for a working reference.

---

## Common Mistakes to Avoid

1. **Using a different `actorId` in Session 2.** Preferences are partitioned by actor. If the actor changes, the namespace changes.
2. **Querying immediately after `CreateEvent`.** Long-term extraction is asynchronous. You must wait.
3. **Searching the wrong namespace.** Preferences live under `/users/{actorId}/preferences/`, summaries under `/summaries/{actorId}/{sessionId}/`.
4. **Forgetting `eventExpiryDuration`.** Without it, the create call may use a default that differs from what you expect.
