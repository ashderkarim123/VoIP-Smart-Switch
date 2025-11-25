# Intelligent Call-Routing Switch Architecture

![Architecture Diagram](./intelligent-call-routing-architecture.svg)

## Overview
The intelligent call-routing switch inserts a stateless Session Border Controller (Kamailio) and analytics layer between Vicidial and multiple SIP carriers. It keeps routing logic outside of Vicidial, enabling near-real-time carrier scoring, automatic failover, observability, and security hardening for a 300-agent BPO with room to scale past 1,000 concurrent outbound legs.

## Data Plane Flow
1. Vicidial sends outbound `INVITE` requests to the Kamailio front-end VIP (UDP/TCP/TLS).
2. Kamailio authenticates the trunk, applies rate limits, and queries the dispatcher set for the best carrier target based on scoring worker updates.
3. If policy requires, Kamailio anchors media via RTPEngine (SIP `INVITE` rewritten to use RTPEngine media endpoints, SRTP/SRTCP termination, DSCP marking and jitter buffering rules).
4. Kamailio forwards toward the selected carrier. On pre-answer unrecoverable errors (e.g., `403`, `503`, `480` prior to alerting), it retries the next-best destination (max two tries) while logging a failover event.
5. Once a carrier answers, media traverses RTPEngine (optional) while Kamailio tracks dialog state via transaction module (TM) and emits start/stop events.

## Control & Metrics Flow
1. Kamailio `t_on_reply` hooks publish compact JSON events to RabbitMQ exchanges (`call.events`, `routing.decisions`).
2. A Python scoring worker consumes the events, writes per-carrier minute buckets into Redis (`calls:{carrier}:{minute}`, `answered:`, `duration:`, `errors:`) with 48-hour TTL, and persists aggregates in MySQL (`carrier_metrics`).
3. Every 15 seconds, the worker calculates short/medium/long window metrics, applies the scoring formula, optionally smooths via EMA, and updates dispatcher flags (`flags = FLOOR(score * 10)`), which Kamailio reads via `ds_reload` or DB watcher.
4. The worker exposes a FastAPI endpoint for admin tooling and automation to fetch live scores, manually override carriers, or trigger forced circuit breaker states.

## Persistence & Messaging
- **MySQL primary/replica** stores carriers, dispatcher sets, call events, carrier_metrics, admin accounts, and audit logs. Binary log replication enables HA and read scaling for analytics.
- **Redis cluster** offers ultra-low-latency counters, circuit breaker caches, and rate limit buckets.
- **RabbitMQ** (or Kafka) decouples Kamailio from asynchronous consumers, enabling multiple downstream analytics services, archive sinks, or ML models without touching the SIP layer.

## Observability & Ops
- Prometheus scrapes Kamailio (via `kamailio_exporter`), RTPEngine, Redis, MySQL exporters, RabbitMQ `prometheus-rabbitmq-exporter`, scoring worker metrics, and host-level node exporters.
- Grafana ships with dashboards for carrier quality (ASR/ACD/fail rate), scaling KPIs, RTPEngine media health, and failover/circuit breaker activity.
- Elastic/Fluentd/Kibana ingest SIP logs, scoring worker traces, and admin activity logs for retention and forensic analysis.
- Alertmanager drives notifications for ASR drops, fail rate spikes, RabbitMQ backlog, scoring lag, and dispatcher divergence.

## High Availability & Scaling
- **Kamailio**: at least three pods across AZs/VMs, stateless front-ends behind anycast VIP or k8s Service, using shared DB-backed dispatcher tables and `rtjson` for dynamic updates.
- **RTPEngine**: at least three nodes collocated with Kamailio nodes, sharing control socket via `ng` protocol; supports per-node health checks and DSCP marking.
- **Redis/MySQL/RabbitMQ**: deployed as clustered StatefulSets with persistence, PodDisruptionBudgets, and topology spread constraints to maintain quorum.
- **Scoring worker & Admin API**: two replicas minimum with horizontal pod autoscaling triggered by RabbitMQ lag and CPU.

## Security & Compliance Integration
- SIP trunks prefer TLS + mutual auth; SRTP termination occurs in RTPEngine.
- Secrets (DB creds, TLS keys, API tokens) retrieved at runtime from HashiCorp Vault with short TTL leases.
- RBAC enforced across Admin API/UI; all changes produce audit logs persisted to MySQL and forwarded to the EFK pipeline.
- Rate limiting and per-carrier caps reduce exposure to traffic spikes or toll fraud.

## Capacity Anchors
- Supports 300 agents @ 85% occupancy with dialing ratio 2.0 (≈510 concurrent outbound legs) and headroom to 1,000 legs.
- Default node sizing: Kamailio (3 × 4 vCPU / 8 GB), RTPEngine (3 × 8 vCPU / 16 GB), Redis (3 × 8 GB), RabbitMQ (3 × 4 vCPU / 8 GB), Scoring Worker/API (2 × 2 vCPU / 4 GB), Observability stack sized for 30k metrics/sec.

## Failure & Recovery
- Circuit breaker automatically penalizes carriers with spikes in failures by adjusting scores and flagging them disabled for a cooldown window.
- RabbitMQ durable queues ensure event persistence; scoring workers replay after outages.
- MySQL replication ensures dispatcher updates continue via read replicas if primary fails; failover orchestrated via Orchestrator/Vitess (outside scope but recommended).
- Observability alerts drive human-in-the-loop interventions with documented runbooks.
