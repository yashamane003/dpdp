"""Phase 4a: Strictly local-only Ollama LLM client (never sends org data outside localhost)."""

from __future__ import annotations

import json
from typing import Any

import httpx

from src.config import DEFAULT_LOCAL_MODEL, DEFAULT_OLLAMA_URL, validate_local_ai_url
from src.models import ComplianceStatus, LegalClause, Severity


class LocalOllamaClient:
    """Air-gapped local AI client bound strictly to loopback (127.0.0.1 / localhost)."""

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        model: str = DEFAULT_LOCAL_MODEL,
        timeout_sec: float = 120.0,
    ) -> None:
        self.base_url = validate_local_ai_url(base_url)
        self.model = model
        # trust_env=False ensures HTTP_PROXY / HTTPS_PROXY env vars can never intercept local traffic
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout_sec, trust_env=False)

    def check_health(self) -> dict[str, Any]:
        """Verify local Ollama server is reachable on loopback and model is available locally."""
        resp = self._client.get("/api/tags")
        resp.raise_for_status()
        models = [m.get("name", "") for m in resp.json().get("models", [])]
        model_ready = any(m == self.model or m.startswith(f"{self.model}:") for m in models)
        return {
            "endpoint": self.base_url,
            "model": self.model,
            "model_ready": model_ready,
            "available_local_models": models,
        }

    def analyze_record(
        self,
        record: dict[str, Any],
        clauses: list[LegalClause],
        deterministic_signals: list[str],
    ) -> dict[str, Any]:
        """Run local-only AI compliance analysis for a single organizational record."""
        legal_context = "\n\n".join(
            f"### {c.section_ref}: {c.title} ({c.max_penalty_inr})\n"
            f"Summary: {c.summary}\n"
            f"Statutory Excerpt:\n{c.full_text[:1100]}"
            for c in clauses
        )

        system_prompt = (
            "You are a strict Indian DPDP Act 2023 & DPDP Rules 2025 compliance auditor running 100% locally. "
            "Evaluate the given organizational record against the provided DPDP statutory text and deterministic rule signals. "
            "Respond ONLY with valid JSON matching this exact schema:\n"
            "{\n"
            '  "status": "COMPLIANT" | "NON_COMPLIANT" | "PARTIAL",\n'
            '  "severity": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO",\n'
            '  "cited_section": "Exact DPDP Act Section / Rule",\n'
            '  "ai_reasoning": "Concise 2-3 sentence legal compliance explanation grounded in the record fields",\n'
            '  "remediation": "Specific actionable fix (or \'No remediation required; maintain periodic review.\' if COMPLIANT)"\n'
            "}"
        )

        user_prompt = (
            f"RELEVANT DPDP STATUTORY TEXT:\n{legal_context}\n\n"
            f"DETERMINISTIC RULE SIGNALS DETECTED:\n"
            f"{json.dumps(deterministic_signals, indent=2) if deterministic_signals else 'None (no deterministic rule breaches detected)'}\n\n"
            f"ORGANIZATIONAL RECORD TO AUDIT:\n{json.dumps(record, indent=2)}\n\n"
            "Return ONLY the JSON object."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.1,
                "num_ctx": 4096,
            },
        }

        resp = self._client.post("/api/chat", json=payload)
        resp.raise_for_status()
        content = resp.json()["message"]["content"]
        parsed = json.loads(content)

        # Normalize enum fields safely
        status_raw = str(parsed.get("status", "PARTIAL")).upper().strip()
        if status_raw not in {s.value for s in ComplianceStatus}:
            status_raw = ComplianceStatus.NON_COMPLIANT.value if deterministic_signals else ComplianceStatus.PARTIAL.value

        severity_raw = str(parsed.get("severity", "MEDIUM")).upper().strip()
        if severity_raw not in {s.value for s in Severity}:
            severity_raw = Severity.HIGH.value if deterministic_signals else Severity.INFO.value

        return {
            "status": ComplianceStatus(status_raw),
            "severity": Severity(severity_raw),
            "cited_section": str(parsed.get("cited_section") or (clauses[0].section_ref if clauses else "DPDP Act 2023")),
            "ai_reasoning": str(parsed.get("ai_reasoning") or "Evaluated against DPDP Act 2023 & Rules 2025."),
            "remediation": str(parsed.get("remediation") or "Review record against DPDP obligations."),
        }

    def close(self) -> None:
        self._client.close()
