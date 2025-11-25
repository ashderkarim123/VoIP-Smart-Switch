# Operational Runbook - Vicidial Routing Switch

## Table of Contents

1. [Emergency Procedures](#emergency-procedures)
2. [Carrier Management](#carrier-management)
3. [Troubleshooting](#troubleshooting)
4. [Monitoring & Alerts](#monitoring--alerts)
5. [Maintenance Procedures](#maintenance-procedures)
6. [Rollback Procedures](#rollback-procedures)

## Emergency Procedures

### Disable a Carrier Immediately

**Via Admin UI:**
1. Navigate to http://admin-ui-url
2. Go to "Carriers" tab
3. Click "Disable" on the problematic carrier
4. Verify in Grafana that traffic stops routing to that carrier

**Via API:**
```bash
curl -X POST http://admin-api:8000/api/admin/carriers/{carrier_id}/disable \
  -H "Content-Type: application/json" \
  -d '{"carrier_id": 1, "reason": "Emergency disable - high fail rate"}'
```

**Via Database (if API unavailable):**
```sql
UPDATE carriers SET enabled = 0 WHERE id = {carrier_id};
UPDATE dispatcher SET flags = 0 WHERE carrier_id = {carrier_id};
```

### Enable a Carrier

**Via Admin UI:**
1. Navigate to Admin UI
2. Click "Enable" on the carrier
3. Monitor metrics to ensure carrier is performing

**Via API:**
```bash
curl -X POST http://admin-api:8000/api/admin/carriers/{carrier_id}/enable \
  -H "Content-Type: application/json" \
  -d '{"carrier_id": 1, "reason": "Carrier restored"}'
```

### Emergency Rollback

If the routing switch is causing issues:

1. **Immediate**: Point Vicidial trunks directly to carriers (bypass Kamailio)
2. **Stop services**:
   ```bash
   kubectl scale deployment vicidial-routing-kamailio --replicas=0
   ```
3. **Investigate**: Check logs and metrics
4. **Fix**: Address root cause
5. **Restore**: Gradually restore traffic

## Carrier Management

### Onboarding a New Carrier

1. **Add carrier to database**:
   ```sql
   INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls)
   VALUES ('New Carrier', 'sip:carrier@example.com:5060', 100, 1, 10000);
   
   INSERT INTO dispatcher (setid, destination, flags, priority, description, carrier_id)
   VALUES (1, 'sip:carrier@example.com:5060', 100, 0, 'New Carrier', LAST_INSERT_ID());
   ```

2. **Via Admin UI**:
   - Navigate to Carriers tab
   - Click "Add Carrier"
   - Fill in details
   - Save

3. **Verify**:
   - Check dispatcher table: `SELECT * FROM dispatcher WHERE carrier_id = {id}`
   - Send test call
   - Monitor metrics in Grafana

### Adjusting Carrier Priority

**Via Admin UI:**
1. Edit carrier
2. Adjust priority (0-1000, higher = more preferred)
3. Save changes

**Via Database:**
```sql
UPDATE carriers SET priority = 150 WHERE id = {carrier_id};
```

Note: Priority is one factor in scoring. Actual routing uses computed scores.

### Adjusting Scoring Weights

1. Edit `/app/config/scoring_config.yaml` in scoring-worker container
2. Adjust weights:
   ```yaml
   scoring:
     weights:
       asr: 50      # Increase for ASR-focused routing
       acd: 30      # Increase for ACD-focused routing
       fail: 40     # Increase penalty for failures
       priority: 10 # Increase for priority-based routing
   ```
3. Restart scoring-worker:
   ```bash
   kubectl rollout restart deployment vicidial-routing-scoring-worker
   ```

## Troubleshooting

### High Fail Rate on a Carrier

**Symptoms:**
- Grafana shows fail_rate > 30%
- Alert: "HighFailRate" triggered

**Investigation:**
1. Check carrier metrics: `SELECT * FROM carrier_metrics WHERE carrier_id = {id}`
2. Review call events: `SELECT sip_code, COUNT(*) FROM call_events WHERE carrier_id = {id} GROUP BY sip_code`
3. Check carrier logs/status page
4. Review network connectivity

**Actions:**
1. If temporary: Monitor for 10-15 minutes
2. If persistent: Disable carrier and contact carrier support
3. Check for rate limiting or capacity issues

### Low ASR on a Carrier

**Symptoms:**
- ASR < 20% for extended period
- Alert: "LowASR" triggered

**Investigation:**
1. Check if carrier is answering calls but hanging up quickly
2. Review ACD metrics
3. Check carrier's answer patterns

**Actions:**
1. Review carrier's recent performance
2. Consider adjusting priority or weights
3. Contact carrier if issue persists

### Scoring Worker Not Updating Scores

**Symptoms:**
- Dispatcher flags not changing
- Metrics stale in Grafana

**Investigation:**
1. Check scoring-worker logs:
   ```bash
   kubectl logs -f deployment/vicidial-routing-scoring-worker
   ```
2. Check RabbitMQ queue:
   ```bash
   # Via RabbitMQ management UI or CLI
   rabbitmqctl list_queues
   ```
3. Check Redis connectivity
4. Check MySQL connectivity

**Actions:**
1. Restart scoring-worker if stuck
2. Check for RabbitMQ backlog
3. Verify Redis and MySQL are accessible

### High Routing Latency

**Symptoms:**
- Alert: "HighRoutingLatency" triggered
- Call setup time > 600ms

**Investigation:**
1. Check Kamailio CPU/memory usage
2. Review dispatcher query performance
3. Check network latency to carriers
4. Review Kamailio logs for slow operations

**Actions:**
1. Scale Kamailio if CPU-bound
2. Optimize dispatcher queries
3. Check network path to carriers

### RabbitMQ Backlog

**Symptoms:**
- Alert: "RabbitMQBacklog" triggered
- Queue has > 1000 messages

**Investigation:**
1. Check scoring-worker status
2. Review scoring-worker processing rate
3. Check for errors in scoring-worker logs

**Actions:**
1. Scale scoring-worker if needed
2. Check for processing bottlenecks
3. Consider increasing worker concurrency

## Monitoring & Alerts

### Key Metrics to Monitor

1. **Per-Carrier Metrics** (Grafana Dashboard):
   - ASR (Answer Seizure Ratio)
   - ACD (Average Call Duration)
   - Fail Rate
   - Score
   - Calls per minute

2. **System Metrics**:
   - Kamailio: Calls/sec, INVITE latency, CPU, memory
   - RTPEngine: Active streams, packet loss, jitter
   - Redis: Memory usage, keys count
   - MySQL: Replication lag, connection count
   - RabbitMQ: Queue depth, message rate

3. **Alert Thresholds**:
   - Fail Rate > 30% for 5 minutes
   - ASR < 20% for 10 minutes
   - Routing latency > 100ms for 5 minutes
   - RabbitMQ backlog > 1000 messages
   - Scoring worker down > 1 minute

### Accessing Dashboards

- **Grafana**: http://grafana-url (admin/admin)
- **Prometheus**: http://prometheus-url:9090
- **RabbitMQ Management**: http://rabbitmq-url:15672 (admin/adminpass)

## Maintenance Procedures

### Database Backup

**MySQL Backup:**
```bash
# Full backup
mysqldump -u root -p vicidial_routing > backup_$(date +%Y%m%d).sql

# Restore
mysql -u root -p vicidial_routing < backup_YYYYMMDD.sql
```

**Redis Backup:**
```bash
# Create snapshot
redis-cli BGSAVE

# Copy RDB file
cp /var/lib/redis/dump.rdb /backup/redis_$(date +%Y%m%d).rdb
```

### Scaling Procedures

**Scale Kamailio:**
```bash
kubectl scale deployment vicidial-routing-kamailio --replicas=5
```

**Scale Scoring Worker:**
```bash
kubectl scale deployment vicidial-routing-scoring-worker --replicas=3
```

**Scale RTPEngine:**
```bash
kubectl scale deployment vicidial-routing-rtpengine --replicas=5
```

### Updating Configuration

1. **Kamailio Config**:
   - Edit config in ConfigMap
   - Restart Kamailio pods: `kubectl rollout restart deployment vicidial-routing-kamailio`

2. **Scoring Weights**:
   - Edit ConfigMap: `scoring-config`
   - Restart scoring-worker

3. **Carrier Settings**:
   - Use Admin UI or API
   - Changes take effect immediately

## Rollback Procedures

### Rollback Configuration Changes

1. **Identify last known good configuration**
2. **Restore from backup or Git**
3. **Apply changes**:
   ```bash
   kubectl apply -f config-backup/
   ```
4. **Restart affected services**

### Rollback Code Deployment

1. **Revert to previous image**:
   ```bash
   kubectl set image deployment/vicidial-routing-scoring-worker \
     scoring-worker=vicidial-routing-scoring-worker:previous-tag
   ```
2. **Monitor for stability**
3. **Investigate issues in new version**

### Complete System Rollback

1. **Stop all routing traffic** (point Vicidial to carriers directly)
2. **Scale down services**:
   ```bash
   kubectl scale deployment --all --replicas=0
   ```
3. **Restore database from backup**
4. **Redeploy previous Helm release**:
   ```bash
   helm rollback vicidial-routing 1
   ```
5. **Verify services are healthy**
6. **Gradually restore traffic**

## Billing Protection

### Daily Call Caps

Carriers have `max_daily_calls` limits. The system tracks daily call counts and will:
- Stop routing to carrier when limit reached
- Reset counter at midnight UTC
- Alert when approaching limit (80% threshold)

### Rate Limiting

Per-carrier rate limits can be configured:
- `max_concurrent_calls`: Maximum simultaneous calls
- Rate limit per minute (configurable)

Monitor in Grafana dashboard for approaching limits.

## Contact Information

- **On-Call Engineer**: [Contact Info]
- **Carrier Support**: [Contact Info]
- **Escalation**: [Contact Info]

## Compliance Notes

- **DNC Compliance**: Ensure carriers respect DNC lists
- **Recording Requirements**: Verify recording compliance per region
- **Data Retention**: Call events retained per policy (default: 90 days)
- **Audit Logging**: All admin actions logged in `admin_audit_log` table
