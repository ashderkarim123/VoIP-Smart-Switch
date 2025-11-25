# Intelligent Call Routing Switch for Vicidial

A production-grade SIP routing switch that intelligently selects the best carrier for outbound calls based on real-time metrics (ASR, ACD, fail rates) to maximize human answers.

## 🏗️ Architecture Overview

```
┌─────────────┐
│  Vicidial   │ (300 agents)
│  (Asterisk) │
└──────┬──────┘
       │ SIP INVITE
       ↓
┌──────────────────────────────────────────────────────────┐
│           Kamailio Routing Layer (Stateless)             │
│  - Dispatcher module for carrier selection               │
│  - <50ms routing decision                                │
│  - Immediate per-call fallback on errors                 │
└───────┬──────────────────────────────┬───────────────────┘
        │                              │
        ↓ (selected carrier)           ↓ (events)
┌───────────────┐              ┌──────────────┐
│  RTPEngine    │              │  RabbitMQ    │
│  (Media)      │              │  (Events)    │
└───────────────┘              └──────┬───────┘
        │                             │
        ↓                             ↓
┌───────────────┐              ┌──────────────────┐
│  Carrier A    │              │ Scoring Worker   │
│  Carrier B    │              │  (Python)        │
│  Carrier C    │              │  - Consume events│
└───────────────┘              │  - Update Redis  │
                               │  - Compute scores│
                               │  - Update flags  │
                               └────┬─────┬───────┘
                                    │     │
                          ┌─────────┘     └──────────┐
                          ↓                          ↓
                    ┌──────────┐            ┌────────────┐
                    │  Redis   │            │   MySQL    │
                    │ (Metrics)│            │  (Config + │
                    │  Buckets │            │   History) │
                    └──────────┘            └────────────┘
                          │                          │
                          └────────┬─────────────────┘
                                   ↓
                          ┌─────────────────┐
                          │  Admin API/UI   │
                          │  Grafana/Prom   │
                          └─────────────────┘
```

## 🎯 Key Features

- **Intelligent Routing**: Automatic carrier selection based on ASR, ACD, fail rates
- **Real-time Adaptation**: 15-60s metric windows with circuit breaker protection
- **High Performance**: <50ms routing decisions, supports 1000+ concurrent calls
- **High Availability**: N+1 redundancy, no single point of failure
- **Per-call Fallback**: Immediate retry to next carrier on SIP errors (1-2 retries max)
- **Full Observability**: Prometheus metrics, Grafana dashboards, ELK logging
- **Production Ready**: K8s/Helm deployment, secret management, RBAC

## 📦 Components

| Component | Purpose | Tech Stack |
|-----------|---------|------------|
| **Kamailio** | SIP routing & dispatcher | C, dispatcher module |
| **RTPEngine** | Media proxy & transcoding | C, kernel module |
| **MySQL** | Config, history, dispatcher table | MariaDB 10.6+ |
| **Redis** | Fast minute-bucket metrics | Redis 7.0+ cluster |
| **RabbitMQ** | Event pipeline | RabbitMQ 3.11+ |
| **Scoring Worker** | Metric aggregation & scoring | Python 3.11, FastAPI |
| **Admin API** | Carrier management | FastAPI, SQLAlchemy |
| **Admin UI** | Web interface | React, Tailwind CSS |
| **Monitoring** | Metrics & dashboards | Prometheus, Grafana |
| **Logging** | Centralized logs | EFK stack |

## 🚀 Quick Start (Docker Compose PoC)

### Prerequisites

- Docker 24.0+ and Docker Compose 2.20+
- 8GB RAM minimum, 16GB recommended
- SIPp (for testing): `apt-get install sipp` or `brew install sipp`

### Run the PoC

```bash
# Clone and start all services
cd docker-compose-poc
docker-compose up -d

# Wait for initialization (30-60s)
docker-compose logs -f scoring-worker

# Check service health
docker-compose ps

# Access services
# - Admin UI: http://localhost:3000
# - Admin API: http://localhost:8000/docs
# - Grafana: http://localhost:3001 (admin/admin)
# - Kamailio SIP: localhost:5060 (UDP/TCP)
```

### Run Test Calls

```bash
# Simulate outbound calls from Vicidial
cd tests/sipp
./run_basic_test.sh

# View metrics in Grafana
# Navigate to Dashboards > Carrier Performance
```

## 📊 Capacity Planning (300 Agents)

- **Agents**: 300 @ 85% occupancy = 255 concurrent calls
- **Dialing Ratio**: 2.0-3.0 = 510-765 outbound legs
- **Design Target**: 1,000 concurrent legs (headroom)

### Resource Requirements (Production)

| Service | Nodes | CPU | RAM | Notes |
|---------|-------|-----|-----|-------|
| Kamailio | 3 | 4 vCPU | 8-16GB | StatefulSet |
| RTPEngine | 3 | 8 vCPU | 16-32GB | High network I/O |
| Redis | 3 | 2 vCPU | 8-16GB | Cluster mode |
| MySQL | 2 | 4 vCPU | 16GB | Primary + Replica |
| RabbitMQ | 3 | 2 vCPU | 4GB | Quorum queues |
| Scoring Worker | 2 | 2 vCPU | 4GB | Stateless |
| Admin API | 2 | 2 vCPU | 2GB | Stateless |

## 🔐 Security

- **Secrets**: HashiCorp Vault or K8s secrets
- **SIP**: TLS 1.3 support, digest auth
- **Media**: SRTP support with DTLS
- **API**: JWT authentication, RBAC
- **Network**: Rate limiting, IP whitelisting

## 📈 Scoring Algorithm

```python
# Configurable weights (default)
w_asr = 50      # Answer seizure ratio weight
w_acd = 30      # Average call duration weight
w_fail = 40     # Failure rate penalty
w_priority = 10 # Manual priority boost

# Normalized score (0-100)
score = (
    w_asr * (answered / total_calls) +
    w_acd * min(avg_duration / 120, 1.0) -
    w_fail * (failed / total_calls) +
    w_priority * (priority / 100)
)
```

### Metric Windows

- **Short**: 5 minutes (react to immediate issues)
- **Medium**: 60 minutes (stable decision making)
- **Long**: 6 hours (trend analysis)

### Circuit Breaker

- **Trigger**: >30% fail rate in 5-minute window
- **Action**: Set dispatcher flags to 0 (disable)
- **Recovery**: Auto re-enable after 15 min cool-down + 5 successful test calls

## 🗄️ Data Models

### carriers
```sql
id, name, sip_uri, priority, enabled, max_daily_calls, created_at
```

### dispatcher (Kamailio)
```sql
id, setid, destination, flags, attrs, description
```

### call_events
```sql
id, carrier_id, call_id, dst, sip_code, sip_reason, 
start_ts, end_ts, duration_seconds, answered, created_at
```

### carrier_metrics
```sql
carrier_id, window_start, calls_total, calls_answered, calls_failed,
asr, acd, fail_rate, score, updated_at
```

### Redis Buckets (minute-level)
```
calls:{carrier_id}:{epoch_minute} -> count
answered:{carrier_id}:{epoch_minute} -> count
duration:{carrier_id}:{epoch_minute} -> sum_seconds
errors:{carrier_id}:{epoch_minute} -> count
```

## 🧪 Testing

### Load Test (300 Agents, Dialing Ratio 2.0)

```bash
cd tests/load
./run_load_test.sh --agents 300 --ratio 2.0 --duration 300
```

**Expected Results:**
- Routing decision: <50ms (p95)
- Call setup: <600ms (p95, carrier dependent)
- CPU: <60% per Kamailio node
- Memory: <4GB per Kamailio node
- Failover retry: 1-2 max per call

### Acceptance Tests

```bash
cd tests/acceptance
pytest test_*.py -v

# Manual checklist
./verify_acceptance.sh
```

## 📚 Documentation

- [Phase A - PoC Deployment](docs/poc-deployment.md)
- [Phase B - Production Deployment](docs/production-deployment.md)
- [Phase C - Kamailio Configuration](docs/kamailio-config.md)
- [Phase D - Scoring System](docs/scoring-system.md)
- [Phase E - Monitoring](docs/monitoring.md)
- [Phase F - Testing](docs/testing.md)
- [Operational Runbook](docs/runbook.md)
- [Security Checklist](docs/security.md)
- [Troubleshooting Guide](docs/troubleshooting.md)

## 🔧 Operations

### Add a Carrier

```bash
curl -X POST http://localhost:8000/api/v1/carriers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Carrier XYZ",
    "sip_uri": "sip:outbound@carrier-xyz.com:5060",
    "priority": 100,
    "enabled": true
  }'
```

### Emergency Disable Carrier

```bash
# Via API
curl -X POST http://localhost:8000/api/v1/carriers/3/disable

# Via UI
# Navigate to Admin UI > Carriers > Disable button
```

### View Real-time Metrics

```bash
# Grafana dashboards
# http://localhost:3001/d/carrier-performance

# CLI metrics
docker-compose exec scoring-worker python -m app.cli metrics
```

## 🏢 Production Deployment

### Kubernetes (Recommended)

```bash
# Deploy with Helm
cd k8s/helm
helm install routing-switch ./routing-switch \
  --namespace routing \
  --create-namespace \
  -f values-production.yaml

# Verify deployment
kubectl get pods -n routing
kubectl get svc -n routing
```

### Terraform (Cloud Agnostic)

```bash
cd terraform
terraform init
terraform plan -var-file=prod.tfvars
terraform apply
```

## 📊 Monitoring & Alerts

### Grafana Dashboards

1. **Carrier Performance**: ASR, ACD, fail rate per carrier
2. **Live Calls**: Real-time concurrent calls, routing decisions
3. **RTP Health**: Packet loss, jitter, MOS scores
4. **System Health**: CPU, memory, network per service
5. **Dispatcher Flags**: Carrier scoring timeline

### Critical Alerts

- ASR drop >20% in 10 minutes
- Fail rate >30% in 5 minutes
- Packet loss >3%
- Routing decision latency >100ms (p95)
- RabbitMQ queue backlog >10,000 messages

## 🐛 Troubleshooting

### Carrier Not Receiving Calls

1. Check dispatcher flags: `SELECT * FROM dispatcher WHERE destination LIKE '%carrier%';`
2. Check carrier enabled: `SELECT * FROM carriers WHERE id = X;`
3. Check recent metrics: `http://localhost:8000/api/v1/metrics/carriers/X`
4. Review Kamailio logs: `docker-compose logs kamailio | grep ERROR`

### High Fail Rate

1. Review SIP error codes: Check Grafana > SIP Error Codes panel
2. Check carrier status page
3. Review network connectivity: `docker-compose exec kamailio sip-test carrier-uri`
4. Enable verbose logging: Edit `kamailio.cfg` debug level

## 📝 License

MIT License - See [LICENSE.md](LICENSE.md)

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and contribution guidelines.

## 📞 Support

- GitHub Issues: [Report bugs](https://github.com/your-org/routing-switch/issues)
- Documentation: [Full docs](https://docs.example.com)
- Email: support@example.com
