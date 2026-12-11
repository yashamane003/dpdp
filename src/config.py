"""Configuration and strict local-only AI boundary enforcement."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DOCS_DIR = DATA_DIR / "raw_docs"
MOCK_ORG_DIR = DATA_DIR / "mock_org"
MOCK_ORG_FILE = MOCK_ORG_DIR / "siemens_mock.json"
LEGAL_DB_PATH = DATA_DIR / "dpdp_legal_store.db"
AUDIT_REPORT_PATH = DATA_DIR / "last_audit_report.json"

# Local Ollama defaults (strictly loopback-only)
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_LOCAL_MODEL = "qwen2.5:3b"
ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

# Public government portals for DPDP Act 2023 & DPDP Rules 2025
PUBLIC_DPDP_SOURCES = [
    {
        "id": "dpdp_act_2023",
        "name": "Digital Personal Data Protection Act, 2023 (MeitY Official PDF)",
        "url": "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf",
        "fallback_url": "https://www.indiacode.nic.in/bitstream/123456789/22037/1/a2023-22.pdf",
        "kind": "pdf",
    },
    {
        "id": "dpdp_rules_2025",
        "name": "Digital Personal Data Protection Rules, 2025 (MeitY G.S.R. 846(E) PDF)",
        "url": "https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf",
        "fallback_url": None,
        "kind": "pdf",
    },
]


class LocalOnlySecurityError(RuntimeError):
    """Raised if an AI endpoint attempts to communicate outside localhost."""


def validate_local_ai_url(url: str) -> str:
    """Ensure the AI inference URL is strictly loopback so org data never leaves this machine."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in ALLOWED_LOCAL_HOSTS:
        raise LocalOnlySecurityError(
            f"Blocked non-local AI endpoint '{url}'. "
            f"Organizational data may only be sent to loopback hosts: {sorted(ALLOWED_LOCAL_HOSTS)}."
        )
    return url.rstrip("/")
