# Production Deployment Guide

## Overview

This guide covers deploying the Intelligent Call Routing Switch to production using Kubernetes/Helm.

## Prerequisites

### Infrastructure Requirements

**Minimum Cluster Specifications (300 agents):**

| Component | Nodes | CPU | RAM | Disk | Network |
|-----------|-------|-----|-----|------|---------|
| Kamailio | 3 | 4 vCPU | 8GB | 50GB | 10 Gbps |
| RTPEngine | 3 | 8 vCPU | 16GB | 100GB | 10 Gbps |
| MySQL | 2 | 4 vCPU | 16GB | 500GB SSD | 1 Gbps |
| Redis | 3 | 2 vCPU | 8GB | 100GB | 1 Gbps |
| RabbitMQ | 3 | 2 vCPU | 4GB | 100GB | 1 Gbps |
| Workers | 2 | 2 vCPU | 4GB | 50GB | 1 Gbps |
| Monitoring | 2 | 2 vCPU | 8GB | 500GB | 1 Gbps |

**Total:** ~15-20 nodes (depending on consolidation)

### Software Requirements

- Kubernetes 1.26+
- Helm 3.12+
- kubectl configured
- Container registry access
- Load balancer (MetalLB, AWS ELB, etc.)
- Storage provisioner (Ceph, AWS EBS, etc.)

### Network Requirements

- Static public IPs for SIP/RTP services
- STUN/TURN server (optional, for NAT traversal)
- Carrier IP addresses whitelisted
- Internal DNS configured

---

## Pre-Deployment Checklist

### 1. Build and Push Container Images

```bash
# Set registry
export REGISTRY=registry.company.com/routing-switch

# Build images
docker build -t $REGISTRY/kamailio:1.0.0 docker/kamailio
docker build -t $REGISTRY/rtpengine:1.0.0 docker/rtpengine
docker build -t $REGISTRY/scoring-worker:1.0.0 scoring-worker
docker build -t $REGISTRY/admin-api:1.0.0 admin-api
docker build -t $REGISTRY/admin-ui:1.0.0 admin-ui

# Push to registry
docker push $REGISTRY/kamailio:1.0.0
docker push $REGISTRY/rtpengine:1.0.0
docker push $REGISTRY/scoring-worker:1.0.0
docker push $REGISTRY/admin-api:1.0.0
docker push $REGISTRY/admin-ui:1.0.0
```

### 2. Prepare Secrets

```bash
# Create namespace
kubectl create namespace routing

# MySQL secrets
kubectl create secret generic routing-switch-mysql \
  --from-literal=root-password=$(openssl rand -base64 32) \
  --from-literal=username=routing \
  --from-literal=password=$(openssl rand -base64 32) \
  --from-literal=database=routing \
  -n routing

# Redis secrets
kubectl create secret generic routing-switch-redis \
  --from-literal=password=$(openssl rand -base64 32) \
  -n routing

# RabbitMQ secrets
kubectl create secret generic routing-switch-rabbitmq \
  --from-literal=username=routing \
  --from-literal=password=$(openssl rand -base64 32) \
  -n routing

# JWT secret
kubectl create secret generic routing-switch-jwt \
  --from-literal=secret=$(openssl rand -base64 64) \
  -n routing

# TLS certificates
kubectl create secret tls routing-switch-tls \
  --cert=/path/to/tls.crt \
  --key=/path/to/tls.key \
  -n routing
```

### 3. Configure Values File

Create `values-production.yaml`:

```yaml
global:
  namespace: routing
  domain: routing.company.com
  storageClass: fast-ssd
  imagePullPolicy: IfNotPresent

kamailio:
  enabled: true
  replicaCount: 3
  image:
    repository: registry.company.com/routing-switch/kamailio
    tag: "1.0.0"
  resources:
    requests:
      cpu: 3000m
      memory: 6Gi
    limits:
      cpu: 4000m
      memory: 8Gi
  service:
    type: LoadBalancer
    loadBalancerIP: 203.0.113.10
    annotations:
      service.beta.kubernetes.io/aws-load-balancer-type: "nlb"

rtpengine:
  enabled: true
  replicaCount: 3
  resources:
    requests:
      cpu: 6000m
      memory: 12Gi
    limits:
      cpu: 8000m
      memory: 16Gi
  service:
    loadBalancerIP: 203.0.113.11

mysql:
  enabled: true
  primary:
    persistence:
      size: 500Gi
      storageClass: fast-ssd
  replica:
    replicaCount: 1
  auth:
    existingSecret: routing-switch-mysql
  backup:
    enabled: true
    schedule: "0 2 * * *"

redis:
  enabled: true
  architecture: replication
  auth:
    existingSecret: routing-switch-redis
  master:
    persistence:
      size: 100Gi

rabbitmq:
  enabled: true
  replicaCount: 3
  auth:
    existingSecret: routing-switch-rabbitmq
  clustering:
    enabled: true

scoringWorker:
  enabled: true
  replicaCount: 2
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 5

prometheus:
  enabled: true
  server:
    retention: 30d
    persistentVolume:
      size: 500Gi

grafana:
  enabled: true
  ingress:
    enabled: true
    hosts:
      - grafana.routing.company.com
    tls:
      - secretName: routing-switch-tls
        hosts:
          - grafana.routing.company.com
```

---

## Deployment Steps

### Step 1: Deploy Helm Chart

```bash
# Add custom Helm repo (if applicable)
helm repo add routing-switch https://charts.company.com/routing-switch
helm repo update

# Install or upgrade
helm upgrade --install routing-switch ./k8s/helm/routing-switch \
  --namespace routing \
  --create-namespace \
  -f values-production.yaml \
  --wait \
  --timeout 15m
```

### Step 2: Verify Deployment

```bash
# Check pod status
kubectl get pods -n routing

# Check services
kubectl get svc -n routing

# Check persistent volumes
kubectl get pvc -n routing

# Check logs
kubectl logs -n routing -l app.kubernetes.io/name=routing-switch -f
```

### Step 3: Initialize Database

```bash
# Database is auto-initialized via init container
# Verify tables exist
kubectl exec -n routing routing-switch-mysql-0 -- \
  mysql -uroot -p$(kubectl get secret routing-switch-mysql -n routing -o jsonpath='{.data.root-password}' | base64 -d) \
  routing -e "SHOW TABLES;"
```

### Step 4: Configure Carriers

```bash
# Port-forward Admin API
kubectl port-forward -n routing svc/routing-switch-admin-api 8000:8000 &

# Add carriers via API
curl -X POST http://localhost:8000/api/v1/carriers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production Carrier A",
    "sip_uri": "sip:outbound.carrier-a.com:5060",
    "priority": 120,
    "enabled": true,
    "region": "US-EAST",
    "cost_per_minute": 0.0110
  }'
```

### Step 5: Configure Vicidial

Update Vicidial to point to Kamailio Load Balancer:

```
Outbound Trunk Configuration:
  Server IP: <KAMAILIO_LOAD_BALANCER_IP>
  Protocol: SIP
  Registration: No (IP auth)
  Codecs: G.711 (PCMU/PCMA)
```

### Step 6: Smoke Test

```bash
# From Vicidial or test environment
# Make 10 test calls
# Verify routing in Grafana
```

---

## Post-Deployment Configuration

### 1. Configure Monitoring Alerts

```bash
# Apply alertmanager config
kubectl apply -f k8s/monitoring/alertmanager-config.yaml -n routing

# Verify alerts
kubectl get prometheusrules -n routing
```

### 2. Set Up Log Aggregation

```bash
# Deploy Fluentd/ELK stack
helm install elasticsearch elastic/elasticsearch -n logging
helm install kibana elastic/kibana -n logging
helm install fluentd fluent/fluentd -n logging
```

### 3. Configure Backup Schedule

```bash
# Verify backup cronjob
kubectl get cronjobs -n routing

# Manually trigger backup
kubectl create job --from=cronjob/routing-switch-mysql-backup manual-backup-$(date +%s) -n routing
```

### 4. Configure Auto-Scaling

```bash
# Install metrics-server (if not present)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Verify HPA
kubectl get hpa -n routing
```

---

## High Availability Configuration

### Multi-Region Deployment (Optional)

For geo-redundancy, deploy to multiple regions:

```
Region 1 (Primary):        Region 2 (Standby):
  - Full stack                - Full stack
  - Active traffic            - Hot standby
  - DNS priority: 1           - DNS priority: 10
```

**DNS Configuration (GeoDNS):**

```
kamailio.routing.company.com:
  - Region 1: 203.0.113.10 (weight: 10, priority: 1)
  - Region 2: 198.51.100.20 (weight: 10, priority: 10)
```

### Database Replication

**MySQL Primary-Replica Setup:**

```yaml
# values-production.yaml
mysql:
  architecture: replication
  primary:
    replicaCount: 1
    persistence:
      size: 500Gi
  replica:
    replicaCount: 2
    persistence:
      size: 500Gi
  replication:
    enabled: true
```

### Redis Cluster Mode

```yaml
redis:
  architecture: cluster
  cluster:
    nodes: 6
    replicas: 1
```

---

## Scaling Guidelines

### Vertical Scaling

When to scale UP resources:

- **Kamailio**: CPU >70% sustained
- **RTPEngine**: Packet loss >1%
- **MySQL**: Query latency >100ms
- **Redis**: Memory >80%

### Horizontal Scaling

When to scale OUT replicas:

- **Kamailio**: Concurrent calls >500 per pod
- **Scoring Worker**: Queue depth >5000
- **Admin API**: Response time >500ms

**Manual scaling:**

```bash
# Scale Kamailio
kubectl scale deployment routing-switch-kamailio --replicas=5 -n routing

# Scale Scoring Worker
kubectl scale deployment routing-switch-scoring-worker --replicas=4 -n routing
```

**Auto-scaling (HPA):**

```yaml
scoringWorker:
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70
    targetMemoryUtilizationPercentage: 80
```

---

## Maintenance Procedures

### Rolling Updates

```bash
# Update image tag
helm upgrade routing-switch ./k8s/helm/routing-switch \
  --namespace routing \
  -f values-production.yaml \
  --set kamailio.image.tag=1.1.0 \
  --wait

# Monitor rollout
kubectl rollout status deployment/routing-switch-kamailio -n routing
```

### Database Migration

```bash
# Backup before migration
kubectl exec -n routing routing-switch-mysql-0 -- \
  mysqldump -uroot -p'PASSWORD' routing | gzip > backup_pre_migration.sql.gz

# Apply migration
kubectl exec -n routing routing-switch-mysql-0 -- \
  mysql -uroot -p'PASSWORD' routing < migration.sql

# Verify
kubectl exec -n routing routing-switch-mysql-0 -- \
  mysql -uroot -p'PASSWORD' routing -e "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1;"
```

### Configuration Changes

```bash
# Update Helm values
vim values-production.yaml

# Apply changes
helm upgrade routing-switch ./k8s/helm/routing-switch \
  --namespace routing \
  -f values-production.yaml \
  --wait

# Verify
kubectl get pods -n routing
```

---

## Disaster Recovery

### Backup Strategy

**Daily Backups:**
- MySQL full dump: 2:00 AM UTC
- Redis snapshot: 3:00 AM UTC
- Config backup: 4:00 AM UTC

**Retention:**
- Daily: 7 days
- Weekly: 4 weeks
- Monthly: 12 months

### Restore Procedure

**1. MySQL Restore:**

```bash
# Copy backup to pod
kubectl cp backup.sql.gz routing/routing-switch-mysql-0:/tmp/

# Restore
kubectl exec -n routing routing-switch-mysql-0 -- \
  bash -c "gunzip < /tmp/backup.sql.gz | mysql -uroot -p'PASSWORD' routing"
```

**2. Redis Restore:**

```bash
# Stop Redis
kubectl scale statefulset routing-switch-redis --replicas=0 -n routing

# Copy dump.rdb to PVC
kubectl cp dump.rdb routing/routing-switch-redis-0:/data/

# Start Redis
kubectl scale statefulset routing-switch-redis --replicas=3 -n routing
```

**3. Full System Restore:**

```bash
# Redeploy from scratch
helm uninstall routing-switch -n routing
helm install routing-switch ./k8s/helm/routing-switch \
  --namespace routing \
  -f values-production.yaml

# Restore data
# (Follow MySQL and Redis restore procedures above)

# Verify
kubectl get pods -n routing
```

---

## Performance Tuning

### Kamailio Tuning

```kamailio
# Increase worker processes (in kamailio.cfg)
children=16

# Increase memory
shm_mem_size=512
pkg_mem_size=16

# TCP tuning
tcp_connection_lifetime=3605
tcp_max_connections=4096
```

### MySQL Tuning

```cnf
[mysqld]
innodb_buffer_pool_size=8G
innodb_buffer_pool_instances=8
innodb_log_file_size=1G
innodb_flush_log_at_trx_commit=2
max_connections=1000
query_cache_size=0
```

### RTPEngine Tuning

```ini
# /etc/rtpengine/rtpengine.conf
max-sessions=10000
num-threads=8
delete-delay=10
```

### Linux Kernel Tuning

```bash
# /etc/sysctl.conf
net.core.rmem_max=134217728
net.core.wmem_max=134217728
net.ipv4.tcp_rmem=4096 87380 67108864
net.ipv4.tcp_wmem=4096 65536 67108864
net.core.netdev_max_backlog=5000
net.ipv4.tcp_max_syn_backlog=8192
```

---

## Monitoring and Alerts

### Key Metrics

**SLA Targets:**

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| ASR | >55% | <45% for 10 min |
| ACD | >45s | <30s for 10 min |
| Fail Rate | <20% | >30% for 5 min |
| Routing Latency | <50ms p95 | >100ms p95 |
| API Latency | <200ms p95 | >500ms p95 |
| System Uptime | 99.9% | <99.5% |

### Grafana Dashboards

Access dashboards at: `https://grafana.routing.company.com`

1. **Carrier Performance** - ASR, ACD, scores by carrier
2. **System Health** - CPU, memory, network by component
3. **Call Volume** - CPS, concurrent calls, trends
4. **RTP Quality** - Packet loss, jitter, MOS scores
5. **SIP Traffic** - Response codes, errors, retries

### Alert Channels

Configure in `values-production.yaml`:

```yaml
prometheus:
  alertmanager:
    config:
      receivers:
        - name: 'slack'
          slack_configs:
            - channel: '#routing-alerts'
              api_url: 'https://hooks.slack.com/services/XXX'
        - name: 'pagerduty'
          pagerduty_configs:
            - service_key: 'YOUR_KEY'
```

---

## Security Hardening

See [Security Checklist](security.md) for detailed security configuration.

**Key security steps:**

1. Enable Network Policies
2. Configure Pod Security Policies
3. Use secrets from Vault
4. Enable audit logging
5. Implement RBAC
6. Configure TLS for all services
7. Enable SRTP for media
8. Set up intrusion detection

---

## Troubleshooting

See [Operational Runbook](runbook.md) for detailed troubleshooting procedures.

**Common issues:**

- **No carriers available**: Check circuit breaker status
- **High latency**: Check database query performance
- **Poor call quality**: Check RTPEngine packet loss
- **Authentication failures**: Verify secrets and certificates

---

## Support and Escalation

| Issue Severity | Contact | Response Time |
|----------------|---------|---------------|
| P0 (Outage) | +1-XXX-XXX-XXXX | <15 min |
| P1 (Degraded) | +1-XXX-XXX-XXXX | <1 hour |
| P2 (Minor) | support@company.com | <4 hours |
| P3 (Question) | support@company.com | <24 hours |

---

**Document Version:** 1.0  
**Last Updated:** 2025-11-25  
**Owner:** Platform Engineering Team
