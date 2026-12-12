# AISX UtilityIQ
Enterprise Agentic AI Utility Intelligence & Predictive Operations Platform

A production-oriented, locally executable **synthetic-only** portfolio implementation. It is not certified, utility-connected, or ready for unattended operational decisions. The API intentionally refuses non-demo mode. All recommendations are advisory; approval changes a local record only.

## Quick start (Docker)
1. Install Docker Desktop and Compose. Copy `.env.example` to `.env`, set a unique password (12+ characters) and random signing secret (32+ characters, preferably `python -c "import secrets; print(secrets.token_hex(32))"`).
2. Run `docker compose up --build` in this directory.
3. Open http://127.0.0.1:8000. Use `operator`, `approver`, `auditor`, or `south-operator` with your configured demo password. The shared password is a local simulation convenience, not a real identity system.
4. Open `/docs` for interactive API documentation. Use the returned login token in the Bearer authorization dialog.
5. Stop with `docker compose down`; add `-v` only to intentionally delete demo records.

## Native development
Python 3.11 recommended. `python -m venv .venv`; activate it (`.venv\Scripts\Activate.ps1` on PowerShell; `source .venv/bin/activate` on bash). `pip install -r requirements-dev.txt`. Set environment variables `UTILITY_DEMO=1`, `UTILITY_PASSWORD`, `UTILITY_SECRET` and optionally `UTILITY_DB` in your shell. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. The application trains small deterministic models at startup. Run `python -m pytest -q` for tests (isolated temporary database). For Windows set variables with `$env:UTILITY_DEMO='1'` etc.

## Modules
| Module | Implemented locally |
|---|---|
| Predictive maintenance | XGBoost binary synthetic failure-risk classifier, priority list |
| Demand forecasting | Hourly calendar/weather ML regression, chronological holdout, residual band |
| Knowledge | TF-IDF extractive grounded manual retrieval, source IDs and abstention |
| Outage intelligence | Synthetic incident register, open customer-count aggregation |
| Workflow automation | Risk-based recommendation and independent approval/rejection; no real dispatch |
| Evaluation | ROC-AUC, Brier, MAE vs seasonal baseline, retrieval recall/MRR, measured query latency, zero external LLM spend |
| MLOps | Immutable model version and metrics registry, standardized feature mean-shift screening |
| Governance | Signed expiring JWT, role checks, tenant scoping, parameterized SQL, audit events |
| Operator UI | Browser-based dashboard, chart, work order queue, citations and audit views |

## Optional stack integrations (not tested here)
- `frontend/`: React alternative frontend; `npm install`, `npm run dev` while API runs. Vite proxies API requests. Default bundled UI is plain browser JavaScript, no build step. React build not validated in this environment.
- `integrations/agent/workflow.py`: LangGraph and LangChain tool example; install compatible packages and run from root with `python -m integrations.agent.workflow`. Not wired into API; default workflow is deterministic.
- `integrations/databricks/`: Spark/Delta lakehouse notebook and MLflow training/export. Set `UTILITYIQ_DELTA_PATH` to a dedicated sandbox path before running notebook; overwrite affects that path. No Databricks account provisioned.
- `integrations/postgres/schema.sql`: pgvector and tenant RLS prototype. API still uses SQLite; no hybrid vector backend connected.
- `integrations/aws/`: deployment design, not infrastructure provisioned.

## Validation
See `docs/validation-metrics.json` for actual local synthetic evaluation. `docs/VALIDATION.md` describes scope and limits. No real-world accuracy, availability or cost claims. The five retrieval questions are small hand-authored checks. The forecast represents a fixed synthetic historical scenario, not today's electricity demand.

## Release gates
See `docs/SECURITY.md` and `docs/ARCHITECTURE.md`. Before real use, implement external identity, per-user credentials and revocation, managed persistence, durable audit, monitoring, independent validation and utility-specific authorization. Never connect to SCADA/OT or production work-order systems without explicit approval, threat modeling and isolated read-only integration tests.
