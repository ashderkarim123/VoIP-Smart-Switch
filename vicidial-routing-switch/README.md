# Intelligent Call Routing Switch for Vicidial

A production-grade intelligent call-routing switch (SBC-style) that integrates with Vicidial (Asterisk) predictive dialer farms and multiple SIP carriers. The system automatically selects the best carrier per outbound call to maximize human answers while maintaining low latency, low distortion, high availability, and operational observability.

## 🏗️ Architecture Overview

```
┌─────────────┐       ┌──────────────┐       ┌──────────────┐
│   Vicidial  │──────▶│   Kamailio   │──────▶│  Carriers    │
│   (Asterisk)│       │  (SIP Proxy) │       │  (SIP Trunk) │
└─────────────┘       └──────┬───────┘       └──────────────┘
                              │
                    ┌─────────▼────────┐
                    │   RabbitMQ       │
                    │  (Event Stream)  │
                    └─────────┬────────┘
                              │
        ┌─────────────────────▼─────────────────────┐
        │            Scoring Worker                 │
        │  (Calculates carrier scores in real-time) │
        └───────┬──────────────────┬────────────────┘
                │                  │
        ┌───────▼────────┐  ┌─────▼──────┐
        │     Redis      │  │   MySQL    │
        │ (Minute Buckets)│  │ (Metrics)  │
        └────────────────┘  └────────────┘
                    │
        ┌───────────▼────────────┐
        │     Admin API/UI       │
        │   (Management Portal)  │
        └────────────────────────┘
```

## 🚀 Features

### Core Features
- **Intelligent Carrier Selection**: Real-time scoring based on ASR, ACD, fail rates
- **Automatic Failover**: Immediate per-call fallback to next best carrier
- **Circuit Breaker**: Auto-disable carriers exceeding failure thresholds
- **Real-time Metrics**: Minute-level rolling metrics with Redis
- **Admin Dashboard**: Web UI for carrier management and monitoring
- **Event Streaming**: RabbitMQ-based event pipeline for all call events
- **Horizontal Scalability**: Stateless design allows easy scaling

### Performance Targets
- **Routing Decision**: < 50ms latency
- **Call Setup**: < 400-600ms where carrier allows
- **Concurrent Calls**: 1,000+ outbound legs
- **Agent Support**: 300+ agents with headroom

## 📋 Prerequisites

- Docker & Docker Compose (v3.8+)
- 8GB RAM minimum (16GB recommended)
- 4 CPU cores minimum (8 recommended)
- Linux or macOS (Windows WSL2 supported)

## 🔧 Quick Start - Docker Compose PoC

### 1. Clone and Setup

```bash
# Clone the repository
git clone https://github.com/your-org/vicidial-routing-switch.git
cd vicidial-routing-switch

# Create necessary directories
mkdir -p logs data

# Set environment variables (optional - defaults provided)
cp .env.example .env
```

### 2. Start the Stack

```bash
# Start all services
docker-compose up -d

# Watch logs
docker-compose logs -f

# Wait for services to be healthy (about 30-60 seconds)
docker-compose ps
```

### 3. Verify Services

Check that all services are running:

```bash
# Expected output should show all services "Up" and "healthy"
docker-compose ps

# Check individual service health
curl http://localhost:8000/api/system/health  # Admin API
curl http://localhost:8001/api/health          # Scoring Worker
curl http://localhost:9090/-/healthy           # Prometheus
```

### 4. Access Web Interfaces

- **Admin UI**: http://localhost:3000
  - Default login: `admin` / `admin123`
- **Grafana**: http://localhost:3001
  - Default login: `admin` / `admin`
- **RabbitMQ Management**: http://localhost:15672
  - Default login: `admin` / `admin123`
- **Prometheus**: http://localhost:9090

## 📊 Testing the System

### 1. Simulate Traffic with SIPp

```bash
# Generate test calls from mock Vicidial to Kamailio
docker-compose run vicidial_mock sipp -sn uac -r 10 -rp 1000 -m 100 kamailio:5060

# Monitor carrier selection in logs
docker-compose logs -f kamailio | grep "Selected carrier"

# Check metrics updating
watch -n 2 'docker-compose exec mysql mysql -uroot -proot_password_123 -e "SELECT * FROM routing_switch.carrier_metrics ORDER BY updated_at DESC LIMIT 5"'
```

### 2. Test Carrier Failover

```bash
# Disable a carrier via API
curl -X POST http://localhost:8000/api/carriers/1/disable \
  -H "Authorization: Bearer <your-token>" \
  -H "Content-Type: application/json"

# Verify traffic redirects to other carriers
docker-compose logs -f kamailio | grep "Failing over"
```

### 3. Test Circuit Breaker

```bash
# Simulate high failure rate on a carrier
docker-compose exec mysql mysql -uroot -proot_password_123 -e "
  UPDATE routing_switch.carrier_metrics 
  SET fail_rate = 0.8 
  WHERE carrier_id = 2 AND window_type = '5min'
"

# Wait for circuit breaker to activate (30-60 seconds)
# Check circuit breaker status
curl http://localhost:8000/api/carriers | jq '.[] | {name, circuit_breaker_status}'
```

## 🔍 Validation Checklist

### Phase A - PoC Validation

- [ ] All Docker containers start successfully
- [ ] MySQL database initialized with schema and sample data
- [ ] Redis accepts connections and stores minute buckets
- [ ] RabbitMQ receives call events from Kamailio
- [ ] Scoring worker consumes events and updates scores
- [ ] Dispatcher flags update based on carrier scores
- [ ] Admin API responds to health checks
- [ ] Grafana dashboards display metrics
- [ ] SIPp can generate test traffic
- [ ] Carrier selection follows scoring algorithm
- [ ] Failover works on carrier failure
- [ ] Circuit breaker activates on high failure rate

### Performance Validation

```bash
# Run performance test
docker-compose run vicidial_mock sipp -sn uac -r 100 -rp 100 -m 1000 kamailio:5060 -trace_stat

# Check routing latency
docker-compose logs kamailio | grep routing_ms | awk '{print $NF}' | sort -n | tail -20

# Monitor resource usage
docker stats
```

Expected results:
- Routing decision: < 50ms (check logs)
- CPU usage: < 50% under load
- Memory: < 2GB per container
- Call setup success rate: > 90%

## 🛠️ Configuration

### Carrier Management

Add a new carrier via API:

```bash
# Get auth token
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123" | jq -r '.access_token')

# Add carrier
curl -X POST http://localhost:8000/api/carriers \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "NewCarrier",
    "sip_uri": "sip:new.carrier.com:5060",
    "priority": 95,
    "enabled": true,
    "max_daily_calls": 5000,
    "max_concurrent_calls": 100
  }'
```

### Scoring Configuration

Edit scoring weights in `config/scoring/config.yaml`:

```yaml
scoring:
  weights:
    asr: 50.0        # Answer Seizure Ratio weight
    acd: 30.0        # Average Call Duration weight
    fail: 40.0       # Failure rate weight
    priority: 10.0   # Carrier priority weight
```

### Alert Rules

Configure alerts via API:

```bash
curl -X POST http://localhost:8000/api/alerts/rules \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Low ASR Alert",
    "metric_type": "asr",
    "threshold_value": 0.3,
    "comparison_operator": "<",
    "severity": "warning",
    "enabled": true,
    "notification_channels": {
      "email": ["ops@example.com"]
    }
  }'
```

## 📈 Monitoring

### Key Metrics to Watch

1. **Per-Carrier Metrics**:
   - ASR (Answer Seizure Ratio) - Target: > 40%
   - ACD (Average Call Duration) - Target: > 90 seconds
   - Fail Rate - Target: < 20%
   - Score - Higher is better (0-100 scale)

2. **System Metrics**:
   - Routing decision latency - Target: < 50ms
   - Active calls - Monitor for capacity
   - Circuit breaker status - Watch for "open" states
   - RabbitMQ queue depth - Should stay low (< 1000)

3. **Infrastructure**:
   - CPU usage per container
   - Memory consumption
   - Network I/O
   - MySQL replication lag (if applicable)

### Grafana Dashboards

Pre-configured dashboards available:
- **Carrier Performance**: ASR, ACD, fail rates per carrier
- **System Overview**: Total calls, active calls, system health
- **Routing Analytics**: Decision latency, failover events
- **Infrastructure**: Container metrics, database performance

## 🔧 Troubleshooting

### Common Issues

1. **Services not starting**:
   ```bash
   # Check logs for specific service
   docker-compose logs [service_name]
   
   # Restart individual service
   docker-compose restart [service_name]
   ```

2. **Database connection errors**:
   ```bash
   # Check MySQL is accepting connections
   docker-compose exec mysql mysql -uroot -proot_password_123 -e "SELECT 1"
   ```

3. **No metrics updating**:
   ```bash
   # Check RabbitMQ queue
   docker-compose exec rabbitmq rabbitmqctl list_queues
   
   # Check scoring worker logs
   docker-compose logs scoring_worker
   ```

4. **High latency**:
   ```bash
   # Check Kamailio performance
   docker-compose exec kamailio kamcmd stats.get_statistics all
   ```

## 🚢 Production Deployment

For production deployment, use the provided Kubernetes Helm charts:

```bash
# Install with Helm
cd infra/helm
helm install routing-switch . -f values.production.yaml

# Or use Terraform
cd infra/terraform
terraform init
terraform plan
terraform apply
```

See [Production Deployment Guide](docs/production-deployment.md) for details.

## 📚 API Documentation

Full API documentation available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

Key endpoints:
- `GET /api/carriers` - List all carriers
- `POST /api/carriers` - Add new carrier
- `PUT /api/carriers/{id}` - Update carrier
- `GET /api/metrics/dashboard` - Dashboard stats
- `GET /api/metrics/carriers` - Carrier metrics
- `POST /api/system/recalculate-scores` - Force score recalculation

## 🔒 Security

### Default Credentials (CHANGE IN PRODUCTION!)

- Admin UI: `admin` / `admin123`
- MySQL root: `root_password_123`
- MySQL user: `routing_user` / `routing_pass_123`
- RabbitMQ: `admin` / `admin123`
- Grafana: `admin` / `admin`

### Security Checklist

- [ ] Change all default passwords
- [ ] Enable TLS for SIP trunks
- [ ] Configure firewall rules
- [ ] Enable audit logging
- [ ] Set up backup strategy
- [ ] Implement rate limiting
- [ ] Configure DDoS protection
- [ ] Enable encryption at rest
- [ ] Set up monitoring alerts
- [ ] Regular security updates

## 📄 License

Copyright (c) 2024. All rights reserved.

## 🤝 Support

For issues, questions, or contributions:
- GitHub Issues: [Create an issue](https://github.com/your-org/vicidial-routing-switch/issues)
- Documentation: [Full docs](docs/)
- Email: support@example.com

## 🎯 Next Steps

1. **Complete Admin UI** (React + Tailwind)
2. **Production Kubernetes deployment**
3. **Advanced routing rules**
4. **Cost-based routing**
5. **Geographic routing**
6. **Machine learning scoring**
7. **WebRTC support**
8. **Multi-tenant support**

---

Built with ❤️ for high-volume call centers