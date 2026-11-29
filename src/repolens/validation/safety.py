"""Command safety rules, guardrails, and policy validation."""

import re
import shlex
from typing import List, Set, Tuple, Union

from repolens.exceptions import SecurityExecutionError

# Dangerous system-level commands and destructive patterns
DANGEROUS_COMMAND_PATTERNS = [
    re.compile(r'\brm\s+-[rf]{1,2}\s+[/~]'),
    re.compile(r'\bformat\s+[c-z]:', re.IGNORECASE),
    re.compile(r'\bdel\s+/[fqs]\s+[c-z]:\\', re.IGNORECASE),
    re.compile(r'\bdd\s+if='),
    re.compile(r'\bmkfs\b'),
    re.compile(r'\bshutdown\b'),
    re.compile(r'\breboot\b'),
    re.compile(r'\bcurl\s+.*\|\s*sh\b'),
    re.compile(r'\bwget\s+.*\|\s*sh\b'),
    re.compile(r':\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;:'),  # Fork bomb
]

# Shell metacharacters that enable arbitrary command chaining or redirection
SHELL_METACHAR_PATTERN = re.compile(r'[;&|`$><]')

# Allowed standard test runner base commands
SAFE_TEST_BINARIES: Set[str] = {
    "pytest",
    "python",
    "python3",
    "py",
    "poetry",
    "pipenv",
    "npm",
    "pnpm",
    "yarn",
    "npx",
    "vitest",
    "jest",
    "go",
    "cargo",
    "mvn",
    "gradle",
    "dotnet",
}

# Standard safe test command invocations
SAFE_TEST_COMMANDS: Set[str] = {
    "pytest",
    "python -m pytest",
    "python3 -m pytest",
    "poetry run pytest",
    "pipenv run pytest",
    "npm test",
    "pnpm test",
    "yarn test",
    "npx vitest run",
    "npx vitest",
    "npx jest",
    "go test ./...",
    "cargo test",
    "mvn test",
    "gradle test",
    "dotnet test",
}


def is_safe_command(cmd: Union[str, List[str]]) -> Tuple[bool, str]:
    """
    Check if a command is considered safe to execute.
    Enforces allowlist validation, rejects dangerous shell metacharacters,
    and blocks destructive command patterns.

    Args:
        cmd: Command string or argument list.

    Returns:
        Tuple of (is_safe: bool, reason: str).
    """
    if isinstance(cmd, list):
        cmd_str = " ".join(cmd)
        args = cmd
    else:
        cmd_str = cmd.strip()
        # Check for dangerous shell metacharacters (chaining, piping, redirection)
        if SHELL_METACHAR_PATTERN.search(cmd_str):
            return False, f"Command contains forbidden shell metacharacters or chaining: '{cmd_str}'"
        try:
            args = shlex.split(cmd_str)
        except Exception as e:
            return False, f"Failed to parse command arguments safely: {e}"

    if not args:
        return False, "Empty command."

    # 1. Check against dangerous patterns
    for pattern in DANGEROUS_COMMAND_PATTERNS:
        if pattern.search(cmd_str):
            return False, f"Command contains potentially destructive or dangerous operations: '{cmd_str}'"

    # 2. Check binary against allowlist of safe tools
    binary = args[0].lower().replace(".exe", "").replace(".cmd", "").replace(".bat", "")
    # Handle path prefixes e.g. /usr/bin/pytest or C:\venv\pytest
    binary_name = binary.split("/")[-1].split("\\")[-1]

    if binary_name not in SAFE_TEST_BINARIES:
        return False, f"Binary '{binary_name}' is not an authorized test/diagnostic runner."

    # 3. Block arbitrary inline code execution
    # e.g. python -c "arbitrary code" or node -e "arbitrary code"
    for idx, arg in enumerate(args):
        if arg in {"-c", "-e", "--eval"}:
            return False, f"Arbitrary code execution flag '{arg}' is disallowed in test execution."

    return True, "Safe"


def validate_safe_command(cmd: Union[str, List[str]]) -> None:
    """
    Validate that a command is safe, raising SecurityExecutionError if unsafe.
    """
    safe, reason = is_safe_command(cmd)
    if not safe:
        raise SecurityExecutionError(reason)
