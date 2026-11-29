# RepoLens Implementation Audit

**Date:** 2026-11-29  
**Auditor:** Senior Architect & Security Engineering Team  
**Repository:** [https://github.com/kunal-yelgate/repolens](https://github.com/kunal-yelgate/repolens)

---

## 1. Executive Summary

RepoLens was designed as an "Autonomous Codebase Analysis & Architecture Agent" consisting of:
- A CLI layer built with Typer and Rich (`src/repolens/cli/`)
- A deterministic scanner and AST parser (`src/repolens/scanner/`, `src/repolens/parsers/`)
- Language, framework, command, CI/CD, and architecture detectors (`src/repolens/detectors/`)
- A NetworkX-based knowledge graph builder (`src/repolens/graph/`)
- A heuristic security and secret scanner (`src/repolens/security/`)
- An optional LLM integration layer (`src/repolens/ai/`)
- Documentation generators (`src/repolens/documentation/`)
- Next.js web landing page (`web/`)

While the foundational pipeline runs and passes basic tests, the audit identified serious security issues, superficial heuristic parsers, hardcoded metric estimations, and missing public APIs.

---

## 2. Verification of Suspected Critical Issues

### Issue A: `SafeCommandRunner` uses `shell=True`
- **Location:** `src/repolens/utils/subprocess.py`, Line 65:
  ```python
  cmd_str = cmd if isinstance(cmd, str) else " ".join(cmd)
  shell = True
  ...
  process = subprocess.Popen(
      cmd,
      cwd=working_dir,
      env=merged_env,
      shell=shell,
      ...
  )
  ```
- **Finding:** **CONFIRMED & CRITICAL**. Passing un-sanitized command strings directly to `shell=True` on both Windows and POSIX systems allows command injection. Untrusted repositories with crafted build/test scripts can execute arbitrary OS commands with user privileges.

### Issue B: Command validation relies on weak regex blacklists & ignores `SAFE_TEST_COMMANDS`
- **Location:** `src/repolens/validation/safety.py`, Lines 6–31:
  ```python
  DANGEROUS_COMMAND_PATTERNS = [ ... ] # 10 regex patterns
  SAFE_TEST_COMMANDS = { ... } # Defined but NEVER referenced
  def is_safe_command(cmd: str) -> Tuple[bool, str]:
      for pattern in DANGEROUS_COMMAND_PATTERNS:
          if pattern.search(cmd):
              return False, ...
      return True, "Safe"
  ```
- **Finding:** **CONFIRMED & CRITICAL**. `SAFE_TEST_COMMANDS` is completely unused. Blacklist validation allows arbitrary malicious commands (e.g. `python -c "..."`, network egress, exfiltration, obfuscated commands) to pass validation and be run by `SafeCommandRunner` with `shell=True`.

### Issue C: JavaScript and TypeScript parsing relies on fragile regex
- **Location:** `src/repolens/parsers/javascript.py`, Lines 20–40, 60–140
- **Finding:** **CONFIRMED**. The parser uses regular expressions (`IMPORT_ES6`, `IMPORT_CJS`, `FUNCTION_DECL`, `ARROW_FUNCTION`, `CLASS_DECL`, etc.). It fails on:
  - Multiline imports with complex destructuring
  - Fake imports in multiline comments or string literals
  - TypeScript interfaces, types, decorators, namespaces
  - Complex arrow functions and nested scopes

### Issue D: Route authentication detection uses file-wide keyword scans
- **Location:** `src/repolens/parsers/javascript.py` (Line 130) and `src/repolens/parsers/python.py` (Line 219):
  - In `javascript.py`:
    ```python
    auth_req = "auth" in content.lower() or "passport" in content.lower() or "jwt" in content.lower()
    ```
    Every route in the file is marked `auth_required=True` if "auth" appears anywhere in the file (even comments).
  - In `python.py`:
    ```python
    auth_required = any("auth" in d.lower() or "current_user" in d.lower() or "depends" in d.lower() for d in [func_repr] + [a.arg for a in getattr(node, "args", ast.arguments()).args if hasattr(a, "arg")])
    ```
    Checks `func_repr` (which is `app.get`, not auth decorators) and parameter names `a.arg` (ignoring default `Depends` calls).
- **Finding:** **CONFIRMED**. High rate of false positives and false negatives.

### Issue E: Architecture confidence values are hardcoded
- **Location:** `src/repolens/analysis/orchestrator.py` (Lines 173, 186, 195, 204), `src/repolens/agents/architecture.py` (Lines 40, 78), `src/repolens/detectors/entrypoint.py`:
  ```python
  ArchitectureFinding(architecture="Full-Stack...", confidence=0.92, ...)
  ArchitectureFinding(architecture="Layered Backend Service", confidence=0.88, ...)
  ArchitectureFinding(architecture="Modular CLI Application", confidence=0.90, ...)
  ArchitectureFinding(architecture="Standard Modular Architecture", confidence=0.75, ...)
  ```
- **Finding:** **CONFIRMED**. Confidence values are arbitrary static floats rather than derived from verifiable evidence.

### Issue F: Lack of high-level public Python API
- **Location:** `src/repolens/__init__.py`
- **Finding:** **CONFIRMED**. `__init__.py` only exposes `__version__` and `__author__`. There is no `RepoLens` class or public programmatic entrypoint for external libraries.

### Issue G: Packaging and Test configuration issues
- **Location:** `pyproject.toml`
- **Finding:** **CONFIRMED**. `[tool.pytest.ini_options]` lacks `pythonpath = ["src"]`. Running `pytest` in a clean checkout without editable installation fails with `ModuleNotFoundError: No module named 'repolens'`.

---

## 3. Detailed Component Audit

| Component | Path | Status | Key Deficiencies |
| :--- | :--- | :--- | :--- |
| **Public API** | `src/repolens/__init__.py` | Missing | No top-level `RepoLens` class or public interface |
| **Command Runner** | `src/repolens/utils/subprocess.py` | Dangerous | Uses `shell=True`, unsanitized command inputs |
| **Command Safety** | `src/repolens/validation/safety.py` | Defective | Blacklist only, `SAFE_TEST_COMMANDS` dead code |
| **JS/TS Parser** | `src/repolens/parsers/javascript.py` | Fragile | Regex based, false positives from comments/strings |
| **Python Parser** | `src/repolens/parsers/python.py` | Partial | AST-based but missing class-based views, line/column evidence |
| **API Detector** | `src/repolens/detectors/api.py` | Inaccurate | File-wide auth heuristics |
| **Framework Detector**| `src/repolens/detectors/framework.py`| Substring matches | `reactions` triggers `react`; returns `List[str]` without evidence |
| **Evidence Engine** | `src/repolens/analysis/evidence.py` | Incomplete | Evidence records not integrated across detectors and graph |
| **Knowledge Graph** | `src/repolens/graph/` | Basic | Edges lack confidence and fine-grained symbol resolution |
| **Impact Analysis** | Missing | Not implemented | No `repolens impact` command or impact analyzer |
| **Web UI** | `web/` | Static page | Landing/marketing site only, not connected to backend API |
| **CI / CD** | `.github/workflows` | Missing | No GitHub Actions workflow files present |
