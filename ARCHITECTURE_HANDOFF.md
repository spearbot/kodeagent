# KodeAgent — Architecture Handoff Document

**Date:** 2026-06-10
**Author:** KodeAgent Build Session
**Status:** Post-restructure — packages/core functional, all imports verified

---

## 1. Executive Summary

### Current State
KodeAgent is a Python 3.10+ AI coding agent using a planner/executor architecture with two LLM models:
- **Planner** (strong model — default: `anthropic/claude-3-opus`) — generates structured execution plans
- **Executor** (local model — default: `qwen2.5-coder:7b` via Ollama) — executes plan steps using registered tools

The codebase was restructured from a flat layout into an **opencode-style monorepo** under `packages/`.

### Why the Restructure
- Match opencode's proven monorepo layout for clarity and scalability
- Fix 10 critical/high severity bugs that prevented the app from running
- Establish clean package boundaries for future multi-package development
- Remove dead code, junk files, and duplicated models

### Desired End-State Architecture
```
kodeagent/
├── main.py                    # CLI entry point
├── pyproject.toml             # Workspace root config
├── .gitignore / .editorconfig
├── AGENTS.md / CONTEXT.md / CONTRIBUTING.md / LICENSE / README.md / SECURITY.md
│
└── packages/
    ├── core/                  # Agent system, tools, memory, models, config
    ├── cli/                   # CLI commands and services
    ├── tui/                   # Terminal UI components
    ├── llm/                   # (future) LLM provider integrations
    ├── server/                # (future) API server
    ├── app/                   # (future) Web application
    ├── web/                   # (future) Landing page
    ├── desktop/               # (future) Desktop application
    ├── sdk/                   # (future) Public SDK
    ├── plugin/                # (future) Plugin system
    └── docs/                  # (future) Documentation
```

### Key Objectives (Completed)
- [x] Delete 18 Zone.Identifier junk files
- [x] Delete outdated projectStructure.txt
- [x] Create packages/ monorepo structure with __init__.py in every directory
- [x] Create missing modules: verifier.py, builder.py, cli.py, streaming.py, shell.py, search.py
- [x] Move all 16 source files to new locations with updated relative imports
- [x] Fix frozen config mutation → made Config mutable
- [x] Fix circular import (generate_summary) → made it a module-level async function
- [x] Fix double-yield bug in streaming.py → removed final yield
- [x] Fix Plan vs PlanStep type annotation in loop.py
- [x] Merge duplicate MemoryEntry models
- [x] Create skeleton stubs for 10 future modules

### Non-Goals
- This is NOT a TypeScript rewrite — Python remains the implementation language
- This is NOT a full feature implementation — skeleton packages remain stubs
- This is NOT a test suite — tests/ directory is empty (ready for test authoring)
- This is NOT a deployment-ready system — still requires Ollama and a planner API endpoint

---

### 1.5 Quickstart

**Minimum requirements:** Python 3.10+, Ollama running locally (for executor model).

```bash
# 1. Create venv and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install pydantic>=2.5 ollama>=0.1.7 libcst>=1.1.0 rich>=13.7 click>=8.1

# 2. Pull the local executor model
ollama pull qwen2.5-coder:7b

# 3. (Optional) Set env vars for the planner model
export PLANNER_MODEL=anthropic/claude-3-opus
export PLANNER_BASE_URL=https://openrouter.ai/api/v1  # or your Ollama endpoint
# Note: If using Ollama for both planner and executor, set:
#   export PLANNER_BASE_URL=http://localhost:11434
#   export PLANNER_MODEL=qwen2.5-coder:7b

# 4. Run the agent
python main.py --project-root . "list all Python files in this project"
```

**Env vars reference:**
| Variable | Default | Purpose |
|----------|---------|---------|
| `PLANNER_MODEL` | `anthropic/claude-3-opus` | Model name for the planner |
| `EXECUTOR_MODEL` | `qwen2.5-coder:7b` | Model name for the executor |
| `PLANNER_BASE_URL` | `None` (uses Ollama default) | API endpoint for planner model |
| `EXECUTOR_BASE_URL` | `http://localhost:11434` | Ollama endpoint for executor |
| `TEMPERATURE` | `0.1` | LLM temperature |
| `MAX_ITERATIONS` | `20` | Max agent loop iterations |
| `MAX_RETRIES` | `3` | Max retries per step |
| `PROJECT_ROOT` | `cwd` | Project root for path safety |

**What breaks without a running Ollama:**
- `Executor` and `Planner` will fail with `ConnectionRefusedError` on first `client.generate()` call
- The app does not produce a helpful error message for this case — it will raise an unhandled exception wrapped in `PlanningError` or `ExecutionError`

---

## 2. Current Project Audit

### 2.1 Directory Tree (Post-Restructure)

```
/home/kartik/kodeagent/
├── main.py                              # 51 lines — CLI entry point
├── pyproject.toml                       # 40 lines — workspace config
├── .editorconfig                        # editor consistency
├── .gitignore                           # Python standard ignores
├── AGENTS.md                            # agent definitions
├── CONTEXT.md                           # project context
├── CONTRIBUTING.md                      # contribution guide
├── LICENSE                              # MIT license
├── README.md                            # project readme
├── SECURITY.md                          # security policy
│
└── packages/
    ├── __init__.py
    │
    ├── core/
    │   ├── __init__.py
    │   ├── src/
    │   │   ├── __init__.py
    │   │   ├── agent/
    │   │   │   ├── __init__.py
    │   │   │   ├── planner.py           # 61 lines — Plan generation via strong LLM
    │   │   │   ├── executor.py          # 85 lines — Step execution via local LLM
    │   │   │   ├── loop.py              # 115 lines — Main agent execution loop
    │   │   │   ├── verifier.py          # 19 lines — Result verification (stub)
    │   │   │   └── prompts/
    │   │   │       ├── __init__.py
    │   │   │       └── builder.py       # 23 lines — Prompt template builder
    │   │   ├── config/
    │   │   │   ├── __init__.py
    │   │   │   └── config.py            # 63 lines — Dataclass-based configuration
    │   │   ├── exceptions/
    │   │   │   ├── __init__.py
    │   │   │   └── exceptions.py        # 34 lines — Exception hierarchy
    │   │   ├── models/
    │   │   │   ├── __init__.py
    │   │   │   ├── models.py            # 88 lines — Pydantic models (Plan, Tool, Memory...)
    │   │   │   └── schema.py            # 12 lines — AgentSession schema
    │   │   ├── tool/
    │   │   │   ├── __init__.py
    │   │   │   ├── base.py              # 43 lines — Abstract Tool base class
    │   │   │   ├── registry.py          # 49 lines — Tool registry + discovery
    │   │   │   ├── file_ops.py          # 173 lines — File reading, listing, AST editing
    │   │   │   ├── shell.py             # 24 lines — Shell command tool (stub)
    │   │   │   └── search.py            # 22 lines — Code search tool (stub)
    │   │   ├── memory/
    │   │   │   ├── __init__.py
    │   │   │   └── manager.py           # 88 lines — Priority-based memory with compression
    │   │   ├── permission/
    │   │   │   ├── __init__.py
    │   │   │   └── confirmation.py      # 28 lines — User confirmation for destructive ops
    │   │   ├── util/
    │   │   │   ├── __init__.py
    │   │   │   ├── ast_edits.py         # 42 lines — LibCST-based structural editing
    │   │   │   ├── parsing.py           # 21 lines — Strict JSON parsing
    │   │   │   └── streaming.py         # 26 lines — Ollama streaming wrapper
    │   │   ├── session/
    │   │   │   ├── __init__.py
    │   │   │   └── session.py           # STUB — session management
    │   │   ├── project/
    │   │   │   ├── __init__.py
    │   │   │   └── project.py           # STUB — project discovery
    │   │   ├── filesystem/
    │   │   │   ├── __init__.py
    │   │   │   └── filesystem.py        # STUB — filesystem operations
    │   │   ├── git/
    │   │   │   ├── __init__.py
    │   │   │   └── git.py               # STUB — git integration
    │   │   ├── plugin/
    │   │   │   ├── __init__.py
    │   │   │   └── plugin.py            # STUB — plugin system
    │   │   ├── process/
    │   │   │   ├── __init__.py
    │   │   │   └── process.py           # STUB — process management
    │   │   ├── event/
    │   │   │   ├── __init__.py
    │   │   │   └── event.py             # STUB — event bus
    │   │   └── workspace.py             # STUB — workspace abstraction
    │   └── tests/
    │       └── __init__.py              # EMPTY — no tests yet
    │
    ├── cli/
    │   ├── __init__.py
    │   └── src/
    │       ├── __init__.py
    │       ├── commands/
    │       │   ├── __init__.py
    │       │   ├── default.py           # 59 lines — Main CLI command (alt entry)
    │       │   └── serve.py             # 9 lines  — Serve command stub
    │       └── services/
    │           ├── __init__.py
    │           └── daemon.py            # STUB — daemon service
    │
    ├── tui/
    │   ├── __init__.py
    │   └── src/
    │       ├── __init__.py
    │       ├── cli.py                   # 18 lines — AgentCLI (text-based TUI)
    │       ├── streaming.py             # 30 lines — StreamingUI (streaming TUI)
    │       └── ui/
    │           └── __init__.py
    │
    ├── docs/   / llm/   / server/   / app/   / web/   / desktop/
    └── sdk/   / plugin/   / core/tests/
```

### 2.2 Existing Modules and Responsibilities

| Module | File | Lines | Responsibility |
|--------|------|-------|----------------|
| Agent.Planner | `agent/planner.py` | 61 | Generates structured `Plan` objects via strong LLM |
| Agent.Executor | `agent/executor.py` | 85 | Executes `PlanStep` via local LLM + tool dispatch |
| Agent.Loop | `agent/loop.py` | 115 | Main orchestration loop (plan → execute → verify → memory) |
| Agent.Verifier | `agent/verifier.py` | 19 | `Verifier.verify()` → `VerificationResult` (stub — always passes) |
| Agent.Prompts | `agent/prompts/builder.py` | 23 | `PromptBuilder` — prompt template assembly for planner |
| Config | `config/config.py` | 63 | Dataclass-based config with env var overrides |
| Exceptions | `exceptions/exceptions.py` | 34 | `AgentError` hierarchy (6 exception types) |
| Models | `models/models.py` | 88 | Pydantic models: `Plan`, `PlanStep`, `ExecutionResult`, `ToolInput`, `ToolOutput`, `MemoryEntry`, `MemorySummary`, `Priority` |
| Schema | `models/schema.py` | 12 | `AgentSession` pydantic model |
| Tool.Base | `tool/base.py` | 43 | Abstract `Tool[I, O]` base class with schema generation |
| Tool.Registry | `tool/registry.py` | 49 | Global `ToolRegistry` singleton + `register_default_tools()` |
| Tool.FileOps | `tool/file_ops.py` | 173 | `list_files`, `read_file`, `edit_file` with AST editing |
| Tool.Shell | `tool/shell.py` | 24 | `run_command` (stub — returns error) |
| Tool.Search | `tool/search.py` | 22 | `code_search` (stub — returns error) |
| Memory | `memory/manager.py` | 88 | `MemoryManager` — priority-based storage, retrieval, compression |
| Permission | `permission/confirmation.py` | 28 | `SafetyLayer` — destructive operation user confirmation |
| Util.Parsing | `util/parsing.py` | 21 | `strict_json_parse()`, `estimate_tokens()` |
| Util.Streaming | `util/streaming.py` | 26 | `stream_model_response()` — Ollama async streaming wrapper |
| Util.AST | `util/ast_edits.py` | 42 | `apply_structural_edit()`, `generate_diff_preview()` |
| TUI.CLI | `tui/src/cli.py` | 18 | `AgentCLI` — basic text-based UI (print-based) |
| TUI.Streaming | `tui/src/streaming.py` | 30 | `StreamingUI` — streaming-capable UI stub |
| CLI.Default | `cli/src/commands/default.py` | 59 | Click CLI command (redundant with root `main.py`) |
| CLI.Serve | `cli/src/commands/serve.py` | 9 | `click.command()` serve stub |
| Root | `main.py` | 51 | CLI entry point (imports from packages) |

**VerificationResult** (not in models.py — inlined in `agent/verifier.py`):
```python
class VerificationResult:
    def __init__(self, passed: bool, reason: str = ""): ...
```

### 2.3 Dependencies

| Dependency | Version | Purpose | Used In | What Breaks If Missing |
|-----------|---------|---------|---------|------------------------|
| `pydantic` | >=2.5 | Data validation via `BaseModel`; JSON schema generation | models, tool inputs/outputs | **Everything** — models.py won't import, tools won't validate |
| `ollama` | >=0.1.7 | `AsyncClient` for Ollama LLM API | planner, executor, streaming | **Planner + Executor fail at runtime** — `client.generate()` raises `ModuleNotFoundError` at import |
| `libcst` | >=1.1.0 | Python CST parsing/manipulation | file_ops, ast_edits | **edit_file tool fails** — import error at module level (`import libcst as cst`), which means `register_default_tools()` errors. Other tools still work. |
| `rich` | >=13.7 | `rich.prompt.Confirm` for user prompts | permission/confirmation | **SafetyLayer.confirm() fails** — import error. Only matters when a destructive tool is invoked. |
| `click` | >=8.1 | CLI argument parsing, `@click.command()` | main.py, default.py, serve.py | **CLI entry point fails** — `python main.py` errors at import. |

**Removed from original:** `python-dotenv`, `watchdog`, `httpx` (never imported in original code).

### 2.4 Agent Execution Flow

```
User Request
     │
     ▼
main.py (CLI entry)
     │
     ▼
AgentLoop.run(request)
     │
     ├── MemoryManager.get_context(request)
     │       └── Returns prioritized memory context string
     │
     ├── Planner.generate_plan(request, context)
     │       └── Calls strong LLM → Plan { objective, steps[], success_criteria }
     │
     └── For each PlanStep in Plan.steps:
             │
             ├── Executor.execute_step(step, context)
             │       ├── Builds prompt with tool schema
             │       ├── Streams from local LLM
             │       ├── Parses JSON → validates input → executes tool
             │       └── Returns ExecutionResult
             │
             ├── SafetyLayer.confirm() [if destructive]
             │
             ├── Verifier.verify(step, result, context)
             │       └── Checks success + no errors
             │
             ├── MemoryManager.add(step result)
             │
             └── Yield formatted output
```

### 2.5 Tool System

```
ToolRegistry (singleton)
  │
  ├── register(tool)    → adds Tool to _tools dict
  ├── get(name)         → retrieves Tool by name
  ├── list_available()  → returns tool names
  ├── get_schema_context() → generates schema snippets for LLM prompts
  └── validate_and_parse() → validates raw dict against tool's input_schema

Each Tool:
  - name, description
  - input_schema (Pydantic BaseModel subclass)
  - output_schema (Pydantic BaseModel subclass)
  - execute(input) → ToolOutput
  - get_schema_snippet() → str (for prompt injection)
  - validate_input(raw_dict) → validated Input instance

Default tools:
  - list_files  → list files with glob
  - read_file   → read file with line limit
  - edit_file   → AST-based structural editing (.py files only)
  - run_command → shell execution (STUB — always returns error)
  - code_search → regex search (STUB — always returns error)
```

### 2.6 Memory System

```
MemoryManager
  │
  ├── entries: list[MemoryEntry]     ← active entries
  ├── summaries: dict[str, MemorySummary]  ← compressed summaries
  │
  ├── add(content, priority, tags)   → creates entry, auto-compresses if threshold exceeded
  ├── get_context(query)             → returns prioritized context string
  │     Order: CRITICAL entries > HIGH entries > LOW summaries
  │     Truncation: 80% of max_tokens (token unit: approx chars/4 via `len(text)//4`)
  │
  ├── _compress()                    → groups LOW entries by tag, summarizes with LLM
  ├── _estimate_tokens()             → cached token estimate (chars/4 heuristic)
  └── clear()                        → reset
```

### 2.7 Configuration System

```
Config (dataclass, mutable)
  ├── model: ModelConfig
  │     planner_model, executor_model
  │     planner_base_url, executor_base_url
  │     planner_max_tokens, executor_max_tokens, temperature
  │
  ├── agent: AgentConfig
  │     max_iterations, max_retries_per_step
  │     context_window, memory_compression_threshold
  │     enable_verification, enable_streaming
  │
  └── safety: SafetyConfig
        project_root (field with default_factory=Path.cwd)
        allowed_directories, forbidden_commands
        require_confirmation_for, max_file_size_bytes

  Config.from_env() reads from:
    PLANNER_MODEL, EXECUTOR_MODEL, PLANNER_BASE_URL, EXECUTOR_BASE_URL,
    TEMPERATURE, MAX_ITERATIONS, MAX_RETRIES, PROJECT_ROOT
```

### 2.8 Known Technical Debt

| # | Issue | Impact | Priority | Effort |
|---|-------|--------|----------|--------|
| 1 | **No unit tests** — `packages/core/tests/` is empty | Regressions go undetected | 🔴 High | Large |
| 2 | **Stub tools** — shell.py and search.py return errors | Plans using these tools fail silently | 🟠 High | Medium |
| 3 | **Stub verifier** — always passes if `success=True` | False positives in agent output | 🟠 High | Medium |
| 4 | **Stub UI** — AgentCLI and StreamingUI are minimal text | Poor UX, no rich terminal features | 🟡 Medium | Small |
| 5 | **No real retry backoff** — no exponential backoff | Can overwhelm LLM API on retries | 🟠 High | Small |
| 6 | **Token estimation is naive** — `len(text) // 4` | ~2x off for code; wrong compression triggers | 🟡 Medium | Small |
| 7 | **AST editing is line-based** — string split/join, not CST | Fragile edits on complex syntax | 🟡 Medium | Large |
| 8 | **Broad except** — `except Exception:` remains in 6 places | Masks KeyboardInterrupt, MemoryError, etc. | 🟠 High | Small |
| 9 | **No rate limiting** — retries can hammer the LLM API | API ban risk | 🟡 Medium | Small |
| 10 | **No .env loading** — `python-dotenv` was removed | Env vars must be set externally | 🟢 Low | Trivial |
| 11 | **Redundant CLI entry** — both `main.py` and `cli/src/commands/default.py` | Maintenance burden | 🟢 Low | Small |
| 12 | **ruff rules are minimal** — only E, F, I, N, W enabled | Missed code quality issues | 🟢 Low | Trivial |

---

### 2.9 Known Runtime Gotchas

| Gotcha | Root Cause | Symptoms | Workaround |
|--------|-----------|----------|------------|
| Ollama not running → inscrutable error | No connection check before `client.generate()` | `ConnectionRefusedError` wrapped in `PlanningError` or `ExecutionError` | Start Ollama first: `ollama serve` |
| `register_default_tools()` fails if libcst missing | `from ..util.ast_edits` triggers `import libcst` at module level | `ModuleNotFoundError: No module named 'libcst'` on startup | `pip install libcst` |
| `run_command` silently returns error | It's a stub returning `success=False` | Agent says "FAIL" but no explanation that tool is unimplemented | Remove from `register_default_tools()` or check `registry.list_available()` |
| `edit_file` only works on `.py` files | Explicit `endswith('.py')` check in `EditFileInput` | `ValidationError: AST editing only supports .py files` | Use another tool for non-Python files |
| `code_search` silently returns error | It's a stub returning `success=False` | Same as run_command above | Remove from `register_default_tools()` |
| Token estimation is inaccurate | Uses `len(text)//4` heuristic | Memory compression triggers at wrong time | No workaround — affects accuracy only, not correctness |
| No API key mechanism for planner | `planner_base_url` exists but no `api_key` field | Cannot call remote Anthropic/OpenAI APIs | Hardcode API key in source (not recommended) or use Ollama-hosted model |

---

## 3. Bug Audit

### Critical

| # | Bug | Root Cause | Files | Fix | Impact After Fix |
|---|-----|-----------|-------|-----|------------------|
| C1 | **Missing modules** — 6 modules referenced in imports didn't exist | Original dev wrote imports but never created files | All agent files | Created: `verifier.py`, `cli.py`, `streaming.py`, `builder.py`, `shell.py`, `search.py` | App no longer crashes on import |
| C2 | **No `__init__.py` in any package** | Missing Python package markers | All directories | Created `__init__.py` in all 25 package directories | Packages are importable; mypy/pytest work correctly |
| C3 | **Circular import → wrong function** — `memory/manager.py:78` imported `generate_summary` as module-level fn, but it was an instance method | Developer tried to avoid circular import but imported wrong symbol | `memory/manager.py`, `agent/planner.py` | Made `generate_summary` a standalone async function in `planner.py` | Memory compression works without ImportError |
| C4 | **Frozen dataclass mutation** — `main.py:24` mutated `config.safety.project_root` but Config was `frozen=True` | Design flaw — CLI arg needs to update config | `config.py`, `main.py` | Removed `frozen=True` from all dataclasses; used `field(default_factory=...)` for mutable defaults | CLI `--project-root` flag works without crash |

### High

| # | Bug | Root Cause | Files | Fix | Impact After Fix |
|---|-----|-----------|-------|-----|------------------|
| H1 | **Double-yield in streaming** — `streaming.py:30` yielded `full_response` after yielding every token | Final yield was intended for "completeness" but doubled output | `utils/streaming.py` | Removed `yield full_response` | Model responses are single-emitted |
| H2 | **Wrong type annotation** — `loop.py:116` declared `step: Plan` but accessed `step.tool_name` which is on `PlanStep` | Copy-paste error | `agent/loop.py` | Changed annotation from `Plan` to `PlanStep` | Mypy compliance; correct intent |
| H3 | **Broad `except Exception`** — 6+ locations catch all exceptions (PARTIALLY FIXED) | Defensive programming, but hides real errors | `file_ops.py`(lines 42, 87, 148, 172), `planner.py`(line 37), `executor.py`(line 74 was narrowed, 80 was narrowed) | Narrowed `executor.py` exceptions (TimeoutError, ConnectionError, JSONDecodeError). `file_ops.py`: narrowed IOError/OSError on write path, but broad `Exception` remains on read/list paths. `planner.py`: broad `Exception` remains after JSONDecodeError handler. | Some paths still swallow KeyboardInterrupt — see Technical Debt #8 |
| H4 | **Unused imports** — `difflib` in file_ops.py, unused imports in registry.py, loop.py, executor.py | Code churn / incomplete refactoring | Multiple files | Removed unused imports | Cleaner code, faster imports |

### Medium

| # | Bug | Root Cause | Files | Fix | Impact After Fix |
|---|-----|-----------|-------|-----|------------------|
| M1 | **Duplicate MemoryEntry model** — `core/models.py` and `memory/models.py` had nearly identical models with different APIs | Two devs created without coordination | `core/models.py`, `memory/models.py` | Merged: kept `core/models.py` version with `estimate_tokens()` from memory version; deleted `memory/models.py` | Single source of truth |
| M2 | **ruff no rules selected** — empty `select` meant no linting | Omission in config | `pyproject.toml` | Added `select = ["E", "F", "I", "N", "W"]` | Basic linting now works |
| M3 | **Missing .gitignore** | Never created | Root | Created `.gitignore` with Python standards | No accidental commits of pycache/venv |
| M4 | **Unused dependencies** — `python-dotenv`, `watchdog`, `httpx` listed but never imported | Copy-pasted from template | `pyproject.toml` | Removed from dependencies | Cleaner dependency list |

### Low

| # | Bug | Root Cause | Files | Fix | Impact After Fix |
|---|-----|-----------|-------|-----|------------------|
| L1 | **18 Zone.Identifier files** — NTFS alternate data stream artifacts | Files downloaded from internet on Windows | Root | Deleted all 18 files | Clean project root |
| L2 | **Outdated projectStructure.txt** | Not updated as code evolved | Root | Deleted | No misleading documentation |
| L3 | **Missing root documentation files** | Never generated | Root | Created: AGENTS.md, CONTEXT.md, CONTRIBUTING.md, LICENSE, README.md, SECURITY.md | Project has standard OSS files |

---

## 4. Current Monorepo Architecture

### 4.1 `packages/core` — Core Agent System

**Purpose:** Everything the agent needs to function — no external dependencies beyond standard packages.

**Responsibilities:**
- Agent lifecycle (plan, execute, verify, loop)
- Tool system (definition, registration, execution, schema generation)
- Memory management (priority-based storage, compression, retrieval)
- Permission/safety layer (destructive operation confirmation)
- Model configuration and environment-based config
- All Pydantic models and exception hierarchy
- Utilities (JSON parsing, token estimation, AST editing, streaming)
- Future: workspace, filesystem, git, process, event, plugin systems

**Public Interfaces:**
- `AgentLoop` — main entry point for running the agent
- `Planner` — plan generation
- `Executor` — step execution
- `ToolRegistry` — tool registration and discovery
- `MemoryManager` — memory storage and retrieval
- `SafetyLayer` — operation confirmation
- `Config` — configuration singleton

**Internal Modules:**
- `agent/prompts/` — prompt builders (internal to Planner)
- `util/` — internal utilities

**Dependency Boundaries:**
- Core imports FROM: standard library, pydantic, ollama, libcst, rich
- Core imports TO: nothing — it's the leaf package
- Other packages import FROM core

### 4.2 `packages/cli` — CLI Commands and Services

**Purpose:** Command-line interface entry points and daemon services.

**Responsibilities:**
- Click-based CLI commands
- Daemon/service management
- Server registration

**Public Interfaces:**
- `commands/default.py:main` — main CLI command
- `commands/serve.py:serve` — serve command

**Internal Modules:**
- `services/daemon.py` — daemon lifecycle (stub)

**Dependency Boundaries:**
- CLI imports FROM: core, tui, click
- CLI is consumed by: root `main.py` (or run directly via `python -m packages.cli.src.commands.default`)

### 4.3 `packages/tui` — Terminal User Interface

**Purpose:** Text-based user interface for the agent.

**Responsibilities:**
- Display agent output to user
- Stream tokens in real-time
- Show plans, step results, verification status
- Handle user interrupt signals

**Public Interfaces:**
- `AgentCLI` — basic text-based CLI (print-based)
- `StreamingUI` — streaming-capable UI stub

**Internal Modules:**
- `ui/` — future UI components (currently empty)

**Dependency Boundaries:**
- TUI imports FROM: nothing (standalone — uses `print()`)
- TUI is consumed by: cli, core (via dependency injection into AgentLoop)

---

## 5. Core Architecture Design

### 5.1 Agent Layer

**Planner (`agent/planner.py`):**
- Creates a `PromptBuilder` instance to assemble the planning prompt
- Calls the strong LLM via `ollama.AsyncClient.generate()` with `format="json"`
  - **Note on Ollama vs Anthropic:** Both planner and executor use the `ollama` Python client. When the planner is configured with `anthropic/claude-3-opus` and a custom `planner_base_url`, the Ollama client sends HTTP requests to that endpoint using Ollama's API format. This works if the endpoint supports Ollama's API compatibility (e.g., running Claude via Ollama's `llama.cpp` backend, or proxying through OpenRouter). It does NOT use Anthropic's official Python SDK or API format.
- Parses JSON response into `Plan` Pydantic model
- Handles `json.JSONDecodeError` → `PlanningError` (retryable)
- Handles other exceptions via broad `except Exception` → `PlanningError` (retryable)
- Exports standalone `generate_summary()` async function for memory compression

**Executor (`agent/executor.py`):**
- For a given `PlanStep`, builds an execution prompt with tool schema
- Streams from local LLM via `stream_model_response()`
- Parses model output with `strict_json_parse()`
- Validates parsed JSON against tool's `input_schema`
- Calls `tool.execute()` and wraps result in `ExecutionResult`
- Handles `ValidationError` gracefully (returns failed result, not an exception)
- Raises `ExecutionError` for `TimeoutError`, `ConnectionError` (retryable)
- Raises `ExecutionError` for `json.JSONDecodeError` (retryable)

**Loop (`agent/loop.py`):**
- `AgentLoop.run(user_request)` → `AsyncGenerator[str, None]`
- Gets initial context from memory
- Generates plan via Planner
- For each step: execute → confirm (if destructive) → verify → retry → store in memory
- Handles SIGINT via `signal.signal()` for graceful interruption
- Tracks iteration count against `config.agent.max_iterations`

**Verifier (`agent/verifier.py`):**
- `Verifier.verify(step, result, context)` → `VerificationResult`
- Stub implementation: passes if `result.success` and no `result.output.error`
- Future: use LLM to verify success criteria against actual output

**Task/Plan Model (`models/models.py`):**
- `Plan` — objective, list of `PlanStep`, success_criteria, estimated_tokens
- `PlanStep` — tool_name, input dict, description, success_criteria, retry_policy, depends_on
- `ExecutionResult` — step_id, success, output (ToolOutput), tokens_used, duration_ms, verification_passed, error_context
- `VerificationResult` — passed (bool), reason (str) — defined in `agent/verifier.py`, not in models

**State Model:**
- No explicit state machine — state is implicit in `AgentLoop`:
  - PLANNING → EXECUTING → CONFIRMING → VERIFYING → RETRYING → COMPLETE
- `_interrupted` flag for graceful interruption

### 5.2 Tool Layer

**Tool Registry (`tool/registry.py`):**
- Global `registry` singleton
- `register(tool)` → adds to `_tools` dict, raises on duplicate
- `get(name)` → raises `ValidationError` if not found
- `get_schema_context(tool_names)` → generates prompt-friendly schema descriptions
- `register_default_tools()` → registers all built-in tools

**Tool Runtime:**
1. Executor gets tool by name: `tool = registry.get(step.tool_name)`
2. Gets schema: `tool.get_schema_snippet()`
3. LLM generates JSON matching the schema
4. Validates: `validated_input = tool.validate_input(parsed_json)`
5. Executes: `output = tool.execute(validated_input)`

**Permissions:**
- `SafetyLayer.requires_confirmation(tool_name, output)` — checks if tool is in `require_confirmation_for` list or if preview is large (>500 chars)
- `SafetyLayer.confirm(preview)` — shows diff preview and asks user via `rich.prompt.Confirm`

**Sandboxing:**
- File operations validate paths against `config.safety.project_root` using `Path.is_relative_to()`
- Future: process sandboxing via subprocess with restricted permissions

**Execution Lifecycle:**
1. Model generates tool input JSON
2. Schema validation
3. Safety check (confirmation if destructive)
4. Tool execution
5. Result wrapping in ToolOutput
6. Verification (optional)
7. Memory storage

### 5.3 Memory Layer

**Memory Storage:**
- `entries: list[MemoryEntry]` — in-memory list
- Each entry has: id, content, priority (CRITICAL/HIGH/LOW), timestamp, tags, metadata

**Retrieval (`get_context`):**
- Always returns CRITICAL entries first
- Then HIGH entries
- Then LOW summaries (filtered by query relevance if query provided)
- Truncates at 80% of `context_window` if over budget
- Token estimation uses `len(text)//4` (chars/4 heuristic) — see Technical Debt #6

**Summarization (`_compress`):**
- Triggered when total estimated tokens > `memory_compression_threshold` (6000 estimated tokens, based on `len(text)//4` heuristic, not real tokenizer)
- Groups LOW priority entries by primary tag
- For groups with ≥3 entries, calls `generate_summary()` (LLM-based via Ollama)
- Replaces individual LOW entries with `MemorySummary`
- Summary contains: tag_group, summary_text, entry_count, time_range

**Persistence:**
- Currently in-memory only — no persistence layer
- Future: SQLite-backed via `packages/core/src/database/`

### 5.4 Context Layer

**Prompt Assembly:**
- `PromptBuilder.build_planning_prompt(request, context)` → assembles prompt with:
  - System instruction
  - User request
  - Context from memory
  - JSON schema for expected response

**Context Compression:**
- Memory context is assembled in priority order
- Truncated if token estimate > 80% of budget
- Token estimation: `len(text) // 4 + 10` (approximate heuristic, not real tokenizer)

**Token Budgeting:**
- Planner: `config.model.planner_max_tokens` (4096)
- Executor: `config.model.executor_max_tokens` (2048)
- Memory: `config.agent.context_window` (8192) with compression threshold at 6000

### 5.5 Workspace Layer (Future)

**Workspace Abstraction:**
- Currently: `config.safety.project_root` (Path)
- Future: workspace detection, multi-root support, file watching

**Project Discovery:**
- Not implemented — `project/project.py` is a stub

**Configuration Loading:**
- Currently: env vars only
- Future: `pyproject.toml`, `.opencode.json`, `.env` loading

**File Indexing:**
- Not implemented — `filesystem/filesystem.py` is a stub

### 5.6 Event System (Future)

**Event Bus Architecture:**
- Not implemented — `event/event.py` is a stub
- Future: observer pattern with typed event classes, async dispatch

**Event Types:**
- Future: PlanGenerated, StepStarted, StepCompleted, StepFailed, ToolCalled, ToolCompleted, MemoryUpdated, etc.

**Publisher/Subscriber:**
- Future: plugins subscribe to events, core publishes events

### 5.7 Git Integration (Future)

**Status:**
- Not implemented — `git/git.py` is a stub
- Future: `git status`, `git diff`, `git log` wrappers

**Checkpointing:**
- Future: auto-commit before destructive operations

**Rollback Strategy:**
- Future: reset to last checkpoint on failure

---

## 6. Dependency Graph

### Current Dependency Graph (Post-Restructure)

```
main.py
  ├── packages.core.src.config.config
  ├── packages.core.src.tool.registry
  ├── packages.core.src.agent.loop
  └── packages.tui.src.cli

packages.core.src.agent.loop
  ├── packages.core.src.config.config
  ├── packages.core.src.models.models
  ├── packages.core.src.exceptions.exceptions
  ├── packages.core.src.agent.planner
  ├── packages.core.src.agent.executor
  ├── packages.core.src.agent.verifier
  ├── packages.core.src.memory.manager
  └── packages.core.src.permission.confirmation

packages.core.src.agent.planner
  ├── packages.core.src.config.config
  ├── packages.core.src.models.models
  ├── packages.core.src.exceptions.exceptions
  └── packages.core.src.agent.prompts.builder

packages.core.src.agent.executor
  ├── packages.core.src.config.config
  ├── packages.core.src.models.models
  ├── packages.core.src.exceptions.exceptions
  ├── packages.core.src.tool.registry
  ├── packages.core.src.util.parsing
  └── packages.core.src.util.streaming

packages.core.src.tool.registry
  ├── packages.core.src.models.models
  ├── packages.core.src.tool.base
  └── packages.core.src.exceptions.exceptions

packages.core.src.tool.file_ops
  ├── packages.core.src.tool.base
  ├── packages.core.src.config.config
  └── packages.core.src.util.ast_edits

packages.core.src.memory.manager
  ├── packages.core.src.config.config
  ├── packages.core.src.models.models
  ├── packages.core.src.util.parsing
  └── packages.core.src.agent.planner (generate_summary)

packages.core.src.permission.confirmation
  ├── packages.core.src.config.config
  └── packages.core.src.models.models
```

### Circular Dependency Analysis
- **No circular dependencies** exist in the current structure
- The original circular import (`memory → agent.planner → memory`) was resolved by making `generate_summary` a standalone function

### Dependency Reduction Opportunities
1. **Memory → Planner dependency**: `memory/manager.py` imports `generate_summary` from `agent/planner.py`. This is a pragmatic expedient (see Section 8 for rationale). Could be refactored to:
   - Event-based: memory emits "compress" event, planner subscribes
   - DI-based: `MemoryManager` receives a `summarizer` callable in constructor
2. **Tool → Config dependency**: `tool/file_ops.py` imports `config` from `config/config.py`. Could be refactored to receive config via constructor.
3. **CLI → Core dependency**: Root `main.py` imports deeply into `packages.core.src.agent.loop`. A facade/`__init__.py` re-export in `packages/core/__init__.py` would simplify this.

---

## 7. Provider Architecture (Future)

The provider system is not implemented. Below is the recommended design:

```
packages/core/src/providers/
├── __init__.py
├── base.py              # Abstract Provider class
├── openai.py            # OpenAI provider (GPT-4, etc.)
├── anthropic.py         # Anthropic provider (Claude)
├── google.py            # Google provider (Gemini)
├── openrouter.py        # OpenRouter aggregator
└── ollama.py            # Local Ollama provider
```

**Provider Interface (recommended):**
```python
class Provider(ABC):
    name: str
    model: str
    base_url: str | None

    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> str: ...

    @abstractmethod
    async def generate_stream(self, prompt: str, on_token: Callable, **kwargs) -> str: ...

    @abstractmethod
    async def generate_with_tools(self, prompt: str, tools: list[Tool], **kwargs) -> ToolCallResult: ...

    @abstractmethod
    def count_tokens(self, text: str) -> int: ...
```

**Failover Strategy:**
- Primary → secondary → fallback provider chain
- Circuit breaker pattern (3 failures → 30s cooldown)
- Automatic retry with exponential backoff

---

## 8. Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| **Mutable Config (removed frozen=True)** | CLI flags need to override config at runtime; frozen dataclasses prevented this |
| **`generate_summary` as standalone function** (not DI) | Broke circular import between memory and planner. Chosen over dependency injection because (a) memory already had a direct dependency on planner, (b) DI would require changing `MemoryManager.__init__` and all callers, (c) the coupling is one-directional (memory → planner). **Preferred future state:** make `MemoryManager` accept a `summarizer: Callable` in constructor, removing the hard import. |
| **Relative imports within packages** | Preferred over absolute imports for package encapsulation; all intra-package imports use `..` syntax |
| **Root `main.py` as CLI entry** | Simpler than installing a console_scripts entry point; Python adds CWD to sys.path, so `packages.*` imports work. `packages/cli/src/commands/default.py` is a redundant duplicate — one should be deleted. |
| **Skeleton stubs for future modules** | Match opencode's layout exactly; stubs are placeholder files, not empty directories |
| **Deleted `memory/models.py`** | Eliminated duplicated MemoryEntry model; merged `estimate_tokens()` into single source |
| **Ollama client for both planner and executor** | Both LLM calls use `ollama.AsyncClient.generate()` regardless of model. For remote models (e.g., Claude via OpenRouter), the Ollama client sends HTTP to `planner_base_url` using Ollama's request format. This works if the endpoint has Ollama API compatibility. A proper provider abstraction (Section 7) would decouple this. |
| **In-memory only (no persistence)** | Simplicity for MVP; full memory persistence will require a database layer |

---

## 9. File Inventory (Final Deliverables)

The complete directory tree in Section 2.1 lists all files post-migration. Breaking down by category:

| Category | Count | Files |
|----------|-------|-------|
| Core source files | 16 | planner.py, executor.py, loop.py, verifier.py, builder.py, config.py, exceptions.py, models.py, schema.py, base.py, registry.py, file_ops.py, shell.py, search.py, manager.py, confirmation.py |
| CLI source files | 2 | default.py, serve.py |
| TUI source files | 2 | cli.py, streaming.py |
| Skeleton stubs | 10 | session.py, project.py, filesystem.py, git.py, plugin.py, process.py, event.py, workspace.py, daemon.py (8 core stubs + 1 cli stub + 1 additional) |
| `__init__.py` files | 25 | One per package directory |
| Root documentation | 8 | AGENTS.md, CONTEXT.md, CONTRIBUTING.md, LICENSE, README.md, SECURITY.md, .gitignore, .editorconfig |
| Root entry point | 1 | main.py |
| Configuration | 1 | pyproject.toml |
| **Total** | **~65 files** | ~1,100 lines Python + ~250 lines documentation/meta |

Note on the "6 missing modules created" objective (Section 1): these are `verifier.py`, `builder.py`, `cli.py`, `streaming.py`, `shell.py`, `search.py`. The first 4 were genuinely missing imports; `shell.py` and `search.py` existed as imports in `registry.py` but had no implementations.
