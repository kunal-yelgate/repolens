"""Cross-platform command execution and OS abstraction."""

import os
import platform
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

from repolens.exceptions import SecurityExecutionError
from repolens.utils.logging import log_debug, log_warning


@dataclass
class CommandResult:
    command: str
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


class CommandRunner:
    """Abstract/base command runner interface."""

    def run(
        self,
        cmd: Union[str, List[str]],
        cwd: Optional[Path] = None,
        timeout: int = 60,
        env: Optional[Dict[str, str]] = None,
        capture_output: bool = True,
        allow_shell: bool = False,
    ) -> CommandResult:
        raise NotImplementedError


def redact_sensitive_env(env_dict: Dict[str, str]) -> Dict[str, str]:
    """Redact sensitive environment variables from logs and output."""
    sensitive_patterns = ("KEY", "SECRET", "TOKEN", "PASSWORD", "AUTH", "CREDENTIAL")
    redacted = {}
    for k, v in env_dict.items():
        if any(pat in k.upper() for pat in sensitive_patterns):
            redacted[k] = "[REDACTED]"
        else:
            redacted[k] = v
    return redacted


class SafeCommandRunner(CommandRunner):
    """
    Cross-platform safe command runner for Windows, Linux, and macOS.
    Executes commands with shell=False by default using argument lists,
    resolves system binaries, sets strict timeouts, and redacts sensitive data.
    """

    def __init__(self) -> None:
        self.os_type = platform.system().lower()  # windows, linux, darwin

    def is_windows(self) -> bool:
        return self.os_type == "windows"

    def run(
        self,
        cmd: Union[str, List[str]],
        cwd: Optional[Path] = None,
        timeout: int = 60,
        env: Optional[Dict[str, str]] = None,
        capture_output: bool = True,
        allow_shell: bool = False,
    ) -> CommandResult:
        working_dir = str(cwd) if cwd else None
        merged_env = os.environ.copy()
        if env:
            merged_env.update(env)

        # Parse command arguments into a list
        if isinstance(cmd, str):
            cmd_str = cmd.strip()
            # If shell is not allowed, check for dangerous metacharacters
            if not allow_shell and re.search(r'[;&|`$><]', cmd_str):
                return CommandResult(
                    command=cmd_str,
                    exit_code=-1,
                    stdout="",
                    stderr=f"Refusing to execute command with shell metacharacters: {cmd_str}",
                    timed_out=False,
                )
            try:
                cmd_args = shlex.split(cmd_str, posix=not self.is_windows())
            except Exception as e:
                return CommandResult(
                    command=cmd_str,
                    exit_code=-1,
                    stdout="",
                    stderr=f"Failed to parse command arguments: {e}",
                    timed_out=False,
                )
        else:
            cmd_args = list(cmd)
            cmd_str = " ".join(cmd_args)

        if not cmd_args:
            return CommandResult(
                command=cmd_str,
                exit_code=-1,
                stdout="",
                stderr="Empty command provided.",
                timed_out=False,
            )

        # Resolve binary path on Windows (e.g. pytest -> pytest.exe, npm -> npm.cmd)
        binary = cmd_args[0]
        resolved_binary = shutil.which(binary)
        if resolved_binary:
            cmd_args[0] = resolved_binary
        elif not Path(binary).exists():
            log_debug(f"Binary '{binary}' not found on system PATH.")

        log_debug(f"SafeCommandRunner executing: {cmd_str} (shell={allow_shell})")

        try:
            process = subprocess.Popen(
                cmd_args,
                cwd=working_dir,
                env=merged_env,
                shell=allow_shell,
                stdout=subprocess.PIPE if capture_output else None,
                stderr=subprocess.PIPE if capture_output else None,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            stdout, stderr = process.communicate(timeout=timeout)
            return CommandResult(
                command=cmd_str,
                exit_code=process.returncode,
                stdout=stdout or "",
                stderr=stderr or "",
                timed_out=False,
            )
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            return CommandResult(
                command=cmd_str,
                exit_code=-1,
                stdout=stdout or "",
                stderr=(stderr or "") + "\nCommand timed out.",
                timed_out=True,
            )
        except FileNotFoundError as e:
            return CommandResult(
                command=cmd_str,
                exit_code=-1,
                stdout="",
                stderr=f"Executable not found: {binary} ({e})",
                timed_out=False,
            )
        except Exception as e:
            return CommandResult(
                command=cmd_str,
                exit_code=-1,
                stdout="",
                stderr=str(e),
                timed_out=False,
            )


default_runner = SafeCommandRunner()
