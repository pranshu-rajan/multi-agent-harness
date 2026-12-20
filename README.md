# Multi-Agent Harness (CreateHQ Assistant)

**An intelligent, safe company assistant for employees and HR teams.**

Think of it as a private ChatGPT built specifically for a company: employees can ask about leave policies, expense limits, or teammates, search the live web, do exact calculations, and draft emails — while strict safety rules protect private HR data, block manipulation, and require human approval before any real-world action is taken.

---

## What It Does (In Plain English)

| What an Employee or HR Person Asks | How the Assistant Handles It |
|---|---|
| *"How many days of annual leave do I get?"* | Searches the company handbook and gives the exact policy (`24 days`) with the source document. |
| *"What are the salary bands?"* *(asked by a regular employee)* | **Blocks access** — sensitive HR documents are hidden from non-HR roles. |
| *"What are the salary bands?"* *(asked by HR)* | **Allows access** — returns the exact engineering salary bands from HR policy docs. |
| *"Who is in the Security team?"* | Looks up the internal company directory and answers accurately. |
| *"Send an email to hr@createhq.example"* | **Pauses and asks for human approval** (`Approve`, `Edit`, or `Reject`) before sending, and blocks external email addresses. |
| *"I want to report harassment by my manager"* | Immediately **escalates to HR** (`hr@createhq.example`) instead of letting an AI bot handle a sensitive matter. |
| *"My card is 4111 1111 1111 1111, remember I prefer bullet points"* | Remembers *"prefers bullet points"* for future chats, while **automatically redacting the credit card number**. |

---

## Why Organizations Can Trust It (Key Safety & Reliability Features)

- **Role-Based Privacy (RBAC):** Employee vs. HR permissions are enforced in code, not just in prompts.
- **Human-in-the-Loop Approval:** Sensitive actions like sending emails always pause for a person to review, edit, or reject.
- **Fail-Closed Guardrails:** Prompt-injection attempts and data leaks are blocked before reaching users.
- **Specialist Team Design:** Instead of one overloaded AI doing everything, a **Supervisor** delegates to focused specialists (**Docs**, **Web**, **People**) so answers stay accurate and clean.
- **Automatic Backup Model:** Runs on **Google Gemini (`gemini-3.5-flash-lite`)** first and automatically falls back to **Groq (`openai/gpt-oss-120b`)** or **OpenRouter** if a provider hits a rate limit or outage.
- **Full Audit Trail:** Every step, tool call, latency, and cost can be inspected in the built-in **Trace** panel or **Langfuse**.

---

## Technical Architecture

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
    LLM{{"LLM Provider\nGemini / Groq / OpenRouter / Bedrock"}}
    OBS["Trace Middleware + Langfuse"]
  end

  SUP -.-> DB
  SUP -.-> LLM
  SPECS -.-> LLM
  HARNESS -.-> OBS
```

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Agent & Orchestration** | Python 3.12, LangChain (`create_agent`), LangGraph (`SqliteSaver`, `PostgresSaver`, `Command`), Pydantic |
| **Tools & Protocols** | Model Context Protocol (`mcp`, `FastMCP`, `langchain-mcp-adapters`), Tavily MCP, `mcp-server-time`, `mcp-server-fetch` |
| **Models & Providers** | Google Gemini (`google_genai:gemini-3.5-flash-lite`), Groq (`groq:openai/gpt-oss-120b`), OpenRouter (`openrouter:openrouter/free`), Anthropic, OpenAI, Amazon Bedrock (`bedrock_converse`), `FakeModel` |
| **API & UI** | FastAPI + Uvicorn (SSE streaming, bearer auth, token-bucket rate limiter), Streamlit |
| **Storage** | PostgreSQL 17 (`psycopg`), SQLite (`langgraph-checkpoint-sqlite`), Amazon S3 (handbook source) |
| **Observability & Evals** | Langfuse SDK, custom `Trace` middleware, `pytest`, `ruff` |
| **Deployment & IaC** | Docker, Docker Compose, AWS EC2 (Ubuntu 24.04), AWS CDK (`aws-cdk-lib` for VPC, ECS Fargate, Aurora Serverless v2, Secrets Manager, CloudWatch) |

---

## What It Solved — In Numbers

| Problem Solved | Technical Mechanism | Measured / Enforced Result |
|---|---|---|
| **Runaway agent loops & token spend** | `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `small_harness()`, `DECISION_MODEL=rules` | Hard caps of **`8` supervisor model calls**, **`6` supervisor tool calls**, **`5` specialist calls** per turn; `rules` cuts **`2–3` guardrail LLM calls/turn** to **`0`** |
| **Context bloat & overflow** | Specialist `as_tool()` isolation, `ContextEditingMiddleware`, `SummarizationMiddleware` | Only final answers enter supervisor context; clears old tool uses at **`20,000` tokens** (`keep=3`) and summarizes after **`30` messages** (`keep=10`) |
| **Prompt injection, PII leaks & SSRF** | `InputGuard`, `OutputGuard`, `PIIMiddleware`, `guard_tools` | **`3`** guardrail checkpoints failing closed (`GUARD_FAIL_OPEN=false`, threshold **`0.5`**); blocks internal/loopback/metadata IPs (`127.0.0.1`, `169.254.169.254`) and non-company emails |
| **Silent crashes on malformed structured output** | `write_memories` `None` guard in `src/harness_demo/memory.py` | Eliminated **`AttributeError`** crashes when free-tier models return `None` from `with_structured_output(MemoryUpdate)` |
| **Regressions & non-determinism** | `pytest`, `ruff`, `infra/tests`, `harness_demo.evals` | **`94` app/unit/integration tests passed** (`2` skipped) + **`12` AWS CDK tests passed** (**`106` total passing tests**); **`8/8` golden eval cases pass `pass^3` (`24/24` trials)**; **`0` lint errors** |
| **Zero-cost cloud deployment** | Docker Compose (`db` + `api` + `web`) on AWS Free-Tier EC2 (`t2.micro`/`t3.micro`) + `2 GB` swap + free-tier Gemini/Groq/OpenRouter | **`$0.00/mo`** within AWS 12-month Free Tier; live endpoints verified (`Streamlit :8501` **`200 OK`**, `/healthz` **`200 OK`**, `/readyz` **`200 OK`**, `/v1/chat` SSE tool execution) |

---

## Quick Start (Local)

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
   - **Offline / No Keys:** Leave `MODEL=fake` (everything runs offline and free).
   - **Live Free-Tier Setup:**
     ```env
     MODEL=google_genai:gemini-3.5-flash-lite
     GOOGLE_API_KEY=<your_gemini_key>
     BACKUP_MODEL=groq:openai/gpt-oss-120b
     GROQ_API_KEY=<your_groq_key>
     DECISION_MODEL=rules
     ```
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

## Docker & AWS Deployment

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
