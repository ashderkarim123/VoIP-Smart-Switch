# PoC Deployment Guide - Docker Compose

## Prerequisites

- Docker 24.0+ installed
- Docker Compose 2.20+ installed
- 16GB RAM minimum (32GB recommended)
- 50GB free disk space
- Linux host (recommended) or macOS/Windows with WSL2

## Quick Start

### 1. Clone Repository

```bash
git clone https://github.com/your-org/routing-switch.git
cd routing-switch
```

### 2. Environment Setup

Create `.env` file (optional, defaults work for PoC):

```bash
cat > .env <<EOF
# MySQL
MYSQL_ROOT_PASSWORD=rootpass123
MYSQL_DATABASE=routing
MYSQL_USER=routing
MYSQL_PASSWORD=routingpass123

# RabbitMQ
RABBITMQ_USER=routing
RABBITMQ_PASS=routingpass123

# API
JWT_SECRET=change-me-in-production

# Monitoring
GRAFANA_ADMIN_PASSWORD=admin
EOF
```

### 3. Start Services

```bash
# Start all services
docker-compose up -d

# Watch logs
docker-compose logs -f

# Check service status
docker-compose ps
```

### 4. Wait for Initialization

Services need 60-90 seconds to fully initialize:

```bash
# Watch scoring worker logs (it waits for dependencies)
docker-compose logs -f scoring-worker

# You should see:
# "Database is ready"
# "Redis is ready"
# "Connected to RabbitMQ"
# "Starting scoring loop"
```

### 5. Verify Installation

Run acceptance tests:

```bash
cd tests/acceptance
chmod +x verify_acceptance.sh
./verify_acceptance.sh
```

Expected output:
```
====================================
  Acceptance Test Verification
====================================

1. Infrastructure Tests
------------------------
[PASS] MySQL is accessible
[PASS] Redis is accessible
[PASS] RabbitMQ is accessible
[PASS] Kamailio is running
...
====================================
  Test Summary
====================================
Total tests: 15
Passed: 15
Failed: 0

✓ All acceptance tests passed!
```

## Access Services

### Admin UI
- URL: http://localhost:3000
- Default credentials: TBD (JWT auth)

### Admin API
- URL: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- Health check: `curl http://localhost:8000/health`

### Scoring Worker API
- URL: http://localhost:8001
- Metrics: http://localhost:8001/metrics/carriers
- Health check: `curl http://localhost:8001/health`

### Grafana
- URL: http://localhost:3001
- Username: `admin`
- Password: `admin`
- Dashboard: Carrier Performance

### Prometheus
- URL: http://localhost:9090
- Targets: http://localhost:9090/targets
- Alerts: http://localhost:9090/alerts

### RabbitMQ Management
- URL: http://localhost:15672
- Username: `routing`
- Password: `routingpass123`

### MySQL
- Host: `localhost:3306`
- Database: `routing`
- Username: `routing`
- Password: `routingpass123`

```bash
# Connect via CLI
docker-compose exec mysql mysql -uroot -prootpass123 routing
```

### Redis
- Host: `localhost:6379`

```bash
# Connect via CLI
docker-compose exec redis redis-cli
```

## Run Test Calls

### Basic Functional Test

```bash
cd tests/sipp
chmod +x run_basic_test.sh
./run_basic_test.sh
```

This sends 1000 test calls through Kamailio to the mock carriers.

### Load Test (300 Agents)

```bash
cd tests/load
chmod +x run_load_test.sh
./run_load_test.sh --agents 300 --ratio 2.0 --duration 300
```

This simulates 300 agents with a 2.0 dialing ratio for 5 minutes.

## View Metrics

### Carrier Performance

```bash
# List all carriers
curl http://localhost:8000/api/v1/carriers | jq

# Get specific carrier metrics
curl http://localhost:8001/metrics/carriers/1 | jq
```

### System Statistics

```bash
# System-wide stats
curl http://localhost:8000/api/v1/stats/system | jq

# Carrier comparison
curl http://localhost:8000/api/v1/stats/carriers | jq
```

### Live Grafana Dashboards

1. Open http://localhost:3001
2. Navigate to Dashboards > Carrier Performance
3. Observe real-time metrics:
   - Carrier scores
   - ASR/ACD by carrier
   - Fail rates
   - Circuit breaker status

## Carrier Management

### Add a Carrier

```bash
curl -X POST http://localhost:8000/api/v1/carriers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Carrier",
    "sip_uri": "sip:outbound.mycarrier.com:5060",
    "priority": 100,
    "enabled": true,
    "region": "US-EAST",
    "cost_per_minute": 0.0120
  }'
```

### Disable a Carrier

```bash
curl -X POST http://localhost:8000/api/v1/carriers/1/disable
```

### Enable a Carrier

```bash
curl -X POST http://localhost:8000/api/v1/carriers/1/enable
```

### Update Carrier Priority

```bash
curl -X PUT http://localhost:8000/api/v1/carriers/1 \
  -H "Content-Type: application/json" \
  -d '{"priority": 150}'
```

## Configuration

### Scoring Algorithm

Edit `config/scoring.yaml`:

```yaml
scoring:
  weights:
    asr: 50      # Answer Seizure Ratio weight
    acd: 30      # Average Call Duration weight
    fail: 40     # Failure rate penalty
    priority: 10 # Manual priority weight
  
  windows:
    short_minutes: 5      # Immediate reactions
    medium_minutes: 60    # Stable decisions
    long_minutes: 360     # Trend analysis
  
  alpha_blend: 0.7        # Short/long window blend

circuit_breaker:
  fail_threshold: 0.30           # 30% fail rate triggers
  fail_window_minutes: 5         # Evaluation window
  cooldown_minutes: 15           # Recovery time
  half_open_test_calls: 5        # Successful calls to close
```

Reload configuration:

```bash
curl -X POST http://localhost:8001/config/reload
```

### Kamailio Configuration

Edit `docker/kamailio/kamailio.cfg` and restart:

```bash
docker-compose restart kamailio
```

## Troubleshooting

### Service Not Starting

```bash
# Check service logs
docker-compose logs [service-name]

# Common issues:
docker-compose logs mysql | grep ERROR
docker-compose logs rabbitmq | grep ERROR
docker-compose logs scoring-worker | grep ERROR
```

### Database Connection Errors

```bash
# Verify MySQL is healthy
docker-compose exec mysql mysql -uroot -prootpass123 -e "SELECT 1"

# Check if tables exist
docker-compose exec mysql mysql -uroot -prootpass123 routing -e "SHOW TABLES"
```

### Scoring Worker Not Updating

```bash
# Check RabbitMQ queue
curl -u routing:routingpass123 http://localhost:15672/api/queues/%2F/scoring_worker

# Check worker logs
docker-compose logs -f scoring-worker

# Restart worker
docker-compose restart scoring-worker
```

### No Calls Routing

```bash
# Check Kamailio dispatcher
docker-compose exec kamailio kamctl dispatcher dump

# Check carrier flags
docker-compose exec mysql mysql -uroot -prootpass123 routing \
  -e "SELECT * FROM dispatcher"

# Check carrier status
curl http://localhost:8000/api/v1/carriers | jq '.[] | {name, enabled, score}'
```

### High Resource Usage

```bash
# Check resource usage
docker stats

# Reduce concurrent calls in load test
# Or adjust resource limits in docker-compose.yml
```

## Stop Services

### Graceful Shutdown

```bash
docker-compose down
```

### Clean Shutdown (Remove Data)

```bash
docker-compose down -v
```

### Restart All Services

```bash
docker-compose restart
```

### Restart Specific Service

```bash
docker-compose restart kamailio
docker-compose restart scoring-worker
```

## Backup and Restore

### Backup Database

```bash
docker-compose exec mysql mysqldump -uroot -prootpass123 routing | gzip > backup_$(date +%Y%m%d).sql.gz
```

### Restore Database

```bash
gunzip < backup_20251125.sql.gz | docker-compose exec -T mysql mysql -uroot -prootpass123 routing
```

### Backup Redis Data

```bash
docker-compose exec redis redis-cli SAVE
docker cp routing-redis:/data/dump.rdb ./backup/redis_$(date +%Y%m%d).rdb
```

## Next Steps

After PoC validation:

1. Review [Production Deployment Guide](production-deployment.md)
2. Review [Security Checklist](security.md)
3. Plan capacity based on load test results
4. Configure real carrier connections
5. Set up monitoring and alerting
6. Deploy to staging environment

## Support

- Documentation: `/docs`
- GitHub Issues: https://github.com/your-org/routing-switch/issues
- Slack: #routing-switch
- Email: support@company.com
