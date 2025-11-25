## Acceptance Test Suite

### Prereqs
- Docker Compose PoC running (`docker compose up -d --build`).
- SIPp installed on test host (or use provided container).
- Admin token set via `.env`.

### Test Matrix
| ID | Name | Steps | Expected |
|----|------|-------|----------|
| AT-01 | Baseline routing | Run `testing/scripts/run_sipp_tests.sh baseline`. | Carrier Bravo receives ~60% calls, ASR panel shows >0.55. |
| AT-02 | Failover on 503 | Run `testing/scripts/run_sipp_tests.sh failover`. | Events show failover count increase; dispatcher flags penalize Carrier Bravo within 60s. |
| AT-03 | Scoring latency | Run `testing/scripts/run_sipp_tests.sh stress`. | `score_compute_seconds` p95 < 2s. |
| AT-04 | Admin override | Call `POST /overrides/route` to set Carrier Alpha flags=999. | Kamailio routes majority to Alpha within next dial cycle. |
| AT-05 | Security checklist | Verify TLS handshake works on port 5061, Admin API requires token. | PASS if TLS handshake success + unauthorized blocked. |

### Verification Steps
1. **Docker stack health:** `docker compose ps` all healthy.  
2. **Metric ingestion:** `redis-cli KEYS calls:*` returns keys for each carrier.  
3. **DB persistence:** `SELECT COUNT(*) FROM call_events` increases after SIPp run.  
4. **Grafana dashboards:** confirm panels update (ASR/Failover).  
5. **Alerts:** simulate fail rate spike (AT-02) and ensure Alertmanager rule `FailRateSpike` fires (log or webhook).  

Document pass/fail plus screenshots and attach SIPp logs for go-live sign-off.
