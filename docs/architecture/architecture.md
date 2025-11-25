## Intelligent Call-Routing Switch Architecture

![Architecture Diagram](architecture.svg)

### Data / Signaling Flow
1. **Vicidial Predictive Dialers** send outbound INVITEs to the **Kamailio SBC cluster** over SIP UDP/TCP/TLS.
2. Kamailio executes dispatcher-based routing:
   - Consults local `dispatcher` table cached from MySQL and enriched with runtime scores.
   - Performs `ds_select_dst` to pick the highest-scoring carrier within <50 ms.
   - Mirrors media through **RTPEngine** (per-call offer/answer manipulation, NAT traversal, SRTP).
3. Kamailio emits SIP transaction events (`INVITE`, replies, BYE) via `t_on_reply` hooks → JSON messages into **RabbitMQ**.
4. The **Python Scoring Worker** consumes events, updates **Redis minute buckets** and **MySQL `carrier_metrics`**, recalculates scores, and pushes updated dispatcher flags.
5. **Admin API (FastAPI)** exposes CRUD + override endpoints; **Admin UI (React/Tailwind)** consumes the API for carrier operations, RBAC, audit logging.
6. **Prometheus** scrapes metrics from Kamailio, RTPEngine, Redis, MySQL, RabbitMQ, scoring worker, and Admin API; **Grafana** visualizes dashboards. Logs ship to **EFK**.
7. **Carriers (SIP trunks)** receive routed calls; responses feed back into event stream for continuous scoring and circuit breaker logic.

### Core Components
- **Signaling Layer:** Kamailio (stateless, horizontal scale, multi-listener TLS/SRTP hints).
- **Media Layer:** RTPEngine clusters (N+1) with kernel tuning guidelines (DSCP, nf_conntrack, multi-queue NICs).
- **Metrics/Scoring:** Redis for hot buckets, MySQL for persistence, Python scoring worker with EMA smoothing, circuit breakers, and per-campaign overrides.
- **Config & Control:** Admin API/UI, RBAC, audit tables, and integration hooks for operator workflows.
- **Eventing:** RabbitMQ durable queues with HA policy; optional Kafka notes.
- **Observability:** Prometheus + Grafana dashboards, Alertmanager rules, EFK for logs.

### Availability & Scaling Notes
- Minimum 3 Kamailio nodes (4 vCPU, 8 GB) fronted by Anycast/LB, with shared MySQL backend and GeoDNS or BGP-based failover.
- RTPEngine pools sized for ≥1,000 simultaneous legs (e.g., 3× nodes, 8 vCPU, 16–32 GB).
- Redis cluster (3 node) for minute buckets; MySQL primary + replica (semi-sync) for durability.
- RabbitMQ quorum queues (3 nodes) to avoid SPOF; scoring worker deployed as ≥2 pods with leader election / queue prefetch of 1.
- Target <50 ms routing path (Kamailio + scoring data), <600 ms answer audio bridging, and automatic carrier suppression on fail spikes.

See `docs/runbooks/operational-runbook.md` for operational flows and `infra/helm/*` for deployment skeletons.
