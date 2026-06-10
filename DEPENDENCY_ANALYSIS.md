# KodeAgent — Dependency Analysis

**Date:** 2026-06-10
**Type:** Post-restructure dependency audit

---

## 1. External (PyPI) Dependencies

### Production Dependencies

| Package | Version | Purpose | Used By | Import Style | Criticality |
|---------|---------|---------|---------|-------------|-------------|
| **pydantic** | >=2.5 | Data validation, JSON schema generation, BaseModel | `models.py`, `tool/base.py`, `tool/file_ops.py` | `from pydantic import BaseModel, Field` | 🔴 **Critical** — 5 files depend on it |
| **ollama** | >=0.1.7 | Ollama LLM API client (generate, generate_stream) | `planner.py`, `executor.py`, `streaming.py` | `from ollama import AsyncClient` | 🔴 **Critical** — 3 files depend on it |
| **libcst** | >=1.1.0 | Python Concrete Syntax Tree parsing and manipulation | `file_ops.py`, `ast_edits.py` | `import libcst as cst` | 🟡 Medium — only AST editing needs it |
| **rich** | >=13.7 | Rich terminal output, Confirm.ask prompts | `confirmation.py` | `from rich.prompt import Confirm` | 🟢 Low — single use; could use plain `input()` |
| **click** | >=8.1 | CLI argument parsing, command decorators | `main.py`, `default.py`, `serve.py` | `import click` | 🟡 Medium — only CLI entry points |

**Total production deps:** 5 (down from 8 — removed `python-dotenv`, `watchdog`, `httpx`)

### Dev Dependencies

| Package | Version | Purpose | Status |
|---------|---------|---------|--------|
| **pytest** | >=7.4 | Test framework | Not yet used (no tests written) |
| **pytest-asyncio** | >=0.23 | Async test support | Not yet used |
| **mypy** | >=1.8 | Static type checking | Not yet run (strict mode enabled) |
| **ruff** | >=0.1 | Linter and formatter | Configured with E/F/I/N/W rules |

---

## 2. Internal Module Dependency Graph

```
Legend:
  ──→  imports from
  ┌─┐  module name

                    ┌─────────────┐
                    │   main.py   │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
       ┌──────────┐ ┌──────────┐ ┌──────────┐
       │  config  │ │ registry │ │ AgentCLI │
       └──────────┘ └────┬─────┘ └──────────┘
                          │
                          ▼
                   ┌──────────────┐
              ┌────│ AgentLoop    │────┐
              │    └──────────────┘    │
              │                       │
     ┌────────┴────────┐     ┌────────┴────────┐
     ▼                 ▼     ▼                 ▼
┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────┐
│ Planner  │    │ Executor │    │ Verifier │    │ MemoryManager│
└────┬─────┘    └────┬─────┘    └──────────┘    └──────┬───────┘
     │               │                                 │
     ▼               ▼                                 ▼
┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────┐
│Prompts   │    │ registry │    │ Config   │    │ Config       │
│Builder   │    └────┬─────┘    └──────────┘    │ Models       │
└──────────┘         │                          │ Parsing      │
                     ▼                          │ Planner      │
              ┌──────────┐                      └──────────────┘
              │  Tool    │
              │  Base    │
              └────┬─────┘
                   │
     ┌─────────────┼─────────────┐
     ▼             ▼             ▼
┌──────────┐ ┌──────────┐ ┌──────────┐
│ FileOps  │ │  Shell   │ │  Search  │
│   Tool   │ │   Tool   │ │   Tool   │
└────┬─────┘ └──────────┘ └──────────┘
     │
     ▼
┌──────────┐
│ AST Edit │
│ Utils    │
└──────────┘
```

### 2.1 Dependency Chain Depth

| Module | Depth | Dependencies | Dependents |
|--------|-------|-------------|------------|
| `config` | 0 (leaf) | None | tool/file_ops, agent/planner, agent/executor, agent/loop, memory/manager, permission/confirmation |
| `exceptions` | 0 (leaf) | None | agent/planner, agent/executor, tool/base, tool/registry, util/parsing, agent/loop |
| `models` | 0 (leaf) | pydantic | tool/base, tool/registry, agent/planner, agent/executor, agent/loop, memory/manager, permission/confirmation, agent/verifier |
| `util/parsing` | 0 (leaf) | exceptions | executor, memory/manager |
| `util/ast_edits` | 0 (leaf) | libcst, difflib | tool/file_ops |
| `util/streaming` | 0 (leaf) | ollama | agent/executor |
| `agent/prompts` | 0 (leaf) | None | agent/planner |
| `tool/base` | 1 | models, exceptions | tool/registry, tool/file_ops |
| `tool/registry` | 2 | models, exceptions, tool/base | agent/executor, main.py |
| `tool/file_ops` | 2 | tool/base, config, util/ast_edits | tool/registry |
| `tool/shell` | 1 | tool/base | tool/registry |
| `tool/search` | 1 | tool/base | tool/registry |
| `permission` | 1 | config, models | agent/loop |
| `memory/manager` | 2 | config, models, parsing, agent/planner | agent/loop |
| `agent/planner` | 2 | config, models, exceptions, prompts | agent/loop, memory/manager |
| `agent/executor` | 3 | config, models, exceptions, registry, parsing, streaming | agent/loop |
| `agent/verifier` | 1 | models | agent/loop |
| `agent/loop` | 4 | config, models, exceptions, planner, executor, verifier, memory, permission | main.py |
| `tui/cli` | 0 (leaf) | None | main.py |
| `tui/streaming` | 0 (leaf) | None | (not imported in active code) |

### 2.2 Circular Dependency Analysis

**Before fix:**
```
memory/manager.py ──→ agent/planner.py (generate_summary)
     ↑                                    │
     └────────────────────────────────────┘
     (circular: memory imports planner, planner could import memory)
```

**After fix:**
```
memory/manager.py ──→ agent/planner.py (generate_summary standalone function)
                       (Planner class does NOT import memory)

agent/planner.py ──→ agent/prompts/builder.py (one-way, no cycle)
```

**Result:** ✅ No circular dependencies remain.

### 2.3 Cross-Package Dependencies

| Source Package | Target Package | Import Path | Notes |
|---------------|---------------|-------------|-------|
| `main.py` (root) | `packages.core` | `packages.core.src.config.config` | 4-level deep import |
| `main.py` (root) | `packages.tui` | `packages.tui.src.cli` | 3-level deep import |
| `cli/src/commands/default.py` | `packages.core` | `packages.core.src.*` | Same as main.py |
| `cli/src/commands/default.py` | `packages.tui` | `packages.tui.src.cli` | Same as main.py |

**Observations:**
- The import paths from root `main.py` into packages are deep and fragile
- A facade layer in `packages/core/__init__.py` and `packages/tui/__init__.py` would simplify this

**Recommended facade:**
```python
# packages/core/__init__.py
from .src.agent.loop import AgentLoop
from .src.config.config import config
from .src.tool.registry import register_default_tools

# packages/tui/__init__.py
from .src.cli import AgentCLI
from .src.streaming import StreamingUI
```

Then root `main.py` becomes:
```python
from packages.core import AgentLoop, config, register_default_tools
from packages.tui import AgentCLI
```

---

## 3. Dependency Reduction Opportunities

### 3.1 Remove `rich` Dependency

**Current:** `SafetyLayer.confirm()` uses `rich.prompt.Confirm`
**Alternative:** `input("Apply? (y/N): ").strip().lower() == 'y'`
**Savings:** Remove 1 dependency
**Risk:** Low — confirmation prompt is a simple UX choice

### 3.2 Remove `click` from Core

**Current:** `click` is only used in CLI entry points (`main.py`, `default.py`, `serve.py`)
**Alternative:** Already correctly placed — `click` is not in core's imports
**Status:** ✅ Correct separation

### 3.3 Remove `libcst` if AST Editing is Optional

**Current:** Only `file_ops.py` and `ast_edits.py` use `libcst`
**Alternative:** Make AST editing a conditional import with a fallback to line-based editing
**Savings:** Remove heavy dependency (libcst is ~5MB)
**Risk:** Medium — AST editing is a core feature

### 3.4 Consolidate Ollama Dependencies

**Current:** 3 files import `ollama.AsyncClient` directly
**Alternative:** Create a provider abstraction layer (see Provider Architecture in ARCHITECTURE_HANDOFF.md)
**Benefit:** Decouple from Ollama; support multiple providers

---

## 4. Proposed Restructuring of Imports

### 4.1 Create Package Facades

```
packages/core/__init__.py:
  - re-export AgentLoop, config, register_default_tools

packages/tui/__init__.py:
  - re-export AgentCLI, StreamingUI
```

### 4.2 Current vs Proposed Import Paths

| Current | Proposed (with facades) |
|---------|------------------------|
| `from packages.core.src.config.config import config` | `from packages.core import config` |
| `from packages.core.src.agent.loop import AgentLoop` | `from packages.core import AgentLoop` |
| `from packages.core.src.tool.registry import register_default_tools` | `from packages.core import register_default_tools` |
| `from packages.tui.src.cli import AgentCLI` | `from packages.tui import AgentCLI` |

---

## 5. Dependency Inventory

### 5.1 Import Statements by File

| File | Imports (external) | Imports (internal) |
|------|-------------------|-------------------|
| `main.py` | click, asyncio, sys, pathlib | config, registry, AgentLoop, AgentCLI |
| `config/config.py` | os, pathlib, dataclasses | None |
| `exceptions/exceptions.py` | None | None |
| `models/models.py` | pydantic, enum, typing, datetime, uuid | None |
| `models/schema.py` | pydantic, uuid, datetime, typing | None |
| `tool/base.py` | abc, typing | models, exceptions |
| `tool/registry.py` | typing | models, tool/base, exceptions |
| `tool/file_ops.py` | pathlib, typing, pydantic, libcst | tool/base, config, util/ast_edits |
| `tool/shell.py` | None | tool/base |
| `tool/search.py` | None | tool/base |
| `memory/manager.py` | collections | config, models, parsing, agent/planner |
| `permission/confirmation.py` | asyncio, rich | config, models |
| `agent/planner.py` | json, ollama | config, models, exceptions, prompts |
| `agent/executor.py` | time, json, typing, ollama | config, models, exceptions, registry, parsing, streaming |
| `agent/loop.py` | asyncio, signal, typing | config, models, exceptions, planner, executor, verifier, memory, permission |
| `agent/verifier.py` | None | models |
| `agent/prompts/builder.py` | None | None |
| `util/parsing.py` | json, re | exceptions |
| `util/streaming.py` | typing, ollama | None |
| `util/ast_edits.py` | difflib, libcst | None |
| `tui/src/cli.py` | None | None |
| `tui/src/streaming.py` | None | None |
| `cli/commands/default.py` | click, asyncio, sys, pathlib | Same as main.py |
| `cli/commands/serve.py` | click | None |
| `cli/services/daemon.py` | None | None |

### 5.2 Python Standard Library Usage

| Module | Used By | Purpose |
|--------|---------|---------|
| `os` | config | Environment variable access |
| `pathlib.Path` | config, file_ops, main, cli | Path manipulation, `.is_relative_to()` |
| `dataclasses` | config | `@dataclass`, `field()` |
| `abc` | tool/base | `ABC`, `abstractmethod` |
| `enum` | models | `Enum`, `auto` |
| `typing` | models, tool/base, tool/registry, multiple | Type hints |
| `datetime` | models | Timestamps |
| `uuid` | models | UUID generation |
| `json` | planner, executor, parsing | JSON serialization |
| `re` | parsing | Regex |
| `time` | executor | Duration measurement |
| `asyncio` | main, loop, permission | Async runtime |
| `signal` | loop | SIGINT handler |
| `collections.defaultdict` | memory | Entry grouping |
| `difflib.unified_diff` | ast_edits | Diff generation |
| `copy` | — | Not currently used |

---

## 6. Optimization Recommendations

### 6.1 Immediate (Low Effort, High Impact)

1. **Create facade exports** in `packages/core/__init__.py` to shorten import paths
2. **Remove `rich` dependency** by using plain `input()` in SafetyLayer
3. **Remove stub tools from `register_default_tools()`** until implemented

### 6.2 Short-term (Medium Effort)

1. **Implement provider abstraction** to decouple from `ollama` directly
2. **Replace `len(text)//4` token estimation** with `tiktoken`
3. **Add `api_key` field** to `ModelConfig` for remote providers

### 6.3 Long-term (High Effort)

1. **Remove `libcst` if AST editing becomes optional** or replace with a lighter parser
2. **Full dependency inversion** — all dependencies injected via constructor (currently mixed: some are injected, some are imported)
3. **Plugin system** — tools become plugins loaded via entry points
