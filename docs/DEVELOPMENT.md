# KodeAgent Development Guide

## Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com) (for running local models)
- Git

## Setup

```bash
# Clone
git clone <repo-url>
cd kodeagent

# Virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install pydantic>=2.5 ollama>=0.1.7 libcst>=1.1.0 rich>=13.7 click>=8.1

# Install dev dependencies
pip install pytest>=7.4 pytest-asyncio>=0.23 mypy>=1.8 ruff>=0.1

# Pull the default executor model
ollama pull qwen2.5-coder:7b
```

## Project Layout

```
kodeagent/
├── main.py                         # CLI entry point
├── pyproject.toml                  # Dependencies, tool config
│
└── packages/
    ├── core/src/                   # Agent system
    │   ├── agent/                  # Planner, executor, loop, verifier
    │   │   └── prompts/            # Prompt templates
    │   ├── config/                 # Configuration
    │   ├── exceptions/             # Exception hierarchy
    │   ├── models/                 # Pydantic data models
    │   ├── tool/                   # Tool system
    │   ├── memory/                 # Memory management
    │   ├── permission/             # Safety layer
    │   ├── util/                   # Utilities
    │   ├── session/                # (stub)
    │   ├── project/                # (stub)
    │   ├── filesystem/             # (stub)
    │   ├── git/                    # (stub)
    │   ├── plugin/                 # (stub)
    │   ├── process/                # (stub)
    │   ├── event/                  # (stub)
    │   ├── workspace.py            # (stub)
    │   └── tests/                  # (empty)
    ├── cli/src/                    # CLI commands
    │   ├── commands/               # default.py, serve.py
    │   └── services/               # daemon.py (stub)
    ├── tui/src/                    # Terminal UI
    └── llm/ / server/ / app/ / web/ / desktop/ / sdk/ / plugin/ / docs/
```

## Running

```bash
# Basic usage
python main.py --project-root . "your request here"

# With verbose logging
python main.py --verbose --project-root . "your request"

# With custom models
PLANNER_MODEL=qwen2.5-coder:7b PLANNER_BASE_URL=http://localhost:11434 \
  python main.py --project-root . "your request"
```

## Code Standards

### Type Hints
All public interfaces must have complete type hints. Use `| None` for optional types (Python 3.10+ syntax).

```python
def execute(self, input: I, timeout: int | None = None) -> O: ...
```

### Imports
- Within `packages/core/src/`, use relative imports: `from ..config.config import config`
- Cross-package imports use absolute paths: `from packages.core.src.agent.loop import AgentLoop`
- Standard library imports first, then third-party, then internal

### Error Handling
- Do not use bare `except:` — always specify exception types
- If catching broad `Exception`, re-raise `KeyboardInterrupt` and `SystemExit`:
  ```python
  except Exception as e:
      if isinstance(e, (KeyboardInterrupt, SystemExit)):
          raise
      # handle error
  ```
- Raise `AgentError` subclasses for agent-specific errors
- Mark retryable errors: `retryable=True` in the exception constructor

### Async Conventions
- All I/O-bound methods are async
- Streaming endpoints are `AsyncGenerator`
- Tool execution is synchronous (tools are short-lived operations)

### Tools
- Every tool extends `Tool[InputModel, OutputModel]`
- Input models extend `ToolInput` (Pydantic, `extra="forbid"`)
- Output is always `ToolOutput(success=bool, data=..., error=...)`
- Side-effect-free tools set `side_effects = False`
- Destructive tools set `requires_confirmation = True`

### Models
- All data models use Pydantic `BaseModel`
- Use `Field(default_factory=...)` for mutable defaults
- Use `field_validator` for input validation
- Use `ConfigDict(extra="forbid")` on input models to reject unknown fields

## Adding a New Tool

1. Define an input model extending `ToolInput`
2. Define a tool class extending `Tool[InputModel, ToolOutput]`
3. Set `name`, `description`, `input_schema`, `output_schema`
4. Implement `execute()`
5. Register in `register_default_tools()` in `tool/registry.py`

```python
from ..tool.base import Tool, ToolInput, ToolOutput
from pydantic import Field

class MyInput(ToolInput):
    param: str = Field(..., description="Description of param")

class MyTool(Tool[MyInput, ToolOutput]):
    name = "my_tool"
    description = "Does something useful"
    input_schema = MyInput
    output_schema = ToolOutput
    side_effects = False

    def execute(self, input: MyInput) -> ToolOutput:
        result = do_something(input.param)
        return ToolOutput(success=True, data={"result": result})
```

## Testing

Tests go in `packages/core/tests/`. No tests have been written yet.

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=packages.core.src

# Run specific test file
pytest packages/core/tests/test_memory.py
```

### Testing Guidelines
- Unit tests for each module in `packages/core/src/`
- Async tests use `pytest-asyncio`
- Mock Ollama calls with `unittest.mock` to avoid requiring a running model
- Memory tests should verify compression logic without LLM calls

## Linting & Type Checking

```bash
# Run ruff linter
ruff check packages/

# Run mypy type checker
mypy packages/

# Run both
ruff check packages/ && mypy packages/
```

Ruff is configured in `pyproject.toml` with rules: E, F, I, N, W.

Mypy runs in strict mode (`strict = true`, `disallow_untyped_defs = true`).

## Current Technical Priorities

### Immediate (High Priority)
1. Implement `RunCommandTool` and `CodeSearchTool`
2. Remove redundant CLI entry point (`packages/cli/src/commands/default.py` or keep `main.py`)
3. Add `api_key` field to `ModelConfig` for remote providers
4. Add retry backoff with exponential delay
5. Add atomic file writes with `.bak` backup

### Short-term (Medium Priority)
1. Replace `len(text)//4` with `tiktoken` for accurate token counting
2. Implement real LLM-based verifier
3. Improve prompt builder with templates
4. Write unit tests
5. Set up GitHub Actions CI

### Long-term (Low Priority)
1. Implement provider abstraction layer
2. Implement workspace, git, filesystem modules
3. Plugin system
4. Server and SDK
5. Desktop and web applications

## Architecture Decisions

| Decision | Rationale |
|----------|-----------|
| Mutable config (not frozen) | CLI `--project-root` flag needs to override config at runtime |
| `generate_summary` as standalone function | Breaks circular import between memory and planner; future: DI |
| Relative imports within packages | Encapsulation; all intra-package imports use `..` syntax |
| Root `main.py` as CLI entry | Python adds CWD to sys.path; `packages.*` imports work without package install |
| Stubs for future modules | Match opencode layout; placeholder files, not empty directories |
| Ollama client for both models | Both planner and executor use `ollama.AsyncClient.generate()` — the client sends HTTP to the configured base URL regardless of model name |

## Common Issues

### "No module named 'libcst'"
`libcst` is required for AST editing. Install it: `pip install libcst`

### "Connection refused" when running
Ollama is not running. Start it: `ollama serve` (in a separate terminal)

### "Unknown tool" errors
The tool registry only has 5 tools registered. If the planner generates a step with an unknown tool name, the executor will raise `ValidationError`. Check `registry.list_available()` for active tools.

### Model not found
The executor model must be pulled before use: `ollama pull qwen2.5-coder:7b`
