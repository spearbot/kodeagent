# KodeAgent — Risk Assessment

**Date:** 2026-06-10
**Assessment For:** Flat → Monorepo Restructure (COMPLETED)
**Residual Risks:** Post-migration risks that remain

---

## Risk Classification

| Severity | Definition | Action Required |
|----------|-----------|-----------------|
| 🔴 **Critical** | Application crash, data loss, security breach | Immediate fix required |
| 🟠 **High** | Feature broken, incorrect behavior | Fix this sprint |
| 🟡 **Medium** | Degraded experience, cosmetic issue | Fix next sprint |
| 🟢 **Low** | Documentation, style, minor tech debt | Track in backlog |

---

## 🔴 Critical Risks (Post-Migration)

### CR-1: No LLM API Key Mechanism

**Risk:** The planner model defaults to `anthropic/claude-3-opus` with `planner_base_url: None`. There is no mechanism to pass API keys.

**Impact:** Connecting to any remote LLM API (Anthropic, OpenAI, etc.) requires source modification.

**Likelihood:** Certain (100%) if user wants to use the planner model.

**Mitigation:**
1. Add `api_key` field to `ModelConfig` with env var fallback
2. Add `planner_api_key` env var support to `Config.from_env()`
3. Document required env vars in a `.env.example` file

**Status:** 🟡 Not yet addressed

### CR-2: No Authentication for CLI Server

**Risk:** The `packages/cli/src/commands/serve.py` stub and `daemon.py` stub have no authentication, no TLS, no rate limiting.

**Impact:** If activated, the CLI server would be an unauthenticated attack surface.

**Likelihood:** Low (stubs are not functional)

**Mitigation:** Ensure serve/daemon commands have authentication built in before making them functional.

**Status:** 🟢 Stub — no functional risk until implemented

### CR-3: No Rollback on Failed File Edit

**Risk:** `EditFileTool.execute()` writes directly to disk with no backup. If the write is interrupted, the file is corrupted.

**Impact:** Permanent data loss of edited files.

**Likelihood:** Low (rare) but impact is high.

**Mitigation:**
1. Create a `.bak` backup before writing
2. Use atomic write (write to temp file, then `os.rename`)
3. Implement git auto-commit before edits (future)

**Status:** 🟠 Not yet addressed

---

## 🟠 High Risks (Post-Migration)

### HR-1: Stub Tools Return Errors

**Risk:** `RunCommandTool` and `CodeSearchTool` return `success=False` with "not yet implemented" errors.

**Impact:** Any plan that includes `run_command` or `code_search` steps will fail.

**Likelihood:** High (these are registered as available tools)

**Mitigation:**
1. Implement `RunCommandTool` using `subprocess` module
2. Implement `CodeSearchTool` using `os.walk` + regex or ripgrep
3. Or remove them from `register_default_tools()`

**Status:** 🟠 Not yet addressed

### HR-2: Verifier Does Nothing

**Risk:** `Verifier.verify()` returns `passed=True` if `result.success` and no output error. It does not actually verify the success criteria against the output.

**Impact:** False positives — agent thinks work is done when it isn't.

**Likelihood:** High (verifier is a no-op)

**Mitigation:**
1. Implement LLM-based verification (pass step + result to model for judgment)
2. Or implement rule-based verification (regexps, file existence checks)
3. Or disable verification in config (`enable_verification=False`)

**Status:** 🟠 Not yet addressed

### HR-3: No Proper Token Counting

**Risk:** `estimate_tokens()` uses `len(text) // 4` which is ~2x off for code and JSON output.

**Impact:** Memory compression triggers at wrong thresholds; context truncation is inaccurate; cost tracking is wrong.

**Likelihood:** Certain (100%)

**Mitigation:**
1. Use `tiktoken` for accurate token counting (OpenAI tokenizer)
2. Or use Ollama's token counting endpoint if available
3. Or calibrate the heuristic (code is ~3 chars/token, not 4)

**Status:** 🟡 Not yet addressed

### HR-4: No Retry Backoff

**Risk:** `_should_retry` checks retry policy but the actual retry loop (`_retry_step`) retries immediately with no delay.

**Impact:** Rapid retries can overwhelm the LLM API (rate limit abuse).

**Likelihood:** Medium (depends on error frequency)

**Mitigation:**
1. Implement exponential backoff: `sleep(base * 2^attempt)`
2. Add jitter to prevent thundering herd
3. Cap max retry delay at 30 seconds

**Status:** 🟡 Not yet addressed

### HR-5: Broad `except Exception` Remains

**Risk:** Several `except Exception` blocks still exist in `file_ops.py` (lines 42, 87, 148, 172) and `planner.py` (line 37).

**Impact:** `KeyboardInterrupt`, `SystemExit`, `MemoryError` caught and swallowed.

**Likelihood:** Low (edge case) but impact is confusing behavior.

**Mitigation:**
```python
except Exception as e:
    if isinstance(e, (KeyboardInterrupt, SystemExit)):
        raise
    return ToolOutput(success=False, error=str(e))
```

**Status:** 🟡 Partially addressed (some exceptions narrowed, broad catches remain)

---

## 🟡 Medium Risks (Post-Migration)

### MR-1: No Test Coverage

**Risk:** Zero unit tests across 1,100+ lines of code. Regressions go undetected.

**Impact:** Any change risks breaking existing functionality without warning.

**Likelihood:** High (proportional to rate of changes)

**Mitigation:**
1. Write tests for critical paths: Plan generation, tool execution, memory management
2. Set up CI to run tests on every change
3. Require tests for all new features

**Priority:** Write tests for agent/loop, executor, memory/manager first

**Status:** 🟡 Tracked in Future Roadmap

### MR-2: Redundant CLI Entry Points

**Risk:** Both `main.py` (root) and `packages/cli/src/commands/default.py` define the same `main()` Click command.

**Impact:** Confusion about which entry point to use; maintenance burden of keeping them in sync.

**Likelihood:** Medium

**Mitigation:**
1. Delete `packages/cli/src/commands/default.py`
2. Or refactor root `main.py` to delegate to `packages.cli.src.commands.default.main`
3. Or remove root `main.py` and only use the packages version

**Status:** 🟢 Low priority — both work currently

### MR-3: Shell and Search Tools Stub Verbosity

**Risk:** The stub implementations log errors on stderr, confusing users who see "not yet implemented" in agent output.

**Impact:** Poor user experience — agent appears broken.

**Likelihood:** High (if planner generates plans using these tools)

**Mitigation:**
1. Remove `RunCommandTool` and `CodeSearchTool` from `register_default_tools()` until implemented
2. Or add a clear warning: "This tool is a stub — planning around it"

**Status:** 🟡 Not yet addressed

### MR-4: No `strict_json_parse` Edge Case Handling

**Risk:** The regex `r'```(?:json)?\s*({.*?})\s*```'` uses non-greedy `.*?` which truncates nested JSON objects.

**Impact:** JSON parsing returns truncated/malformed data for nested structures.

**Likelihood:** Medium (depends on model output format)

**Mitigation:**
1. Use a proper JSON extraction algorithm (brace-counting)
2. Or try the regex first, if JSON parsing fails, try extracting between outermost `{` and `}`
3. Or use `pydantic`'s model_validate_json directly

**Status:** 🟡 Not yet addressed

### MR-5: No `ruff` Rule Correlation

**Risk:** Only basic rules (E, F, I, N, W) are enabled. Code quality rules (D, UP, SIM, PL, etc.) are not.

**Impact:** Code quality issues undetected by automated linting.

**Likelihood:** Certain

**Mitigation:** Gradually enable rule categories as codebase stabilizes.

**Status:** 🟢 Low priority — basic rules are better than none

---

## 🟢 Low Risks (Post-Migration)

### LR-1: Placeholder Stubs in Production Path

**Risk:** 10 skeleton modules (session/, project/, filesystem/, git/, plugin/, process/, event/, workspace.py, serve.py, daemon.py) are just string constants.

**Impact:** If imported, they provide no functionality.

**Likelihood:** Low (they're not imported by any active code)

**Status:** 🟢 Acceptable — stubs are intentional

### LR-2: No `.env.example`

**Risk:** No documented env vars file. Users don't know which env vars to set.

**Impact:** Configuration requires reading source code.

**Likelihood:** Medium (for new users)

**Mitigation:** Create `.env.example` with all recognized env vars.

**Status:** 🟢 Not yet created

### LR-3: No Git Repository

**Risk:** The project is not under version control. No history, no blame, no branches, no rollback.

**Impact:** Impossible to revert changes; no collaboration.

**Likelihood:** Immediate

**Mitigation:** `git init && git add . && git commit -m "Initial restructure"`

**Status:** 🟢 Not yet initialized

### LR-4: No CI/CD

**Risk:** No automated testing, linting, or type checking in CI.

**Impact:** Easy to merge code that breaks tests or linting.

**Likelihood:** Medium (as project grows)

**Mitigation:** Set up GitHub Actions with pytest, ruff, mypy.

**Status:** 🟢 Not yet configured

---

## Risk Heat Map

```
                    Likelihood
               Low     Med     High    Certain
Impact  Critical | CR-3   |       |       | CR-1   |
        High     |        | HR-4  | HR-2  | HR-3   |
                  |        | HR-5  | HR-1  |        |
        Medium   | LR-1   | MR-2  | MR-1  | MR-5   |
                  | LR-2   | MR-3  | MR-4  |        |
        Low      | LR-3   |        |       |        |
                  | LR-4   |        |       |        |
```

## Mitigation Priority Matrix

| Risk | Severity | Effort | Priority |
|------|----------|--------|----------|
| CR-1: API key mechanism | Critical | Small | **P0 — Immediate** |
| HR-1: Stub tools | High | Medium | **P0 — Immediate** |
| HR-2: Verifier no-op | High | Medium | **P1 — This sprint** |
| HR-3: Token counting | High | Small | **P1 — This sprint** |
| HR-4: Retry backoff | High | Small | **P1 — This sprint** |
| HR-5: Broad except | High | Small | **P1 — This sprint** |
| CR-3: File edit rollback | Critical | Medium | **P1 — This sprint** |
| MR-1: No tests | Medium | Large | **P2 — Next sprint** |
| MR-4: JSON parsing | Medium | Small | **P2 — Next sprint** |
| MR-3: Stub verbosity | Medium | Trivial | **P2 — Next sprint** |
| MR-2: Redundant CLI | Medium | Small | **P3 — Backlog** |
| LR-*: All low risks | Low | Small | **P3 — Backlog** |

---

## Go/No-Go Decision

**Current Status:** ✅ **GO** — Migration is complete. All imports resolve, all bugs listed in the initial audit are fixed.

**Criteria:**
- [x] All packages import without ModuleNotFoundError
- [x] Tool registry initializes and tools register
- [x] Memory manager stores and retrieves entries
- [x] Config loads from environment
- [x] CLI entry point parses arguments
- [x] No frozen config mutation errors
- [x] No circular imports
- [x] No duplicate models
- [x] No Zone.Identifier files
- [x] ruff has rules enabled
- [x] .gitignore exists

**Remaining work:** Feature implementation and hardening as outlined in the Future Roadmap.
