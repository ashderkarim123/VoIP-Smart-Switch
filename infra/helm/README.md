## Helm Skeletons

This folder contains skeleton charts / values for each subsystem. Usage examples:

| Component | Path | Notes |
|-----------|------|-------|
| Kamailio | `kamailio/` | Custom chart with Deployment, Service, PDB, ConfigMap. |
| RTPEngine | `rtpengine/values.yaml` | Deploy as DaemonSet using host networking + sysctl init containers. |
| Redis | `redis/values.yaml` | Overlay for Bitnami `redis-cluster` (3 master, 3 replica). |
| MySQL | `mysql/values.yaml` | Overlay for Bitnami `mysql` with primary/replica + semi-sync. |
| RabbitMQ | `rabbitmq/values.yaml` | Overlay for Bitnami `rabbitmq` using quorum queues. |
| Scoring Worker | `scoring-worker/values.yaml` | Deploy FastAPI worker w/ HPA + config mount. |
| Admin API/UI | `admin-api/values.yaml`, `admin-ui/values.yaml` | Basic Deployments with ingress + RBAC. |
| Observability | `observability/*` | Prometheus/Grafana/EFK overlays. |

Install example:

```bash
helm upgrade --install kamailio ./kamailio -n voice --values kamailio/values.yaml
helm upgrade --install scoring-worker oci://registry/fastapi-chart -f scoring-worker/values.yaml
```
