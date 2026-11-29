"""Unit tests for KnowledgeGraph queries and Codebase Impact Analysis."""

from pathlib import Path
from typer.testing import CliRunner

from repolens import RepoLens
from repolens.analysis.impact import ImpactAnalyzer, ImpactSeverity
from repolens.cli.main import app
from repolens.graph.builder import KnowledgeGraph
from repolens.graph.models import EntityType, GraphEdge, GraphNode, RelationType


def test_knowledge_graph_operations():
    kg = KnowledgeGraph()
    n_a = GraphNode(id="file:a.py", label="a.py", entity_type=EntityType.FILE)
    n_b = GraphNode(id="file:b.py", label="b.py", entity_type=EntityType.FILE)
    n_c = GraphNode(id="file:c.py", label="c.py", entity_type=EntityType.FILE)

    kg.add_node(n_a)
    kg.add_node(n_b)
    kg.add_node(n_c)

    # b imports a, c imports b -> c -> b -> a
    kg.add_edge(GraphEdge(source="file:b.py", target="file:a.py", relation=RelationType.IMPORTS))
    kg.add_edge(GraphEdge(source="file:c.py", target="file:b.py", relation=RelationType.IMPORTS))

    assert kg.get_dependencies("file:b.py") == ["file:a.py"]
    assert kg.get_dependents("file:b.py") == ["file:c.py"]
    assert kg.get_dependents("file:a.py") == ["file:b.py"]

    # Shortest path
    path = kg.find_shortest_path("file:c.py", "file:a.py")
    assert path == ["file:c.py", "file:b.py", "file:a.py"]

    # Connected components
    components = kg.find_connected_components()
    assert len(components) == 1
    assert len(components[0]) == 3

    # Export JSON
    json_str = kg.export_json()
    assert '"file:a.py"' in json_str
    assert '"IMPORTS"' in json_str

    # Export GraphML
    graphml_str = kg.export_graphml()
    assert "<graphml" in graphml_str
    assert "file:b.py" in graphml_str


def test_impact_analyzer_chain_and_endpoints(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()

    # db.py
    (src / "db.py").write_text("class UserModel: pass\n", encoding="utf-8")
    # service.py imports db.py
    (src / "service.py").write_text("from src.db import UserModel\nclass UserService: pass\n", encoding="utf-8")
    # routes.py imports service.py and defines route
    (src / "routes.py").write_text(
        "from fastapi import FastAPI\nfrom src.service import UserService\n"
        "app = FastAPI()\n"
        "@app.get('/users')\ndef get_users(): pass\n",
        encoding="utf-8",
    )
    # test_service.py imports service.py
    (src / "test_service.py").write_text("from src.service import UserService\ndef test_u(): pass\n", encoding="utf-8")

    repo = RepoLens(tmp_path)
    result = repo.analyze()

    analyzer = ImpactAnalyzer(repo.dependencies(), result)

    # Analyze impact of db.py
    report = analyzer.analyze("src/db.py")

    assert report.target == "src/db.py"
    assert "src/service.py" in report.direct_dependents
    # routes.py and test_service.py should be indirect dependents
    assert "src/routes.py" in report.indirect_dependents or "src/routes.py" in report.direct_dependents
    assert any("/users" in ep for ep in report.affected_endpoints)
    assert any("test_service.py" in t for t in report.affected_test_files)
    assert len(report.relations) >= 2


def test_cli_impact_command(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "core.py").write_text("def base(): pass\n", encoding="utf-8")
    (src / "app.py").write_text("from src.core import base\n", encoding="utf-8")

    runner = CliRunner()

    # Help flag
    help_res = runner.invoke(app, ["impact", "--help"])
    assert help_res.exit_code == 0
    assert "impact" in help_res.stdout.lower()

    # Execute impact command with JSON
    run_res = runner.invoke(app, ["impact", "src/core.py", "--path", str(tmp_path), "--json"])
    assert run_res.exit_code == 0
    assert "src/core.py" in run_res.stdout
    assert "src/app.py" in run_res.stdout
