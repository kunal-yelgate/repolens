"""RepoLens exception hierarchy."""

class RepoLensError(Exception):
    """Base exception for all RepoLens operations."""
    pass


class RepositoryNotFoundError(RepoLensError, FileNotFoundError):
    """Raised when the specified repository path does not exist."""
    pass


class InvalidRepositoryError(RepoLensError, ValueError):
    """Raised when the specified path is not a valid directory."""
    pass


class ConfigurationError(RepoLensError):
    """Raised when configuration is invalid or missing required fields."""
    pass


class AnalysisError(RepoLensError):
    """Raised when static analysis encounters an unrecoverable failure."""
    pass


class SecurityExecutionError(RepoLensError):
    """Raised when an unsafe or unauthorized command execution is attempted."""
    pass
