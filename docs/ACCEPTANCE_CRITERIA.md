# Acceptance Criteria - Vicidial Routing Switch

## Overview

This document outlines the acceptance criteria that must be met before the system can be considered production-ready.

## Test Environment Setup

- [ ] Docker Compose PoC runs successfully
- [ ] All services are healthy and accessible
- [ ] Database initialized with sample data
- [ ] Monitoring dashboards accessible
- [ ] Test carriers configured

## Functional Requirements

### 1. Call Routing

- [ ] **Requirement**: System accepts INVITE from Vicidial and routes to selected carrier
- [ ] **Test**: Send INVITE to Kamailio, verify routing to carrier
- [ ] **Pass Criteria**: Call successfully routed, carrier receives INVITE

- [ ] **Requirement**: Routing decision latency < 50ms
- [ ] **Test**: Measure time from INVITE receipt to carrier selection
- [ ] **Pass Criteria**: Average latency < 50ms (p95 < 100ms)

- [ ] **Requirement**: Per-call failover on unrecoverable SIP errors
- [ ] **Test**: Simulate 503 error from carrier, verify retry to next carrier
- [ ] **Pass Criteria**: Failover occurs within 200ms, max 2 retries

### 2. Carrier Selection

- [ ] **Requirement**: System selects carrier based on highest score
- [ ] **Test**: Configure carriers with different scores, verify routing distribution
- [ ] **Pass Criteria**: Higher-scored carriers receive more calls

- [ ] **Requirement**: Dispatcher flags updated based on scores
- [ ] **Test**: Change carrier metrics, verify flags update within 60s
- [ ] **Pass Criteria**: Flags update within 60 seconds of metric changes

- [ ] **Requirement**: Support multiple carriers (add/remove/update)
- [ ] **Test**: Add carrier via Admin UI, verify routing includes new carrier
- [ ] **Pass Criteria**: New carrier appears in dispatcher, receives calls

### 3. Metrics Collection

- [ ] **Requirement**: Minute-level metrics stored in Redis
- [ ] **Test**: Send calls, verify Redis buckets updated
- [ ] **Pass Criteria**: Buckets contain correct counts (calls, answered, duration, errors)

- [ ] **Requirement**: Metrics persisted to MySQL
- [ ] **Test**: Verify call_events and carrier_metrics tables updated
- [ ] **Pass Criteria**: All call events stored, metrics aggregated correctly

- [ ] **Requirement**: Score computation uses configurable weights
- [ ] **Test**: Adjust weights, verify score changes
- [ ] **Pass Criteria**: Scores reflect weight changes, routing adjusts accordingly

### 4. Scoring Algorithm

- [ ] **Requirement**: Score computed from ASR, ACD, fail rate, priority
- [ ] **Test**: Set known metrics, verify computed score matches formula
- [ ] **Pass Criteria**: Score matches expected value within 0.1

- [ ] **Requirement**: Smoothing applied if enabled
- [ ] **Test**: Enable smoothing, verify score changes gradually
- [ ] **Pass Criteria**: Score changes smoothly, no sudden jumps

- [ ] **Requirement**: Circuit breaker triggers on high fail rate
- [ ] **Test**: Simulate 30% fail rate, verify carrier penalized/disabled
- [ ] **Pass Criteria**: Carrier score drops or carrier disabled within 5 minutes

### 5. Admin Interface

- [ ] **Requirement**: Admin UI displays carriers and metrics
- [ ] **Test**: Access Admin UI, verify carrier list and metrics visible
- [ ] **Pass Criteria**: UI loads, data displays correctly

- [ ] **Requirement**: Enable/disable carriers via UI
- [ ] **Test**: Toggle carrier enabled status, verify routing changes
- [ ] **Pass Criteria**: Disabled carriers stop receiving calls

- [ ] **Requirement**: Admin API provides CRUD operations
- [ ] **Test**: Create, read, update, delete carriers via API
- [ ] **Pass Criteria**: All operations succeed, changes persist

### 6. Observability

- [ ] **Requirement**: Grafana dashboards display metrics
- [ ] **Test**: Access Grafana, verify dashboards load with data
- [ ] **Pass Criteria**: Dashboards display ASR, ACD, fail rate, scores

- [ ] **Requirement**: Prometheus collects metrics
- [ ] **Test**: Query Prometheus for carrier metrics
- [ ] **Pass Criteria**: Metrics available in Prometheus

- [ ] **Requirement**: Alerts trigger on thresholds
- [ ] **Test**: Simulate alert conditions, verify alerts fire
- [ ] **Pass Criteria**: Alerts fire within configured timeframes

## Non-Functional Requirements

### 1. Performance

- [ ] **Requirement**: Support 1,000 concurrent outbound SIP legs
- [ ] **Test**: Run load test with 1,000 concurrent calls
- [ ] **Pass Criteria**: System handles load, CPU < 70%, no critical failures

- [ ] **Requirement**: Call setup time < 600ms (where carrier allows)
- [ ] **Test**: Measure time from INVITE to 200 OK
- [ ] **Pass Criteria**: Average setup time < 600ms (p95 < 1000ms)

- [ ] **Requirement**: Score update frequency every 15-60s
- [ ] **Test**: Monitor score update interval
- [ ] **Pass Criteria**: Scores update within configured interval

### 2. Availability

- [ ] **Requirement**: N+1 redundancy for critical services
- [ ] **Test**: Kill one Kamailio pod, verify traffic continues
- [ ] **Pass Criteria**: No service interruption, automatic failover

- [ ] **Requirement**: Database replication working
- [ ] **Test**: Verify MySQL replica lag < 1s
- [ ] **Pass Criteria**: Replica lag consistently < 1s

- [ ] **Requirement**: Redis cluster healthy
- [ ] **Test**: Verify Redis cluster status
- [ ] **Pass Criteria**: All nodes healthy, no data loss

### 3. Scalability

- [ ] **Requirement**: Horizontal scaling works
- [ ] **Test**: Scale Kamailio from 3 to 5 replicas
- [ ] **Pass Criteria**: New pods join cluster, load distributes

- [ ] **Requirement**: No single point of failure
- [ ] **Test**: Review architecture, verify redundancy
- [ ] **Pass Criteria**: All critical components have redundancy

### 4. Security

- [ ] **Requirement**: Secrets stored securely (not in plaintext)
- [ ] **Test**: Verify secrets in Vault or encrypted secrets
- [ ] **Pass Criteria**: No plaintext passwords in configs/logs

- [ ] **Requirement**: TLS enabled for SIP where supported
- [ ] **Test**: Verify TLS listener configured and working
- [ ] **Pass Criteria**: TLS connections accepted on port 5061

- [ ] **Requirement**: RBAC implemented for Admin UI
- [ ] **Test**: Verify authentication and authorization
- [ ] **Pass Criteria**: Unauthorized users cannot access admin functions

- [ ] **Requirement**: Audit logging enabled
- [ ] **Test**: Perform admin action, verify audit log entry
- [ ] **Pass Criteria**: All admin actions logged with user, action, timestamp

## Load Testing

### Baseline Load (300 agents, dialing ratio 2.0)

- [ ] **Test**: Run 510 concurrent calls for 10 minutes
- [ ] **Pass Criteria**:
  - CPU usage < 70%
  - Memory usage within limits
  - Routing latency < 50ms
  - No call failures due to system issues
  - Score updates continue

### Stress Test (1000 concurrent legs)

- [ ] **Test**: Run 1000 concurrent calls for 5 minutes
- [ ] **Pass Criteria**:
  - System remains stable
  - No critical errors
  - Graceful degradation acceptable
  - Recovery after load reduction

### Error Handling Test

- [ ] **Test**: Simulate carrier returning 503 for 30% of calls
- [ ] **Pass Criteria**:
  - Failover occurs correctly
  - Circuit breaker triggers
  - Carrier penalized in scoring
  - System continues routing to other carriers

## Documentation

- [ ] **Requirement**: Architecture diagram provided
- [ ] **Pass Criteria**: Diagram shows all components and data flow

- [ ] **Requirement**: Deployment guide complete
- [ ] **Pass Criteria**: Guide allows successful deployment

- [ ] **Requirement**: Runbook provided
- [ ] **Pass Criteria**: Runbook covers common operations and emergencies

- [ ] **Requirement**: Security checklist complete
- [ ] **Pass Criteria**: All security items addressed

- [ ] **Requirement**: Test documentation provided
- [ ] **Pass Criteria**: Tests can be run by operations team

## Final Verification

### Pre-Go-Live Checklist

- [ ] All acceptance criteria met
- [ ] Load tests passed
- [ ] Security review completed
- [ ] Documentation reviewed and approved
- [ ] Operations team trained
- [ ] Monitoring and alerts configured
- [ ] Backup procedures tested
- [ ] Rollback plan documented and tested
- [ ] On-call procedures established
- [ ] Carrier onboarding process documented

### Go-Live Sign-Off

**Sign-off required from:**
- [ ] Engineering Lead
- [ ] Operations Manager
- [ ] Security Team
- [ ] Product Owner

**Date**: _______________

**Notes**: _______________

## Test Results Summary

| Test Category | Status | Notes |
|--------------|--------|-------|
| Functional Requirements | ⬜ Pass / ⬜ Fail | |
| Non-Functional Requirements | ⬜ Pass / ⬜ Fail | |
| Load Testing | ⬜ Pass / ⬜ Fail | |
| Security | ⬜ Pass / ⬜ Fail | |
| Documentation | ⬜ Pass / ⬜ Fail | |

**Overall Status**: ⬜ **APPROVED** / ⬜ **NOT APPROVED**

**Approver**: _______________

**Date**: _______________
