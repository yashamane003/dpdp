"""Phase 2: Fetch official DPDP Act 2023 & DPDP Rules 2025 from MeitY and index locally in SQLite."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader

from src.config import LEGAL_DB_PATH, PUBLIC_DPDP_SOURCES, RAW_DOCS_DIR
from src.models import LegalClause


# Structured compliance domain definitions mapped to official Act Sections and Rules
DPDP_CLAUSE_SPECS: list[dict[str, Any]] = [
    {
        "clause_id": "DPDP-NOTICE-01",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 5 & Rule 3",
        "title": "Notice to Data Principal",
        "domain": "notice_and_consent",
        "summary": (
            "Itemized standalone notice in clear and plain language before/at consent, stating exact "
            "personal data items, specified purpose, withdrawal mechanism, grievance contact, and DPBI complaint link. "
            "Must be available in English or any 8th Schedule language."
        ),
        "max_penalty_inr": "Up to ₹50 Crore (Schedule I)",
        "act_markers": ["\n5. (1) Every request"],
        "rules_markers": ["\n3. Notice given by Data Fiduciary"],
    },
    {
        "clause_id": "DPDP-CONSENT-02",
        "source_doc": "DPDP Act 2023",
        "section_ref": "Section 6",
        "title": "Free, Specific, Informed Consent & Ease of Withdrawal",
        "domain": "notice_and_consent",
        "summary": (
            "Consent must be free, specific, informed, unconditional, and unambiguous via clear affirmative action "
            "(no pre-ticked boxes or bundled dark patterns). Ease of withdrawing consent must be comparable to giving consent."
        ),
        "max_penalty_inr": "Up to ₹50 Crore (Schedule I)",
        "act_markers": ["\n6. (1) The consent"],
        "rules_markers": ["\n4. Registration and obligations of Consent Manager"],
    },
    {
        "clause_id": "DPDP-SECURITY-03",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 8(5) & Rule 6",
        "title": "Reasonable Security Safeguards",
        "domain": "security_and_breaches",
        "summary": (
            "Data Fiduciary must protect personal data using reasonable security safeguards including encryption/obfuscation/masking, "
            "access controls, visibility logs (minimum 1-year log retention), backups, and contractual safeguards with Data Processors."
        ),
        "max_penalty_inr": "Up to ₹250 Crore (Schedule I)",
        "act_markers": ["(5) A Data Fiduciary shall protect personal data"],
        "rules_markers": ["\n6. Reasonable security safeguards"],
    },
    {
        "clause_id": "DPDP-BREACH-04",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 8(6) & Rule 7",
        "title": "Personal Data Breach Intimation (72-Hour SLA)",
        "domain": "security_and_breaches",
        "summary": (
            "Upon becoming aware of a personal data breach, the Data Fiduciary must promptly intimate affected Data Principals "
            "without delay and submit an initial report + detailed follow-up to the Data Protection Board of India within 72 hours."
        ),
        "max_penalty_inr": "Up to ₹200 Crore (Schedule I)",
        "act_markers": ["(6) In the event of a personal data breach"],
        "rules_markers": ["\n7. Intimation of personal data breach"],
    },
    {
        "clause_id": "DPDP-RETENTION-05",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 8(7) & Rule 8",
        "title": "Purpose Limitation, Erasure & Retention Limits",
        "domain": "data_retention",
        "summary": (
            "Personal data must be erased when consent is withdrawn or the specified purpose is no longer served (and after "
            "inactivity thresholds with 48-hour prior notice for specified classes), unless retention is legally mandated."
        ),
        "max_penalty_inr": "Up to ₹50 Crore (Schedule I)",
        "act_markers": ["(7) A Data Fiduciary shall, unless retention"],
        "rules_markers": ["\n8. Time period for specified purpose"],
    },
    {
        "clause_id": "DPDP-CHILDREN-06",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 9 & Rule 10",
        "title": "Processing Personal Data of Children (<18) & Verifiable Parental Consent",
        "domain": "childrens_data",
        "summary": (
            "Before processing data of any child under 18, verifiable consent of the parent/lawful guardian is mandatory. "
            "Tracking, behavioral monitoring, and targeted advertising directed at children are strictly prohibited."
        ),
        "max_penalty_inr": "Up to ₹200 Crore (Schedule I)",
        "act_markers": ["\n9. (1) The Data Fiduciary"],
        "rules_markers": ["\n10. Verifiable consent for processing of personal data of child"],
    },
    {
        "clause_id": "DPDP-SDF-07",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 10 & Rule 13",
        "title": "Significant Data Fiduciary (SDF) Obligations & DPO",
        "domain": "org_governance",
        "summary": (
            "Significant Data Fiduciaries must appoint an India-based Data Protection Officer (DPO), appoint an independent Data Auditor, "
            "and conduct periodic Data Protection Impact Assessments (DPIA) and algorithmic risk verification."
        ),
        "max_penalty_inr": "Up to ₹150 Crore (Schedule I)",
        "act_markers": ["\n10. (1) The Central Government"],
        "rules_markers": ["\n13. Additional obligations of Significant Data Fiduciary"],
    },
    {
        "clause_id": "DPDP-RIGHTS-08",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Sections 11–13 & Rule 14",
        "title": "Data Principal Rights & Grievance Redressal SLA",
        "domain": "org_governance",
        "summary": (
            "Data Principals have the right to access information, correction/updating/erasure, grievance redressal within prescribed "
            "timelines (not exceeding 90 days under Rule 14), and nomination."
        ),
        "max_penalty_inr": "Up to ₹50 Crore (Schedule I)",
        "act_markers": ["\n11. (1) The Data Principal", "\n13. (1) A Data Principal"],
        "rules_markers": ["\n14. Rights of Data Principals"],
    },
    {
        "clause_id": "DPDP-PROCESSORS-09",
        "source_doc": "DPDP Act 2023 & Rules 2025",
        "section_ref": "Section 8(2), Section 16 & Rule 15",
        "title": "Data Processors & Cross-Border Transfer Restrictions",
        "domain": "third_party_processors",
        "summary": (
            "Data Fiduciary may engage a Data Processor only under a valid contract and remains liable for processor compliance. "
            "Cross-border transfers must comply with Central Government restrictions/notifications."
        ),
        "max_penalty_inr": "Up to ₹250 Crore (Schedule I)",
        "act_markers": ["\n16. (1) The Central Government", "(2) A Data Fiduciary may engage"],
        "rules_markers": ["\n15. Transfer of personal data outside the territory of India"],
    },
]


def _extract_pdf_text(pdf_path: Path) -> str:
    """Extract clean text from a downloaded PDF file."""
    reader = PdfReader(str(pdf_path))
    pages = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            pages.append(txt)
    full = "\n\n".join(pages)
    # Normalize excessive whitespace while preserving paragraph structure
    full = re.sub(r"[ \t]+", " ", full)
    full = re.sub(r"\n{3,}", "\n\n", full)
    return full


def _find_excerpt(text: str, markers: list[str], window: int = 1100) -> str:
    """Find the most relevant statutory excerpt around any marker in extracted legal text."""
    if not text:
        return ""
    lowered = text.lower()
    for marker in markers:
        idx = lowered.find(marker.lower())
        if idx != -1:
            start = max(0, idx - 80)
            end = min(len(text), idx + window)
            return text[start:end].strip()
    return ""


def _init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS legal_clauses (
            clause_id TEXT PRIMARY KEY,
            source_doc TEXT NOT NULL,
            section_ref TEXT NOT NULL,
            title TEXT NOT NULL,
            domain TEXT NOT NULL,
            summary TEXT NOT NULL,
            full_text TEXT NOT NULL,
            max_penalty_inr TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            source_url TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_metadata (
            source_id TEXT PRIMARY KEY,
            source_name TEXT NOT NULL,
            source_url TEXT NOT NULL,
            local_pdf_path TEXT,
            char_count INTEGER NOT NULL,
            fetched_at TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def sync_dpdp_from_online(timeout_sec: float = 30.0) -> dict[str, Any]:
    """
    Fetch the latest official DPDP Act 2023 & DPDP Rules 2025 PDFs from MeitY,
    extract text locally, and store structured clauses in SQLite.
    """
    RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()
    extracted_texts: dict[str, str] = {}
    sync_results: list[dict[str, Any]] = []

    headers = {"User-Agent": "DPDP-Local-Compliance-Auditor/1.0"}

    with httpx.Client(follow_redirects=True, timeout=timeout_sec, headers=headers) as client:
        for src in PUBLIC_DPDP_SOURCES:
            src_id = src["id"]
            urls_to_try = [src["url"]] + ([src["fallback_url"]] if src.get("fallback_url") else [])
            pdf_path = RAW_DOCS_DIR / f"{src_id}.pdf"
            txt_path = RAW_DOCS_DIR / f"{src_id}.txt"
            downloaded_from = None
            error_msg = None

            for candidate_url in urls_to_try:
                try:
                    resp = client.get(candidate_url)
                    if resp.status_code == 200 and len(resp.content) > 10_000:
                        pdf_path.write_bytes(resp.content)
                        text = _extract_pdf_text(pdf_path)
                        txt_path.write_text(text, encoding="utf-8")
                        extracted_texts[src_id] = text
                        downloaded_from = str(resp.url)
                        break
                    error_msg = f"HTTP {resp.status_code} ({len(resp.content)} bytes)"
                except Exception as exc:
                    error_msg = str(exc)

            # Reuse previously cached local raw file if online fetch failed
            if src_id not in extracted_texts and txt_path.exists():
                extracted_texts[src_id] = txt_path.read_text(encoding="utf-8")
                downloaded_from = f"cached:{txt_path}"

            sync_results.append(
                {
                    "source_id": src_id,
                    "source_name": src["name"],
                    "source_url": downloaded_from or src["url"],
                    "local_pdf_path": str(pdf_path) if pdf_path.exists() else None,
                    "char_count": len(extracted_texts.get(src_id, "")),
                    "status": "ONLINE_FETCHED" if downloaded_from and not downloaded_from.startswith("cached:") else (
                        "CACHED_LOCAL" if src_id in extracted_texts else f"FAILED: {error_msg}"
                    ),
                }
            )

    act_text = extracted_texts.get("dpdp_act_2023", "")
    rules_text = extracted_texts.get("dpdp_rules_2025", "")

    conn = _init_db(LEGAL_DB_PATH)
    clauses_saved = 0

    for item in sync_results:
        conn.execute(
            """
            INSERT OR REPLACE INTO sync_metadata
            (source_id, source_name, source_url, local_pdf_path, char_count, fetched_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["source_id"],
                item["source_name"],
                item["source_url"],
                item["local_pdf_path"],
                item["char_count"],
                fetched_at,
                item["status"],
            ),
        )

    for spec in DPDP_CLAUSE_SPECS:
        act_excerpt = _find_excerpt(act_text, spec["act_markers"], window=900)
        rules_excerpt = _find_excerpt(rules_text, spec["rules_markers"], window=900)
        combined_parts = []
        if act_excerpt:
            combined_parts.append(f"[DPDP Act 2023 Excerpt]\n{act_excerpt}")
        if rules_excerpt:
            combined_parts.append(f"[DPDP Rules 2025 Excerpt]\n{rules_excerpt}")
        if not combined_parts:
            combined_parts.append(spec["summary"])

        clause = LegalClause(
            clause_id=spec["clause_id"],
            source_doc=spec["source_doc"],
            section_ref=spec["section_ref"],
            title=spec["title"],
            domain=spec["domain"],
            summary=spec["summary"],
            full_text="\n\n".join(combined_parts),
            max_penalty_inr=spec["max_penalty_inr"],
            fetched_at=fetched_at,
            source_url=sync_results[0]["source_url"],
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO legal_clauses
            (clause_id, source_doc, section_ref, title, domain, summary, full_text, max_penalty_inr, fetched_at, source_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clause.clause_id,
                clause.source_doc,
                clause.section_ref,
                clause.title,
                clause.domain,
                clause.summary,
                clause.full_text,
                clause.max_penalty_inr,
                clause.fetched_at,
                clause.source_url,
            ),
        )
        clauses_saved += 1

    conn.commit()
    conn.close()

    return {
        "fetched_at": fetched_at,
        "sources": sync_results,
        "clauses_indexed": clauses_saved,
        "db_path": str(LEGAL_DB_PATH),
    }


def load_clauses_by_domain(domain: str | None = None) -> list[LegalClause]:
    """Read indexed DPDP legal clauses strictly from the local SQLite database (offline)."""
    if not LEGAL_DB_PATH.exists():
        raise FileNotFoundError(
            f"Local legal store not found at {LEGAL_DB_PATH}. Run online legal sync first."
        )
    conn = sqlite3.connect(str(LEGAL_DB_PATH))
    conn.row_factory = sqlite3.Row
    if domain:
        rows = conn.execute(
            "SELECT * FROM legal_clauses WHERE domain = ? ORDER BY clause_id", (domain,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM legal_clauses ORDER BY clause_id").fetchall()
    conn.close()
    return [LegalClause(**dict(r)) for r in rows]


def get_sync_metadata() -> list[dict[str, Any]]:
    """Return metadata about locally synced DPDP legal documents."""
    if not LEGAL_DB_PATH.exists():
        return []
    conn = sqlite3.connect(str(LEGAL_DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM sync_metadata ORDER BY source_id").fetchall()
    conn.close()
    return [dict(r) for r in rows]
