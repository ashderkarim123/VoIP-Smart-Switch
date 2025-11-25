## Production Deployment Plan (Kubernetes/Helm)

### Phase 0 – Prep
- Provision k8s cluster (3 control plane, 6 worker nodes w/ 8 vCPU/32 GB).
- Install Vault/CSI, cert-manager, Prometheus stack.
- Reserve Anycast/BGP VIP for Kamailio SIP ingress; configure MetalLB or cloud LB with UDP support.

### Phase 1 – Data Plane
1. Deploy MySQL primary/replica via `infra/helm/mysql` (enable semi-sync).
2. Deploy Redis cluster (`redis-ha`) sized for 3 shards.
3. Deploy RabbitMQ quorum cluster (3 nodes) via Helm; configure persistent volumes.

### Phase 2 – Signaling & Media
1. Roll out Kamailio chart:
   - 3 replicas, PodDisruptionBudget (minAvailable=2), HPA 3–6.
   - Mount config via ConfigMap/Secret (TLS certs from cert-manager).
   - Liveness probe: `/bin/kamcmd core.ps`.
2. Deploy RTPEngine DaemonSet (host networking, `NET_ADMIN`). Pin CPU sets and apply sysctl via DaemonSet init.

### Phase 3 – Control Plane
1. Deploy scoring worker (Deployment, 2 replicas) with HPA (CPU 60%, Rabbit lag custom metric).
2. Deploy Admin API + UI; front with HTTPS Ingress (basic auth or OIDC).
3. Seed MySQL using `docker/mysql/init` schema or run migrations job.

### Phase 4 – Observability
1. Apply Prometheus scrape configs + Alertmanager rules (`monitoring/alert-rules.yml`).
2. Import Grafana dashboards under `observability/grafana`.
3. Enable EFK stack (Filebeat/FluentBit -> Elastic/OpenSearch) for SIP logs.

### Cutover Steps
1. Point single Vicidial campaign to Kamailio LB. Monitor ASR/failover for 30 min.
2. Gradually migrate remaining dialers (25% increments) while watching CPU (<60%) and mem (<70%).
3. Validate failover by forcing SIP 503 from one carrier (SIPp scenario).
4. Enable alert webhooks to NOC and configure PagerDuty routing.

### Rollback
- Maintain previous SBC/trunk route; revert Vicidial trunk to old carrier if critical bug.
- Keep Helm release history; `helm rollback kamailio <rev>` to revert config.
- Backups: nightly MySQL dump, hourly Redis snapshot for disaster recovery.
