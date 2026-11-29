"""Unit tests for the public Python library API."""

import pytest
from pathlib import Path
from repolens import (
    RepoLens,
    AnalysisResult,
    RepoLensConfig,
    RepositoryNotFoundError,
    InvalidRepositoryError,
)


def test_public_imports():
    """Verify primary classes are exported cleanly from top-level repolens package."""
    assert RepoLens is not None
    assert AnalysisResult is not None
    assert RepoLensConfig is not None
    assert RepositoryNotFoundError is not None
    assert InvalidRepositoryError is not None


def test_repolens_path_validation(tmp_path: Path):
    """Verify repository path validation."""
    non_existent = tmp_path / "does_not_exist"
    with pytest.raises(RepositoryNotFoundError):
        RepoLens(non_existent)

    single_file = tmp_path / "hello.py"
    single_file.write_text("print('hello')", encoding="utf-8")
    with pytest.raises(InvalidRepositoryError):
        RepoLens(single_file)


def test_repolens_analyze(tmp_path: Path):
    """Verify analyzing a repository through the public API."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    app_file = src_dir / "app.py"
    app_file.write_text(
        '"""App module."""\n\n'
        'class ServerConfig:\n'
        '    port: int = 8000\n\n'
        'def start_server(host: str = "0.0.0.0") -> None:\n'
        '    """Start server logic."""\n'
        '    pass\n',
        encoding="utf-8",
    )

    repo = RepoLens(tmp_path)
    result = repo.analyze()

    assert isinstance(result, AnalysisResult)
    assert "Python" in result.languages
    assert result.file_count >= 1
    assert isinstance(result.frameworks, list)

    # Test serialization
    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    assert as_dict["repository"]["name"] == tmp_path.name

    as_json = result.to_json()
    assert isinstance(as_json, str)
    assert "Python" in as_json
    assert "repository" in as_json


def test_repolens_symbols_and_search(tmp_path: Path):
    """Verify symbols extraction and search via public API."""
    lib_dir = tmp_path / "lib"
    lib_dir.mkdir()
    auth_file = lib_dir / "auth.py"
    auth_file.write_text(
        'def authenticate_user(token: str) -> bool:\n'
        '    """Verify user JWT token."""\n'
        '    return token == "secret"\n',
        encoding="utf-8",
    )

    repo = RepoLens(tmp_path)
    symbols = repo.symbols()
    assert any(s["name"] == "authenticate_user" and s["kind"] == "function" for s in symbols)

    # Symbol filtering
    py_symbols = repo.symbols(language_filter="Python")
    assert len(py_symbols) >= 1

    # Search
    search_results = repo.search("authenticate")
    assert len(search_results) >= 1
    assert any("auth.py" in r.file_path for r in search_results)


def test_repolens_impact(tmp_path: Path):
    """Verify impact analysis tracking."""
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    mod_a = pkg / "a.py"
    mod_a.write_text("def helper(): pass\n", encoding="utf-8")
    mod_b = pkg / "b.py"
    mod_b.write_text("from pkg.a import helper\ndef run(): helper()\n", encoding="utf-8")

    repo = RepoLens(tmp_path)
    repo.analyze()
    impact = repo.impact("pkg/a.py")

    assert impact["target"] == "pkg/a.py"
    assert "pkg/b.py" in impact["direct_dependents"]
