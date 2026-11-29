"""Evidence tracking, categorical confidence estimation, and evidence validation."""

from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from repolens.utils.filesystem import read_file_safely


class ConfidenceLevel(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"


class EvidenceLocation(BaseModel):
    file: str
    line: int = 1
    column: Optional[int] = None
    end_line: Optional[int] = None
    end_column: Optional[int] = None
    snippet: Optional[str] = None


class Evidence(BaseModel):
    finding_type: str  # dependency, route, framework, entrypoint, database, security, architecture
    source: Optional[str] = None
    target: Optional[str] = None
    location: EvidenceLocation
    method: str  # ast_import_resolution, ast_decorator, manifest_dependency, pattern_match
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    is_valid: bool = True
    validation_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.finding_type,
            "source": self.source,
            "target": self.target,
            "evidence": {
                "file": self.location.file,
                "line": self.location.line,
                "column": self.location.column,
            },
            "method": self.method,
            "confidence": self.confidence.value.lower(),
            "valid": self.is_valid,
        }


# Backwards compatibility models
class EvidenceRecord(BaseModel):
    category: str
    fact: str
    source_file: str
    line_number: int = 1
    confidence: float = 1.0


class ConfidenceScore(BaseModel):
    value: float  # 0.0 to 1.0
    label: str  # High (>= 0.85), Moderate (0.60 - 0.84), Low (< 0.60)

    @classmethod
    def from_float(cls, val: float) -> "ConfidenceScore":
        val_clamped = max(0.0, min(1.0, val))
        if val_clamped >= 0.85:
            lbl = "High"
        elif val_clamped >= 0.60:
            lbl = "Moderate"
        else:
            lbl = "Low"
        return cls(value=round(val_clamped, 2), label=lbl)

    @classmethod
    def from_level(cls, level: ConfidenceLevel) -> "ConfidenceScore":
        mapping = {
            ConfidenceLevel.HIGH: (0.95, "High"),
            ConfidenceLevel.MEDIUM: (0.75, "Moderate"),
            ConfidenceLevel.LOW: (0.50, "Low"),
            ConfidenceLevel.UNKNOWN: (0.0, "Unknown"),
        }
        val, lbl = mapping.get(level, (0.0, "Unknown"))
        return cls(value=val, label=lbl)


class EvidenceValidator:
    """Validates evidence records against the physical repository on disk."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root.resolve()

    def validate(self, evidence: Evidence) -> Evidence:
        """
        Validate evidence:
        1. Target file must exist.
        2. Line number must be >= 1 and <= total file lines.
        3. Optional snippet must match or overlap lines.
        """
        file_path = self.repo_root / evidence.location.file
        if not file_path.exists():
            evidence.is_valid = False
            evidence.validation_message = f"Referenced evidence file does not exist: {evidence.location.file}"
            evidence.confidence = ConfidenceLevel.UNKNOWN
            return evidence

        if file_path.is_dir():
            evidence.is_valid = False
            evidence.validation_message = f"Referenced evidence target is a directory, not a file: {evidence.location.file}"
            evidence.confidence = ConfidenceLevel.UNKNOWN
            return evidence

        content = read_file_safely(file_path)
        if content is None:
            evidence.is_valid = False
            evidence.validation_message = f"Unable to read evidence file: {evidence.location.file}"
            evidence.confidence = ConfidenceLevel.UNKNOWN
            return evidence

        lines = content.splitlines()
        total_lines = len(lines)

        if evidence.location.line < 1 or (total_lines > 0 and evidence.location.line > total_lines):
            evidence.is_valid = False
            evidence.validation_message = (
                f"Line number {evidence.location.line} out of range (total lines: {total_lines})"
            )
            evidence.confidence = ConfidenceLevel.LOW
            return evidence

        # Validate snippet if present
        if evidence.location.snippet:
            clean_snippet = evidence.location.snippet.strip()
            # Check context window of +/- 3 lines around target line
            start_idx = max(0, evidence.location.line - 4)
            end_idx = min(total_lines, evidence.location.line + 3)
            window_text = "\n".join(lines[start_idx:end_idx])
            if clean_snippet not in window_text:
                evidence.is_valid = False
                evidence.validation_message = "Snippet text does not match content near line number (stale evidence)"
                evidence.confidence = ConfidenceLevel.LOW
                return evidence

        evidence.is_valid = True
        evidence.validation_message = "Evidence verified against current codebase."
        return evidence
