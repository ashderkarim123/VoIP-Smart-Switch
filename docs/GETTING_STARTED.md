# Getting Started with Vicidial Routing Switch

Welcome! This guide will help you get the Vicidial Routing Switch up and running quickly.

## Prerequisites

Before you begin, ensure you have:

- **Docker** 20.10+ installed
- **Docker Compose** 2.0+ installed
- **8GB+ RAM** available
- **20GB+ disk space**
- **Ports available**: 5060, 8000, 8080, 3000, 3306, 6379, 5672, 15672, 9090

### Verify Prerequisites

```bash
# Check Docker
docker --version

# Check Docker Compose
docker-compose --version
# or
docker compose version

# Check available ports (Linux/Mac)
netstat -an | grep -E ':(5060|8000|8080|3000)'
```

## Quick Start (5 Minutes)

### Step 1: Clone and Navigate

```bash
cd /workspace
# Or if cloning from repo:
# git clone <repository-url>
# cd vicidial-routing
```

### Step 2: Validate Setup

```bash
make validate
# or
./scripts/validate-setup.sh
```

### Step 3: Start Services

```bash
make up
# or
docker-compose up -d
```

Wait 30-60 seconds for all services to start.

### Step 4: Verify Services

```bash
# Check service status
make ps
# or
docker-compose ps

# Check logs if needed
make logs
# or
docker-compose logs -f
```

### Step 5: Access Admin UI

Open your browser:
- **Admin UI**: http://localhost:8080
- **Grafana**: http://localhost:3000 (admin/admin)
- **Admin API**: http://localhost:8000/health

## First Steps

### 1. View Carriers

In the Admin UI (http://localhost:8080):
- Navigate to "Carriers" tab
- You should see two sample carriers (Carrier A and Carrier B)

### 2. View Metrics

- Navigate to "Metrics" tab in Admin UI
- Or access Grafana at http://localhost:3000
- Metrics may be empty initially until calls are made

### 3. Send Test Call

If you have SIPp installed:

```bash
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 5 \
     -r 1 \
     -d 1000 \
     localhost:5060
```

### 4. Check Metrics Update

After sending calls:
- Wait 60 seconds for scoring worker to update metrics
- Refresh Admin UI or Grafana to see updated metrics
- Check dispatcher flags in database:

```bash
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing \
  -e "SELECT * FROM dispatcher ORDER BY flags DESC;"
```

## Common Tasks

### Add a New Carrier

**Via Admin UI:**
1. Click "Add Carrier" (if implemented) or use API
2. Fill in carrier details
3. Save

**Via API:**
```bash
curl -X POST http://localhost:8000/api/carriers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "New Carrier",
    "sip_uri": "sip:carrier@example.com:5060",
    "priority": 100,
    "enabled": true
  }'
```

### Disable a Carrier

**Via Admin UI:**
1. Find carrier in list
2. Click "Disable" button
3. Verify status changes

**Via API:**
```bash
curl -X POST http://localhost:8000/api/admin/carriers/1/disable \
  -H "Content-Type: application/json" \
  -d '{"carrier_id": 1, "reason": "Testing"}'
```

### View Logs

```bash
# All services
make logs

# Specific service
docker-compose logs -f kamailio
docker-compose logs -f scoring-worker
docker-compose logs -f admin-api
```

### Check Health

```bash
make health
# or
curl http://localhost:8000/health
curl http://localhost:8001/health
```

## Troubleshooting

### Services Won't Start

```bash
# Check logs
docker-compose logs

# Check for port conflicts
netstat -an | grep -E ':(5060|8000|8080)'

# Restart services
make restart
```

### Database Not Initialized

```bash
# Manually initialize
make init-db
# or
docker-compose exec mysql mysql -uroot -prootpass < docker/init.sql
```

### Can't Access Admin UI

```bash
# Check if service is running
docker-compose ps admin-ui

# Check logs
docker-compose logs admin-ui

# Verify port
curl http://localhost:8080
```

For more troubleshooting help, see [docs/TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Next Steps

1. **Read Documentation**:
   - [Architecture](ARCHITECTURE.md) - Understand the system
   - [Runbook](RUNBOOK.md) - Operational procedures
   - [Security](SECURITY.md) - Security configuration

2. **Run Tests**:
   ```bash
   make test
   ```

3. **Explore Features**:
   - Try different carrier configurations
   - Send test calls and observe routing
   - Monitor metrics in Grafana

4. **Plan Production Deployment**:
   - Review [Deployment Guide](DEPLOYMENT.md)
   - Configure Kubernetes
   - Set up monitoring and alerts

## Stopping the System

```bash
# Stop services
make down
# or
docker-compose down

# Remove volumes (cleans database)
docker-compose down -v
```

## Getting Help

- **Documentation**: See `docs/` directory
- **Troubleshooting**: [docs/TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Runbook**: [docs/RUNBOOK.md](RUNBOOK.md)

## What's Next?

Once you're comfortable with the PoC:

1. **Customize Configuration**:
   - Adjust scoring weights in `config/scoring_config.yaml`
   - Modify Kamailio settings
   - Configure monitoring thresholds

2. **Production Deployment**:
   - Review security checklist
   - Set up Kubernetes cluster
   - Deploy using Helm charts
   - Configure secrets management

3. **Integration**:
   - Connect to real Vicidial instance
   - Add real SIP carriers
   - Configure TLS/SRTP
   - Set up log aggregation

Happy routing! 🚀
