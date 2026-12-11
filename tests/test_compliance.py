"""Unit and integration tests for DPDP local-only compliance auditor."""

from __future__ import annotations

import pytest

from src.auditor import evaluate_deterministic_signals, run_local_compliance_audit
from src.config import LocalOnlySecurityError, validate_local_ai_url
from src.legal_fetcher import load_clauses_by_domain
from src.mock_data_generator import build_mock_organization_datasets, generate_mock_data_files
from src.models import ComplianceStatus, Severity


def test_local_ai_security_boundary_blocks_external_hosts() -> None:
    assert validate_local_ai_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    assert validate_local_ai_url("http://localhost:11434/") == "http://localhost:11434"
    for bad_url in [
        "https://api.openai.com/v1",
        "http://192.168.1.50:11434",
        "https://generativelanguage.googleapis.com",
        "ftp://127.0.0.1:11434",
    ]:
        with pytest.raises(LocalOnlySecurityError):
            validate_local_ai_url(bad_url)


def test_mock_data_covers_compliant_and_non_compliant_records() -> None:
    datasets = build_mock_organization_datasets()
    assert len(datasets) == 6
    total = sum(len(d["records"]) for d in datasets.values())
    assert total == 15

    # Verify child without verifiable parental consent is flagged CRITICAL
    child_bad = datasets["childrens_data"]["records"][1]
    signals, sev = evaluate_deterministic_signals("childrens_data", child_bad)
    assert len(signals) >= 2
    assert sev == Severity.CRITICAL

    # Verify child WITH verifiable parental consent passes
    child_ok = datasets["childrens_data"]["records"][0]
    ok_signals, ok_sev = evaluate_deterministic_signals("childrens_data", child_ok)
    assert ok_signals == []
    assert ok_sev is None


def test_breach_72_hour_sla_detection() -> None:
    datasets = build_mock_organization_datasets()
    breach = datasets["security_and_breaches"]["records"][2]
    signals, sev = evaluate_deterministic_signals("security_and_breaches", breach)
    assert any("72-hour SLA" in s for s in signals)
    assert sev == Severity.CRITICAL


def test_deterministic_audit_end_to_end() -> None:
    generate_mock_data_files()
    clauses = load_clauses_by_domain()
    assert len(clauses) >= 9

    report = run_local_compliance_audit(use_llm=False)
    assert report.total_checks == 15
    assert report.compliant_count == 6
    assert report.non_compliant_count == 9
    assert report.endpoint_verified_local == "deterministic-offline-only"
    assert any(f.status == ComplianceStatus.NON_COMPLIANT for f in report.findings)


def test_cli_deterministic_run() -> None:
    from src.cli import main

    exit_code = main(["audit", "--deterministic-only"])
    assert exit_code == 0
