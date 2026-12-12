# Multi-Agent Harness

A production-oriented multi-agent assistant (**CreateHQ Assistant**) built with LangChain, LangGraph, MCP, FastAPI, Streamlit, and AWS CDK. It answers company-policy questions with role-based access control, searches the web, looks up colleagues, performs exact arithmetic, remembers user context across chats, enforces guardrails with human-in-the-loop email approval, and includes observability (in-app Trace + Langfuse), automated evals (`pass^k`), Docker support, and AWS infrastructure as code.

---

## Architecture Highlights

- **Supervisor + Isolated Specialists (`src/harness_demo/agent.py`, `agents.py`)**: Supervisor delegates to `docs_agent`, `web_agent`, and `people_agent` with context isolation and optional `ModelRouterMiddleware` + `TodoListMiddleware`.
- **Harness Middleware (`src/harness_demo/middleware.py`)**: Model/tool call limits, retries, fallback model, PII redaction, SSRF & email-domain policy hooks (`guard_tools`), context editing, and summarization.
- **Guardrails & Human Approval (`src/harness_demo/guardrails.py`, `decisions.py`)**: Typed decision-model checks (`RuleDecisionModel`, `ChatDecisionModel`, `OpenAIClassifier`) and `HumanInTheLoopMiddleware` for `send_email`.
- **MCP Integrations (`src/harness_demo/mcp_tools.py`)**: Connects to `directory` (local stdio), `tavily`, `time`, and `fetch` with graceful degradation.
- **Persistence & Memory (`src/harness_demo/persistence.py`, `memory.py`)**: SQLite (local) or PostgreSQL (Docker / AWS Aurora) for thread checkpoints and per-user long-term facts.
- **Observability & Evals (`src/harness_demo/observability.py`, `evals.py`)**: Built-in `Trace` panel, Langfuse callback tracing, and a golden-set `pass^3` evaluator.
- **Service API & Cloud Infra (`src/harness_demo/service/`, `infra/`)**: FastAPI backend, Docker Compose stack, and AWS CDK stack (VPC, Aurora Serverless v2, S3, Secrets Manager, ECS Fargate, CloudWatch).

---

## Quick Start (Local)

1. **Install `uv`**: https://docs.astral.sh/uv/getting-started/installation/
2. **Clone and install dependencies:**
   ```bash
   git clone https://github.com/pranshu-rajan/multi-agent-harness.git
   cd multi-agent-harness
   uv sync
   ```
3. **Configure environment:**
   ```bash
   cp .env.example .env
   ```
   With `MODEL=fake` everything runs offline and free. For live models, set `MODEL` and an API key (see below).
4. **Verify setup:**
   ```bash
   uv run python scripts/check_setup.py
   ```
5. **Run the Streamlit app:**
   ```bash
   uv run streamlit run app.py
   ```
6. **Run the FastAPI service (optional):**
   ```bash
   uv run uvicorn harness_demo.service.api:app --reload --port 8000
   ```
7. **Run tests & evals:**
   ```bash
   uv run ruff check
   uv run pytest -q
   uv run python -m harness_demo.evals
   ```

### Model Options

| Option | `.env` | Key from |
|---|---|---|
| Offline (no key) | `MODEL=fake` | – |
| OpenRouter (free tier & many models) | `MODEL=openrouter:openrouter/free` + `OPENROUTER_API_KEY` | openrouter.ai/keys |
| Anthropic | `MODEL=anthropic:claude-haiku-5-5` + `ANTHROPIC_API_KEY` | console.anthropic.com |
| OpenAI | `MODEL=openai:<model id>` + `OPENAI_API_KEY` | platform.openai.com |
| Amazon Bedrock (AWS) | `MODEL=bedrock_converse:<model id>` + AWS credentials (`uv sync --extra aws`) | AWS Console → Bedrock |

---

## Docker & AWS Deployment

- **Local Docker stack (API + Streamlit + PostgreSQL):**
  ```bash
  docker compose up --build
  ```
- **AWS CDK deployment (`infra/`):**
  See [`docs/AWS.md`](docs/AWS.md) for the full AWS architecture, security model, cost drivers, and step-by-step `aws-cdk` deployment commands.
- **Architecture & Design Docs:**
  - [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
  - [`docs/HLD.md`](docs/HLD.md)
  - [`docs/LLD.md`](docs/LLD.md)
  - [`docs/steps/`](docs/steps)

## License

MIT
