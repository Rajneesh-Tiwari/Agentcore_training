# Module 12 -- Multi-Agent Communication: Quiz

> 10 questions: 7 multiple-choice (MCQ) + 3 short answer.
> Answers are at the bottom. Try to answer without peeking first.

---

## Multiple Choice

### Q1. Which port must an A2A agent listen on when deployed to AgentCore Runtime?

A) 8000
B) 8080
C) 9000
D) 443

---

### Q2. Where does an A2A agent expose its Agent Card for discovery?

A) `/agent-card.json`
B) `/.well-known/agent-card.json`
C) `/a2a/discovery`
D) `/mcp/agent-card`

---

### Q3. In the A2A task lifecycle, which state indicates the agent needs additional information from the client before proceeding?

A) `working`
B) `waiting`
C) `input-required`
D) `pending`

---

### Q4. What transport does an MCP server agent use by default on AgentCore?

A) WebSocket
B) gRPC
C) streamable-http
D) raw TCP

---

### Q5. An orchestrator agent needs to delegate an open-ended analysis task that may require multi-turn clarification. Which protocol is the best fit?

A) HTTP -- because it is the simplest
B) MCP -- because it supports tools/list
C) A2A -- because it supports task lifecycle and input-required state
D) gRPC -- because it supports bidirectional streaming

---

### Q6. Which of the following is NOT a capability that an MCP server can expose?

A) Tools
B) Resources
C) Prompts
D) Agent Cards

---

### Q7. In a hub-and-spoke orchestration pattern, what is the main disadvantage?

A) Specialist agents cannot be updated independently
B) The orchestrator is a bottleneck and single point of failure
C) Agents must all use the same framework
D) Only two specialist agents can be connected at a time

---

## Short Answer

### Q8. Explain the fundamental difference between calling an agent via MCP versus A2A. When would you choose one over the other?

*(3-5 sentences)*

---

### Q9. A company has three teams that each maintain their own agent: Team A uses LangGraph, Team B uses CrewAI, and Team C uses Strands Agents. How does AgentCore enable these agents to collaborate despite using different frameworks?

*(3-5 sentences)*

---

### Q10. Describe the three main orchestration patterns (hub-and-spoke, peer-to-peer, pipeline) and give one real-world scenario where each would be the best fit.

*(5-8 sentences)*

---

## Answers

### MCQ Answers

| Question | Answer | Explanation |
|----------|--------|-------------|
| Q1 | **C) 9000** | A2A agents run on port 9000 in AgentCore Runtime. MCP uses 8000, HTTP uses 8080. |
| Q2 | **B) `/.well-known/agent-card.json`** | This is the standard A2A protocol location for Agent Cards, following the well-known URI convention. |
| Q3 | **C) `input-required`** | The A2A task lifecycle states are: submitted, working, input-required, completed, and failed. `input-required` signals the agent needs more information. |
| Q4 | **C) streamable-http** | MCP servers on AgentCore use the streamable-http transport, running on port 8000 at the `/mcp` path. |
| Q5 | **C) A2A** | A2A supports the full task lifecycle including the `input-required` state for multi-turn clarification, making it ideal for open-ended tasks that need agent reasoning. |
| Q6 | **D) Agent Cards** | MCP servers expose tools, resources, and prompts. Agent Cards are an A2A concept, not MCP. |
| Q7 | **B) The orchestrator is a bottleneck and single point of failure** | All communication flows through the hub, making it both a performance bottleneck and a reliability risk. |

### Short Answer Guidance

**Q8**: MCP treats the callee as a "vending machine" -- the caller selects a specific tool, provides exact parameters, and gets a deterministic result. A2A treats the callee as a "colleague" -- the caller describes a goal, and the agent reasons about how to accomplish it, potentially asking clarifying questions via `input-required`. Choose MCP when you have well-defined, discrete capabilities with clear inputs/outputs. Choose A2A when the callee needs to reason, adapt its approach, or engage in multi-turn dialogue.

**Q9**: AgentCore provides protocol-level standardization through A2A and MCP that works independently of the agent framework. Each team deploys their agent as an independent AgentCore Runtime with its own container. Team A's LangGraph agent, Team B's CrewAI agent, and Team C's Strands agent all expose their capabilities via A2A Agent Cards or MCP tool listings. An orchestrator (built with any framework) can discover and communicate with all three agents through these standardized protocols, without any framework needing to know about the others.

**Q10**: **Hub-and-spoke**: A central orchestrator delegates to specialists. Best for a customer support system where a triage agent routes requests to billing, technical, and account specialist agents. **Peer-to-peer**: Agents communicate directly with each other without a central coordinator. Best for a supply chain system where a procurement agent negotiates directly with multiple supplier agents. **Pipeline**: Agents are chained sequentially where each agent's output feeds the next. Best for a document processing workflow: intake agent validates the document, extraction agent pulls structured data, quality agent reviews the output, and filing agent stores the result.
