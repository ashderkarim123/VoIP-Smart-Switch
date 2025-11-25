## Operational Runbook

### Normal Operations
- Monitor Grafana dashboards (`Carrier Comparison`, `Failover Events`, `RTP Health`) for ASR/FCR anomalies.
- Review RabbitMQ backlog; backlog > 5k for >2 min indicates scoring lag.
- Confirm Redis minute buckets are refreshing via `INFO keyspace`.

### Onboard a Carrier
1. Collect SIP URI, transport (UDP/TCP/TLS), codecs, and auth requirements.
2. Insert carrier via Admin UI or `POST /carriers`.
3. Add dispatcher row or reuse auto-generated row; verify `attrs` contains `carrier_id`.
4. Validate with SIPp scenario hitting DID/test number.
5. Set initial priority relative to current mix (higher priority = more traffic).

### Emergency Disable / Enable
- Use Admin UI toggle or `POST /admin/force_disable` with `carrier_id`.
- Verify `dispatcher.flags` set to `0` and Kamailio `ds_list` no longer lists the carrier.
- For re-enable, ensure circuit breaker TTL expired or manually delete `cb:{carrier_id}` in Redis.

### Troubleshooting ASR Drop
1. Check Grafana ASR panel for affected carrier(s).
2. Review call events in MySQL: `SELECT sip_code, COUNT(*) ... GROUP BY`.
3. Capture SIP traces via Kamailio `siptrace` or `ngrep`.
4. If carrier issue confirmed, disable and notify carrier NOC; failover path should auto engage.

### Scoring Worker Lag
1. Inspect worker logs; look for RabbitMQ requeue or DB errors.
2. Scale worker deployment (HPA) or check MySQL/Redis latency.
3. If queue > threshold, temporarily pause Vicidial traffic or enforce static routing.

### Database Replication Lag
- Monitor `SHOW SLAVE STATUS` or exporter metric.
- If lag > 5s, freeze dispatcher updates (`SET GLOBAL read_only=1` on replica) until resolved.

### Rollback Plan
1. Maintain previous Kamailio/RTPEngine container images.
2. For config rollback, keep `kamailio.cfg` versions in Git; `docker compose up` will redeploy.
3. Always backup MySQL before schema changes (`mysqldump icr > backup.sql`).

### Billing Protection
- Each carrier row has `max_daily_calls`. Create scheduled job to compare against `call_events` counts; disable carriers exceeding budget.
- Rate limiting: implement per-carrier concurrency cap via dispatcher subsets (future enhancement).
