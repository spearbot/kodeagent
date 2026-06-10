# KodeAgent Architecture

## Overview

KodeAgent is a structured coding agent built around a three-stage pipeline: **Plan → Execute → Verify**. Each stage has a distinct responsibility and uses a dedicated LLM (or the same LLM configured differently).

The codebase is organized as a monorepo under `packages/`, mirroring opencode's architectural pattern:

```
packages/
├── core/      — All agent business logic
├── cli/       — CLI entry points and daemon services
├── tui/       — Terminal user interface components
├── llm/       — (future) Provider abstraction layer
├── server/    — (future) HTTP API server
├── app/       — (future) Web application
├── web/       — (future) Landing page
├── desktop/   — (future) Desktop application
├── sdk/       — (future) Public SDK
├── plugin/    — (future) Plugin system
└── docs/      — Documentation
```

Only `packages/core`, `packages/cli`, and `packages/tui` contain functional code. All other packages are skeleton stubs for future development.

---

## Agent Layer

### Planner (`packages/core/src/agent/planner.py`)

Generates a structured execution plan from a user request and memory context.

**Input:** `user_request: str`, `context: str` (from memory)
**Output:** `Plan` (Pydantic model)
**Model:** Configurable via `PLANNER_MODEL` / `PLANNER_BASE_URL` (default: `anthropic/claude-3-opus`)

The planner:
1. Assembles a prompt via `PromptBuilder.build_planning_prompt()`
2. Calls the LLM with `format="json"` for structured output
3. Parses the JSON response into a `Plan` model
4. Raises `PlanningError` (retryable) on failure

Also exports `generate_summary()` — a standalone async function used by the memory system to compress low-priority entries.

### Executor (`packages/core/src/agent/executor.py`)

Executes a single plan step by generating tool input via LLM, validating it, and dispatching to a registered tool.

**Input:** `PlanStep`, `context: str`
**Output:** `ExecutionResult` (Pydantic model)
**Model:** Configurable via `EXECUTOR_MODEL` / `EXECUTOR_BASE_URL` (default: `qwen2.5-coder:7b` via Ollama)

The executor:
1. Looks up the tool from `ToolRegistry` by name
2. Gets the tool's schema description via `get_schema_snippet()`
3. Builds a prompt with the step description, schema, and context
4. Streams the LLM response token-by-token
5. Parses JSON from the response using `strict_json_parse()`
6. Validates the parsed JSON against the tool's `input_schema`
7. Calls `tool.execute(validated_input)`
8. Wraps the result in `ExecutionResult` with timing and token estimates

### Loop (`packages/core/src/agent/loop.py`)

Orchestrates the full agent lifecycle as an async generator.

```
AgentLoop.run(request) → AsyncGenerator[str, None]
  1. Get context from memory
  2. Generate plan via Planner
  3. For each step:
     a. Execute via Executor
     b. Confirm if destructive (SafetyLayer)
     c. Verify result (Verifier)
     d. Retry if failed and policy allows
     e. Store in memory
  4. Yield status strings
```

### Verifier (`packages/core/src/agent/verifier.py`)

Validates execution results against success criteria. Currently a stub implementation:

- Returns `passed=False` if `result.success` is `False` or `result.output.error` exists
- Returns `passed=True` otherwise
- No LLM-based verification is performed yet

---

## Tool Layer

### Tool Base (`packages/core/src/tool/base.py`)

Generic abstract base class:

```python
class Tool(ABC, Generic[I, O]):
    name: str
    description: str
    input_schema: Type[I]   # Subclass of ToolInput (Pydantic)
    output_schema: Type[O]  # Subclass of ToolOutput (Pydantic)

    @abstractmethod
    def execute(self, input: I) -> O: ...

    def get_schema_snippet(self) -> str: ...
    def validate_input(self, raw_input: dict) -> I: ...
```

### Tool Registry (`packages/core/src/tool/registry.py`)

Global singleton for tool registration and discovery:

- `register(tool)` — adds a tool; raises on duplicate names
- `get(name)` — retrieves a tool; raises `ValidationError` if not found
- `list_available()` — returns registered tool names
- `get_schema_context(names)` — generates combined schema snippets for prompt injection

### Implemented Tools

#### ListFilesTool
- **Name:** `list_files`
- **Input:** `directory` (str), `pattern` (str, optional glob)
- **Path safety:** Validates path is within `project_root`

#### ReadFileTool
- **Name:** `read_file`
- **Input:** `path` (str), `max_lines` (int, optional)
- **Path safety:** Validates path is within `project_root`

#### EditFileTool
- **Name:** `edit_file`
- **Input:** `path` (str), `edits` (list of `EditOperationInput`), `preview_only` (bool)
- **Safety:** Requires confirmation, shows diff preview
- **AST validation:** Re-parses via libcst after edit to ensure syntax validity
- **Restriction:** Only `.py` files

### Stub Tools

#### RunCommandTool
- **Name:** `run_command`
- **Status:** Input schema defined; execution returns "not yet implemented"

#### CodeSearchTool
- **Name:** `code_search`
- **Status:** Input schema defined; execution returns "not yet implemented"

---

## Memory Layer

### Memory Manager (`packages/core/src/memory/manager.py`)

In-memory storage with priority-based retrieval and automatic compression.

**Data model:**
- `MemoryEntry` — content, priority (CRITICAL/HIGH/LOW), timestamp, tags, metadata
- `MemorySummary` — tag group, LLM-generated summary, entry count, time range

**Operations:**
- `add(content, priority, tags)` — creates entry; triggers compression if threshold exceeded
- `get_context(query)` — assembles context string in priority order; truncates at 80% of `context_window`
- `_compress()` — groups LOW entries by tag; for groups ≥3, calls `generate_summary()` via LLM

**Token estimation:** Uses `len(text) // 4` heuristic (not a real tokenizer).

---

## Safety Layer

### SafetyLayer (`packages/core/src/permission/confirmation.py`)

User confirmation for destructive operations:

- `requires_confirmation(tool_name, output)` — checks if tool is in the confirmation list or preview exceeds 500 chars
- `confirm(preview)` — displays diff and uses Rich's `Confirm.ask` for user input

Path validation is enforced at the tool input level via Pydantic validators.

---

## Configuration

### Config (`packages/core/src/config/config.py`)

Mutable dataclass hierarchy with environment variable overrides:

- `ModelConfig` — planner/executor model names, base URLs, max tokens, temperature
- `AgentConfig` — max iterations, retries, context window, memory threshold, feature flags
- `SafetyConfig` — project root, allowed directories, forbidden commands, confirmation policies

Module-level singleton: `config = Config.from_env()`

---

## Exception Hierarchy

```
AgentError (base)
├── PlanningError      — retryable
├── ExecutionError     — retryable
├── ValidationError    — not retryable
├── SafetyError        — not retryable
├── ContextOverflowError
└── InterruptError     — not retryable
```

---

## Utilities

### `util/streaming.py`
Async generator wrapping Ollama's streaming API with an `on_token` callback.

### `util/parsing.py`
- `strict_json_parse(text)` — extracts JSON from markdown fences, parses, raises `ValidationError`
- `estimate_tokens(text)` — `len(text) // 4 + 10` heuristic

### `util/ast_edits.py`
- `apply_structural_edit(tree, edit)` — line-based insert/replace/delete with libcst re-parse
- `generate_diff_preview(original, modified, filepath)` — unified diff string

---

## Package Dependency Flow

```
main.py
  ├── packages.core (config, agent, tools, memory, permission, models, exceptions)
  └── packages.tui (AgentCLI)

packages.core.agent.loop
  ├── packages.core.agent.planner
  ├── packages.core.agent.executor
  │     ├── packages.core.tool.registry
  │     │     ├── packages.core.tool.base
  │     │     └── packages.core.tool.file_ops
  │     ├── packages.core.util.parsing
  │     └── packages.core.util.streaming
  ├── packages.core.agent.verifier
  ├── packages.core.memory.manager
  │     ├── packages.core.util.parsing
  │     └── packages.core.agent.planner (generate_summary)
  └── packages.core.permission.confirmation
```

No circular dependencies exist. All intra-package imports use relative `..` syntax.

---

## Future Architecture

### Provider System
A provider abstraction layer will decouple the agent from Ollama:

```python
class Provider(ABC):
    async def generate(self, prompt, **kwargs) -> str: ...
    async def generate_stream(self, prompt, on_token, **kwargs) -> str: ...
    async def generate_with_tools(self, prompt, tools, **kwargs) -> ToolCallResult: ...
    def count_tokens(self, text) -> int: ...
```

Supported providers (planned): Ollama, Anthropic, OpenAI, Google, OpenRouter.

### Event System
Typed event bus for internal communication:
- Events: PlanGenerated, StepStarted, StepCompleted, StepFailed, ToolCalled, ToolCompleted, MemoryUpdated
- Pattern: Publisher/Subscriber with async dispatch

### Git Integration
- `git status`, `git diff`, `git log` wrappers
- Auto-commit before destructive edits
- Checkpoint/rollback for failed operations
