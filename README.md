# Intelligent Call-Routing Switch for Vicidial

Production-grade intelligent SIP routing layer that automatically selects the best carrier per outbound call based on real-time metrics (ASR, ACD, fail rates, SIP errors).

## Quick Start (Docker Compose PoC)

### Prerequisites
- Docker and Docker Compose
- 8GB+ RAM recommended
- Ports: 5060 (SIP), 5061 (SIP TLS), 10000-20000 (RTP)

### Run the PoC

```bash
# Start all services
docker-compose up -d

# Wait for services to be healthy (check logs)
docker-compose logs -f

# Initialize database
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing < docker/init.sql

# View services
docker-compose ps
```

### Test the System

1. **Simulate Vicidial calls** (using SIPp):
```bash
# Install SIPp if not available
# On Ubuntu: sudo apt-get install sipp

# Send INVITE to Kamailio
sipp -sf tests/sipp/vicidial_invite.xml -s 1001 -m 10 -r 1 -d 1000 kamailio:5060
```

2. **View metrics in Grafana**:
   - Open http://localhost:3000
   - Login: admin/admin
   - Navigate to "Carrier Metrics" dashboard

3. **Access Admin UI**:
   - Open http://localhost:8080
   - View carriers, metrics, and manage configuration

### Stop the PoC

```bash
docker-compose down -v
```

## Project Structure

```
.
├── docker/              # Dockerfiles and init scripts
├── config/              # Configuration files
├── kamailio/            # Kamailio configuration
├── rtpengine/           # RTPEngine configuration
├── scoring-worker/       # Python scoring service
├── admin-api/           # FastAPI admin interface
├── admin-ui/            # React admin UI
├── monitoring/          # Prometheus/Grafana configs
├── scripts/             # Utility scripts
├── tests/               # Test scenarios and scripts
├── docs/                # Documentation
└── helm-charts/         # Kubernetes deployment charts
```

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed architecture documentation.

## Key Features

- **Intelligent Routing**: Automatic carrier selection based on ASR, ACD, fail rates
- **Per-Call Failover**: Immediate retry on SIP errors (403/503/603)
- **Real-Time Metrics**: Minute-level buckets in Redis, persistent storage in MySQL
- **Circuit Breaker**: Auto-disable carriers exceeding fail thresholds
- **Observability**: Pre-built Grafana dashboards and Prometheus alerts
- **Horizontal Scaling**: Designed for N+1 redundancy

## Production Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for Kubernetes/Helm deployment instructions.

## Testing

See [tests/README.md](tests/README.md) for load testing scenarios and acceptance criteria.

## Operational Runbook

See [docs/RUNBOOK.md](docs/RUNBOOK.md) for operational procedures and troubleshooting.

## License

See LICENSE.md
