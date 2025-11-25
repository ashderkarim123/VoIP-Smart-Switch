# Docker Compose PoC Playbook

This guide explains how to bring up the local PoC stack and validate the end-to-end loop (Vicidial simulator → Kamailio → mock carriers → RabbitMQ → Scoring Worker → Dispatcher updates → Admin UI).

## Prerequisites
- Docker Desktop / Engine 24+
- Docker Compose v2
- `sipp` CLI (optional if you want to launch additional traffic from the host)

## 1. Boot the stack
```bash
cd /path/to/repo
cp services/scoring-worker/config.yaml.example services/scoring-worker/config.yaml  # only if you customize
export ICRS_KAMAILIO_EVENT_TOKEN=kamailio-secret
export ADMIN_API_JWT_SECRET=supersecretjwt
export VITE_ADMIN_API_URL=http://localhost:8081

docker compose up --build
```
Components:
- `kamailio`: SIP ingress / SBC layer
- `rtpengine`: media proxy (light config)
- `mysql`, `redis`, `rabbitmq`: data plane stores
- `scoring-worker`: FastAPI worker + background consumer
- `admin-api`: RBAC control plane
- `admin-ui`: React UI served via nginx
- `mock-carrier-a/b`: SIPp responders (A answers, B sends 503s)

## 2. Seed / inspect data
Default credentials load from `docker/mysql/init.sql`. Use the mysql CLI to inspect dispatcher entries:
```bash
docker compose exec mysql mysql -uicrs_app -picrs_app_pw icrs -e "SELECT * FROM dispatcher;"
```

## 3. Simulate outbound traffic (Vicidial side)
Launch SIPp against Kamailio with 20 concurrent calls:
```bash
sipp kamailio:5060 -sf scripts/sipp/vicidial-uac.xml -inf scripts/sipp/dests.csv -l 50 -r 10 -rp 1000 -m 200
```
- `scripts/sipp/dests.csv` is a simple CSV file containing destination numbers (create on the fly or use `0000000000`).
- Carrier A (`mock-carrier-a`) will accept calls (ASR ~60%).
- Carrier B (`mock-carrier-b`) uses `carrier-error.xml` to return `503` for every INVITE; Kamailio failsover once per call.

## 4. Verify scoring loop
1. Visit `http://localhost:4173` and log in with `admin / ChangeMe!`. You should see CarrierAlpha enabled with higher score than CarrierBravo.
2. Fetch live metrics via the Admin API:
   ```bash
   curl -H "Authorization: Bearer <token>" http://localhost:8081/metrics/carriers | jq
   ```
3. Hit the scoring worker control plane (requires `X-Admin-Key: local-admin`):
   ```bash
   curl -H "X-Admin-Key: local-admin" http://localhost:8080/metrics/carriers | jq
   ```
4. Check dispatcher flags changing (higher score = higher `flags`):
   ```bash
   docker compose exec mysql mysql -uicrs_app -picrs_app_pw icrs -e "SELECT destination, flags FROM dispatcher;"
   ```
5. Inspect Redis buckets (minute-level stats):
   ```bash
   docker compose exec redis redis-cli KEYS 'calls:*'
   ```
6. Review scoring worker Prometheus metrics at `http://localhost:8080/metrics`.

## 5. Validate failover
Watch Kamailio logs while SIPp runs:
```bash
docker compose logs -f kamailio | grep Failover
```
You should see `Failover for <Call-ID>` whenever CarrierBravo rejects.

## 6. Healthchecks
- `scoring-worker`: `curl http://localhost:8080/health/readiness`
- `admin-api`: `curl http://localhost:8081/docs`
- RabbitMQ UI: `http://localhost:15672` (`guest/guest`). Queue `icrs.call-events` should show messages in/out.

## 7. Tear down
```bash
docker compose down -v
```
This removes containers, volumes, and seeded data.

## Troubleshooting
- **Kamailio fails to start**: ensure ports 5060/udp/tcp free and MySQL reachable. Run `docker compose logs kamailio` for module errors.
- **Scoring worker cannot connect to RabbitMQ**: wait for Rabbit to report healthy or adjust `ICRS_RABBITMQ_URL`.
- **Admin login fails**: credentials hashed in `docker/mysql/init.sql`. Default password is `ChangeMe!`. Change via SQL `UPDATE admin_users SET password_hash=...`.
- **SIPp not installed**: use `docker compose run --rm drachtio/sipp ...` with scenarios from `scripts/sipp`.
