# Architecture
```mermaid
flowchart TD
 U[Operator browser] --> A[FastAPI API]
 A --> P[JWT and role/tenant checks]
 P --> M[XGBoost asset risk]
 P --> F[Hourly demand regression]
 P --> K[Extractive manual retrieval]
 P --> W[Recommendation and independent approval]
 P --> S[SQLite synthetic incidents and audit]
 M --> E[Evaluation and drift metrics]
 F --> E
 K --> E
 W --> S
 E --> U
```
Single-process API, deterministic models trained at startup, persistent SQLite workflow state, signed 30-minute demo tokens, same-origin dashboard. SQL queries use parameter binding and server-derived tenant. No remote execution or control-plane integration. A future enterprise design separates UI/API, OIDC, policy enforcement, PostgreSQL/pgvector, lakehouse ingestion, managed model registry and observability. Use a private read-only integration boundary for utility data; approval must never directly control equipment.
