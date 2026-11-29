"""Codebase impact analysis and dependency change propagation engine."""

from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from repolens.analysis.orchestrator import AnalysisResult
from repolens.graph.builder import KnowledgeGraph
from repolens.graph.models import EntityType, RelationType


class ImpactSeverity(str, Enum):
    DIRECT = "DIRECT"
    INDIRECT = "INDIRECT"
    POTENTIAL = "POTENTIAL"
    UNKNOWN = "UNKNOWN"


class ImpactRelation(BaseModel):
    source: str
    target: str
    severity: ImpactSeverity
    reason: str
    evidence_file: str
    line: Optional[int] = None


class ImpactReport(BaseModel):
    target: str
    target_type: str  # file, module, symbol
    direct_dependents: List[str] = Field(default_factory=list)
    indirect_dependents: List[str] = Field(default_factory=list)
    affected_endpoints: List[str] = Field(default_factory=list)
    affected_database_models: List[str] = Field(default_factory=list)
    affected_test_files: List[str] = Field(default_factory=list)
    relations: List[ImpactRelation] = Field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


class ImpactAnalyzer:
    """
    Analyzes codebase dependency impact for proposed changes to files, modules, or symbols.
    Identifies direct dependents, indirect dependents, affected API endpoints, and database models.
    """

    def __init__(self, knowledge_graph: KnowledgeGraph, analysis_result: AnalysisResult) -> None:
        self.kg = knowledge_graph
        self.result = analysis_result

    def analyze(self, target: str) -> ImpactReport:
        clean_target = target.replace("\\", "/").strip().lstrip("./")

        # Determine target node ID
        file_node_id = f"file:{clean_target}"
        mod_node_id = f"module:{clean_target}"

        matched_node = None
        target_type = "file"
        if file_node_id in self.kg.graph:
            matched_node = file_node_id
            target_type = "file"
        elif mod_node_id in self.kg.graph:
            matched_node = mod_node_id
            target_type = "module"
        else:
            # Check if any node matches the symbol or partial path
            for nid in self.kg.graph.nodes:
                if nid.endswith(f":{clean_target}") or nid.endswith(f"/{clean_target}"):
                    matched_node = nid
                    target_type = "symbol"
                    break

        if not matched_node:
            return ImpactReport(
                target=clean_target,
                target_type="unknown",
                summary=(
                    f"Target '{clean_target}' was not found in the codebase knowledge graph. "
                    "Ensure the path is relative to the repository root."
                ),
            )

        direct_deps: Set[str] = set()
        indirect_deps: Set[str] = set()
        relations: List[ImpactRelation] = []

        # 1. Direct Dependents (predecessors in imports / calls)
        for pred in self.kg.graph.predecessors(matched_node):
            edge_data = self.kg.graph.get_edge_data(pred, matched_node) or {}
            rel = edge_data.get("relation", "DEPENDS_ON")
            pred_name = pred.split(":", 1)[-1]
            if pred_name != clean_target:
                direct_deps.add(pred_name)
                relations.append(
                    ImpactRelation(
                        source=pred_name,
                        target=clean_target,
                        severity=ImpactSeverity.DIRECT,
                        reason=f"Directly {rel.lower()} {clean_target}",
                        evidence_file=pred_name,
                        line=edge_data.get("line_number", 1),
                    )
                )

        # 2. Indirect Dependents (predecessors of direct dependents)
        for direct_dep in list(direct_deps):
            direct_id = f"file:{direct_dep}"
            if direct_id in self.kg.graph:
                for second_pred in self.kg.graph.predecessors(direct_id):
                    sec_name = second_pred.split(":", 1)[-1]
                    if (
                        sec_name != clean_target
                        and sec_name not in direct_deps
                        and sec_name not in indirect_deps
                    ):
                        indirect_deps.add(sec_name)
                        sec_edge = self.kg.graph.get_edge_data(second_pred, direct_id) or {}
                        sec_rel = sec_edge.get("relation", "DEPENDS_ON")
                        relations.append(
                            ImpactRelation(
                                source=sec_name,
                                target=direct_dep,
                                severity=ImpactSeverity.INDIRECT,
                                reason=f"Transitively depends on {clean_target} via {direct_dep} ({sec_rel.lower()})",
                                evidence_file=sec_name,
                                line=sec_edge.get("line_number", 1),
                            )
                        )

        # 3. Affected Endpoints
        affected_files = {clean_target} | direct_deps | indirect_deps
        affected_endpoints: List[str] = []
        for ep in self.result.endpoints:
            if ep.file_path in affected_files:
                affected_endpoints.append(
                    f"{ep.http_method} {ep.path} [{ep.file_path}:{ep.line_number}]"
                )

        # 4. Affected Database Models
        affected_models: List[str] = []
        for db in self.result.database:
            for m in db.models:
                if any(m in f for f in affected_files):
                    affected_models.append(f"{db.technology}: {m}")

        # 5. Affected Test Files
        affected_tests: List[str] = []
        for f in affected_files:
            fname = Path(f).name.lower()
            if "test" in fname or fname.startswith("test_") or fname.endswith("_test.py"):
                affected_tests.append(f)

        summary = (
            f"Modifying '{clean_target}' potentially affects {len(direct_deps)} direct dependent(s), "
            f"{len(indirect_deps)} transitive dependent(s), {len(affected_endpoints)} API endpoint(s), "
            f"and {len(affected_tests)} test file(s)."
        )

        return ImpactReport(
            target=clean_target,
            target_type=target_type,
            direct_dependents=sorted(list(direct_deps)),
            indirect_dependents=sorted(list(indirect_deps)),
            affected_endpoints=sorted(affected_endpoints),
            affected_database_models=sorted(affected_models),
            affected_test_files=sorted(affected_tests),
            relations=relations,
            summary=summary,
        )
