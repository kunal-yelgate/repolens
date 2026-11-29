"""Shared CLI helpers."""

from typing import Any
from repolens.analysis.orchestrator import AnalysisOrchestrator, AnalysisResult
from repolens.utils.logging import error_console


def unwrap_opt(val: Any) -> Any:
    """Unwrap Typer default OptionInfo or ArgumentInfo objects."""
    if val is not None and type(val).__name__ in {"OptionInfo", "ArgumentInfo"}:
        return getattr(val, "default", None)
    return val


def run_analysis_with_progress(orchestrator: AnalysisOrchestrator) -> AnalysisResult:
    """Run repository analysis with live progress on the terminal."""
    with error_console.status("Starting repository analysis...", spinner="dots") as status:
        return orchestrator.analyze(progress_callback=status.update)
