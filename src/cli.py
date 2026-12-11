"""Phase 5: Terminal-first Rich CLI for DPDP Act 2023 & Rules 2025 Local AI Compliance Auditor."""

from __future__ import annotations

import argparse
import sys

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich import box

from src.auditor import load_last_report, run_local_compliance_audit
from src.config import DEFAULT_LOCAL_MODEL, DEFAULT_OLLAMA_URL, MOCK_ORG_DIR, LEGAL_DB_PATH
from src.legal_fetcher import get_sync_metadata, load_clauses_by_domain, sync_dpdp_from_online
from src.local_llm import LocalOllamaClient
from src.mock_data_generator import generate_mock_data_files, load_mock_org_data
from src.models import AuditReport, ComplianceStatus, Severity

console = Console()


def _status_badge(status: ComplianceStatus) -> str:
    if status == ComplianceStatus.COMPLIANT:
        return "[bold green]COMPLIANT[/bold green]"
    if status == ComplianceStatus.PARTIAL:
        return "[bold yellow]PARTIAL[/bold yellow]"
    return "[bold red]NON_COMPLIANT[/bold red]"


def _severity_badge(severity: Severity) -> str:
    colors = {
        Severity.CRITICAL: "bold white on red",
        Severity.HIGH: "bold red",
        Severity.MEDIUM: "bold yellow",
        Severity.LOW: "cyan",
        Severity.INFO: "green",
    }
    style = colors.get(severity, "white")
    return f"[{style}]{severity.value}[/{style}]"


def render_legal_summary() -> None:
    meta = get_sync_metadata()
    clauses = load_clauses_by_domain()

    src_table = Table(title="Synced Official DPDP Legal Sources (Public Online -> Local SQLite)", box=box.ROUNDED)
    src_table.add_column("Source ID", style="cyan")
    src_table.add_column("Document", style="white")
    src_table.add_column("Status", style="green")
    src_table.add_column("Extracted Chars", justify="right", style="magenta")
    for m in meta:
        src_table.add_row(m["source_id"], m["source_name"], m["status"], f"{m['char_count']:,}")
    console.print(src_table)

    clause_table = Table(title=f"Indexed DPDP Compliance Clauses ({len(clauses)} domains/sections)", box=box.ROUNDED)
    clause_table.add_column("ID", style="cyan", no_wrap=True)
    clause_table.add_column("Section / Rule", style="yellow")
    clause_table.add_column("Title", style="white")
    clause_table.add_column("Max Penalty", style="red")
    for c in clauses:
        clause_table.add_row(c.clause_id, c.section_ref, c.title, c.max_penalty_inr)
    console.print(clause_table)


def render_mock_data_summary() -> None:
    data = load_mock_org_data()
    table = Table(title=f"Mock Organizational Datasets ({MOCK_ORG_DIR})", box=box.ROUNDED)
    table.add_column("Domain", style="cyan")
    table.add_column("Record ID", style="yellow")
    table.add_column("Entity Type", style="white")
    table.add_column("Scenario Summary", style="dim")
    for domain, payload in data.items():
        for rec in payload["records"]:
            table.add_row(domain, rec["record_id"], rec["entity_type"], rec.get("notes", "")[:90])
    console.print(table)


def render_audit_report(report: AuditReport) -> None:
    score_color = "green" if report.compliance_score_pct >= 80 else ("yellow" if report.compliance_score_pct >= 50 else "red")

    header = (
        f"[bold]Organization:[/bold] {report.organization_name}\n"
        f"[bold]Local AI Model:[/bold] {report.model_used}\n"
        f"[bold]Verified Endpoint:[/bold] [green]{report.endpoint_verified_local}[/green] "
        "(Strict localhost-only; zero organizational data leaves this machine)\n"
        f"[bold]Total Checks:[/bold] {report.total_checks}  |  "
        f"[green]Compliant: {report.compliant_count}[/green]  |  "
        f"[yellow]Partial: {report.partial_count}[/yellow]  |  "
        f"[red]Non-Compliant: {report.non_compliant_count}[/red]\n"
        f"[bold]Overall DPDP Compliance Score:[/bold] [{score_color}][bold]{report.compliance_score_pct}%[/bold][/{score_color}]"
    )
    console.print(Panel(header, title="DPDP Act 2023 & Rules 2025 — Local AI Compliance Dashboard", border_style="blue"))

    table = Table(title="Compliance Findings Overview", box=box.ROUNDED, show_lines=True)
    table.add_column("Check", style="cyan", no_wrap=True)
    table.add_column("Domain", style="white")
    table.add_column("Record", style="yellow", no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("Severity", no_wrap=True)
    table.add_column("DPDP Citation", style="magenta")
    table.add_column("Key Finding", style="white")

    for f in report.findings:
        table.add_row(
            f.check_id,
            f.domain,
            f.record_ref,
            _status_badge(f.status),
            _severity_badge(f.severity),
            f.cited_section,
            f.ai_reasoning[:140] + ("..." if len(f.ai_reasoning) > 140 else ""),
        )
    console.print(table)

    non_compliant = [f for f in report.findings if f.status != ComplianceStatus.COMPLIANT]
    if non_compliant:
        console.print("\n[bold red]Detailed Non-Compliant / Partial Findings & Remediation[/bold red]")
        for f in non_compliant:
            body = (
                f"[bold]Record:[/bold] {f.record_ref} ({f.domain}) | [bold]Citation:[/bold] {f.cited_section}\n"
                f"[bold]Severity:[/bold] {_severity_badge(f.severity)}\n"
                f"[bold]Rule Signals:[/bold] {'; '.join(f.deterministic_signals) if f.deterministic_signals else 'AI semantic finding'}\n"
                f"[bold]AI Analysis:[/bold] {f.ai_reasoning}\n"
                f"[bold green]Remediation:[/bold green] {f.remediation}"
            )
            console.print(Panel(body, title=f"{f.check_id}: {f.record_ref}", border_style="red"))


def cmd_sync(_args: argparse.Namespace) -> int:
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        progress.add_task("Fetching official DPDP Act 2023 & DPDP Rules 2025 from MeitY...", total=None)
        sync_dpdp_from_online()
    render_legal_summary()
    return 0


def cmd_mock(_args: argparse.Namespace) -> int:
    generate_mock_data_files()
    render_mock_data_summary()
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    if not LEGAL_DB_PATH.exists():
        console.print("[yellow]Local legal DB not found. Syncing DPDP Act & Rules first...[/yellow]")
        cmd_sync(args)

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("Running 100% local AI compliance audit...", total=None)

        def _on_progress(i: int, total: int, rec_id: str) -> None:
            progress.update(task, description=f"[Local AI @ 127.0.0.1] Auditing {i}/{total}: {rec_id}")

        report = run_local_compliance_audit(
            ollama_url=args.ollama_url,
            model=args.model,
            use_llm=not getattr(args, "deterministic_only", False),
            on_progress=_on_progress,
        )
    render_audit_report(report)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    console.print(
        Panel(
            "[bold]Phase 1:[/bold] Fetch latest public DPDP Act 2023 & Rules 2025 from MeitY (Online)\n"
            "[bold]Phase 2:[/bold] Load organization data from siemens_mock.json (Local)\n"
            "[bold]Phase 3:[/bold] Run local-only AI compliance auditor on 127.0.0.1 (Air-Gapped)",
            title="DPDP Act Local AI Compliance Pipeline",
            border_style="cyan",
        )
    )
    cmd_sync(args)
    return cmd_audit(args)


def cmd_ask(args: argparse.Namespace) -> int:
    clauses = load_clauses_by_domain()
    last_report = load_last_report()
    client = LocalOllamaClient(base_url=args.ollama_url, model=args.model)
    try:
        health = client.check_health()
        if not health["model_ready"]:
            console.print(f"[red]Local model '{args.model}' not installed in Ollama.[/red]")
            return 1

        legal_ctx = "\n".join(f"- {c.section_ref} ({c.title}): {c.summary}" for c in clauses)
        audit_ctx = (
            f"Last Audit Score: {last_report.compliance_score_pct}% "
            f"({last_report.non_compliant_count} non-compliant out of {last_report.total_checks}).\n"
            + "\n".join(
                f"- {f.record_ref} [{f.status.value}]: {f.ai_reasoning}"
                for f in last_report.findings
            )
            if last_report
            else "No audit report generated yet."
        )
        resp = client._client.post(
            "/api/chat",
            json={
                "model": args.model,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a 100% local DPDP Act 2023 & Rules 2025 compliance assistant. "
                            "Answer concisely using only the provided local legal summary and local audit report."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"DPDP Clauses:\n{legal_ctx}\n\nLocal Audit Context:\n{audit_ctx}\n\nQuestion: {args.question}",
                    },
                ],
                "options": {"temperature": 0.2},
            },
        )
        resp.raise_for_status()
        answer = resp.json()["message"]["content"]
        console.print(Panel(answer, title=f"Local AI Answer ({args.model} @ {health['endpoint']})", border_style="green"))
        return 0
    finally:
        client.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dpdp-compliance",
        description="Local-only DPDP Act 2023 & Rules 2025 AI Compliance Auditor",
    )
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL, help="Strictly loopback Ollama URL (default: http://127.0.0.1:11434)")
    parser.add_argument("--model", default=DEFAULT_LOCAL_MODEL, help=f"Local Ollama model (default: {DEFAULT_LOCAL_MODEL})")

    sub = parser.add_subparsers(dest="command")
    run_p = sub.add_parser("run", help="Sync DPDP online, generate mock data, and run full local AI audit")
    run_p.add_argument("--deterministic-only", action="store_true", help="Skip LLM reasoning and run deterministic rule checks only")
    sub.add_parser("sync", help="Fetch latest DPDP Act 2023 & Rules 2025 from MeitY into local SQLite")
    sub.add_parser("mock", help="Generate realistic mock organizational JSON files")

    audit_p = sub.add_parser("audit", help="Run local compliance audit against mock data")
    audit_p.add_argument("--deterministic-only", action="store_true", help="Skip LLM reasoning and run deterministic rule checks only")

    ask_p = sub.add_parser("ask", help="Ask a local-only compliance question about DPDP & your audit")
    ask_p.add_argument("question", help="Compliance question")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.command or "run"
    if cmd == "sync":
        return cmd_sync(args)
    if cmd == "mock":
        return cmd_mock(args)
    if cmd == "audit":
        return cmd_audit(args)
    if cmd == "ask":
        return cmd_ask(args)
    return cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
