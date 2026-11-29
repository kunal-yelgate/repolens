# RepoLens Known Limitations

**Date:** 2026-11-29  
**Version:** 0.1.0  

The following limitations are explicitly documented and acknowledged:

1. **Static Analysis Only (No Runtime Execution)**
   RepoLens analyzes code statically. It does not execute repository code to inspect dynamically registered routes, runtime metaclasses, or dynamic dependency injection containers.

2. **JavaScript / TypeScript Parser Scope**
   The JavaScript and TypeScript parser (`src/repolens/parsers/javascript.py`) uses comment-masked lexical analysis. While it isolates fake imports in comments/strings and parses multiline imports and exports, deeply nested TypeScript macro transformations or complex Babel plugins are not evaluated.

3. **Subprocess Isolation on Windows**
   Command execution enforces `shell=False`, argument list parsing, binary allowlisting, and timeout enforcement. Full OS-level sandboxing (e.g. Linux cgroups/namespaces) requires containerization when analyzing completely adversarial environments.

4. **Dynamic Import and Alias Resolution**
   Dynamic runtime imports (e.g. `importlib.import_module(var)` in Python, or dynamic computed `import(pkg)` in JavaScript) cannot be resolved without runtime execution. Standard relative imports and common module paths are resolved deterministically.

5. **Route Authentication Boundary**
   Detecting whether a route requires authentication relies on static inspection of decorators (e.g., `@login_required`, `@jwt_required`), route dependencies (e.g., `Depends(get_current_user)`), or explicit middleware chains (`verifyToken`). Custom imperative authentication checks performed inside arbitrary controller function bodies without decorators are treated as `UNKNOWN` rather than guessed.

6. **Evidence and Confidence Modeling**
   RepoLens derives confidence from tangible evidence categories (`HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`). It does not invent decimal precision numbers without empirical backing.

7. **Web UI Status**
   The current `web/` application is a Next.js documentation and marketing landing page. An interactive real-time analysis dashboard connected to the FastAPI engine is designed to consume the new `RepoLens` public API.
