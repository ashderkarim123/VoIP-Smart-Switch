# Intelligent Call-Routing Switch for Vicidial

Production-grade, stateless SIP routing layer that sits between Vicidial (Asterisk) dialer farms and multiple SIP carriers. The switch combines Kamailio SBC logic, RTPEngine media anchoring, a scoring/analytics pipeline, observability stack, and operator tooling to maximize human answers while preserving latency, availability, and compliance.

## Highlights
- <50 ms routing decisions driven by live carrier scoring (ASR, ACD, fail rate, priority).
- Docker Compose PoC for local validation and Helm-based production skeleton for Kubernetes or bare-metal clusters.
- Kamailio dispatcher-backed routing with per-call failover and circuit breaker logic.
- Python scoring worker + FastAPI Admin API, React/Tailwind Admin UI, Redis minute buckets, MySQL persistence, RabbitMQ event bus.
- Observability bundle (Prometheus, Grafana dashboards, Alertmanager, EFK logging) and SIPp-based acceptance tests.
- Operator runbooks, security checklist, and billing protection guardrails.

## Repository Layout (high level)
```
configs/            # Kamailio, RTPEngine, Prometheus, Grafana, logging, load tests
  kamailio/
  rtpengine/
  ...
docs/               # Architecture, operations, security, testing, observability
infra/
  helm/
    intelligent-switch/  # Helm umbrella chart skeleton
services/
  admin-api/        # FastAPI admin + RBAC + audit logging
  admin-ui/         # React/Tailwind web UI
  scoring-worker/   # Python worker/service computing carrier scores
scripts/
  sipp/             # SIPp load/validation scenarios
tests/
  acceptance/       # Automated acceptance & verification scripts
docker/
  mysql/            # Init SQL for schemas & seed data
```

Additional directories will appear as the implementation matures (e.g., CI workflows, Helm values per environment, Grafana dashboards, etc.).

## Getting Started
1. `docker compose up --build` inside the repository to launch the PoC stack (Kamailio, RTPEngine mock, MySQL, Redis, RabbitMQ, scoring worker, admin API/UI, mock carriers). Detailed validation steps live in `docs/testing/poc-guide.md`.
2. Use the SIPp scenarios in `scripts/sipp/` to simulate Vicidial agents (`vicidial-uac.xml`) and carrier failures (`carrier-error.xml`). Acceptance flows and KPIs are documented in `tests/acceptance/README.md`.
3. Access the Admin UI at `http://localhost:4173` (login `admin` / `ChangeMe!`) to toggle carriers and view live scores; RabbitMQ UI is exposed at `http://localhost:15672`.
4. Tweak scoring weights in `services/scoring-worker/config.yaml` and run unit tests via `pytest -q` from `services/scoring-worker`.

## Open Implementation Questions
To tailor routing policies precisely, please confirm:
1. **Geo-aware carriers:** Are there carrier POP or geo-preference rules we must encode (e.g., US-East vs APAC termination) for the dispatcher sets?
2. **Cost-aware routing:** Should the scoring engine factor in per-minute carrier costs or negotiated rates alongside quality metrics?
3. **Regulatory/recording constraints:** Are there compliance rules (PCI, HIPAA, GDPR, call recording storage) in the target region that affect media handling or logging retention?
4. **CI/CD & secrets:** Preferred deployment pipeline (GitHub Actions, GitLab CI, Jenkins, etc.) and secret management platform (HashiCorp Vault, cloud KMS, etc.)?

Please provide answers early; the Admin UI/API and scoring overrides can incorporate them before the production runbook is finalized.
