# Validation report
Local Python API tests: 16 passed. Test suite covers authentication, bad credentials, invalid token, asset and forecast responses, invalid horizon, grounding and abstention, outage count, role restrictions, cross-tenant isolation, approval replay, audit access and metrics. Tests use synthetic data and FastAPI TestClient; no browser, Docker, cloud, optional stack or real integration testing performed. See validation-metrics.json for computed metrics. These are engineering checks, not independent safety certification.

## Demonstration sequence
1. Sign in as operator; examine assets and 24-hour forecast.
2. Search `transformer temperature vibration`; show manual citations and query latency. Search unrelated nonsense; show abstention.
3. Recommend review for an asset; show pending order. Sign out.
4. Sign in as approver; approve simulation. Show that no external execution occurred.
5. Sign in as south-operator; show north assets and work orders are absent.
6. Sign in as auditor; inspect audit records and evaluation dashboard.
7. Run tests and discuss synthetic limitations, actual production gates and model trade-offs.
