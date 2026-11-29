"""CLI command for dependency and codebase impact analysis."""

from pathlib import Path
from typing import Annotated, Optional
import typer
from rich.panel import Panel
from rich.table import Table

from repolens.api import RepoLens
from repolens.cli.common import unwrap_opt
from repolens.utils.logging import console, print_error, print_info


def run_impact_cmd(
    target: Annotated[str, typer.Argument(help="Relative file path or symbol to analyze for impact")],
    path: Annotated[Path, typer.Option("--path", "-p", help="Repository directory")] = Path("."),
    json_output: Annotated[bool, typer.Option("--json", help="Output in JSON format")] = False,
) -> None:
    """Analyze the impact of modifying a specific file or symbol across the codebase."""
    target_str = unwrap_opt(target)
    root_path = unwrap_opt(path) or Path(".")

    if not target_str:
        print_error("A target file or symbol is required. Example: repolens impact src/services/user.py")
        raise typer.Exit(1)

    try:
        repo = RepoLens(root_path)
        with console.status(f"[bold cyan]Analyzing impact of modifying '{target_str}'...[/bold cyan]"):
            impact = repo.impact(target_str)
    except Exception as e:
        print_error(f"Impact analysis failed: {e}")
        raise typer.Exit(1)

    if json_output:
        import json
        console.print(json.dumps(impact.to_dict(), indent=2))
        return

    console.print(
        Panel.fit(
            f"[bold cyan]RepoLens Impact Analysis[/bold cyan]\n"
            f"Target: [bold yellow]{impact.target}[/bold yellow] ({impact.target_type.upper()})\n"
            f"[dim]{impact.summary}[/dim]",
            border_style="cyan",
        )
    )

    # 1. Direct Dependents Table
    if impact.direct_dependents:
        table_direct = Table(title="Direct Dependents (Directly Imports Target)", border_style="green")
        table_direct.add_column("Dependent File", style="bold green")
        for dep in impact.direct_dependents:
            table_direct.add_row(dep)
        console.print(table_direct)
    else:
        print_info("No direct dependents found. Target appears isolated or leaf component.")

    # 2. Transitive Dependents Table
    if impact.indirect_dependents:
        table_indirect = Table(title="Indirect Dependents (Transitive Dependency Chain)", border_style="yellow")
        table_indirect.add_column("Transitively Affected File", style="yellow")
        for dep in impact.indirect_dependents:
            table_indirect.add_row(dep)
        console.print(table_indirect)

    # 3. Affected API Endpoints
    if impact.affected_endpoints:
        table_ep = Table(title="Potentially Affected API Endpoints", border_style="magenta")
        table_ep.add_column("Method & Path", style="bold magenta")
        for ep in impact.affected_endpoints:
            table_ep.add_row(ep)
        console.print(table_ep)

    # 4. Affected Tests
    if impact.affected_test_files:
        table_tests = Table(title="Recommended Tests to Run", border_style="blue")
        table_tests.add_column("Test File", style="cyan")
        for t in impact.affected_test_files:
            table_tests.add_row(t)
        console.print(table_tests)
