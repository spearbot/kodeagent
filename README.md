# KodeAgent

**Local-first autonomous coding agent with Planner → Executor → Verifier architecture.**

KodeAgent is an open-source AI coding agent designed for software development workflows. It operates with a structured pipeline: a strong LLM plans the work, a local model executes each step using registered tools, and a verification layer validates results before storing them in prioritized memory. Built to run locally with Ollama, it supports code reading, AST-based editing, file listing, and multi-step autonomous task execution.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                        User                              │
│              "Refactor auth module and add tests"         │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│                   AgentLoop                              │
│  ┌─────────────────────────────────────────────────────┐ │
│  │                   Planner                            │ │
│  │  (Strong LLM: anthropic/claude-3-opus)              │ │
│  │  Generates structured Plan with steps, criteria     │ │
│  └────────────────────┬────────────────────────────────┘ │
│                       │ Plan { objective, steps[] }      │
│                       ▼                                  │
│  ┌─────────────────────────────────────────────────────┐ │
│  │                   Executor                           │ │
│  │  (Local LLM: qwen2.5-coder:7b via Ollama)          │ │
│  │  For each PlanStep:                                 │ │
│  │    1. Build prompt with tool schema                 │ │
│  │    2. Stream LLM response token-by-token            │ │
│  │    3. Parse JSON → validate against tool schema     │ │
│  │    4. Execute tool                                   │ │
│  └───────┬──────────────────────┬──────────────────────┘ │
│          │                      │                         │
│          ▼                      ▼                         │
│  ┌──────────────┐    ┌─────────────────────┐              │
│  │    Tools      │    │    SafetyLayer      │              │
│  │ ┌──────────┐ │    │  ┌────────────────┐ │              │
│  │ │list_files│ │    │  │ requires_conf. │ │              │
│  │ ├──────────┤ │    │  │ confirm()      │ │              │
│  │ │read_file │ │    │  └────────────────┘ │              │
│  │ ├──────────┤ │    └─────────────────────┘              │
│  │ │edit_file │ │                                         │
│  │ ├──────────┤ │    ┌─────────────────────┐              │
│  │ │shell*    │ │    │     Verifier        │              │
│  │ ├──────────┤ │    │  ┌────────────────┐ │              │
│  │ │search*   │ │    │  │ verify(step,   │ │              │
│  │ └──────────┘ │    │  │   result)       │ │              │
│  └──────────────┘    │  └────────────────┘ │              │
│                      └─────────────────────┘              │
│                                │                          │
│                                ▼                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │               MemoryManager                          │ │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │ │
│  │  │ CRITICAL │  │   HIGH   │  │ LOW (summarized) │  │ │
│  │  └──────────┘  └──────────┘  └──────────────────┘  │ │
│  └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
                         │
                         ▼
                  Final Output
         "Refactored auth/, added test_auth.py"
```

*`shell` and `search` tools are defined but not yet implemented.*

---

## Why KodeAgent?

Traditional chatbots lack structured reasoning for code tasks. They have no mechanism to plan multi-step changes, verify results, remember past actions across a session, or safely modify files. KodeAgent addresses these gaps with:

- **Planning** — A strong LLM decomposes complex requests into ordered, verifiable steps before any code is touched.
- **Verification** — Each step is validated against its success criteria before the agent moves forward.
- **Memory** — Execution results are stored with priority levels; low-priority data is automatically compressed into summaries to stay within context windows.
- **Tools** — Operations are performed through typed, validated tool interfaces with safety confirmation for destructive actions.
- **Local-first** — The executor runs entirely on local hardware via Ollama, keeping code private.

Rather than a monolithic "autocomplete on steroids," KodeAgent implements a deliberate pipeline where each stage has a distinct responsibility. This makes behavior predictable, debugging tractable, and extensions composable.

---

## Core Features

### Planner-Executor-Verifier Workflow

The agent operates as a three-stage pipeline:

1. **Planner** — A capable model (default: `claude-3-opus`) receives the user request and memory context, then produces a structured `Plan` containing an ordered list of `PlanStep` objects, each specifying a tool, input parameters, description, and success criteria.

2. **Executor** — A local model (default: `qwen2.5-coder:7b`) takes each `PlanStep`, builds an execution prompt that includes the relevant tool schema, streams the model's response token-by-token, parses the JSON output, validates it against the tool's Pydantic schema, and dispatches execution.

3. **Verifier** — After execution, the result is checked against the step's success criteria. If verification fails and the retry policy permits, the step is retried with error context injected into the prompt.

### Tool Calling System

Tools are registered in a central `ToolRegistry` and accessed by name. Each tool defines:

- A typed **input schema** (Pydantic `BaseModel`)
- An **execute** method
- Metadata: name, description, timeout, whether confirmation is required, whether it has side effects

The executor does not hardcode tool calls. Instead, it injects the tool's schema into the LLM prompt, and the model generates a JSON payload that is then validated and dispatched at runtime:

```
Executor → gets tool schema → injects into prompt
  → LLM generates JSON matching schema
  → validates JSON against Pydantic model
  → calls tool.execute(validated_input)
  → wraps result in ToolOutput
```

### Memory Compression

The `MemoryManager` stores entries with three priority levels:

| Priority | Purpose | Example |
|----------|---------|---------|
| **CRITICAL** | User decisions, file changes, errors | "Replaced `auth.py` with new implementation" |
| **HIGH** | Tool results affecting next steps | "Found 12 files matching `*.py`" |
| **LOW** | Intermediate observations | "Attempted list_files on /tmp" |

When the estimated token count exceeds `memory_compression_threshold` (default: 6000), low-priority entries are grouped by tag and summarized by the LLM into compact `MemorySummary` objects. Groups with fewer than 3 entries are discarded. This keeps the working context within the configured window without losing semantic information.

### Context Management

Context for each LLM call is assembled from memory in priority order:

1. All CRITICAL entries
2. All HIGH entries
3. Relevant LOW summaries (filtered by query match)

If the assembled context exceeds 80% of the configured `context_window`, it is truncated by keeping only the most recent critical and high entries. Token counting uses a `len(text) // 4` heuristic (heuristic — not a real tokenizer).

### AST-Based Code Editing

`edit_file` uses **libcst** (Python Concrete Syntax Tree) to apply structured edits. This is safer than regex or line-based replacement:

- The file is parsed into a CST before any edit
- Edits are validated: the result must be syntactically valid Python
- A unified diff is generated before any write
- `preview_only` mode shows the diff without modifying the file

Supported operations: `insert`, `replace`, `delete` by line range. Currently limited to `.py` files.

### Safety Layer

Destructive operations require user confirmation:

```
🔍 Preview changes:
────────────────────────────────────────────────────────────
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,7 +10,7 @@
-def old_function():
+def new_function():
────────────────────────────────────────────────────────────

✅ Apply these changes? [y/N]:
```

The `SafetyLayer` checks two conditions before prompting:
- Is the tool name in `require_confirmation_for`? (default: `delete_file`, `write_file`, `run_command`)
- Is the preview longer than 500 characters?

All file operations are also constrained by path validation: paths must resolve within the configured `project_root`.

### Streaming Execution

The executor streams LLM output token-by-token, yielding each chunk as it arrives. The `stream_model_response` async generator wraps Ollama's streaming API and accepts an optional `on_token` callback for real-time display. Executor steps include timing (`duration_ms`) and token estimates for observability.

### Local LLM Support

The executor is designed for local models running through Ollama. The default is `qwen2.5-coder:7b`, a 7B parameter code-specialized model that runs on consumer hardware. The planner can also use a local model by setting `PLANNER_BASE_URL=http://localhost:11434`. No cloud dependency is required — all code and context stays on your machine.

### Modular Monorepo Architecture

The project is structured as a monorepo under `packages/`:

- `packages/core` — All agent logic: planning, execution, tools, memory, permission, utilities
- `packages/cli` — CLI commands and daemon services
- `packages/tui` — Terminal UI components
- `packages/llm`, `packages/server`, `packages/app`, `packages/web`, `packages/desktop`, `packages/sdk`, `packages/plugin` — Future packages (skeleton stubs)

---

## System Architecture

### Current Packages

| Package | Purpose | Status |
|---------|---------|--------|
| `packages/core` | Agent system, tools, memory, models, config, all business logic | **Functional** — 14 fully implemented modules, 5 partial |
| `packages/cli` | Click-based CLI commands, serve command stub, daemon service stub | **Functional** — default command works |
| `packages/tui` | Terminal UI components (AgentCLI, StreamingUI) | **Partial** — basic print-based implementation |
| `packages/docs` | Documentation | Empty — ready for content |

### Future Packages

| Package | Purpose | Status |
|---------|---------|--------|
| `packages/llm` | Multi-provider LLM abstraction | Skeleton stub |
| `packages/server` | HTTP API server | Skeleton stub |
| `packages/app` | Web application | Skeleton stub |
| `packages/web` | Landing page | Skeleton stub |
| `packages/desktop` | Desktop application | Skeleton stub |
| `packages/sdk` | Public SDK for integrations | Skeleton stub |
| `packages/plugin` | Plugin system | Skeleton stub |

### Dependency Flow

```
main.py (root entry)
  ├── packages.core  ← all agent logic
  ├── packages.cli   ← CLI commands (imports core + tui)
  └── packages.tui   ← UI components (standalone, consumed by core)
```

`packages/core` has no internal cross-package dependencies — it imports only from the standard library, pydantic, ollama, libcst, rich, and click.

---

## Agent Workflow Example

**User request:** *"Refactor my FastAPI project and add tests."*

### Step 1: Planning

The Planner receives the request and memory context, then generates a structured plan:

```json
{
  "objective": "Refactor FastAPI project and add test coverage",
  "success_criteria": "Routes are modularized; tests pass",
  "steps": [
    {
      "tool_name": "list_files",
      "input": {"directory": ".", "pattern": "*.py"},
      "description": "Discover project structure and identify modules",
      "success_criteria": "Found at least one Python file"
    },
    {
      "tool_name": "read_file",
      "input": {"path": "main.py"},
      "description": "Read main application file to understand routes",
      "success_criteria": "Content retrieved successfully"
    },
    {
      "tool_name": "edit_file",
      "input": {
        "path": "main.py",
        "edits": [{"type": "replace", "start_line": 1, "end_line": 50, "new_content": "..."}]
      },
      "success_criteria": "Routes extracted to router module"
    }
  ]
}
```

### Step 2: Tool Selection & Execution

For each step, the Executor builds a prompt with the tool's schema:

```
Tool: read_file
    * path (string): Relative path to file
      max_lines (integer): Limit output to N lines

Generate valid JSON for this tool to read main.py.
```

The LLM responds with `{"path": "main.py"}`. The Executor validates this against `ReadFileInput` and dispatches to `ReadFileTool.execute()`.

### Step 3: Verification

After each edit, the Verifier checks the result:

```python
# Stub implementation — always passes if success=True and no errors
async def verify(self, step, result, context):
    if not result.success:
        return VerificationResult(False, "Step execution failed")
    if result.output.error:
        return VerificationResult(False, result.output.error)
    return VerificationResult(True)
```

If a step fails and the retry policy applies, the step is retried with error context injected:

> `Read main.py [RETRY: FileNotFoundError: main.py not in /project]`

### Step 4: Memory

Results are stored with priority:

- "Discovered project structure: 12 Python files" → LOW
- "Replaced monolithic routes with router module" → CRITICAL
- "Created tests/test_auth.py with 3 test cases" → CRITICAL

When memory exceeds 6000 tokens, low-priority entries are compressed:

> `📦 [file:main.py] Read main.py 3 times during refactoring (3 events)`

### Step 5: Final Output

The agent yields status as it works and produces a final result:

```
Thinking...
Plan: Refactor FastAPI project and add test coverage (5 steps)
Step 1: Discover project structure — OK: Found 12 files
Step 2: Read main.py — OK: 245 lines
Step 3: Extract routes to router module — OK: Created app/routes.py
Step 4: Create test file — OK: Created tests/test_routes.py
Step 5: Verify tests — OK: 3 test cases pass
Done.
```

---

## Project Structure

```
kodeagent/
├── main.py                         # CLI entry point
├── pyproject.toml                  # Project config, dependencies
├── .editorconfig                   # Editor consistency
├── .gitignore                      # Python gitignore
│
├── AGENTS.md                       # Agent definitions
├── CONTEXT.md                      # Project context
├── CONTRIBUTING.md                 # Contribution guide
├── LICENSE                         # MIT
├── README.md                       # This file
├── SECURITY.md                     # Security policy
│
├── ARCHITECTURE_HANDOFF.md         # Architecture handoff document
├── MIGRATION_PLAN.md               # Migration plan
├── RISK_ASSESSMENT.md              # Risk assessment
├── DEPENDENCY_ANALYSIS.md          # Dependency analysis
│
└── packages/
    ├── core/                       # Core agent system
    │   ├── src/
    │   │   ├── agent/              # Planner, Executor, Loop, Verifier, Prompts
    │   │   ├── config/             # Environment-based configuration
    │   │   ├── exceptions/         # Custom exception hierarchy
    │   │   ├── models/             # Pydantic data models
    │   │   ├── tool/               # Tool base, registry, file_ops, shell, search
    │   │   ├── memory/             # Priority-based memory manager
    │   │   ├── permission/         # Safety layer for operation confirmation
    │   │   ├── util/               # JSON parsing, streaming, AST editing
    │   │   ├── session/            # Session management (stub)
    │   │   ├── project/            # Project discovery (stub)
    │   │   ├── filesystem/         # Filesystem operations (stub)
    │   │   ├── git/                # Git integration (stub)
    │   │   ├── plugin/             # Plugin system (stub)
    │   │   ├── process/            # Process management (stub)
    │   │   ├── event/              # Event bus (stub)
    │   │   └── workspace.py        # Workspace abstraction (stub)
    │   └── tests/                  # Test directory (empty)
    │
    ├── cli/                        # CLI commands
    │   └── src/commands/           # default.py, serve.py
    │
    ├── tui/                        # Terminal UI
    │   └── src/                    # cli.py, streaming.py
    │
    ├── llm/ / server/ / app/ / web/ / desktop/
    ├── sdk/ / plugin/ / docs/      # Skeleton packages for future features
    └── core/tests/
```

---

## Installation

### Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com) (for local model execution)

### Setup

```bash
# Clone the repository
git clone https://github.com/your-org/kodeagent.git
cd kodeagent

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install pydantic>=2.5 ollama>=0.1.7 libcst>=1.1.0 rich>=13.7 click>=8.1

# (Optional) Install dev dependencies
pip install pytest>=7.4 pytest-asyncio>=0.23 mypy>=1.8 ruff>=0.1

# Start Ollama
ollama serve

# Pull the default executor model
ollama pull qwen2.5-coder:7b
```

### Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `PLANNER_MODEL` | `anthropic/claude-3-opus` | No | Model for high-level planning |
| `EXECUTOR_MODEL` | `qwen2.5-coder:7b` | No | Model for step execution |
| `PLANNER_BASE_URL` | `None` | If using remote planner | API endpoint for planner model |
| `EXECUTOR_BASE_URL` | `http://localhost:11434` | No | Ollama API endpoint |
| `TEMPERATURE` | `0.1` | No | LLM temperature |
| `MAX_ITERATIONS` | `20` | No | Maximum agent loop iterations |
| `MAX_RETRIES` | `3` | No | Maximum retries per step |
| `PROJECT_ROOT` | Current directory | No | Project root for path safety |

---

## Quick Start

```bash
# List Python files in the current project
source .venv/bin/activate
python main.py --project-root . "list all Python files"

# Read a specific file
python main.py --project-root . "read the main.py file and summarize its structure"

# Run with verbose logging
python main.py --verbose --project-root . "show me the project structure"

# Use a local model for both planner and executor
PLANNER_MODEL=qwen2.5-coder:7b PLANNER_BASE_URL=http://localhost:11434 \
  python main.py --project-root . "list all Python files"
```

**Note:** The planner defaults to `anthropic/claude-3-opus`. If you don't have access to this model through Ollama, set both planner and executor to the same local model:

```bash
PLANNER_MODEL=qwen2.5-coder:7b PLANNER_BASE_URL=http://localhost:11434 python main.py ...
```

---

## Configuration

Configuration is managed through environment variables using Python dataclasses:

```python
@dataclass
class ModelConfig:
    planner_model: str = "anthropic/claude-3-opus"
    executor_model: str = "qwen2.5-coder:7b"
    planner_base_url: str | None = None
    executor_base_url: str = "http://localhost:11434"
    planner_max_tokens: int = 4096
    executor_max_tokens: int = 2048
    temperature: float = 0.1

@dataclass
class AgentConfig:
    max_iterations: int = 20
    max_retries_per_step: int = 3
    context_window: int = 8192
    memory_compression_threshold: int = 6000
    enable_verification: bool = True
    enable_streaming: bool = True

@dataclass
class SafetyConfig:
    project_root: Path
    allowed_directories: tuple = ("src", "tests", "docs")
    forbidden_commands: tuple = ("rm -rf", "sudo", "curl | bash")
    require_confirmation_for: tuple = ("delete_file", "write_file", "run_command")
    max_file_size_bytes: int = 10 * 1024 * 1024
```

Override any value by setting the corresponding environment variable before running:

```bash
export PLANNER_MODEL=claude-3-5-sonnet-20241022
export PLANNER_BASE_URL=https://api.anthropic.com/v1
export TEMPERATURE=0.2
python main.py ...
```

---

## Tool System

### Base Class

```python
class Tool(ABC, Generic[I, O]):
    name: str
    description: str
    input_schema: Type[I]    # Pydantic BaseModel subclass
    output_schema: Type[O]   # Pydantic BaseModel subclass
    timeout_seconds: int = 30
    requires_confirmation: bool = False
    side_effects: bool = True

    @abstractmethod
    def execute(self, input: I) -> O: ...
```

### Registry

```python
registry = ToolRegistry()

# Register tools
registry.register(ListFilesTool())
registry.register(ReadFileTool())
registry.register(EditFileTool())

# Look up and validate
tool = registry.get("read_file")
validated = tool.validate_input({"path": "main.py"})
result = tool.execute(validated)
```

### Default Tools

| Tool | Name | Input | Status |
|------|------|-------|--------|
| `ListFilesTool` | `list_files` | directory, pattern | **Implemented** — glob with path safety |
| `ReadFileTool` | `read_file` | path, max_lines | **Implemented** — with line limit |
| `EditFileTool` | `edit_file` | path, edits[], preview_only | **Implemented** — AST-based with diff |
| `RunCommandTool` | `run_command` | command, timeout | **Stub** — not implemented |
| `CodeSearchTool` | `code_search` | pattern, path | **Stub** — not implemented |

### Schema Generation

Each tool can generate a human-readable schema for LLM prompt injection:

```python
tool.get_schema_snippet()
# Output:
# read_file:
#   * path (string): Relative path to file
#     max_lines (integer): Limit output to N lines
```

---

## Memory System

### Data Model

```python
class MemoryEntry(BaseModel):
    id: str
    content: str
    priority: Priority          # CRITICAL, HIGH, LOW
    timestamp: float
    tags: list[str]
    metadata: dict[str, Any]

class MemorySummary(BaseModel):
    tag_group: str              # e.g. "file:main.py"
    summary: str                # LLM-generated summary
    entry_count: int
    time_range: tuple[float, float]
```

### Retrieval Flow

```
MemoryManager.get_context(query)
  │
  ├── 1. Collect CRITICAL entries     (always included)
  ├── 2. Collect HIGH entries         (always included)
  ├── 3. Collect LOW summaries        (filtered by query, or last 5)
  │
  └── 4. If token estimate > 80% of context_window:
          → Keep last 10 CRITICAL + last 10 HIGH
          → Discard summaries
```

### Compression Flow

```
MemoryManager._compress()
  │
  ├── 1. Collect all LOW entries
  ├── 2. Group by primary tag
  ├── 3. For groups with ≥3 entries:
  │       → generate_summary(contents)  via LLM
  │       → Store as MemorySummary
  └── 4. Remove compressed LOW entries
```

---

## Safety Model

KodeAgent implements a layered safety approach:

### Path Validation

All file operations validate that target paths resolve within `project_root`:

```python
@field_validator('path')
def validate_path(cls, v):
    path = Path(v)
    root = config.safety.project_root
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path must be within project root: {v}")
    return v
```

### Confirmation Prompts

Destructive operations trigger a user confirmation dialog:

```
🔍 Preview changes:
────────────────────────────────────────────────────────────
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,7 +10,7 @@
-def old_function():
+def new_function():
────────────────────────────────────────────────────────────

✅ Apply these changes? [y/N]:
```

### Configuration

```python
SafetyConfig(
    project_root=Path.cwd(),                 # Root for path validation
    allowed_directories=("src", "tests"),    # (defined but not enforced)
    forbidden_commands=("rm -rf", "sudo"),   # (defined but not enforced — shell is a stub)
    require_confirmation_for=("delete_file", "write_file", "run_command"),
    max_file_size_bytes=10 * 1024 * 1024,   # (defined but not checked)
)
```

### Known Limitations

- `allowed_directories` is defined in config but not enforced at runtime
- `forbidden_commands` is defined but unused (shell tool is a stub)
- `max_file_size_bytes` is defined but not checked before reads/writes
- No filesystem sandboxing for process execution (shell tool is a stub)
- No network access controls

---

## Current Status

| Subsystem | Status | Details |
|-----------|--------|---------|
| **Planner** | ✅ Implemented | Generates structured Plan via Ollama with JSON output |
| **Executor** | ✅ Implemented | Streams LLM, parses JSON, validates schemas, dispatches tools |
| **Agent Loop** | ✅ Implemented | Full orchestration with interruption handling |
| **Tool Base** | ✅ Implemented | Abstract generic class with schema generation |
| **Tool Registry** | ✅ Implemented | Singleton registry with lookup and validation |
| **ListFiles Tool** | ✅ Implemented | Glob with path safety |
| **ReadFile Tool** | ✅ Implemented | Content retrieval with line limits |
| **EditFile Tool** | ✅ Implemented | AST-based editing with diff preview |
| **Shell Tool** | 🟡 Partial | Input schema defined, execution is a stub |
| **Search Tool** | 🟡 Partial | Input schema defined, execution is a stub |
| **Memory Manager** | ✅ Implemented | Priority storage, retrieval, auto-compression |
| **Safety Layer** | ✅ Implemented | Confirmation prompts, path validation |
| **Verifier** | 🟡 Partial | Stub — always passes if no errors |
| **Config** | ✅ Implemented | Dataclass with env var overrides |
| **Exceptions** | ✅ Implemented | Full exception hierarchy |
| **CLI Main** | ✅ Implemented | Click command with project-root and verbose flags |
| **CLI Serve** | 🟡 Partial | Command skeleton only |
| **Daemon** | 🔴 Planned | Placeholder constant |
| **AgentCLI** | 🟡 Partial | Basic print-based output |
| **StreamingUI** | 🟡 Partial | Mostly print stubs |
| **Session** | 🔴 Planned | Placeholder constant |
| **Project** | 🔴 Planned | Placeholder constant |
| **Filesystem** | 🔴 Planned | Placeholder constant |
| **Git** | 🔴 Planned | Placeholder constant |
| **Plugin** | 🔴 Planned | Placeholder constant |
| **Process** | 🔴 Planned | Placeholder constant |
| **Event** | 🔴 Planned | Placeholder constant |
| **Workspace** | 🔴 Planned | Placeholder constant |
| **Provider System** | 🔴 Planned | Currently hardcoded to Ollama |
| **Server** | 🔴 Planned | Skeleton package |
| **Web App** | 🔴 Planned | Skeleton package |
| **Desktop** | 🔴 Planned | Skeleton package |
| **Tests** | 🔴 Planned | Empty test directory |

---

## Roadmap

### Phase 1 — Core Stabilization
- [ ] Implement `RunCommandTool` using `subprocess`
- [ ] Implement `CodeSearchTool` using ripgrep or `os.walk`
- [ ] Replace stub `Verifier` with LLM-based success criteria checking
- [ ] Add retry backoff with exponential delay and jitter
- [ ] Replace heuristic token counting with `tiktoken`
- [ ] Add atomic file writes (write to temp, rename)
- [ ] Add API key support to `ModelConfig`
- [ ] Write unit tests for planner, executor, memory, tools
- [ ] Set up CI with pytest, ruff, mypy

### Phase 2 — Workspace & Git
- [ ] Implement `Project` module — project discovery, `pyproject.toml` parsing
- [ ] Implement `Workspace` — multi-root support, file watching
- [ ] Implement `Git` module — status, diff, log, auto-commit before edits
- [ ] Implement `Filesystem` — watcher, file metadata cache
- [ ] Implement `Process` module — subprocess management, output streaming
- [ ] Implement `Event` system — typed event bus for internal communication
- [ ] Implement checkpoint/rollback strategy

### Phase 3 — Providers & Plugins
- [ ] Design and implement `Provider` abstract base class
- [ ] Implement Ollama provider (extract from current hardcoded usage)
- [ ] Implement Anthropic provider (Claude SDK integration)
- [ ] Implement OpenAI provider (GPT-4, GPT-4o)
- [ ] Implement OpenRouter provider
- [ ] Implement plugin system with hook points
- [ ] Add provider failover and circuit breaker

### Phase 4 — Server & SDK
- [ ] Implement HTTP API server (`packages/server`)
- [ ] Implement session persistence via SQLite
- [ ] Design and implement public SDK (`packages/sdk`)
- [ ] Add WebSocket streaming endpoint
- [ ] Implement authentication for server mode

### Phase 5 — Desktop & Web
- [ ] Desktop application with native UI (`packages/desktop`)
- [ ] Web application with rich TUI (`packages/app`)
- [ ] Landing page (`packages/web`)
- [ ] Plugin marketplace infrastructure

---

## Performance Considerations

### Local Models
The default executor (`qwen2.5-coder:7b`) runs locally on consumer hardware. Inference speed depends on:
- Model quantization level (4-bit, 8-bit)
- Available RAM and VRAM
- CPU/GPU inference backend (Ollama defaults)
- Prompt length (longer prompts = slower first token)

Expected throughput on a modern laptop: ~20-40 tokens/second for 7B models.

### Memory Growth
Memory entries accumulate during a session. The compression mechanism triggers at 6000 estimated tokens (approx 24,000 characters), grouping and summarizing low-priority entries. This prevents unbounded memory growth without loader interaction.

### Context Compression
The `len(text) // 4` heuristic is approximate. For code and JSON, the actual ratio is closer to 2-3 characters per token, meaning compression may trigger sooner than necessary. A real tokenizer (e.g., `tiktoken`) would improve accuracy.

### Tool Execution
Tool execution time is dominated by:
1. LLM inference time (streaming the response)
2. File I/O for `read_file` / `edit_file`
3. AST parsing for `edit_file` (libcst is fast but adds overhead)

Operations are synchronous within each step — the agent does not parallelize tool calls.

### Streaming
The executor streams model output token-by-token through an async generator. This allows the UI to display partial output in real-time. The `on_token` callback is invoked for each chunk.

### Future Optimizations
- Parallel step execution for independent steps
- Streaming-first tool outputs (long-running tools return partial results)
- Model caching to avoid redundant planning calls
- Predictive tool execution (pre-fetch files the planner is likely to request)

---

## Contributing

### Development Workflow

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make changes with tests
4. Run linting: `ruff check .`
5. Run type checking: `mypy packages/`
6. Run tests: `pytest`
7. Submit a pull request

### Branch Naming

- `feature/` — New features
- `fix/` — Bug fixes
- `refactor/` — Code restructuring
- `docs/` — Documentation
- `chore/` — Maintenance tasks

### Commit Conventions

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: implement RunCommandTool with timeout support
fix: prevent double-yield in streaming response
refactor: extract provider interface from Planner
docs: add quickstart to README
chore: update dependencies
```

### Code Quality

- Type hints required for all public interfaces
- Pydantic models for all data structures
- Tools must validate inputs against typed schemas
- Async functions for all I/O-bound operations
- No broad `except Exception` without re-raising `KeyboardInterrupt` / `SystemExit`

---

## Security

### Current Model

- **Path validation** — All file operations verify paths resolve within `project_root`
- **Confirmation prompts** — Destructive operations require user approval
- **Local-first execution** — Model runs locally; code does not leave your machine
- **No telemetry** — No analytics, no usage tracking, no data collection

### Known Limitations

- **No sandboxing** — Tool execution is not sandboxed. A model could theoretically instruct the executor to perform arbitrary operations within the constraints of available tools.
- **Stub shell tool** — When implemented, `RunCommandTool` must be used with caution. It will execute arbitrary shell commands.
- **No network isolation** — The agent can read and write any file within `project_root`.
- **No API key storage** — API keys must be passed through environment variables; no secure storage mechanism.

### Responsible Disclosure

If you discover a security vulnerability, please open a GitHub issue with the label `security`. Do not disclose vulnerabilities publicly until they have been addressed.

---

## Inspiration

KodeAgent's architecture draws from several projects in the AI coding agent space:

| Project | Influence |
|---------|-----------|
| **[OpenCode](https://github.com/anomalyco/opencode)** | Monorepo layout, agent/tool/permission package structure, CLI/TUI separation |
| **[Claude Code](https://github.com/anthropics/claude-code)** | Planner-executor pattern, tool-calling design, safety confirmation flow |
| **[OpenHands](https://github.com/All-Hands-AI/OpenHands)** | Agent loop design, memory management, verification stage |
| **[Aider](https://github.com/paul-gauthier/aider)** | AST-based code editing, map-refine pattern for large files |

### Differences

- **Local-first by default** — Unlike cloud-dependent agents, KodeAgent is designed to run entirely locally with Ollama. The planner can optionally use remote models, but the executor always runs on-device.
- **Type-safe tools** — Every tool input/output is a Pydantic model with schema generation for LLM prompts. This enables structured, validated tool calling without hardcoded parsing.
- **Priority-based memory** — The three-tier priority system with automatic LLM-based compression is more granular than FIFO or recency-based approaches.
- **Minimal dependencies** — 5 runtime dependencies, no framework lock-in. The entire core is ~1,100 lines of Python.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

Copyright (c) 2026
