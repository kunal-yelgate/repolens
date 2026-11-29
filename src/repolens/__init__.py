"""
RepoLens - Evidence-backed intelligence for understanding any codebase.
"""

from repolens.api import RepoLens
from repolens.analysis.orchestrator import AnalysisResult, RepositoryInfo
from repolens.config.models import RepoLensConfig
from repolens.exceptions import (
    AnalysisError,
    ConfigurationError,
    InvalidRepositoryError,
    RepoLensError,
    RepositoryNotFoundError,
    SecurityExecutionError,
)

__version__ = "0.1.0"
__author__ = "RepoLens Team"

__all__ = [
    "RepoLens",
    "AnalysisResult",
    "RepositoryInfo",
    "RepoLensConfig",
    "RepoLensError",
    "RepositoryNotFoundError",
    "InvalidRepositoryError",
    "ConfigurationError",
    "AnalysisError",
    "SecurityExecutionError",
    "__version__",
]
