# DPDP Act AI Compliance Auditor (100% Local AI)

A terminal-first compliance auditor that:
1. **Fetches the latest official DPDP Act, 2023 & DPDP Rules, 2025** PDFs directly from **MeitY** (`meity.gov.in`) and indexes statutory clauses in a local SQLite database.
2. **Generates realistic mock organizational datasets** (`FinServe Bharat Pvt. Ltd.`) containing both compliant and intentionally non-compliant records across 6 DPDP domains.
3. **Runs compliance audits 100% locally** via **Ollama (`qwen2.5:3b`)** strictly bound to `http://127.0.0.1:11434` (`trust_env=False`, blocking non-loopback endpoints with `LocalOnlySecurityError`). **No organizational data ever leaves your machine.**

## Project Structure

- `src/config.py` — Loopback-only AI security guard & MeitY source URLs
- `src/legal_fetcher.py` — Online public DPDP Act 2023 & Rules 2025 PDF downloader + SQLite indexer
- `src/mock_data_generator.py` — Mock organizational dataset generator (`data/mock_org/*.json`)
- `src/local_llm.py` — Air-gapped Ollama client (`127.0.0.1` enforced)
- `src/auditor.py` — Hybrid deterministic + local LLM compliance engine
- `src/cli.py` — Rich terminal CLI dashboard
- `tests/test_compliance.py` — Automated pytest suite

## Usage

```bash
cd /home/yash/Desktop/DPDP_Act_AI_Compliance

# Run full pipeline in terminal (Sync online DPDP Act/Rules -> Generate Mock Data -> Local AI Audit)
.venv/bin/python -m src.cli run

# Or run individual phases:
.venv/bin/python -m src.cli sync
.venv/bin/python -m src.cli mock
.venv/bin/python -m src.cli audit
.venv/bin/python -m src.cli audit --deterministic-only

# Ask a local-only compliance question:
.venv/bin/python -m src.cli ask "What are the top critical DPDP violations in our system?"

# Run unit tests:
.venv/bin/pytest -v
```
