# Testing Guide

## Prerequisites

- Docker and Docker Compose
- SIPp installed (or use Docker image)
- curl, jq for test scripts

## Running Tests

### 1. Start the PoC Environment

```bash
cd /workspace
docker-compose up -d
```

Wait for all services to be healthy (check with `docker-compose ps`).

### 2. Functional Tests

#### Test Basic Call Routing

```bash
# Send INVITE to Kamailio
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 10 \
     -r 1 \
     -d 1000 \
     kamailio:5060
```

#### Test Failover Behavior

```bash
# Simulate carrier failure (503 errors)
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 5 \
     -r 1 \
     -d 1000 \
     -error_respond_503 30 \
     kamailio:5060
```

### 3. Load Tests

#### Baseline Load (300 agents, dialing ratio 2.0)

```bash
# ~510 concurrent outbound legs
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 510 \
     -r 10 \
     -d 100 \
     -l 510 \
     kamailio:5060
```

#### Stress Test (1000 concurrent legs)

```bash
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 1000 \
     -r 20 \
     -d 50 \
     -l 1000 \
     kamailio:5060
```

### 4. Acceptance Tests

Run the acceptance test script:

```bash
./tests/acceptance_tests.sh
```

This script will:
1. Verify all services are healthy
2. Send test calls
3. Verify metrics are updated
4. Verify scoring updates dispatcher flags
5. Test failover behavior
6. Measure latency

### 5. Expected Thresholds

- **Routing Decision Latency**: <50ms
- **Call Setup Time**: <600ms (where carrier allows)
- **Score Update Frequency**: Every 60 seconds
- **Dispatcher Flags Update**: Within 60s of metric changes
- **Failover Retries**: Max 1-2 attempts
- **CPU Usage**: <70% under baseline load
- **Memory Usage**: Within container limits

## Monitoring During Tests

### View Metrics in Grafana

1. Open http://localhost:3000
2. Login: admin/admin
3. Navigate to "Carrier Metrics" dashboard

### Check Logs

```bash
# Kamailio logs
docker-compose logs -f kamailio

# Scoring worker logs
docker-compose logs -f scoring-worker

# Admin API logs
docker-compose logs -f admin-api
```

### Check Redis Metrics

```bash
docker-compose exec redis redis-cli
> KEYS calls:*
> GET calls:1:17000045
```

### Check MySQL Metrics

```bash
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing
> SELECT * FROM carrier_metrics;
> SELECT * FROM dispatcher ORDER BY flags DESC;
```

## Test Scenarios

### Scenario 1: Normal Operation
- Carrier A: 40% ASR, 60s ACD
- Carrier B: 60% ASR, 45s ACD
- Expected: Scoring picks Carrier B more frequently

### Scenario 2: Error Spike
- Carrier A returns 503 for 30% of attempts
- Expected: Circuit breaker triggers, Carrier A penalized

### Scenario 3: Latency Test
- 1000 concurrent INVITEs
- Expected: CPU <70%, routing latency <50ms, no critical failures
