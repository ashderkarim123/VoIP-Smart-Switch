# Deployment Guide - Vicidial Routing Switch

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Docker Compose PoC Deployment](#docker-compose-poc-deployment)
3. [Kubernetes Deployment](#kubernetes-deployment)
4. [Post-Deployment Configuration](#post-deployment-configuration)
5. [Verification](#verification)

## Prerequisites

### For Docker Compose PoC

- Docker Engine 20.10+
- Docker Compose 2.0+
- 8GB+ RAM
- 20GB+ disk space
- Ports available: 5060, 5061, 3306, 6379, 5672, 8000, 8080, 3000, 9090

### For Kubernetes Deployment

- Kubernetes cluster 1.24+
- Helm 3.8+
- kubectl configured
- Ingress controller (optional)
- Storage class for persistent volumes
- LoadBalancer or NodePort for SIP services

## Docker Compose PoC Deployment

### Step 1: Clone Repository

```bash
git clone <repository-url>
cd vicidial-routing
```

### Step 2: Configure Environment (Optional)

Create `.env` file for custom configuration:

```bash
# Database
MYSQL_ROOT_PASSWORD=your_secure_password
MYSQL_PASSWORD=your_secure_password

# RabbitMQ
RABBITMQ_DEFAULT_PASS=your_secure_password

# Admin UI
REACT_APP_API_URL=http://localhost:8000
```

### Step 3: Build and Start Services

```bash
# Build all services
docker-compose build

# Start all services
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f
```

### Step 4: Initialize Database

The database should auto-initialize from `docker/init.sql`. Verify:

```bash
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing -e "SHOW TABLES;"
```

### Step 5: Verify Services

```bash
# Check Admin API
curl http://localhost:8000/health

# Check Scoring Worker
curl http://localhost:8001/health

# Check Grafana (admin/admin)
curl http://localhost:3000

# Check RabbitMQ Management (admin/adminpass)
curl http://localhost:15672
```

### Step 6: Access Admin UI

Open http://localhost:8080 in your browser.

## Kubernetes Deployment

### Step 1: Prepare Kubernetes Cluster

Ensure your cluster meets requirements:

```bash
# Check cluster version
kubectl version --short

# Check available nodes
kubectl get nodes

# Check storage class
kubectl get storageclass
```

### Step 2: Create Namespace

```bash
kubectl create namespace vicidial-routing
```

### Step 3: Create Secrets

**Option A: Manual Secret Creation**

```bash
kubectl create secret generic vicidial-routing-secrets \
  --from-literal=mysql-root-password='CHANGE_ME' \
  --from-literal=mysql-user='routing_user' \
  --from-literal=mysql-password='CHANGE_ME' \
  --from-literal=rabbitmq-user='admin' \
  --from-literal=rabbitmq-password='CHANGE_ME' \
  -n vicidial-routing
```

**Option B: Use External Secrets Operator with Vault**

See [SECURITY.md](SECURITY.md) for Vault integration.

### Step 4: Build and Push Container Images

```bash
# Build images
docker build -t your-registry/vicidial-routing-kamailio:1.0.0 -f docker/kamailio/Dockerfile .
docker build -t your-registry/vicidial-routing-scoring-worker:1.0.0 -f scoring-worker/Dockerfile ./scoring-worker
docker build -t your-registry/vicidial-routing-admin-api:1.0.0 -f admin-api/Dockerfile ./admin-api
docker build -t your-registry/vicidial-routing-admin-ui:1.0.0 -f admin-ui/Dockerfile ./admin-ui

# Push to registry
docker push your-registry/vicidial-routing-kamailio:1.0.0
docker push your-registry/vicidial-routing-scoring-worker:1.0.0
docker push your-registry/vicidial-routing-admin-api:1.0.0
docker push your-registry/vicidial-routing-admin-ui:1.0.0
```

### Step 5: Update Helm Values

Edit `helm-charts/vicidial-routing/values.yaml`:

```yaml
# Update image repositories
kamailio:
  image:
    repository: your-registry/vicidial-routing-kamailio
    tag: "1.0.0"

scoringWorker:
  image:
    repository: your-registry/vicidial-routing-scoring-worker
    tag: "1.0.0"

adminApi:
  image:
    repository: your-registry/vicidial-routing-admin-api
    tag: "1.0.0"

adminUi:
  image:
    repository: your-registry/vicidial-routing-admin-ui
    tag: "1.0.0"

# Update service types
kamailio:
  service:
    type: LoadBalancer  # or NodePort

# Configure resource limits based on capacity
kamailio:
  resources:
    requests:
      cpu: "2"
      memory: "4Gi"
    limits:
      cpu: "4"
      memory: "8Gi"
```

### Step 6: Deploy with Helm

```bash
# Add Helm repo (if using chart repository)
helm repo add vicidial-routing ./helm-charts/vicidial-routing

# Install release
helm install vicidial-routing ./helm-charts/vicidial-routing \
  --namespace vicidial-routing \
  --create-namespace \
  --values helm-charts/vicidial-routing/values.yaml

# Or upgrade existing release
helm upgrade vicidial-routing ./helm-charts/vicidial-routing \
  --namespace vicidial-routing \
  --values helm-charts/vicidial-routing/values.yaml
```

### Step 7: Verify Deployment

```bash
# Check pods
kubectl get pods -n vicidial-routing

# Check services
kubectl get svc -n vicidial-routing

# Check logs
kubectl logs -f deployment/vicidial-routing-kamailio -n vicidial-routing
kubectl logs -f deployment/vicidial-routing-scoring-worker -n vicidial-routing
```

### Step 8: Initialize Database

```bash
# Copy init script to pod
kubectl cp docker/init.sql vicidial-routing-mysql-0:/tmp/init.sql -n vicidial-routing

# Execute init script
kubectl exec -it vicidial-routing-mysql-0 -n vicidial-routing -- \
  mysql -uroot -pCHANGE_ME < /tmp/init.sql
```

## Post-Deployment Configuration

### 1. Configure Vicidial to Use Kamailio

In Vicidial Asterisk configuration:

```ini
# /etc/asterisk/sip.conf
[vicidial-routing]
type=peer
host=your-kamailio-host
port=5060
username=vicidial
secret=your-secret
context=trunkinbound
canreinvite=no
```

### 2. Add Carriers

**Via Admin UI:**
1. Navigate to Admin UI
2. Go to Carriers tab
3. Click "Add Carrier"
4. Fill in carrier details:
   - Name: Carrier Name
   - SIP URI: sip:carrier@host:port
   - Priority: 100 (default)
   - Max Daily Calls: 10000 (or as needed)

**Via API:**
```bash
curl -X POST http://admin-api:8000/api/carriers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Carrier Name",
    "sip_uri": "sip:carrier@host:5060",
    "priority": 100,
    "enabled": true,
    "max_daily_calls": 10000
  }'
```

### 3. Configure Scoring Weights

Edit scoring config:

```bash
# In Kubernetes
kubectl edit configmap vicidial-routing-scoring-config -n vicidial-routing

# Or update values.yaml and upgrade
helm upgrade vicidial-routing ./helm-charts/vicidial-routing \
  --set scoringWorker.config.weights.asr=50 \
  --set scoringWorker.config.weights.acd=30 \
  --namespace vicidial-routing
```

### 4. Set Up Monitoring

**Grafana Dashboards:**
1. Access Grafana: http://grafana-url
2. Login: admin/admin
3. Dashboards should auto-provision from `monitoring/grafana/dashboards/`

**Prometheus Alerts:**
- Alerts configured in `monitoring/prometheus/alerts.yml`
- Alertmanager should be configured separately

### 5. Configure Ingress (Optional)

**For Admin UI/API:**

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: vicidial-routing-ingress
  namespace: vicidial-routing
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - admin.vicidial-routing.example.com
    secretName: admin-tls
  rules:
  - host: admin.vicidial-routing.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: vicidial-routing-admin-ui
            port:
              number: 80
      - path: /api
        pathType: Prefix
        backend:
          service:
            name: vicidial-routing-admin-api
            port:
              number: 8000
```

## Verification

### 1. Run Acceptance Tests

```bash
# From tests directory
./acceptance_tests.sh
```

### 2. Send Test Calls

```bash
# Using SIPp
sipp -sf tests/sipp/vicidial_invite.xml \
     -s 1001 \
     -m 10 \
     -r 1 \
     -d 1000 \
     your-kamailio-host:5060
```

### 3. Verify Metrics

- Check Grafana dashboard for carrier metrics
- Verify scores are being computed
- Verify dispatcher flags are updating

### 4. Verify Failover

```bash
# Disable a carrier
curl -X POST http://admin-api:8000/api/admin/carriers/1/disable

# Send test calls - should route to other carriers
# Re-enable carrier
curl -X POST http://admin-api:8000/api/admin/carriers/1/enable
```

## Capacity Planning

### For 300 Agents

**Recommended Starting Configuration:**

- **Kamailio**: 3 nodes (4 vCPU, 8GB RAM each)
- **RTPEngine**: 3 nodes (8 vCPU, 16GB RAM each)
- **Redis**: 3 nodes (8GB RAM each)
- **MySQL**: Primary + 1 Replica (disk-optimized)
- **RabbitMQ**: 3 nodes (2GB RAM each)
- **Scoring Worker**: 2 nodes (2 vCPU, 2GB RAM each)

**Scaling Guidelines:**

- Scale Kamailio if CPU > 70% or routing latency > 50ms
- Scale RTPEngine if packet loss > 1% or jitter > 20ms
- Scale Scoring Worker if RabbitMQ backlog > 1000 messages
- Scale Redis if memory > 80%

## Troubleshooting Deployment

### Pods Not Starting

```bash
# Check pod status
kubectl describe pod <pod-name> -n vicidial-routing

# Check logs
kubectl logs <pod-name> -n vicidial-routing

# Check events
kubectl get events -n vicidial-routing --sort-by='.lastTimestamp'
```

### Database Connection Issues

```bash
# Test MySQL connectivity
kubectl run -it --rm mysql-test --image=mysql:8.0 --restart=Never -- \
  mysql -h vicidial-routing-mysql -u routing_user -p

# Check MySQL logs
kubectl logs -f statefulset/vicidial-routing-mysql -n vicidial-routing
```

### Service Discovery Issues

```bash
# Check DNS resolution
kubectl run -it --rm dns-test --image=busybox --restart=Never -- \
  nslookup vicidial-routing-mysql.vicidial-routing.svc.cluster.local
```

## Rollback

If deployment fails:

```bash
# Rollback Helm release
helm rollback vicidial-routing -n vicidial-routing

# Or delete and redeploy
helm uninstall vicidial-routing -n vicidial-routing
# Fix issues and redeploy
```

## Next Steps

1. Review [RUNBOOK.md](RUNBOOK.md) for operational procedures
2. Review [SECURITY.md](SECURITY.md) for security configuration
3. Set up monitoring and alerts
4. Configure backup procedures
5. Train operations team
