# Google ADK — Enterprise AI Agent Architecture

**Version 1.0 | December 5, 2026 | Training and interview reference**

This repository explores Google Agent Development Kit (ADK) through practical Python exercises and enterprise architecture patterns. The objective is to understand component relationships, deterministic and hybrid orchestration, governance, evaluation and production deployment—not to memorize every API.

> Baseline: Google ADK 2.15.1, Python 3.13.2, Poetry, macOS, Antigravity IDE. Examples reflect our training environment. Tested exercises are identified below; conceptual examples and version-sensitive APIs require local verification.

## Contents

1. [Environment](#1-environment)
2. [ADK architecture](#2-adk-architecture)
3. [Agents and workflows](#3-agents-and-workflows)
4. [Runner and events](#4-runner-and-events)
5. [Session and context](#5-session-and-context)
6. [Memory](#6-memory)
7. [Callbacks and plugins](#7-callbacks-and-plugins)
8. [Streaming](#8-streaming)
9. [Human-in-the-loop](#9-human-in-the-loop)
10. [Evaluation](#10-evaluation)
11. [Observability](#11-observability)
12. [Production architecture](#12-production-architecture)
13. [ADK versus LangGraph](#13-adk-versus-langgraph)
14. [Practical exercises](#14-practical-exercises)
15. [Interview preparation](#15-interview-preparation)

## 1. Environment

```bash
cd ~/google-adk-interview
poetry install
poetry run python --version
poetry show google-adk
poetry run adk web --port 8000
```

The existing project uses Gemini through `gemini-flash-latest`. Local environment files in `support_agent/` and `hybrid_support/` contain configuration such as:

```dotenv
GOOGLE_GENAI_USE_ENTERPRISE=FALSE
GOOGLE_API_KEY=<your-key>
```

Never commit API keys, `.env` files, or local session databases. Keep dependencies pinned and commit `poetry.lock`. Example ignore patterns:

```gitignore
.env
.env.*
!.env.example
.adk/
__pycache__/
*.pyc
.venv/
```

## 2. ADK architecture

The **Runner is the central execution coordinator**. The Agent defines behavior; the Workflow defines orchestration; the Runner executes the configured root component using runtime services.

```mermaid
flowchart TD
    UI[Application: Web UI / FastAPI / CLI]
    R[Runner]
    RC[RunConfig]
    SS[Session Service]
    S[Session: history and state]
    MS[Memory Service]
    P[Plugins]
    W[Root Agent or Workflow]
    A[LlmAgent / function nodes]
    C[Context]
    CB[Callbacks]
    L[LLM]
    T[Tools]
    E[Execution events]
    UI -->|User message and IDs| R
    RC --> R
    R <-->|Read and persist| SS
    SS --> S
    R --- MS
    P -.->|Centralized interception| R
    R --> W
    W --> A
    A --> L
    A --> T
    C -.->|Runtime access| A
    C -.-> T
    CB -.->|Interception| A
    CB -.-> T
    A --> E
    E --> R
    R -->|Stream events| UI
```

This is a conceptual relationship diagram, not an exact class hierarchy or internal call sequence. Memory is accessed when needed, not automatically on every request.

### Ten components in five functional groups

| Group | Component | Responsibility |
|---|---|---|
| Execution management | Runner | Coordinates execution and exposes events |
| Execution management | RunConfig | Configures invocation behavior, including streaming |
| Business execution | Agent | Defines model behavior, instructions and tools |
| Business execution | Workflow | Defines execution flow and routing |
| Information management | Session | Holds conversation history and state |
| Information management | Memory Service | Supports retrieval across conversations |
| Runtime communication | Event | Carries execution content, actions and metadata |
| Runtime communication | Context | Provides runtime access to state and services |
| Governance | Callback | Intercepts supported agent operations |
| Governance | Plugin | Centralizes supported interception across a Runner |

### Three essential distinctions

- **Agent versus Runner:** behavior versus execution management.
- **Event versus Context:** information emitted by execution versus information available during execution.
- **Callback versus Plugin:** agent-level interception versus centralized runtime interception. Neither replaces authorization in backend services.

## 3. Agents and workflows

### LLM-driven agent

```python
from google.adk.agents import LlmAgent

agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="You are a helpful customer support agent.",
)
```

An LlmAgent can use an LLM to interpret requests and select tools. LLM-driven delegation is flexible but does not guarantee business-policy compliance.

### Deterministic workflow

Use Python nodes and explicit routing for eligibility, authorization, transaction decisions and other business rules. In the tested support workflow, order lookup produces a typed `OrderResult`, eligibility checks a 30-day rule, and routing selects an eligible or ineligible branch.

```python
from google.adk import Event, Workflow
from google.adk.events.event_actions import EventActions

# Fragment: assumes the named functions and OrderResult are defined.
def check_eligibility(node_input: OrderResult):
    node_input.eligible = (
        node_input.found and node_input.days_since_delivery <= 30
    )
    route = "eligible" if node_input.eligible else "ineligible"
    return Event(actions=EventActions(route=route), output=node_input)

root_agent = Workflow(
    name="support_workflow",
    edges=[
        ("START", lookup_order, check_eligibility),
        (check_eligibility, {
            "eligible": replacement_path,
            "ineligible": rejection_path,
        }),
    ],
)
```

The eligibility expression assumes delivery age is present for found orders. Production code must validate all required data and authorization.

### Hybrid architecture (tested routing)

```mermaid
flowchart TD
    U[Customer request] --> I[LLM intent extraction]
    I --> V[Python validation and routing]
    V -->|refund| F[Refund path]
    V -->|replacement| R[Replacement path]
    V -->|general_support| G[General support path]
    V -->|missing_order| M[Request order ID]
```

```python
from typing import Literal
from pydantic import BaseModel
from google.adk.agents import LlmAgent
from google.adk import Event
from google.adk.events.event_actions import EventActions

class CustomerIntent(BaseModel):
    intent: Literal["refund", "replacement", "general_support"]
    order_id: str | None = None

intent_agent = LlmAgent(
    name="intent_agent",
    model="gemini-flash-latest",
    instruction="Extract intent and order ID. Never invent an order ID.",
    output_schema=CustomerIntent,
)

def validate_and_route(node_input: CustomerIntent):
    if node_input.intent in ("refund", "replacement") and not node_input.order_id:
        route = "missing_order"
    else:
        route = node_input.intent
    return Event(actions=EventActions(route=route), output=node_input)
```

Local testing confirmed that a typed Pydantic object reached the Python node and all four routing paths executed. The destination nodes were placeholders, not real refund or replacement services. Structured output validates shape, not factual correctness.

Production target: intent extraction → validation → authoritative order lookup → eligibility and authorization → action or approval → response generation.

### Parallel execution (conceptual)

Fan out independent operations, then join validated outputs. Parallel latency is approximately the slowest branch plus orchestration overhead, rather than the sum of branch latencies. Define timeout, partial-failure, cancellation and join policies. Avoid conflicting shared-state writes. Exact ADK parallel workflow syntax remains to be tested locally.

## 4. Runner and events

```python
import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv("hybrid_support/.env")
APP_NAME = "support_app"
USER_ID = "customer_001"
SESSION_ID = "session_001"

async def main():
    agent = LlmAgent(name="support_agent", model="gemini-flash-latest",
                     instruction="You are a helpful support agent.")
    service = InMemorySessionService()
    await service.create_session(app_name=APP_NAME, user_id=USER_ID,
                                 session_id=SESSION_ID)
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=service)
    message = types.Content(role="user", parts=[types.Part(text="My name is Peter.")])
    async for event in runner.run_async(user_id=USER_ID, session_id=SESSION_ID,
                                        new_message=message):
        if event.is_final_response() and event.content:
            for part in event.content.parts or []:
                if part.text and not part.thought:
                    print(part.text)

if __name__ == "__main__":
    asyncio.run(main())
```

The application creates a `Content` object, not a user Event. The Runner records the user message in the session and coordinates agent execution. The agent constructs the model request using applicable conversation history and instructions. `run_async()` is an asynchronous generator; `async for` receives events as execution progresses. No manual event registration is required.

| Event field or method | Purpose |
|---|---|
| `author` | Originating agent or user |
| `content` | Conversation content |
| `output` | Workflow node output |
| `actions.route` | Routing decision |
| `actions.state_delta` | State changes |
| `node_info` | Workflow node metadata |
| `partial` | Partial streaming indicator |
| `get_function_calls()` | Tool requests |
| `get_function_responses()` | Tool results |
| `is_final_response()` | Identifies a final-response event |

Local inspection confirmed that `Event` inherits `LlmResponse`, and routing is specified through `EventActions(route=...)`, not `Event(route=...)`. `Event.create()` is inherited from `LlmResponse` and is not a general workflow event factory. A final response event does not necessarily mean all invocation cleanup has finished.

## 5. Session and context

A session is identified by `(app_name, user_id, session_id)`. The Runner is configured with the app namespace, which is why `run_async()` only needs user and session IDs. Namespace separation alone is not an authorization boundary.

| State key | Scope |
|---|---|
| `customer_name` | Current session |
| `user:language` | User across sessions in the application |
| `app:setting` | Application-wide |
| `temp:working_value` | Current invocation |

Conversation history and explicit state are different. Our four-turn experiment remembered Peter and a laptop from history while `session.state` remained `{}`; eight user/model events were stored.

Context gives tools and callbacks access to runtime information:

```python
from google.adk.tools import ToolContext

def save_customer_name(name: str, tool_context: ToolContext) -> dict:
    tool_context.state["customer_name"] = name
    return {"status": "success", "customer_name": name}
```

The LLM supplies business arguments such as `name`; ADK supplies the context. State updates are tracked through runtime state deltas. The dedicated state-delta exercise is awaiting local verification.

Session service choices: `InMemorySessionService` for development; database-backed or managed session services for production. In-memory storage does not survive process restarts. Use shared persistence and appropriate concurrency control for multiple replicas.

## 6. Memory

Session history serves the current conversation; Memory Service supports retrieval across conversations. Neither is a substitute for authoritative business records.

```python
from google.adk.memory import InMemoryMemoryService
from google.adk.tools import load_memory

memory_service = InMemoryMemoryService()
# Configure Runner with memory_service=memory_service.
# Configure LlmAgent with tools=[load_memory].
# After retrieving a completed session:
await memory_service.add_session_to_memory(session)
```

Our local experiment stored session 001, then asked about a laptop in session 002. The agent called `load_memory` with query `laptop purchase` and correctly answered Dell laptop.

Production options include managed Vertex AI Memory Bank and custom persistent memory services. Verify current API, permissions, region, retention and deletion requirements before deployment. Memory extraction and retrieval are not guaranteed to reproduce all original conversation details. Define retention based on business and privacy needs, not arbitrary defaults.

## 7. Callbacks and plugins

| Callback | Purpose |
|---|---|
| Before / after agent | Invocation-level controls and logging |
| Before / after model | Model request and response inspection |
| Before / after tool | Tool argument validation, authorization and result inspection |

Our agent/model callback experiment confirmed this order: before agent → before model → after model → final response → after agent. Model and tool hooks may repeat during a single invocation.

### Tool policy example (awaiting execution)

```python
import math
from google.adk.tools import BaseTool, ToolContext

def before_tool(tool: BaseTool, args: dict, tool_context: ToolContext) -> dict | None:
    if tool.name == "issue_refund":
        amount = args.get("amount")
        if (isinstance(amount, bool) or not isinstance(amount, (int, float))
                or not math.isfinite(amount) or amount <= 0):
            return {"status": "rejected", "reason": "Invalid amount"}
        if amount > 100:
            return {"status": "approval_required", "reason": "Exceeds $100 limit"}
    return None
```

`None` permits normal execution; a returned dictionary substitutes a result and skips the tool. Register using `before_tool_callback=before_tool` on the LlmAgent. This illustrative fragment adds stricter amount checks than the original lab; it has not been executed locally. The $100 threshold is a simulated policy, not a real approval system. Production money amounts should use decimal or integer minor units, and the service must independently enforce authorization, eligibility, cumulative limits and idempotency.

### Plugins (next lesson)

Register shared controls at the Runner level to avoid duplicating policy logic across dozens of agents. Typical use cases include auditing, telemetry, tool authorization and sensitive-data handling. Exact plugin implementation and callback signatures remain to be tested in ADK 2.15.1. Plugins cover supported hooks in configured runtimes, not every external service or arbitrary function call.

## 8. Streaming

`runner.run_async()` exposes execution events. LLM text streaming is a separate option:

```python
from google.adk.agents.run_config import RunConfig, StreamingMode
run_config = RunConfig(streaming_mode=StreamingMode.SSE)
# Pass run_config=run_config to runner.run_async().
```

### Actual local results — Lesson 12.6.1

| Metric | NONE | SSE |
|---|---:|---:|
| Total output events | 1 | 13 |
| Partial events | 0 | 12 |
| Partial events containing text | 0 | 11 |
| Final response events | 1 | 1 |
| Stored session events | 2 | 2 |
| Time to first visible text | 12.171 s | 7.756 s |
| Total execution time | 12.173 s | 9.745 s |

The SSE response began 4.415 seconds earlier (36.3% reduction in this run). These are two individual invocations, not a statistically reliable performance benchmark. First visible text is an application-level approximation of time to first token.

```mermaid
sequenceDiagram
    participant UI as Application
    participant R as Runner
    participant A as LlmAgent / Gemini
    participant S as Session Service
    UI->>R: User message + SSE RunConfig
    R->>S: Record user event
    R->>A: Execute request
    loop Partial events
        A-->>R: Text chunk or other partial event
        R-->>UI: Stream event
    end
    A-->>R: Complete aggregated response
    R->>S: Persist complete response
    R-->>UI: Final response event
```

In the tested SSE run, events 1–11 contained text, event 12 had no visible text, and event 13 contained the complete answer. Both modes retained only the user question and complete answer in session history. Do not print the aggregate again after displaying all partial text. Preserve opaque model metadata such as thought signatures; they are not readable reasoning traces.

## 9. Human-in-the-loop

Conceptual policy: small eligible refunds may proceed automatically; larger refunds require authorized human approval. ADK tool confirmation mechanisms and requested confirmation events support approval interactions, but the full lifecycle has not been tested in this lab.

For long-running approvals, persist the pending request, approver identity, decision, policy version, timeout and audit history. Authenticate the approver, revalidate eligibility before execution, and use an idempotency key. Consider a durable workflow engine such as Temporal when approvals span hours or days. Do not hold a server request open indefinitely.

## 10. Evaluation

Evaluate both the answer and the execution trajectory. A correct answer obtained without a mandatory order lookup is a workflow failure.

| Evaluation layer | Example |
|---|---|
| Deterministic assertions | Correct route, required tool called, forbidden action absent |
| Tool trajectory | Expected tools and arguments, ordering where required |
| Response quality | Correctness, groundedness, relevance, instruction following |
| Safety and governance | Unauthorized actions, privacy leaks, prompt injection |
| Operational quality | Latency, errors, cost and reliability |

Build golden datasets with normal, boundary, adversarial and failure cases. Use isolated sessions for independent regression tests. Combine deterministic checks with calibrated LLM judges and human reference labels. Native ADK evaluation and external frameworks such as DeepEval and RAGAS can complement each other. Exact native evaluation metric names and CLI configuration require local verification:

```bash
poetry run adk eval --help
poetry run adk eval_set --help
```

Release gates should block critical security failures even when aggregate pass rate is high. For judge calibration, measure judge–human agreement and missed failure rate (judge pass / human fail divided by all human failures), rather than relying on agreement alone.

## 11. Observability

Use structured logs for individual events, metrics for aggregate trends, and distributed traces for end-to-end execution. Correlate app, session, invocation, trace, span and tool-call identifiers. Capture routing decisions, tool failures, model latency, first visible text, token usage and policy outcomes. Redact sensitive payloads and enforce access controls.

ADK Web tracing was observed in local workflow exercises. OpenTelemetry and Google Cloud Logging, Monitoring and Trace are production integration options; the complete integration has not been implemented in this repository.

## 12. Production architecture

```mermaid
flowchart TD
    U[Client] --> G[API gateway: authentication and rate limits]
    G --> R[Stateless agent runtime replicas]
    R --> W[Hybrid workflow]
    R <--> S[(Shared session storage)]
    R <--> M[(Governed memory service)]
    W --> L[Model endpoint]
    W --> T[Authorized business services]
    T --> D[(Authoritative business database)]
    W --> H[Durable approval workflow]
    R --> O[Logs, metrics and traces]
    T --> O
    E[CI evaluation and release gates] -.-> R
```

Deployment candidates include GKE, Cloud Run and Vertex AI Agent Engine; validate supported runtime versions and operational requirements before choosing. Use least-privilege identities, secret management, tenant isolation, bounded concurrency, rate limits, timeouts, backpressure and circuit breakers. Retry transient failures only when safe. For a refund timeout, query the authoritative transaction status and reuse the same idempotency key; do not blindly issue a second refund.

Keep business logic framework-independent, pin dependencies, maintain contract tests, and use staged rollout and rollback. MCP can standardize tool integration; A2A can support inter-agent interoperability. Neither protocol replaces authorization or governance. Their hands-on integration is future work.

## 13. ADK versus LangGraph

| Responsibility | Google ADK | LangGraph |
|---|---|---|
| Orchestration | Workflow | StateGraph |
| Execution | Runner | Compiled graph runtime |
| Business unit | Agent / function node | Node |
| Routing | EventActions.route / workflow edges | Conditional edges / Command |
| Data transfer | Typed node input/output, session state | Shared graph state and reducers |
| Streaming | run_async events | astream updates/messages/custom |
| Persistence | Session Service | Checkpointer |
| Cross-session memory | Memory Service | Store |
| Runtime access | Context | Runtime / State / Config |
| Governance | Callbacks / Plugins | Middleware / explicit nodes / wrappers |
| Execution configuration | RunConfig | RunnableConfig and execution options |

These are conceptual mappings, not exact API equivalents. LangChain agent middleware does not automatically intercept arbitrary custom LangGraph StateGraph nodes. ADK provides integrated agent runtime services; LangGraph provides explicit graph and state control. Select based on requirements, ecosystem, operational maturity and team skills.

## 14. Practical exercises

Status reflects observed training results, not a fresh inspection of the local repository.

| Exercise / file | Status |
|---|---|
| `lesson1_agent_identity.py` | Identity/inheritance inspection discussed; exact results not confirmed |
| `support_agent/tools.py` | Order lookup verified; state-saving variant not confirmed |
| `support_agent/agent.py` | Deterministic eligible route verified; other routes pending |
| `lesson3_event_inspection.py` | Event constructor, inheritance and route/output inspection verified |
| `hybrid_support/agent.py` | Typed intent transfer and all four routes verified |
| `lesson12_1_runner.py` | Runner and four-turn session history verified |
| `lesson12_3_context.py` | State-delta exercise pending |
| `lesson12_4_memory.py` | Cross-session memory verified |
| `lesson12_5_callbacks.py` | Agent/model callbacks verified |
| `lesson12_6_tool_callbacks.py` | $50 allowed / $250 blocked tests pending |
| `lesson12_6_1_streaming.py` | NONE and SSE modes verified |
| Lesson 12.7 | Runner-level plugins — next |
| Lesson 12.8 | Persistent sessions — planned |
| Lessons 12.9–12.12 | HITL, parallel workflow, dynamic execution, integrated agent — planned |

Run standalone exercises from the repository root, for example:

```bash
poetry run python lesson12_1_runner.py
poetry run python lesson12_4_memory.py
poetry run python lesson12_5_callbacks.py
poetry run python lesson12_6_1_streaming.py
poetry run python lesson12_6_tool_callbacks.py
```

The hybrid routing tests used the same session; rerun with isolated sessions for independent regression coverage. No production refund transaction was performed.

## 15. Interview preparation

| Question | Key answer |
|---|---|
| What is the Runner? | Execution coordinator connecting the root agent, runtime services and event stream. |
| Why hybrid orchestration? | Use LLMs for interpretation and deterministic code for business decisions. |
| How do you govern 50 agents? | Shared Runner plugins, agent-specific controls, independent service authorization and audit. |
| How does streaming affect persistence? | Partial delivery can differ from stored history; our SSE test retained only complete conversation events. |
| How do you scale agents? | Stateless replicas, shared persistent services, bounded concurrency and idempotent actions. |
| How do you evaluate agents? | Golden datasets, deterministic assertions, tool trajectory, response quality and critical release gates. |
| How do you handle long approvals? | Durable pending state, authenticated approver, revalidation, timeout and idempotency. |
| How do you investigate high P95 latency? | Trace model, tool, queue and retrieval spans before deciding what to optimize. |
| How do you manage framework changes? | Pin versions, isolate business logic, contract-test adapters and stage upgrades. |
| ADK or LangGraph? | Choose based on orchestration needs, integrated services, ecosystem and operational requirements. |

### Architecture principle to remember

**LLMs interpret and generate. Workflows coordinate. Business services authorize and execute. Evaluation and observability establish evidence of quality.**

### References for further verification

- [Google ADK documentation](https://google.github.io/adk-docs/)
- [Google ADK Python repository](https://github.com/google/adk-python)
- [LangGraph documentation](https://docs.langchain.com/oss/python/langgraph/overview)

These are reference destinations for checking version-specific APIs, not sources independently revalidated during preparation of this README.

---

**Maintenance:** Update this living document as exercises are completed. Keep verified results separate from conceptual architecture. Next checkpoint: complete tool callback tests, then implement centralized plugins.
