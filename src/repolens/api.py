"""Public Python library API for RepoLens."""

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from repolens.agents.architecture import ArchitectureAgent
from repolens.agents.base import AgentResponse
from repolens.agents.question import QuestionAgent
from repolens.ai.factory import get_llm_provider
from repolens.analysis.impact import ImpactAnalyzer, ImpactReport
from repolens.analysis.orchestrator import AnalysisOrchestrator, AnalysisResult
from repolens.analysis.ranking import CodebaseRanker, SearchResult
from repolens.config.loader import load_config
from repolens.config.models import RepoLensConfig
from repolens.detectors.base import ArchitectureFinding
from repolens.documentation.generator import DocumentationGenerator
from repolens.exceptions import (
    AnalysisError,
    InvalidRepositoryError,
    RepositoryNotFoundError,
)
from repolens.graph.builder import KnowledgeGraph
from repolens.security.scanner import SecurityFinding


class RepoLens:
    """
    Main programmatic interface for RepoLens repository analysis.

    Example:
        >>> from repolens import RepoLens
        >>> repo = RepoLens("./my-project")
        >>> result = repo.analyze()
        >>> print(result.languages)
        >>> print(result.frameworks)
        >>> print(result.file_count)
    """

    def __init__(
        self,
        path: Union[str, Path] = ".",
        config: Optional[RepoLensConfig] = None,
    ) -> None:
        self.raw_path = Path(path)
        if not self.raw_path.exists():
            raise RepositoryNotFoundError(f"Repository path does not exist: {self.raw_path}")
        if not self.raw_path.is_dir():
            raise InvalidRepositoryError(f"Repository path must be a directory: {self.raw_path}")

        self.root = self.raw_path.resolve()
        self.config = config or load_config(root_dir=self.root)
        # Ensure project root in config matches resolved path
        self.config.project.root = self.root

        self._orchestrator = AnalysisOrchestrator(self.config)
        self._last_result: Optional[AnalysisResult] = None

    @property
    def path(self) -> Path:
        """Returns the resolved root path of the repository."""
        return self.root

    def analyze(
        self, progress_callback: Optional[Callable[[str], None]] = None
    ) -> AnalysisResult:
        """
        Execute static codebase analysis and build the knowledge graph.

        Args:
            progress_callback: Optional callback receiving progress status messages.

        Returns:
            AnalysisResult with repository metadata, symbols, routes, detectors, and graph.
        """
        try:
            result = self._orchestrator.analyze(progress_callback=progress_callback)
            self._last_result = result
            return result
        except Exception as e:
            raise AnalysisError(f"Static analysis failed: {e}") from e

    def _ensure_analyzed(self) -> AnalysisResult:
        if self._last_result is None:
            return self.analyze()
        return self._last_result

    def dependencies(self) -> KnowledgeGraph:
        """
        Return the repository knowledge graph representing module and file dependencies.
        """
        self._ensure_analyzed()
        return self._orchestrator.knowledge_graph

    def symbols(
        self,
        file_filter: Optional[str] = None,
        language_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Extract code symbols (classes, functions, methods, routes, database models).

        Args:
            file_filter: Optional substring filter for relative file paths.
            language_filter: Optional language name (e.g. 'Python', 'TypeScript').

        Returns:
            List of structured symbol descriptors with line numbers.
        """
        self._ensure_analyzed()
        symbol_list: List[Dict[str, Any]] = []

        for rel_path, parsed in self._orchestrator.parsed_sources.items():
            if file_filter and file_filter not in rel_path:
                continue
            if language_filter and parsed.language.lower() != language_filter.lower():
                continue

            # Classes
            for cls_obj in parsed.classes:
                symbol_list.append({
                    "name": cls_obj.name,
                    "kind": "class",
                    "file": rel_path,
                    "line": cls_obj.line_number,
                    "language": parsed.language,
                    "bases": cls_obj.base_classes,
                    "docstring": cls_obj.docstring,
                })
                for m in cls_obj.methods:
                    symbol_list.append({
                        "name": f"{cls_obj.name}.{m.name}",
                        "kind": "method",
                        "file": rel_path,
                        "line": m.line_number,
                        "language": parsed.language,
                        "args": m.args,
                        "is_async": m.is_async,
                    })

            # Functions
            for fn in parsed.functions:
                symbol_list.append({
                    "name": fn.name,
                    "kind": "function",
                    "file": rel_path,
                    "line": fn.line_number,
                    "language": parsed.language,
                    "args": fn.args,
                    "is_async": fn.is_async,
                    "docstring": fn.docstring,
                })

            # Routes
            for r in parsed.routes:
                symbol_list.append({
                    "name": f"{r.http_method} {r.path}",
                    "kind": "route",
                    "file": rel_path,
                    "line": r.line_number,
                    "language": parsed.language,
                    "handler": r.handler_name,
                    "auth_required": r.auth_required,
                })

            # Database Models
            for db_model in parsed.db_models:
                symbol_list.append({
                    "name": db_model,
                    "kind": "database_model",
                    "file": rel_path,
                    "line": 1,
                    "language": parsed.language,
                })

        return symbol_list

    def architecture(self) -> List[ArchitectureFinding]:
        """Return detected architecture findings and high-level architectural patterns."""
        result = self._ensure_analyzed()
        return result.architecture

    def security(self) -> List[SecurityFinding]:
        """Return security scanner findings including potential secrets and risk patterns."""
        result = self._ensure_analyzed()
        return result.security_findings

    def search(self, query: str, top_k: int = 10) -> List[SearchResult]:
        """
        Search codebase files and symbols using relevance-ranked matching.

        Args:
            query: Term or question to search for.
            top_k: Maximum number of ranked results.
        """
        self._ensure_analyzed()
        ranker = CodebaseRanker(
            inventory=self._orchestrator.inventory,
            parsed_sources=self._orchestrator.parsed_sources,
            max_file_size=self.config.analysis.max_file_size,
        )
        return ranker.search(query=query, top_k=top_k)

    def impact(self, target: str) -> ImpactReport:
        """
        Trace direct and indirect dependencies to assess the impact of modifying a file.

        Args:
            target: Relative file path or symbol name.

        Returns:
            ImpactReport with direct dependents, callers, affected routes, and evidence.
        """
        result = self._ensure_analyzed()
        analyzer = ImpactAnalyzer(self._orchestrator.knowledge_graph, result)
        return analyzer.analyze(target)

    def explain(self, topic: Optional[str] = None) -> AgentResponse:
        """Explain the codebase architecture or a specific module."""
        result = self._ensure_analyzed()
        llm = get_llm_provider(self.config.ai)
        agent = ArchitectureAgent(result, llm=llm)
        return agent.explain(module_name=topic)

    def ask(self, question: str) -> AgentResponse:
        """Ask a question about the repository and receive grounded code citations."""
        result = self._ensure_analyzed()
        llm = get_llm_provider(self.config.ai)
        ranker = CodebaseRanker(
            inventory=self._orchestrator.inventory,
            parsed_sources=self._orchestrator.parsed_sources,
            max_file_size=self.config.analysis.max_file_size,
        )
        agent = QuestionAgent(result, ranker=ranker, llm=llm)
        return agent.ask(question)

    def generate_docs(self, output_dir: Optional[Path] = None) -> Dict[str, Path]:
        """Generate markdown documentation suite for the repository."""
        result = self._ensure_analyzed()
        target_dir = output_dir or self.root
        generator = DocumentationGenerator(target_dir)
        return generator.generate_all(result)
