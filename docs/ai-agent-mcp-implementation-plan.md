# AI Agent ↔ MCP Integration — Implementation Plan (Markdown Export)

> **Purpose:** A concrete, code-agent–friendly plan to build a **robust, low-coupling, pluggable** integration between an AI Agent (Claude Agent SDK) and multiple HTTP MCP servers.  
> **Outcome:** Drop-in scaffolding, declarative manifests, dynamic tool registry, resilient runtime, tests, CI, and rollout plan.

---

## 0) High-Level Goals & Non-Goals

- **Goals**
  - Low coupling: agent depends on **ToolAdapter** + **manifests**, not MCP client code.
  - Hot add/remove tools & services through **config/feature flags**.
  - Built-in **resilience** (timeouts, retries, circuit breakers, rate limiting).
  - **Versioned schemas** and deprecation windows.
  - **Observability** (logs/metrics/traces) + structured error model.

- **Non-Goals (POC)**
  - No complex UI dashboards (text logs + basic metrics only).
  - No write-heavy workflows; focus on **safe GET** actions first.
  - No multi-tenant auth broker; use per-service bearer tokens/env.

---

## 1) Repository Layout

```
repo/
├─ agent/
│  ├─ app.py                     # Agent bootstrap (Claude Agent SDK)
│  ├─ tool_adapter/
│  │  ├─ registry.py             # Loads manifests, builds runtime tools
│  │  ├─ caller.py               # Resilient HTTP caller (retry/timeout/breaker)
│  │  ├─ schemas.py              # Pydantic/JSONSchema helpers
│  │  ├─ errors.py               # Normalized error types
│  │  └─ observability.py        # Logging/Metrics/Tracing hooks
│  ├─ config/
│  │  ├─ agent.config.yaml       # Services, flags, limits
│  │  └─ prompts/
│  │     └─ system_prompt.txt    # Role & constraints
│  └─ cli.py                     # Local CLI to run flows (no Desktop needed)
├─ manifests/                    # Example MCP manifests (for dev/CI)
│  ├─ odoo/.well-known/mcp.tools.json
│  └─ salesforce/.well-known/mcp.tools.json
├─ ops/
│  ├─ .env.example
│  ├─ Makefile                   # One-liners for dev/ci/run
│  └─ docker-compose.yml         # Optional local stack
├─ tests/
│  ├─ test_contracts.py          # Manifest & schema contract tests
│  ├─ test_resilience.py         # Timeouts/retries/breakers
│  ├─ test_registry.py           # Dynamic register/hot-reload
│  └─ data/fixtures.json         # Mock responses
├─ ci/
│  ├─ lint.yml
│  └─ test.yml
└─ README.md
```

---

## 2) Tooling & Dependencies

- **Language**: Python 3.11+
- **Agent SDK**: `claude-agent-sdk` (Claude Messages API wrapper)
- **HTTP**: `httpx[http2]`
- **Validation**: `pydantic`, `jsonschema`
- **Resilience**: `tenacity` (retry), simple CircuitBreaker, `aiolimiter`
- **Config**: `pydantic-settings` or `python-dotenv`, `pyyaml`
- **Obs**: `structlog` (logs), optional `opentelemetry-sdk`
- **Tests**: `pytest`, `pytest-asyncio`, `respx` (HTTP mocks)
- **CLI**: `typer` (optional)
- **Packaging**: `poetry` (recommended)

```bash
poetry add claude-agent-sdk httpx pydantic jsonschema tenacity aiolimiter pyyaml structlog python-dotenv typer pytest pytest-asyncio respx
```

---

## 3) Configuration Files

### 3.1 `agent/config/agent.config.yaml`
```yaml
services:
  - name: odoo
    base_url: ${ODOO_BASE_URL}                # e.g. https://mcp-odoo.acme
    token: ${ODOO_TOKEN}
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: true

  - name: salesforce
    base_url: ${SF_BASE_URL}
    token: ${SF_TOKEN}
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: false

runtime:
  timeout_ms_default: 8000
  retry:
    attempts: 3
    min_wait_ms: 300
    max_wait_ms: 2500
  circuit_breaker:
    failure_threshold: 5
    reset_seconds: 30
  cache:
    read_ttl_seconds: 15
feature_flags:
  enable.hot_reload: true
  enable.metrics: true
```

### 3.2 `ops/.env.example`
```
ANTHROPIC_API_KEY=your_key
ODOO_BASE_URL=https://mcp-odoo.acme
ODOO_TOKEN=token_here
SF_BASE_URL=https://mcp-sf.acme
SF_TOKEN=token_here
```

---

## 4) MCP Manifest Contract (served by each MCP)

**Path**: `/.well-known/mcp.tools.json` (GET)  
**Shape**:
```json
{
  "mcp": "fastmcp",
  "service": "odoo",
  "version": "1.3.0",
  "tools": [
    {
      "name": "get_daily_purchase_orders",
      "description": "Fetch purchase orders within a lookback window.",
      "input_schema": {
        "$id": "odoo.get_daily_pos.v1",
        "type": "object",
        "properties": { "since_hours": { "type": "integer", "minimum": 1, "maximum": 168, "default": 24 } }
      },
      "output_schema": {
        "$id": "odoo.po_list.v1",
        "type": "object",
        "properties": {
          "items": { "type": "array", "items": { "type": "object" } },
          "meta": { "type": "object", "properties": { "generated_at": { "type": "string", "format": "date-time" } } }
        },
        "required": ["items"]
      },
      "endpoint": { "method": "GET", "path": "/purchase_orders" },
      "auth": { "type": "bearer" },
      "rate_limit": { "rps": 5, "burst": 10 },
      "idempotency": { "header": "Idempotency-Key" },
      "timeout_ms": 5000,
      "deprecation": { "sunset": null, "successor": null }
    }
  ]
}
```

> **Versioning:** Embed version in `$id` and manifold `version`. New major = new `$id` (e.g., `v2`) offered alongside `v1` during migration.

---

## 5) Agent Runtime — Key Modules

### 5.1 `tool_adapter/registry.py`
- Load `agent.config.yaml`, fetch each service’s manifest.
- Validate manifest shape; store as `MCPService` + `ToolSpec`.
- Build **Claude tools** dynamically from specs.
- Hot-reload (file watcher or timed refresh) if `feature_flags.enable.hot_reload=true`.

### 5.2 `tool_adapter/caller.py`
Responsibilities:
- Input validation via `jsonschema`.
- Rate limit per tool/service using `AsyncLimiter`.
- Timeout from spec (fallback to default).
- **Retry with jitter** (safe ops only; GET/PUT with idempotency).
- **Circuit breaker** per tool key.
- Optional **read cache** (GET + args + version).

**Normalized response** (to Agent handler):
```json
{
  "partial": false,
  "data": { "...": "tool result, schema-validated..." },
  "meta": { "latency_ms": 123, "from_cache": false }
}
```
**On error**
```json
{
  "partial": true,
  "code": "UPSTREAM_TIMEOUT|BAD_SCHEMA|HTTP_5XX|CIRCUIT_OPEN",
  "hint": "Retry later",
  "data": null
}
```

### 5.3 `tool_adapter/observability.py`
- `structlog` formatter: add `tool`, `service`, `status`, `latency_ms`, `breaker_state`, `retries`.
- Metrics hooks (pluggable): `counter(tool_success)`, `counter(tool_error)`, `hist(latency_ms)`.

### 5.4 `agent/app.py` (Claude Agent SDK bootstrap)
- Reads config, builds tools via registry, creates `Agent(system_prompt=... , tools=[...])`.
- **System Prompt** should instruct tool usage rules, error handling, and concise answers.

`agent/config/prompts/system_prompt.txt` (excerpt)
```
You are an operations analyst. 
Prefer tools over assumptions. 
If a tool returns partial=true or an error code, summarize what is missing, suggest next steps, and continue with best effort using available data. 
Never expose raw stack traces or internal URLs. 
```

---

## 6) CLI Entrypoints (local testing without Desktop)

### 6.1 `agent/cli.py`
```python
import asyncio
import typer
from agent.app import build_agent

app = typer.Typer(add_completion=False)

@app.command()
def summarize_odoo(since_hours: int = 24):
    """
    Runs a one-shot agent turn asking for Odoo PO summary.
    """
    async def _run():
        agent = await build_agent()
        user_text = f"Summarize Odoo purchase orders for the last {since_hours} hours. Flag anomalies."
        result = await agent.run(user_text)  # SDK handles tool_use/tool_result loop
        print(result)
    asyncio.run(_run())

if __name__ == "__main__":
    app()
```

---

## 7) Makefile Targets (`ops/Makefile`)

```makefile
.PHONY: setup run test lint contracts

setup:
	poetry install

run:
	poetry run python -m agent.cli summarize-odoo --since-hours 24

lint:
	poetry run ruff check .
	poetry run mypy agent

contracts:
	poetry run pytest -k test_contracts -q

test:
	poetry run pytest -q
```

---

## 8) Testing Strategy

### 8.1 Contract Tests — `tests/test_contracts.py`
- Validate manifest JSON shape (required keys).
- Validate each `input_schema` & `output_schema` is valid JSON Schema draft.
- Negative tests: missing `endpoint.method`, unsupported schema keywords.

### 8.2 Resilience — `tests/test_resilience.py`
- Mock HTTP timeouts, 500s, malformed JSON → verify normalized error, breaker opens after N failures, resets after window.
- Retry only for idempotent methods and when `code` ∈ retryable set.

### 8.3 Registry/Hot-Reload — `tests/test_registry.py`
- Toggle `enabled` service flag → tools added/removed without restart.
- Bump manifest `$id` version → both v1 & v2 coexist, agent prefers latest compatible.

### 8.4 Golden/Replay
- `respx` to record a successful call → replay in CI; verify identical normalized output.

---

## 9) CI Pipelines (GitHub Actions)

### 9.1 `ci/lint.yml`
- Run ruff + mypy.

### 9.2 `ci/test.yml`
- `pytest` full suite.
- Upload coverage.
- On `main`, run `contracts` job against **dev manifests**.

---

## 10) Observability

- **Logs**: JSON lines via `structlog`; include `correlation_id` per request (UUID).
- **Metrics** (optional): export Prometheus endpoints or stdout counters.
- **Tracing** (optional): basic spans around tool calls.

Log example:
```json
{"ts":"2025-11-08T07:22:15Z","level":"info","service":"odoo","tool":"get_daily_purchase_orders","status":"success","latency_ms":184,"retries":0,"circuit":"closed"}
```

---

## 11) Security

- Per-service **bearer token** via env; injected by adapter.
- **Idempotency-Key** header for unsafe methods (if added later).
- **PII minimization**: only return required fields in MCP outputs.
- Consider mTLS and IP allowlists in production.

---

## 12) Rollout Plan

1. **Dev**: Run against **mock manifests** & a local FastMCP Odoo.
2. **Stage**: Enable **read-only tools** (`enabled: true`) with rate limits.
3. **Prod**: Canary 10% traffic; observe error budget & breaker activity.
4. **Scale**: Add more MCPs by dropping their manifest URL in `agent.config.yaml`.

---

## 13) Acceptance Criteria (POC)

- Dynamic tool discovery from at least **1 live MCP** (Odoo) ✅
- Agent can **summarize 24h POs** via Claude SDK with **≤6s P95** latency ✅
- Resilience: **≥95%** successful runs; breaker protects upstream during faults ✅
- Add/remove a tool by **manifest change only**; no code change ✅
- Contract tests pass for **manifests** and **schemas** ✅

---

## 14) Developer Runbook (Quick Start)

```bash
# 1) Setup
cp ops/.env.example .env
poetry install

# 2) (Optional) start mock MCP or point ODOO_BASE_URL to real MCP
# uvicorn mcp_odoo:app --port 8000

# 3) Run contract tests
poetry run pytest -k test_contracts -q

# 4) Local one-shot run
poetry run python -m agent.cli summarize-odoo --since-hours 24
```

---

## 15) Code Agent Tasks (Atomic, Machine-Consumable)

```
[TASK-001] Create repo structure as specified in Section 1.
[TASK-002] Add poetry config and dependencies from Section 2.
[TASK-003] Implement tool_adapter/schemas.py (Pydantic models: MCPService, ToolSpec).
[TASK-004] Implement tool_adapter/registry.py: load config, fetch manifests, validate, build tools.
[TASK-005] Implement tool_adapter/caller.py: validate input, limiter, timeout, retry, breaker, cache, normalized responses.
[TASK-006] Implement tool_adapter/errors.py and observability.py (structlog hooks).
[TASK-007] Implement agent/app.py using Claude Agent SDK and dynamic tools from registry.
[TASK-008] Implement agent/cli.py (summarize_odoo).
[TASK-009] Provide sample manifests in /manifests for Odoo and Salesforce.
[TASK-010] Add tests in /tests per Section 8 (contracts, resilience, registry, replay).
[TASK-011] Add CI workflows (lint/test) from Section 9.
[TASK-012] Add Makefile targets from Section 7 and README Quick Start.
```

---

## 16) Extension Hooks

- **Feature Flags per Tool**: name-matching regex → on/off per env.
- **Schema Coercion**: optional lightweight coercion (e.g., `since_hours: "24"` → `24`) with warnings.
- **RAG Grounding**: add vector store for historical PO embeddings (Phase+1).
- **Write Paths**: introduce POST/PUT with idempotency & explicit risk prompts.

---

## 17) Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Manifest drift | Contract tests + versioned `$id` + deprecation fields |
| Retry storms | Jittered backoff + circuit breakers + client-side rate limits |
| Latency spikes | Caching + timeouts + partial result returns |
| Schema breakage | Side-by-side `v1`/`v2` + compatibility checks in CI |
| Secret leakage | Env-only tokens, never log secrets; redact headers |

---

## 18) Minimal Example: Turning a Tool Spec into a Claude Tool

```python
# agent/tool_adapter/registry.py (excerpt)
from claude_agent_sdk import Tool
from jsonschema import validate as js_validate
from .caller import call_tool

def to_claude_tool(reg, service_name: str, tool_name: str, token: str | None) -> Tool:
    spec = reg.get_tool(service_name, tool_name)

    async def handler(args: dict):
        # Validate before call to provide fast feedback to the model
        js_validate(instance=args, schema=spec.input_schema)
        return await call_tool(reg, service_name, tool_name, args, token)

    return Tool(
        name=f"{service_name}.{spec.name}",
        description=spec.description,
        input_schema=spec.input_schema,
        handler=handler
    )
```

---

## 19) Prompts (Starter)

`agent/config/prompts/system_prompt.txt`
```
You are an operations analyst agent that uses tools to retrieve enterprise data.
Rules:
- Prefer tool calls over assumptions.
- Validate tool inputs; if validation fails, ask for a narrower input.
- If a tool returns {partial:true}, explain what’s missing and proceed with best-effort using available data.
- Keep answers concise, with bullet points and clear actions.
- Never expose internal URLs, tokens, or stack traces.
```

---

## 20) Done Definition (POC)

- ✅ All tasks [TASK-001..012] complete.  
- ✅ `poetry run python -m agent.cli summarize-odoo --since-hours 24` returns a human-readable summary.  
- ✅ Manifests can enable/disable tools without code changes.  
- ✅ Tests cover contracts and resilience; CI green on `main`.  

---

**This markdown is ready for a code agent to scaffold the project, implement modules, and run the POC end-to-end.**
