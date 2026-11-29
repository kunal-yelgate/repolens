# RepoLens Master Implementation Plan

This implementation plan details the phases for evolving RepoLens into an evidence-backed codebase intelligence platform.

---

## Phase Breakdown

### Phase 0: Complete Audit and Test Environment Stability
- [x] Audit codebase for security, architectural, and parsing issues.
- [x] Verify suspected issues A through G.
- [x] Create `docs/IMPLEMENTATION_AUDIT.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/IMPLEMENTATION_PLAN.md`.
- [x] Fix `pyproject.toml` so `pythonpath = ["src"]` enables `pytest` out of the box.

### Phase 1: Public Python Library API
- Introduce `repolens.api` and export `RepoLens` from `repolens/__init__.py`.
- Implement high-level methods:
  - `repo.analyze() -> AnalysisResult`
  - `repo.dependencies() -> DependencyGraph`
  - `repo.symbols() -> List[SymbolInfo]`
  - `repo.architecture() -> ArchitectureReport`
  - `repo.security() -> List[SecurityFinding]`
  - `repo.search(query: str) -> List[SearchResult]`
  - `repo.impact(file_or_symbol: str) -> ImpactReport`
- Ensure CLI commands consume this public API rather than ad-hoc orchestrator calls.
- Add unit tests for the public API in `tests/unit/test_api.py`.

### Phase 2: Secure Command Execution & Safety Enforcement (P0 Priority)
- Fix `src/repolens/utils/subprocess.py`: remove `shell=True`, implement safe `shlex` argument splitting, strict timeouts, error handling.
- Fix `src/repolens/validation/safety.py`: enforce `SAFE_TEST_COMMANDS` allowlist, reject shell metacharacters and piping, provide structured rejection reasons.
- Ensure static analysis never runs repository scripts.
- Add security regression tests in `tests/unit/test_security_execution.py`.

### Phase 3: Parsing and Language Support
- Enhance `src/repolens/parsers/python.py` with position spans (`line`, `column`, `end_line`), class-based views, method parsing.
- Refactor `src/repolens/parsers/javascript.py` to robust token-aware parsing, stripping comments/strings to prevent false positives.
- Ensure parsers do not crash on invalid syntax and return structured error objects.
- Add parser fixtures and tests in `tests/unit/test_parsers_advanced.py`.

### Phase 4: Language, Framework, and Evidence-backed Detection
- Modernize `FrameworkDetector` and `LanguageDetector` to return structured detections with `EvidenceRecord` (file, line, confidence).
- Eliminate arbitrary substring false positives (e.g. `reactions` matching `react`).
- Add confidence categorization: `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`.

### Phase 5: Evidence Engine & Validator
- Define standard `Evidence` model: `file_path`, `line`, `column`, `finding_type`, `method`, `confidence`, `snippet`.
- Implement `EvidenceValidator` to check file existence, valid lines, and stale evidence.
- Add tests in `tests/unit/test_evidence.py`.

### Phase 6: Accurate API and Database Intelligence
- Implement precise route-level authentication detection using decorator lists and explicit dependency analysis.
- Prevent file-wide auth false positives.
- Return `UNKNOWN` when authentication status cannot be statically confirmed.
- Link database models to endpoints only with verified AST call/import evidence.

### Phase 7: Knowledge Graph & Dependency Resolution
- Enrich NetworkX knowledge graph with edge evidence, confidence, and relationship types.
- Add graph query methods: dependencies, dependents, shortest paths, circular dependencies.
- Support JSON and GraphML export.

### Phase 8: Impact Analysis Engine
- Implement `src/repolens/analysis/impact.py`.
- Add `repolens impact <file-or-symbol>` CLI command.
- Trace direct dependents, indirect dependents, affected API endpoints, and database models with evidence.

### Phase 9: AI Assistant Grounding & Citations
- Enhance `src/repolens/agents/question.py` to validate citations against actual graph and source evidence.
- Retain deterministic fallback when AI is unconfigured or unavailable.

### Phase 10: Packaging, CI/CD, and Release Preparation
- Configure `.github/workflows/ci.yml` for automated testing across Python 3.11, 3.12, 3.13 on Ubuntu and Windows.
- Validate `pyproject.toml` metadata, wheel build, and clean environment installation.
- Complete documentation updates.
