# Multi-Agent Harness

A production-oriented multi-agent enterprise assistant (**CreateHQ Assistant**) engineered with bounded execution, role-based access control, typed guardrails, human-in-the-loop approval, durable persistence, observability, and cloud deployment.

---

## 1. What I Built

1. **Supervisor + Isolated Specialists (`src/harness_demo/agent.py`, `agents.py`)**:
   - A supervisor agent orchestrates `docs_agent`, `web_agent`, and `people_agent` via `as_tool()` context isolation (only final specialist answers return to the supervisor), paired with `TodoListMiddleware` planning and optional `ModelRouterMiddleware` (`SMALL_MODEL` / `LARGE_MODEL`).
2. **Deterministic Harness Middleware (`src/harness_demo/middleware.py`)**:
   - Enforces call budgets, transient retries (`ConnectionError`, `TimeoutError`), structured tool error recovery, credit-card PII redaction, SSRF URL blocking (`is_private_url` for loopback/private/link-local IPs), email domain enforcement (`@createhq.example`), context clearing, and conversation summarization.
3. **Typed Guardrails & Human-in-the-Loop (`src/harness_demo/guardrails.py`, `decisions.py`)**:
   - Uses `BaseDecisionModel` (`RuleDecisionModel`, `ChatDecisionModel`, `OpenAIClassifier`) for fail-closed `InputGuard` (`allow` / `escalate` / `block`), `OutputGuard` leak detection, `AutoModeMiddleware` tool-risk screening, and `HumanInTheLoopMiddleware` pause/resume approval (`Command(resume=...)`) on `send_email`.
4. **MCP Tooling & Graceful Degradation (`src/harness_demo/mcp_tools.py`, `servers/directory_server.py`)**:
   - Connects to 4 MCP servers (`directory` stdio, `tavily` streamable HTTP, `time` stdio, `fetch` stdio) with a `60s` discovery timeout and `ServerStatus` isolation so an unavailable server never crashes startup.
5. **Two-Tier Persistence & Long-Term Memory (`src/harness_demo/persistence.py`, `memory.py`)**:
   - Supports SQLite (local) and PostgreSQL 17 (Docker / AWS Aurora) for thread checkpoints and per-user long-term facts, with regex credit-card redaction and a `None`-safe structured-output guard in `write_memories`.
6. **Observability, Automated Evals & Service API (`observability.py`, `evals.py`, `service/`)**:
   - In-app `Trace` middleware + Langfuse `CallbackHandler` tracing, a `pass^3` golden evaluation suite with `ToolStrategy(Verdict)` LLM-as-judge, a FastAPI SSE streaming API (`/v1/chat`, `/v1/threads`, `/v1/memories`, `/healthz`, `/readyz`), Docker Compose stack, and AWS CDK IaC (`infra/`).

---

## 2. Technical Architecture

```mermaid
flowchart TB
  U["User / Client"] -->|"HTTP :8501"| UI["Streamlit UI (app.py)"]
  U -->|"SSE / REST :8000"| API["FastAPI Service (service/api.py)"]

  UI --> SUP
  API --> SUP

  subgraph HARNESS["Supervisor Agent & Harness (agent.py, middleware.py, guardrails.py)"]
    direction TB
    IG["InputGuard (fail-closed)"] --> RT["ModelRouter / TodoList"]
    RT --> MW["Harness Middleware: Limits (8/6), Retries, PII Redaction, Policy Hook, Summarization"]
    MW --> SUP["Supervisor (create_agent)"]
    SUP --> HITL["HumanInTheLoopMiddleware (send_email approval)"]
    HITL --> OG["OutputGuard (leak check)"]
  end

  subgraph SPECS["Isolated Specialists (agents.py, run_limit=5)"]
    DOCS["docs_agent"]
    WEB["web_agent"]
    PPL["people_agent"]
  end

  SUP -->|"as_tool()"| DOCS
  SUP -->|"as_tool()"| WEB
  SUP -->|"as_tool()"| PPL

  DOCS --> LOCAL_DOCS["search_docs (RBAC: employee vs hr)"]
  WEB --> MCP_WEB["MCP: tavily, fetch"]
  PPL --> MCP_DIR["MCP: directory (stdio)"]
  SUP --> LOCAL_TOOLS["calculator, send_email, MEMORY_TOOLS, MCP: time"]

  subgraph STATE["Persistence & Observability"]
    DB[("PostgreSQL 17 / SQLite\nCheckpointer + Memory Store")]
    LLM{{"LLM Provider\nOpenRouter / Bedrock / OpenAI / Anthropic"}}
    OBS["Trace Middleware + Langfuse"]
  end

  SUP -.-> DB
  SUP -.-> LLM
  SPECS -.-> LLM
  HARNESS -.-> OBS
```

---

## 3. Tech Stack ("Using What")

| Layer | Technologies |
|---|---|
| **Agent & Orchestration** | Python 3.12, LangChain (`create_agent`), LangGraph (`SqliteSaver`, `PostgresSaver`, `Command`), Pydantic |
| **Tools & Protocols** | Model Context Protocol (`mcp`, `FastMCP`, `langchain-mcp-adapters`), Tavily MCP, `mcp-server-time`, `mcp-server-fetch` |
| **Models & Providers** | Google Gemini (`google_genai:gemini-3.5-flash-lite`), Groq (`groq:openai/gpt-oss-120b` fallback), OpenRouter (`openrouter:openrouter/free`), Anthropic, OpenAI, Amazon Bedrock (`bedrock_converse`), `FakeModel` (offline double) |
| **API & UI** | FastAPI + Uvicorn (SSE streaming, bearer auth, token-bucket rate limiter), Streamlit |
| **Storage** | PostgreSQL 17 (`psycopg`), SQLite (`langgraph-checkpoint-sqlite`), Amazon S3 (handbook source) |
| **Observability & Evals** | Langfuse SDK, custom `Trace` middleware, `pytest`, `ruff` |
| **Deployment & IaC** | Docker, Docker Compose, AWS EC2 (Ubuntu 24.04), AWS CDK (`aws-cdk-lib` for VPC, ECS Fargate, Aurora Serverless v2, Secrets Manager, CloudWatch) |

---

## 4. What It Solved — In Numbers

| Problem Solved | Technical Mechanism | Measured / Enforced Result |
|---|---|---|
| **Runaway agent loops & token spend** | `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `small_harness()`, `DECISION_MODEL=rules` | Hard caps of **`8` supervisor model calls**, **`6` supervisor tool calls**, **`5` specialist calls** per turn; `rules` cuts **`2–3` guardrail LLM calls/turn** to **`0`** |
| **Context bloat & overflow** | Specialist `as_tool()` isolation, `ContextEditingMiddleware`, `SummarizationMiddleware` | Only final answers enter supervisor context; clears old tool uses at **`20,000` tokens** (`keep=3`) and summarizes after **`30` messages** (`keep=10`) |
| **Prompt injection, PII leaks & SSRF** | `InputGuard`, `OutputGuard`, `PIIMiddleware`, `guard_tools` | **`3`** guardrail checkpoints failing closed (`GUARD_FAIL_OPEN=false`, threshold **`0.5`**); blocks internal/loopback/metadata IPs (`127.0.0.1`, `169.254.169.254`) and non-company emails |
| **Silent crashes on malformed structured output** | `write_memories` `None` guard in `src/harness_demo/memory.py` | Eliminated **`AttributeError`** crashes when free-tier models return `None` from `with_structured_output(MemoryUpdate)` |
| **Regressions & non-determinism** | `pytest`, `ruff`, `infra/tests`, `harness_demo.evals` | **`93` app/unit/integration tests passed** (`2` skipped) + **`12` AWS CDK tests passed** (**`105` total passing tests**); **`8/8` golden eval cases pass `pass^3` (`24/24` trials)**; **`0` lint errors** |
| **Zero-cost cloud deployment** | Docker Compose (`db` + `api` + `web`) on AWS Free-Tier EC2 (`t2.micro`/`t3.micro`) + `2 GB` swap + `openrouter/free` | **`$0.00/mo`** within AWS 12-month Free Tier; live endpoints verified (`Streamlit :8501` **`200 OK`**, `/healthz` **`200 OK`**, `/readyz` **`200 OK`**, `/v1/chat` SSE tool execution returning **`77`**) |

---

## 5. Quick Start (Local)

1. **Install `uv`**: https://docs.astral.sh/uv/getting-started/installation/
2. **Clone and install dependencies:**
   ```bash
   git clone https://github.com/pranshu-rajan/multi-agent-harness.git
   cd multi-agent-harness
   uv sync
   ```
3. **Configure `.env`:**
   ```bash
   cp .env.example .env
   ```
   Defaults to `MODEL=fake` (offline, free). For free live models, set `MODEL=openrouter:openrouter/free`, `OPENROUTER_API_KEY=...`, and `DECISION_MODEL=rules`.
4. **Verify & Run:**
   ```bash
   uv run python scripts/check_setup.py
   uv run streamlit run app.py
   ```
5. **Run Tests & Evals:**
   ```bash
   uv run ruff check
   uv run pytest -q
   uv run python -m harness_demo.evals
   ```

---

## 6. Docker & AWS Deployment

- **Local / Free-Tier EC2 Docker Stack (`db` + `api` + `web`):**
  ```bash
  docker compose up -d --build
  ```
- **Production AWS CDK Stack (`infra/`):**
  See [`docs/AWS.md`](docs/AWS.md) for the full VPC, ECS Fargate, Aurora Serverless v2, S3, Secrets Manager, and CloudWatch architecture.
- **Architecture & Design Docs:**
  - [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
  - [`docs/HLD.md`](docs/HLD.md)
  - [`docs/LLD.md`](docs/LLD.md)

## License

MIT
