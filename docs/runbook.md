# Operational Runbook - Intelligent Call Routing Switch

## Table of Contents

1. [System Overview](#system-overview)
2. [Daily Operations](#daily-operations)
3. [Carrier Management](#carrier-management)
4. [Emergency Procedures](#emergency-procedures)
5. [Troubleshooting](#troubleshooting)
6. [Monitoring & Alerts](#monitoring--alerts)
7. [Maintenance](#maintenance)
8. [Escalation Procedures](#escalation-procedures)

---

## System Overview

### Architecture Components

| Component | Purpose | Port(s) | Critical |
|-----------|---------|---------|----------|
| Kamailio | SIP routing engine | 5060/UDP/TCP | YES |
| RTPEngine | Media proxy | 22222, 30000-30100 | YES |
| MySQL | Configuration & history | 3306 | YES |
| Redis | Fast metrics cache | 6379 | YES |
| RabbitMQ | Event pipeline | 5672, 15672 | YES |
| Scoring Worker | Metric aggregation | 8001 | YES |
| Admin API | Management interface | 8000 | NO |
| Grafana | Monitoring dashboards | 3001 | NO |

### Key Metrics to Monitor

- **ASR (Answer Seizure Ratio)**: Target >50%
- **ACD (Average Call Duration)**: Target >30 seconds
- **Fail Rate**: Alert if >30%
- **Routing Latency**: Target <50ms
- **Concurrent Calls**: Monitor capacity (target: <1000)

---

## Daily Operations

### Morning Checklist (9:00 AM)

1. **Check system health**
   ```bash
   cd /opt/routing-switch
   docker-compose ps
   ```

2. **Review overnight metrics**
   - Open Grafana: http://grafana.company.com
   - Check "Carrier Performance" dashboard
   - Look for ASR drops or fail rate spikes

3. **Check carrier status**
   ```bash
   curl http://localhost:8000/api/v1/carriers | jq
   ```

4. **Review alerts**
   - Check email/Slack for overnight alerts
   - Check Prometheus alerts: http://prometheus.company.com/alerts

5. **Check queue health**
   ```bash
   curl -u routing:routingpass123 http://localhost:15672/api/queues
   ```

### Midday Check (2:00 PM)

1. Review peak hour performance (11 AM - 1 PM)
2. Check circuit breaker status
3. Review any carrier degradation

### End of Day (6:00 PM)

1. Generate daily report
2. Archive logs older than 7 days
3. Check tomorrow's scheduled maintenance

---

## Carrier Management

### Add a New Carrier

1. **Gather information:**
   - Carrier name
   - SIP URI (e.g., `sip:outbound.carrier.com:5060`)
   - Priority (default: 100)
   - Expected cost per minute
   - Region/POP

2. **Add via Admin API:**
   ```bash
   curl -X POST http://localhost:8000/api/v1/carriers \
     -H "Content-Type: application/json" \
     -d '{
       "name": "Carrier XYZ",
       "sip_uri": "sip:outbound.carrier-xyz.com:5060",
       "priority": 100,
       "enabled": true,
       "region": "US-EAST"
     }'
   ```

3. **Verify:**
   ```bash
   # Check carrier was added
   curl http://localhost:8000/api/v1/carriers | jq '.[] | select(.name=="Carrier XYZ")'
   
   # Check dispatcher entry
   docker-compose exec mysql mysql -uroot -prootpass123 routing \
     -e "SELECT * FROM dispatcher WHERE description='Carrier XYZ'"
   ```

4. **Monitor initial performance:**
   - Watch Grafana for 30 minutes
   - Check scoring updates every 1-2 minutes
   - Verify calls are routing to new carrier

### Disable a Carrier

**When to disable:**
- High fail rate (>40%)
- Carrier maintenance window
- Quality issues reported
- Billing dispute

**Procedure:**

1. **Emergency disable (immediate):**
   ```bash
   curl -X POST http://localhost:8000/api/v1/carriers/3/disable
   ```

2. **Verify:**
   ```bash
   # Check carrier is disabled
   curl http://localhost:8000/api/v1/carriers/3 | jq '.enabled'
   
   # Verify dispatcher flags set to 0
   docker-compose exec mysql mysql -uroot -prootpass123 routing \
     -e "SELECT destination, flags FROM dispatcher WHERE attrs LIKE '%carrier_id=3%'"
   ```

3. **Notify stakeholders:**
   - Update #routing-ops Slack channel
   - Email operations@company.com
   - Log in incident tracker

4. **Contact carrier support:**
   - Open ticket with carrier
   - Document issue details
   - Attach metrics/logs

### Re-enable a Carrier

**Prerequisites:**
- Issue resolved
- Carrier confirms service restored
- Test calls successful

**Procedure:**

1. **Enable carrier:**
   ```bash
   curl -X POST http://localhost:8000/api/v1/carriers/3/enable
   ```

2. **Monitor closely:**
   - Watch first 50-100 calls
   - Check ASR and fail rate
   - Review call quality reports

3. **Gradual ramp-up:**
   - If using weighted routing, increase priority gradually
   - Monitor for 2-4 hours before full weight

### Adjust Carrier Priority

**Use cases:**
- Cost optimization
- Quality preference
- Load balancing
- Testing new carrier

**Procedure:**

```bash
curl -X PUT http://localhost:8000/api/v1/carriers/3 \
  -H "Content-Type: application/json" \
  -d '{"priority": 120}'
```

**Priority guidelines:**
- 200: Premium/preferred carrier
- 100-150: Standard carriers
- 50-99: Backup/cost-optimized
- 0-49: Test/low-priority

---

## Emergency Procedures

### All Carriers Down

**Symptoms:**
- All calls failing
- 503 errors in Kamailio logs
- No carriers showing in dispatcher

**Immediate actions:**

1. **Check system status:**
   ```bash
   docker-compose ps
   curl http://localhost:8000/api/v1/carriers
   ```

2. **Check network connectivity:**
   ```bash
   docker-compose exec kamailio ping carrier1.example.com
   ```

3. **Review circuit breaker status:**
   ```bash
   curl http://localhost:8001/metrics/carriers | jq '.[] | select(.circuit_breaker_state != "closed")'
   ```

4. **Force re-enable carriers (if circuit breaker opened incorrectly):**
   ```bash
   # Reset circuit breaker state in database
   docker-compose exec mysql mysql -uroot -prootpass123 routing \
     -e "UPDATE carrier_metrics SET circuit_breaker_state='closed', consecutive_failures=0"
   
   # Reload dispatcher
   docker-compose exec kamailio kamctl dispatcher reload
   ```

5. **Emergency fallback:**
   - If issue persists, manually set high dispatcher flags:
   ```bash
   docker-compose exec mysql mysql -uroot -prootpass123 routing \
     -e "UPDATE dispatcher SET flags=100 WHERE setid=1"
   ```

### Scoring Worker Down

**Symptoms:**
- Scores not updating
- Dispatcher flags static
- RabbitMQ queue backing up

**Immediate actions:**

1. **Check worker status:**
   ```bash
   docker-compose logs scoring-worker | tail -50
   docker-compose ps scoring-worker
   ```

2. **Restart worker:**
   ```bash
   docker-compose restart scoring-worker
   ```

3. **Check for errors:**
   ```bash
   docker-compose logs -f scoring-worker
   ```

4. **Verify recovery:**
   ```bash
   curl http://localhost:8001/health
   curl http://localhost:8001/metrics/carriers
   ```

### Database Replication Lag

**Symptoms:**
- Metrics delayed
- Read queries slow
- Replication alerts

**Immediate actions:**

1. **Check replication status:**
   ```sql
   SHOW SLAVE STATUS\G
   ```

2. **Measure lag:**
   ```sql
   SELECT TIMESTAMPDIFF(SECOND, MAX(created_at), NOW()) as lag_seconds 
   FROM call_events;
   ```

3. **If lag >60 seconds:**
   - Stop making dispatcher updates temporarily
   - Alert DBA team
   - Monitor only (don't write)

### High Packet Loss (RTPEngine)

**Symptoms:**
- Poor call quality reports
- High jitter/packet loss in Grafana
- Customer complaints

**Immediate actions:**

1. **Check RTPEngine status:**
   ```bash
   docker-compose exec rtpengine rtpengine-ctl list
   ```

2. **Check network interface:**
   ```bash
   docker-compose exec rtpengine ip link show
   docker-compose exec rtpengine ifconfig eth0
   ```

3. **Check for interface errors:**
   ```bash
   docker-compose exec rtpengine netstat -i
   ```

4. **Temporarily reduce load:**
   - Reduce concurrent calls
   - Disable problematic carriers
   - Shift traffic to backup RTPEngine node

5. **Contact network team:**
   - Escalate to network operations
   - Provide metrics and logs

---

## Troubleshooting

### Carrier Not Receiving Calls

**Diagnostic steps:**

1. **Check carrier enabled:**
   ```bash
   curl http://localhost:8000/api/v1/carriers/3 | jq '.enabled'
   ```

2. **Check dispatcher flags:**
   ```bash
   docker-compose exec mysql mysql -uroot -prootpass123 routing \
     -e "SELECT destination, flags, attrs FROM dispatcher WHERE attrs LIKE '%carrier_id=3%'"
   ```

3. **Check carrier score:**
   ```bash
   curl http://localhost:8001/metrics/carriers/3 | jq '.current_metrics.score'
   ```

4. **Check circuit breaker:**
   ```bash
   curl http://localhost:8001/metrics/carriers/3 | jq '.current_metrics.circuit_breaker_state'
   ```

5. **Review recent call history:**
   ```sql
   SELECT COUNT(*), sip_code, sip_reason 
   FROM call_events 
   WHERE carrier_id=3 AND start_ts >= NOW() - INTERVAL 1 HOUR
   GROUP BY sip_code, sip_reason;
   ```

### High Fail Rate Investigation

1. **Identify affected carrier(s):**
   ```bash
   curl http://localhost:8000/api/v1/stats/carriers | jq '.[] | select(.fail_rate > 0.30)'
   ```

2. **Review SIP error codes:**
   ```sql
   SELECT sip_code, COUNT(*) as count 
   FROM call_events 
   WHERE carrier_id=3 
     AND answered=0 
     AND start_ts >= NOW() - INTERVAL 1 HOUR
   GROUP BY sip_code 
   ORDER BY count DESC;
   ```

3. **Check for patterns:**
   - Specific time of day?
   - Specific destination numbers?
   - Network issues?

4. **Review Kamailio logs:**
   ```bash
   docker-compose logs kamailio | grep "ERROR\|WARN" | tail -100
   ```

### Slow Routing Decisions

**Target: <50ms P95**

1. **Check current latency:**
   - View Grafana "Routing Decision Latency" panel
   - Look for P95/P99 metrics

2. **Check database query performance:**
   ```sql
   SHOW PROCESSLIST;
   SELECT * FROM information_schema.INNODB_TRX;
   ```

3. **Check for table locks:**
   ```sql
   SHOW OPEN TABLES WHERE In_use > 0;
   ```

4. **Review Kamailio children:**
   ```bash
   docker-compose exec kamailio kamctl moni
   ```

5. **Check Redis performance:**
   ```bash
   docker-compose exec redis redis-cli --latency
   docker-compose exec redis redis-cli slowlog get 10
   ```

---

## Monitoring & Alerts

### Alert Response Matrix

| Alert | Severity | Response Time | Action |
|-------|----------|---------------|--------|
| ASR Drop >20% | Warning | 15 min | Investigate carrier |
| Fail Rate >30% | Critical | 5 min | Disable carrier if persists |
| Circuit Breaker Open | Warning | 10 min | Check carrier status |
| No Carriers Available | Critical | Immediate | Emergency procedure |
| Worker Down | Critical | 5 min | Restart service |
| Database Lag >60s | Warning | 15 min | Alert DBA |
| High Packet Loss | Critical | 10 min | Check network/RTPEngine |

### Grafana Dashboards

**Primary dashboards:**

1. **Carrier Performance** (main dashboard)
   - Carrier scores
   - ASR/ACD by carrier
   - Fail rates
   - Circuit breaker status

2. **System Health**
   - Service uptime
   - CPU/Memory/Disk
   - Network throughput
   - API latency

3. **Live Calls**
   - Concurrent calls
   - Call rate (CPS)
   - Active carriers
   - Routing decisions/sec

### Log Locations

| Service | Log Location | Retention |
|---------|--------------|-----------|
| Kamailio | `/var/log/kamailio/kamailio.log` | 7 days |
| Scoring Worker | stdout (Docker logs) | 7 days |
| Admin API | stdout (Docker logs) | 7 days |
| MySQL | `/var/log/mysql/error.log` | 30 days |
| RabbitMQ | `/var/log/rabbitmq/` | 7 days |

---

## Maintenance

### Weekly Tasks

**Monday:**
- Review previous week's metrics
- Check for trending issues
- Update carrier performance report

**Wednesday:**
- Review database size and growth
- Check for slow queries
- Archive old call events (>30 days)

**Friday:**
- Weekly system health check
- Review upcoming maintenance windows
- Backup configuration

### Monthly Tasks

**First week:**
- Review and update runbook
- Test emergency procedures
- Update contact lists

**Second week:**
- Review carrier contracts and costs
- Analyze routing efficiency
- Capacity planning review

**Third week:**
- Security patch review
- Update dependencies
- Disaster recovery drill

**Fourth week:**
- Month-end reporting
- Archive old logs
- Performance review

### Database Maintenance

**Archive old call events:**

```bash
# Archive events older than 30 days
docker-compose exec mysql mysql -uroot -prootpass123 routing <<EOF
CREATE TABLE IF NOT EXISTS call_events_archive LIKE call_events;
INSERT INTO call_events_archive 
SELECT * FROM call_events 
WHERE start_ts < DATE_SUB(NOW(), INTERVAL 30 DAY);
DELETE FROM call_events 
WHERE start_ts < DATE_SUB(NOW(), INTERVAL 30 DAY);
OPTIMIZE TABLE call_events;
EOF
```

**Database backup:**

```bash
# Daily backup
docker-compose exec mysql mysqldump -uroot -prootpass123 routing | gzip > backup/routing_$(date +%Y%m%d).sql.gz

# Weekly full backup (including archive)
docker-compose exec mysql mysqldump -uroot -prootpass123 --all-databases | gzip > backup/full_$(date +%Y%m%d).sql.gz
```

---

## Escalation Procedures

### Level 1 - Operations Team
- Daily monitoring
- Basic troubleshooting
- Carrier enable/disable
- Log review

**Escalate to Level 2 if:**
- Issue not resolved in 30 minutes
- Multiple carriers affected
- System-wide degradation
- Database issues

### Level 2 - Senior Operations / Engineering
- Complex troubleshooting
- System configuration changes
- Performance optimization
- Code fixes (hot patches)

**Escalate to Level 3 if:**
- Code bugs requiring development
- Architecture changes needed
- Multi-system issues
- Security incidents

### Level 3 - Engineering / DevOps
- Code changes and deployment
- Infrastructure changes
- Major incidents
- Architecture decisions

### Emergency Contacts

| Role | Name | Phone | Email | Slack |
|------|------|-------|-------|-------|
| On-Call Ops | Rotation | +1-XXX-XXX-XXXX | oncall-ops@ | @oncall-ops |
| Senior Engineer | TBD | +1-XXX-XXX-XXXX | senior-eng@ | @senior-eng |
| DBA | TBD | +1-XXX-XXX-XXXX | dba@ | @dba-team |
| Network Team | TBD | +1-XXX-XXX-XXXX | network@ | @network-ops |
| Security | TBD | +1-XXX-XXX-XXXX | security@ | @security-team |

### Carrier Support Contacts

| Carrier | Support Number | Email | Portal |
|---------|---------------|-------|--------|
| Carrier A | +1-XXX-XXX-XXXX | support@carrier-a.com | https://portal.carrier-a.com |
| Carrier B | +1-XXX-XXX-XXXX | support@carrier-b.com | https://portal.carrier-b.com |
| Carrier C | +1-XXX-XXX-XXXX | support@carrier-c.com | https://portal.carrier-c.com |

---

## Quick Reference

### Useful Commands

```bash
# Check system status
docker-compose ps

# View logs
docker-compose logs -f [service]

# Restart service
docker-compose restart [service]

# Check carrier status
curl http://localhost:8000/api/v1/carriers

# Check metrics
curl http://localhost:8001/metrics/carriers

# Reload Kamailio dispatcher
docker-compose exec kamailio kamctl dispatcher reload

# Check Kamailio status
docker-compose exec kamailio kamctl moni

# MySQL query
docker-compose exec mysql mysql -uroot -prootpass123 routing -e "QUERY"

# Redis check
docker-compose exec redis redis-cli ping

# RabbitMQ queues
curl -u routing:routingpass123 http://localhost:15672/api/queues
```

### Important File Locations

- Docker Compose: `/opt/routing-switch/docker-compose.yml`
- Kamailio Config: `/opt/routing-switch/docker/kamailio/kamailio.cfg`
- Scoring Config: `/opt/routing-switch/config/scoring.yaml`
- Grafana Dashboards: `/opt/routing-switch/docker/grafana/dashboards/`
- Backup Location: `/backup/routing-switch/`

---

**Document Version:** 1.0  
**Last Updated:** 2025-11-25  
**Next Review:** 2025-12-25  
**Owner:** Operations Team
