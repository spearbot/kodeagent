# KodeAgent

Local-first autonomous coding agent with Planner → Executor → Verifier architecture.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pydantic ollama libcst rich click
ollama pull qwen2.5-coder:7b
```

## Quick Start

```bash
python main.py --project-root . "list all Python files"
```

## Features

- Planner-Executor-Verifier workflow
- AST-based code editing with libcst
- Priority memory with auto-compression
- Tool calling with Pydantic schema validation
- Local-first via Ollama (no cloud required)
- Safety confirmation for destructive operations
- Streaming execution with real-time output

## Status

Agent core: functional. Shell/search tools, verifier, test suite, provider system: in development. See [README.md](README.md) for full details.

## License

MIT
