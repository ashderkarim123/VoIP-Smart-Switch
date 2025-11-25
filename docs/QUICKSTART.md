# Quick Start Guide

Get the Vicidial Routing Switch running in 5 minutes!

## Prerequisites

- Docker and Docker Compose installed
- 8GB+ RAM available
- Ports 5060, 8000, 8080, 3000 available

## Steps

### 1. Start Services

```bash
cd /workspace
docker-compose up -d
```

Wait 30-60 seconds for all services to start.

### 2. Verify Services

```bash
# Check all services are running
docker-compose ps

# Check logs if needed
docker-compose logs -f
```

### 3. Access Admin UI

Open http://localhost:8080 in your browser.

You should see:
- List of carriers (Carrier A and Carrier B)
- Metrics dashboard (may be empty initially)

### 4. Send Test Call

If you have SIPp installed:

```bash
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 5 \
     -r 1 \
     -d 1000 \
     localhost:5060
```

Or use any SIP client to send INVITE to `localhost:5060`.

### 5. View Metrics

- **Admin UI**: http://localhost:8080 (Metrics tab)
- **Grafana**: http://localhost:3000 (admin/admin)
- **Admin API**: http://localhost:8000/api/metrics/carriers

### 6. Test Carrier Management

In Admin UI:
1. Click on a carrier
2. Click "Disable"
3. Verify carrier status changes
4. Click "Enable" to restore

## Troubleshooting

### Services won't start

```bash
# Check logs
docker-compose logs

# Restart services
docker-compose restart

# Rebuild if needed
docker-compose build --no-cache
```

### Database not initialized

```bash
# Manually initialize
docker-compose exec mysql mysql -uroot -prootpass < docker/init.sql
```

### Can't access Admin UI

```bash
# Check if service is running
docker-compose ps admin-ui

# Check logs
docker-compose logs admin-ui

# Verify port is not in use
netstat -an | grep 8080
```

## Next Steps

- Read [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment
- Read [RUNBOOK.md](RUNBOOK.md) for operational procedures
- Run acceptance tests: `./tests/acceptance_tests.sh`

## Stopping the System

```bash
# Stop all services
docker-compose stop

# Stop and remove containers/volumes
docker-compose down -v
```
