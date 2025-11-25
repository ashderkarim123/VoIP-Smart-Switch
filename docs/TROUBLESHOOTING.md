# Troubleshooting Guide

## Common Issues and Solutions

### Issue: Kamailio not routing calls

**Symptoms:**
- Calls not reaching carriers
- 503 Service Unavailable errors

**Diagnosis:**
```bash
# Check Kamailio logs
docker-compose logs kamailio

# Check dispatcher table
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing -e "SELECT * FROM dispatcher;"

# Check Kamailio status
docker-compose exec kamailio kamcmd dispatcher.list
```

**Solutions:**
1. Verify dispatcher destinations are correct
2. Check carrier SIP URIs are reachable
3. Verify dispatcher flags are set (should be > 0)
4. Check network connectivity to carriers

### Issue: Scoring worker not updating scores

**Symptoms:**
- Dispatcher flags not changing
- Metrics stale in Grafana

**Diagnosis:**
```bash
# Check scoring worker logs
docker-compose logs scoring-worker

# Check RabbitMQ queue
docker-compose exec rabbitmq rabbitmqctl list_queues

# Check Redis connectivity
docker-compose exec redis redis-cli ping
```

**Solutions:**
1. Restart scoring worker: `docker-compose restart scoring-worker`
2. Check RabbitMQ for message backlog
3. Verify Redis is accessible
4. Check MySQL connection

### Issue: Events not being published to RabbitMQ

**Symptoms:**
- No events in RabbitMQ queue
- Call events not appearing in metrics

**Diagnosis:**
```bash
# Check Kamailio logs for exec errors
docker-compose logs kamailio | grep publish_event

# Test Python script manually
docker-compose exec kamailio python3 /usr/local/bin/publish_event.py '{"test":"data"}'
```

**Solutions:**
1. Verify RabbitMQ is running: `docker-compose ps rabbitmq`
2. Check network connectivity between Kamailio and RabbitMQ
3. Verify Python pika module is installed
4. Check RabbitMQ credentials

### Issue: Admin UI not loading

**Symptoms:**
- Blank page or connection errors
- API calls failing

**Diagnosis:**
```bash
# Check admin-ui logs
docker-compose logs admin-ui

# Check admin-api logs
docker-compose logs admin-api

# Test API directly
curl http://localhost:8000/health
```

**Solutions:**
1. Verify admin-api is running: `docker-compose ps admin-api`
2. Check API_URL environment variable
3. Verify CORS settings in admin-api
4. Check browser console for errors

### Issue: High memory usage

**Symptoms:**
- Containers being killed
- OOM errors in logs

**Diagnosis:**
```bash
# Check memory usage
docker stats

# Check Redis memory
docker-compose exec redis redis-cli INFO memory
```

**Solutions:**
1. Increase container memory limits in docker-compose.yml
2. Reduce Redis retention period
3. Optimize Kamailio worker processes
4. Scale services horizontally

### Issue: Database connection errors

**Symptoms:**
- "Can't connect to MySQL server" errors
- Services failing to start

**Diagnosis:**
```bash
# Check MySQL status
docker-compose ps mysql

# Test MySQL connection
docker-compose exec mysql mysql -uroot -prootpass -e "SELECT 1"

# Check MySQL logs
docker-compose logs mysql
```

**Solutions:**
1. Wait for MySQL to fully initialize (may take 30-60 seconds)
2. Verify database credentials
3. Check MySQL is accessible from other containers
4. Verify database exists: `SHOW DATABASES;`

### Issue: Redis connection errors

**Symptoms:**
- "Connection refused" errors
- Metrics not updating

**Diagnosis:**
```bash
# Check Redis status
docker-compose ps redis

# Test Redis connection
docker-compose exec redis redis-cli ping

# Check Redis logs
docker-compose logs redis
```

**Solutions:**
1. Restart Redis: `docker-compose restart redis`
2. Check Redis memory limits
3. Verify Redis is accessible from scoring-worker
4. Clear Redis if corrupted: `docker-compose exec redis redis-cli FLUSHALL`

### Issue: RTPEngine not handling media

**Symptoms:**
- No audio on calls
- RTP packets not flowing

**Diagnosis:**
```bash
# Check RTPEngine status
docker-compose logs rtpengine

# Check RTPEngine control
docker-compose exec rtpengine rtpengine-ctl list
```

**Solutions:**
1. Verify RTPEngine is running
2. Check UDP ports 10000-20000 are open
3. Verify NAT traversal settings
4. Check network connectivity

### Issue: Grafana dashboards empty

**Symptoms:**
- No data in Grafana panels
- Metrics not appearing

**Diagnosis:**
```bash
# Check Prometheus targets
curl http://localhost:9090/api/v1/targets

# Check Prometheus metrics
curl http://localhost:9090/api/v1/query?query=up
```

**Solutions:**
1. Verify Prometheus is scraping targets
2. Check Prometheus configuration
3. Verify exporters are running
4. Check time range in Grafana

### Issue: Load test failures

**Symptoms:**
- High error rate during load tests
- Calls failing

**Diagnosis:**
```bash
# Check resource usage
docker stats

# Check Kamailio performance
docker-compose exec kamailio kamcmd stats

# Check system resources
top
```

**Solutions:**
1. Increase container resources
2. Scale services horizontally
3. Optimize Kamailio configuration
4. Check network bandwidth

## Debugging Tips

### Enable Debug Logging

**Kamailio:**
```bash
# Edit kamailio.cfg
debug=4  # Increase from 3 to 4

# Restart
docker-compose restart kamailio
```

**Scoring Worker:**
```python
# Edit main.py
logging.basicConfig(level=logging.DEBUG)
```

### Network Debugging

```bash
# Test connectivity between containers
docker-compose exec kamailio ping mysql
docker-compose exec scoring-worker ping redis

# Check DNS resolution
docker-compose exec kamailio nslookup rabbitmq
```

### Database Debugging

```bash
# Enable MySQL slow query log
docker-compose exec mysql mysql -uroot -prootpass -e "SET GLOBAL slow_query_log = 'ON';"

# Check table sizes
docker-compose exec mysql mysql -uroot -prootpass vicidial_routing -e "SELECT table_name, ROUND(((data_length + index_length) / 1024 / 1024), 2) AS 'Size (MB)' FROM information_schema.TABLES WHERE table_schema = 'vicidial_routing';"
```

### Performance Profiling

```bash
# Kamailio statistics
docker-compose exec kamailio kamcmd stats

# Redis statistics
docker-compose exec redis redis-cli INFO stats

# MySQL process list
docker-compose exec mysql mysql -uroot -prootpass -e "SHOW PROCESSLIST;"
```

## Getting Help

1. Check logs: `docker-compose logs [service-name]`
2. Review documentation: [RUNBOOK.md](RUNBOOK.md)
3. Check GitHub issues
4. Contact support team

## Useful Commands

```bash
# View all logs
docker-compose logs -f

# Restart a service
docker-compose restart [service-name]

# Rebuild a service
docker-compose build [service-name]
docker-compose up -d [service-name]

# Execute command in container
docker-compose exec [service-name] [command]

# Check service health
curl http://localhost:8000/health
curl http://localhost:8001/health

# View metrics
curl http://localhost:8000/api/metrics/carriers | jq
```
