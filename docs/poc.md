## Docker Compose PoC Instructions

### Prerequisites
- Docker Engine ≥ 24 with Compose v2.
- Ports 5060/5061/5062/5063/8080/8081/3000/3100/9090 free.

### Steps
1. Copy `.env.example` → `.env` and adjust secrets.
2. Build & run:
   ```bash
   docker compose up -d --build
   docker compose logs -f kamailio
   ```
3. Seed data auto-runs via MySQL init scripts.
4. Generate calls:
   ```bash
   chmod +x testing/scripts/run_sipp_tests.sh
   ./testing/scripts/run_sipp_tests.sh baseline
   ```
5. Inspect:
   - Admin UI http://localhost:3000 (token `changeme` via `src/api.ts`).
   - Admin API http://localhost:8080/docs
   - Scoring worker metrics http://localhost:8081/metrics
   - Grafana http://localhost:3100 (import dashboards from `observability/grafana`).

### Validation
- `docker exec -it icr-mysql mysql -uicr -picrpass -e "SELECT * FROM carrier_metrics;" icr`
- `redis-cli -h localhost --scan --pattern "calls:*"`
- RabbitMQ UI http://localhost:15672 (user/pass from `.env`).

### Cleanup
```
docker compose down -v
```
