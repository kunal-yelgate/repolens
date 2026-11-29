"""Unit tests for Evidence Engine and Evidence Validator."""

from pathlib import Path
from repolens.analysis.evidence import (
    ConfidenceLevel,
    ConfidenceScore,
    Evidence,
    EvidenceLocation,
    EvidenceValidator,
)


def test_evidence_model_serialization():
    ev = Evidence(
        finding_type="dependency",
        source="UserController",
        target="UserService",
        location=EvidenceLocation(file="src/controllers/user.py", line=12, column=1),
        method="ast_import_resolution",
        confidence=ConfidenceLevel.HIGH,
    )
    d = ev.to_dict()
    assert d["type"] == "dependency"
    assert d["source"] == "UserController"
    assert d["target"] == "UserService"
    assert d["evidence"]["file"] == "src/controllers/user.py"
    assert d["evidence"]["line"] == 12
    assert d["evidence"]["column"] == 1
    assert d["method"] == "ast_import_resolution"
    assert d["confidence"] == "high"
    assert d["valid"] is True


def test_evidence_validator_valid_file_and_line(tmp_path: Path):
    target_file = tmp_path / "service.py"
    target_file.write_text("class UserService:\n    def get_user(self): pass\n", encoding="utf-8")

    validator = EvidenceValidator(tmp_path)
    ev = Evidence(
        finding_type="class",
        source="UserService",
        location=EvidenceLocation(
            file="service.py",
            line=1,
            snippet="class UserService:",
        ),
        method="ast_class_def",
        confidence=ConfidenceLevel.HIGH,
    )

    validated = validator.validate(ev)
    assert validated.is_valid is True
    assert "verified" in validated.validation_message.lower()


def test_evidence_validator_missing_file(tmp_path: Path):
    validator = EvidenceValidator(tmp_path)
    ev = Evidence(
        finding_type="route",
        location=EvidenceLocation(file="non_existent.py", line=10),
        method="ast_route",
    )
    validated = validator.validate(ev)
    assert validated.is_valid is False
    assert "does not exist" in validated.validation_message


def test_evidence_validator_out_of_range_line(tmp_path: Path):
    target_file = tmp_path / "small.py"
    target_file.write_text("line 1\nline 2\n", encoding="utf-8")

    validator = EvidenceValidator(tmp_path)
    ev = Evidence(
        finding_type="line",
        location=EvidenceLocation(file="small.py", line=99),
        method="parser",
    )
    validated = validator.validate(ev)
    assert validated.is_valid is False
    assert "out of range" in validated.validation_message


def test_evidence_validator_stale_snippet(tmp_path: Path):
    target_file = tmp_path / "modified.py"
    target_file.write_text("def new_implementation():\n    pass\n", encoding="utf-8")

    validator = EvidenceValidator(tmp_path)
    ev = Evidence(
        finding_type="function",
        location=EvidenceLocation(
            file="modified.py",
            line=1,
            snippet="def old_deprecated_function():",
        ),
        method="ast_function",
    )
    validated = validator.validate(ev)
    assert validated.is_valid is False
    assert "stale evidence" in validated.validation_message.lower()
