"""Console rendering of findings."""

from __future__ import annotations

from rich.console import Console

from .checks import ASSUMPTIONS, ERROR, INFO, OK, WARN, Finding, worst_level

console = Console()
_STYLE = {OK: ("green", " ok "), INFO: ("cyan", "info"), WARN: ("yellow", "WARN"),
          ERROR: ("bold red", "FAIL")}


def print_findings(findings: list[Finding], title: str) -> str:
    console.rule(title)
    for f in findings:
        style, tag = _STYLE[f.level]
        console.print(f"[{style}]\\[{tag}][/{style}] {f.message}", highlight=False)
        if f.hint and f.level in (WARN, ERROR):
            console.print(f"       [dim]-> {f.hint}[/dim]", highlight=False)
    worst = worst_level(findings)
    n_err = sum(f.level == ERROR for f in findings)
    n_warn = sum(f.level == WARN for f in findings)
    if worst == ERROR:
        console.print(f"[bold red]{n_err} problem(s) must be fixed[/bold red], {n_warn} warning(s).")
    elif worst == WARN:
        console.print(f"[yellow]Usable, with {n_warn} warning(s).[/yellow]")
    else:
        console.print("[green]All checks passed.[/green]")
    return worst


def print_assumptions(findings: list[Finding]) -> None:
    """One line: the four assumptions visual odometry rests on and whether they hold."""
    parts = []
    for name, codes in ASSUMPTIONS.items():
        hits = [f for f in findings if f.code in codes]
        if not hits:
            parts.append(f"[dim]{name} ?[/dim]")
            continue
        lvl = worst_level(hits)
        style = {ERROR: "bold red", WARN: "yellow"}.get(lvl, "green")
        mark = {ERROR: "x", WARN: "!"}.get(lvl, "ok")
        parts.append(f"[{style}]{name} {mark}[/{style}]")
    console.print("  VO assumptions: " + "   ".join(parts), highlight=False)
