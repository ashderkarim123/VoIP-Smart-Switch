## Intelligent Call-Routing Switch for Vicidial

Stateless, horizontally scalable SIP routing layer that sits between Vicidial predictive dialers and multiple SIP carriers. The switch optimizes carrier selection per outbound call using near-real-time quality metrics (ASR, ACD, fail rate, network health) gathered from Kamailio/RTPEngine events, Redis buckets, and persisted MySQL data. This repository contains the PoC artifacts (Docker Compose with scoring loop), production-grade configuration templates (Kamailio, RTPEngine, Helm), observability dashboards, runbooks, and acceptance tests.

### Key Capabilities
- <50 ms routing decisions with dispatcher-driven Kamailio logic and Redis-backed scoring caches.
- Real-time carrier scoring worker (Python/FastAPI) consuming SIP events via RabbitMQ, persisting metrics to MySQL, and publishing dispatcher flags.
- Admin API + React/Tailwind UI for carrier management, overrides, RBAC, and audit logging.
- RTPEngine integration guidance (media proxy, SRTP/TLS support, kernel/network tuning).
- Observability stack (Prometheus, Grafana, EFK), Grafana JSON dashboards, and Prometheus alert rules.
- SIPp-based load / failover / scoring verification scenarios with scripted validations.

### Repository Layout
```
docs/                  -> architecture, runbook, security checklist, acceptance criteria
docker/                -> docker-compose stack configs, Kamailio/RTPEngine/MySQL init scripts
services/              -> Python scoring worker, FastAPI Admin API, React UI code
infra/helm/            -> production Kubernetes Helm skeletons per component
observability/         -> Grafana dashboards, Prometheus rules, alerting configs
testing/               -> SIPp scenarios, automation scripts, verification docs
schemas/               -> SQL schema files and Redis bucket definitions
monitoring/            -> Alertmanager rules, exporters integration notes
```

### Quick Start (Docker Compose PoC)
1. Install Docker Desktop / Docker Engine (>= 24) and Docker Compose v2.
2. Copy `.env.example` to `.env` (populate SIP credentials, RabbitMQ creds, etc.).
3. Run `docker compose up -d --build`.
4. Validate:
   - Kamailio listening on `5060/udp`, RTPEngine on `22222`.
   - Admin API at `http://localhost:8080`, Admin UI at `http://localhost:3000`.
   - Grafana at `http://localhost:3100` (default admin/admin, change after first login).
5. Use provided SIPp scripts (`testing/sipp`) to simulate Vicidial traffic and mock carriers.
6. Inspect Redis buckets (`redis-cli KEYS calls:*`) and MySQL (`docker exec -it mysql mysql -uroot -p`).
7. Detailed steps + validation live in `docs/poc.md`.

### Production Deployment (Helm Skeleton)
- Templates located under `infra/helm/*` per component with values files for sizing (300 agents baseline, 1,000 concurrent legs headroom).
- Includes StatefulSets/Deployments, PodDisruptionBudgets, HPA hints, Vault/Secrets integration, RBAC rules, and Prometheus scrape annotations.
- Refer to `docs/runbooks/production-deployment.md` for phased rollout steps.

### Observability
- Grafana dashboards under `observability/grafana/dashboards/*.json`.
- Prometheus recording/alerting rules under `observability/prometheus`.
- EFK pipeline guidance under `infra/helm/observability/efk`.

### Testing & Acceptance
- SIPp scenarios plus automation scripts located in `testing/`.
- Acceptance checklist and run instructions in `docs/acceptance-tests.md`.

### Open Questions (Must Confirm)
1. Geo-aware routing requirements and carrier POP list?
2. Need for cost-aware scoring (rate decks) alongside quality?
3. Regulatory/recording constraints per target geography?
4. Preferred CI/CD + secret management platform (Vault, cloud KMS, etc.)?

Please file responses via `docs/questions.md` or issue tracker so defaults can be adjusted.
