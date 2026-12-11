"""Phase 3: Generate realistic mock organizational data (compliant & non-compliant cases)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import MOCK_ORG_DIR, MOCK_ORG_FILE


def build_mock_organization_datasets() -> dict[str, dict[str, Any]]:
    """Return structured mock datasets for FinServe Bharat Pvt. Ltd. across all DPDP domains."""
    generated_at = datetime.now(timezone.utc).isoformat()

    return {
        "org_governance": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "org_governance",
            "records": [
                {
                    "record_id": "GOV-SDF-001",
                    "entity_type": "Significant Data Fiduciary Profile",
                    "notified_sdf": True,
                    "dpo_appointed": True,
                    "dpo_based_in_india": True,
                    "dpo_contact": "dpo@finservebharat.example",
                    "independent_data_auditor_appointed": False,
                    "last_dpia_date": "2024-03-10",
                    "dpia_overdue_months": 21,
                    "algorithmic_risk_assessment_done": False,
                    "notes": "Notified SDF has India-based DPO, but annual DPIA/independent audit is overdue and algorithmic risk check is missing.",
                },
                {
                    "record_id": "GOV-GRV-002",
                    "entity_type": "Data Principal Rights & Grievance Redressal",
                    "grievance_officer_published": True,
                    "access_and_erasure_portal_live": True,
                    "average_resolution_days": 14,
                    "max_open_ticket_id": "GRV-2026-104",
                    "max_open_ticket_days": 112,
                    "rule_14_max_days_allowed": 90,
                    "notes": "Most grievances resolved in 14 days, but ticket GRV-2026-104 has remained unresolved for 112 days (>90 day ceiling).",
                },
            ],
        },
        "notice_and_consent": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "notice_and_consent",
            "records": [
                {
                    "record_id": "NOTICE-ONBOARD-V3",
                    "entity_type": "Privacy Notice",
                    "standalone_before_consent": True,
                    "itemized_data_categories": ["full_name", "mobile_number", "pan_number", "email"],
                    "specified_purposes": ["KYC verification", "Wallet account opening"],
                    "languages_supported": ["English", "Hindi", "Tamil", "Bengali", "Marathi"],
                    "withdrawal_link_included": True,
                    "dpbi_complaint_info_included": True,
                    "notes": "Standalone plain-language notice with 8th Schedule language support and DPBI grievance link.",
                },
                {
                    "record_id": "NOTICE-MARKETING-BUNDLED",
                    "entity_type": "Privacy Notice",
                    "standalone_before_consent": False,
                    "bundled_inside_terms_of_service": True,
                    "itemized_data_categories": [],
                    "specified_purposes": ["General business operations and partner promotions"],
                    "languages_supported": ["English"],
                    "withdrawal_link_included": False,
                    "dpbi_complaint_info_included": False,
                    "notes": "Notice is buried inside a 40-page Terms of Service PDF with vague purposes, no itemized fields, and no DPBI complaint details.",
                },
                {
                    "record_id": "CONSENT-USR-1001",
                    "entity_type": "Consent Log",
                    "user_id": "USR-1001",
                    "consent_mechanism": "explicit_unchecked_checkbox",
                    "bundled_with_service": False,
                    "purpose": "kyc_verification",
                    "consent_timestamp": "2026-10-12T09:15:00Z",
                    "withdrawal_mechanism": "one_click_in_app_toggle",
                    "ease_of_withdrawal_comparable": True,
                    "notes": "Clean, explicit, unbundled consent with instant 1-click withdrawal.",
                },
                {
                    "record_id": "CONSENT-USR-1002",
                    "entity_type": "Consent Log",
                    "user_id": "USR-1002",
                    "consent_mechanism": "pre_ticked_checkbox",
                    "bundled_with_service": True,
                    "purpose": "third_party_loan_cross_sell",
                    "consent_timestamp": "2026-11-03T11:20:00Z",
                    "withdrawal_mechanism": "email_legal_team_15_business_days",
                    "ease_of_withdrawal_comparable": False,
                    "notes": "Pre-ticked box bundled with app signup; withdrawal requires emailing legal and waiting 15 business days.",
                },
            ],
        },
        "childrens_data": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "childrens_data",
            "records": [
                {
                    "record_id": "CHILD-EDU-201",
                    "entity_type": "Minor Account Processing",
                    "user_id": "USR-TEEN-201",
                    "user_age": 14,
                    "is_minor_under_18": True,
                    "verifiable_parental_consent": True,
                    "parent_verification_method": "DigiLocker_Parent_Token_Verified",
                    "behavioral_tracking_enabled": False,
                    "targeted_advertising_enabled": False,
                    "notes": "Valid verifiable parental consent obtained; tracking and targeted ads disabled.",
                },
                {
                    "record_id": "CHILD-EDU-202",
                    "entity_type": "Minor Account Processing",
                    "user_id": "USR-TEEN-202",
                    "user_age": 15,
                    "is_minor_under_18": True,
                    "verifiable_parental_consent": False,
                    "parent_verification_method": "self_declared_checkbox_only",
                    "behavioral_tracking_enabled": True,
                    "targeted_advertising_enabled": True,
                    "notes": "Child under 18 onboarded via self-declaration without verifiable parental consent; ad-tech behavioral profiling active.",
                },
            ],
        },
        "data_retention": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "data_retention",
            "records": [
                {
                    "record_id": "RET-ACTIVE-301",
                    "entity_type": "Retention Policy Record",
                    "dataset_name": "active_loan_kyc_records",
                    "purpose_active": True,
                    "consent_withdrawn": False,
                    "inactive_days": 12,
                    "statutory_retention_required": True,
                    "statutory_basis": "RBI KYC Master Direction",
                    "erasure_pending": False,
                    "notes": "Active account retained under ongoing purpose and statutory RBI retention mandate.",
                },
                {
                    "record_id": "RET-DORMANT-302",
                    "entity_type": "Retention Policy Record",
                    "dataset_name": "dormant_wallet_marketing_profiles",
                    "record_count": 42500,
                    "purpose_active": False,
                    "consent_withdrawn": True,
                    "days_since_consent_withdrawal": 95,
                    "inactive_days": 1530,
                    "pre_erasure_48h_notice_sent": False,
                    "statutory_retention_required": False,
                    "data_erased": False,
                    "notes": "42,500 dormant profiles inactive for >4 years (and withdrawn 95 days ago) still stored in primary DB without legal hold or erasure.",
                },
            ],
        },
        "security_and_breaches": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "security_and_breaches",
            "records": [
                {
                    "record_id": "SEC-CORE-401",
                    "entity_type": "Security Control",
                    "system_name": "Core Ledger & KYC Vault",
                    "encryption_at_rest": "AES-256",
                    "encryption_in_transit": "TLS 1.3",
                    "pii_masking_enabled": True,
                    "rbac_enforced": True,
                    "access_log_retention_days": 400,
                    "notes": "Encrypted at rest/transit, masked PII, RBAC enforced, and 400-day log retention (>= 1 year Rule 6 baseline).",
                },
                {
                    "record_id": "SEC-ANALYTICS-402",
                    "entity_type": "Security Control",
                    "system_name": "BI Analytics Staging Bucket",
                    "encryption_at_rest": "none_plaintext_csv",
                    "encryption_in_transit": "TLS 1.2",
                    "pii_masking_enabled": False,
                    "contains_unmasked_fields": ["pan_number", "mobile_number", "bank_account_no"],
                    "rbac_enforced": False,
                    "access_log_retention_days": 30,
                    "notes": "Unencrypted plaintext CSV exports with raw PAN/mobile/bank account numbers and only 30-day access logs (< 1-year Rule 6 requirement).",
                },
                {
                    "record_id": "BREACH-INC-2026-09",
                    "entity_type": "Personal Data Breach Incident",
                    "incident_summary": "Misconfigured cloud bucket exposed 18,400 customer KYC records",
                    "affected_data_principals": 18400,
                    "discovered_at": "2026-11-01T08:00:00Z",
                    "reported_to_dpbi_at": "2026-11-06T14:30:00Z",
                    "hours_to_notify_dpbi": 126.5,
                    "affected_users_notified": False,
                    "notes": "Breach reported to DPBI 126.5 hours after discovery (exceeds 72-hour SLA) and affected Data Principals still not notified.",
                },
            ],
        },
        "third_party_processors": {
            "organization_name": "FinServe Bharat Pvt. Ltd.",
            "generated_at": generated_at,
            "domain": "third_party_processors",
            "records": [
                {
                    "record_id": "PROC-CLOUD-501",
                    "entity_type": "Data Processor",
                    "vendor_name": "MeghCloud India Pvt. Ltd.",
                    "hosting_region": "ap-south-1 (Mumbai, India)",
                    "valid_dpa_signed": True,
                    "security_obligations_in_contract": True,
                    "cross_border_transfer": False,
                    "notes": "Domestic processor with signed DPA enforcing DPDP security & erasure clauses.",
                },
                {
                    "record_id": "PROC-VENDOR-502",
                    "entity_type": "Data Processor",
                    "vendor_name": "GlobalMetric Insights LLC",
                    "hosting_region": "Outside India (unverified jurisdiction)",
                    "valid_dpa_signed": False,
                    "security_obligations_in_contract": False,
                    "cross_border_transfer": True,
                    "transfers_unmasked_pii": True,
                    "government_restriction_check_passed": False,
                    "notes": "External analytics vendor receiving unmasked Indian PII cross-border without a signed Data Processing Agreement.",
                },
            ],
        },
    }


def generate_mock_data_files(output_dir: Path | None = None) -> list[Path]:
    """Write all mock organizational JSON files to disk locally."""
    target_dir = output_dir or MOCK_ORG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    datasets = build_mock_organization_datasets()
    written_files: list[Path] = []
    for domain, payload in datasets.items():
        path = target_dir / f"{domain}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        written_files.append(path)
    return written_files


def load_mock_org_data(input_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load organizational JSON data from MOCK_ORG_FILE (or given path/dir)."""
    target = input_path or MOCK_ORG_FILE
    if target.is_dir():
        loaded: dict[str, dict[str, Any]] = {}
        for path in sorted(target.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            loaded[data["domain"]] = data
        return loaded

    if not target.exists():
        raise FileNotFoundError(f"Organization data file not found: {target}")

    raw = json.loads(target.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {item["domain"]: item for item in raw}
    if isinstance(raw, dict) and "domain" in raw and "records" in raw:
        return {raw["domain"]: raw}
    if isinstance(raw, dict):
        return raw
    raise ValueError(f"Unsupported JSON structure in {target}")
