# Security Checklist - Intelligent Call Routing Switch

## Overview

This document outlines security best practices and requirements for deploying the Intelligent Call Routing Switch in production.

## Table of Contents

1. [Secret Management](#secret-management)
2. [Network Security](#network-security)
3. [Authentication & Authorization](#authentication--authorization)
4. [SIP Security](#sip-security)
5. [Database Security](#database-security)
6. [API Security](#api-security)
7. [Monitoring & Logging](#monitoring--logging)
8. [Compliance](#compliance)
9. [Incident Response](#incident-response)

---

## Secret Management

### Required Secrets

| Secret | Description | Rotation Period |
|--------|-------------|-----------------|
| MySQL root password | Database admin | 90 days |
| MySQL routing password | App database user | 90 days |
| Redis password | Cache access | 90 days |
| RabbitMQ password | Message queue | 90 days |
| JWT secret | API authentication | 90 days |
| TLS certificates | SIP/HTTPS encryption | 365 days |

### HashiCorp Vault Integration

**Recommended for production:**

```bash
# Store secrets in Vault
vault kv put secret/routing-switch/mysql \
  root_password="$(openssl rand -base64 32)" \
  routing_password="$(openssl rand -base64 32)"

vault kv put secret/routing-switch/rabbitmq \
  password="$(openssl rand -base64 32)"

vault kv put secret/routing-switch/jwt \
  secret="$(openssl rand -base64 64)"
```

**Application configuration:**

```yaml
# In Kubernetes/Helm values.yaml
secrets:
  provider: vault
  vault:
    address: https://vault.company.com
    role: routing-switch
    path: secret/data/routing-switch
```

### Kubernetes Secrets (Alternative)

```bash
# Create secrets
kubectl create secret generic routing-switch-mysql \
  --from-literal=root-password=$(openssl rand -base64 32) \
  --from-literal=routing-password=$(openssl rand -base64 32) \
  -n routing

kubectl create secret generic routing-switch-rabbitmq \
  --from-literal=password=$(openssl rand -base64 32) \
  -n routing

kubectl create secret generic routing-switch-jwt \
  --from-literal=secret=$(openssl rand -base64 64) \
  -n routing
```

### Secret Rotation Procedure

1. Generate new secret
2. Update Vault/Kubernetes secret
3. Rolling restart affected services
4. Verify connectivity
5. Remove old secret after 24 hours

---

## Network Security

### Firewall Rules

**Kamailio (SIP):**
```
Source: Vicidial servers (10.0.1.0/24)
Destination: Kamailio (10.0.2.0/24)
Ports: 5060/UDP, 5060/TCP, 5061/TCP
Action: ALLOW

Source: Carrier IPs (whitelist)
Destination: Kamailio (10.0.2.0/24)
Ports: 5060/UDP, 5060/TCP
Action: ALLOW

Source: Any
Destination: Kamailio
Ports: *
Action: DENY
```

**RTPEngine (Media):**
```
Source: Carrier IPs (whitelist)
Destination: RTPEngine (10.0.3.0/24)
Ports: 30000-30100/UDP
Action: ALLOW

Source: Vicidial servers
Destination: RTPEngine
Ports: 30000-30100/UDP
Action: ALLOW
```

**Admin API:**
```
Source: Internal network (10.0.0.0/8)
Destination: Admin API
Ports: 8000/TCP (via HTTPS)
Action: ALLOW

Source: Internet
Destination: Admin API
Action: DENY (use VPN)
```

### Network Segmentation

```
DMZ (Public)          Application Layer      Data Layer
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│  Carriers   │ ----→ │  Kamailio   │ ----→ │   MySQL     │
│  (External) │       │  RTPEngine  │       │   Redis     │
└─────────────┘       └─────────────┘       │  RabbitMQ   │
                             ↓               └─────────────┘
                      ┌─────────────┐
                      │ Admin API   │
                      │ Admin UI    │
                      └─────────────┘
                             ↑
                      (VPN/Private)
```

### TLS/SRTP Configuration

**SIP over TLS:**

```kamailio
# Kamailio TLS configuration
enable_tls=yes

loadmodule "tls.so"
modparam("tls", "config", "/etc/kamailio/tls.cfg")
modparam("tls", "private_key", "/etc/kamailio/certs/key.pem")
modparam("tls", "certificate", "/etc/kamailio/certs/cert.pem")
modparam("tls", "ca_list", "/etc/kamailio/certs/ca-bundle.pem")
modparam("tls", "require_certificate", 0)
modparam("tls", "verify_certificate", 1)
```

**Generate TLS certificates:**

```bash
# Self-signed (for testing)
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem \
  -days 365 -nodes -subj "/CN=kamailio.routing.company.com"

# Production: Use Let's Encrypt or commercial CA
certbot certonly --standalone -d kamailio.routing.company.com
```

**RTPEngine SRTP:**

```ini
# rtpengine.conf
dtls = yes
certificate = /etc/rtpengine/cert.pem
key = /etc/rtpengine/key.pem
```

---

## Authentication & Authorization

### Admin API - JWT Authentication

**Implementation:**

```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt

security = HTTPBearer()

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm]
        )
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return username
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

**RBAC Roles:**

| Role | Permissions |
|------|-------------|
| `viewer` | View carriers, metrics (read-only) |
| `operator` | Enable/disable carriers, adjust priorities |
| `admin` | Full access, create/delete carriers, config changes |

**Example:**

```python
@app.post("/api/v1/carriers/{carrier_id}/disable")
async def disable_carrier(
    carrier_id: int,
    user: str = Depends(verify_token),
    db: Session = Depends(get_db)
):
    # Check user role
    if not has_permission(user, "operator"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Proceed with disable
    ...
```

### Carrier Authentication (SIP)

**IP-based authentication:**

```kamailio
# Check source IP against whitelist
if (!pike_check_req()) {
    xlog("L_WARN", "Rate limit exceeded from $si\n");
    sl_send_reply("403", "Forbidden");
    exit;
}

# Authenticate by IP
if (!is_in_subnet($si, "carrier_a_subnet")) {
    if (!is_in_subnet($si, "carrier_b_subnet")) {
        xlog("L_WARN", "Unknown source IP: $si\n");
        sl_send_reply("403", "Forbidden - Unknown Source");
        exit;
    }
}
```

**Digest authentication (optional):**

```kamailio
loadmodule "auth.so"
loadmodule "auth_db.so"

if (!auth_check("$fd", "subscriber", "1")) {
    auth_challenge("$fd", "0");
    exit;
}
```

---

## SIP Security

### Rate Limiting

**Kamailio pike module:**

```kamailio
loadmodule "pike.so"
modparam("pike", "sampling_time_unit", 10)
modparam("pike", "reqs_density_per_unit", 50)
modparam("pike", "remove_latency", 120)

# Check rate limit
if (!pike_check_req()) {
    xlog("L_WARN", "Rate limit exceeded from $si\n");
    sl_send_reply("403", "Too Many Requests");
    exit;
}
```

### Anti-Fraud Protection

**Daily call caps:**

```sql
-- Check carrier daily limit
SELECT COUNT(*) FROM call_events 
WHERE carrier_id = 3 
  AND DATE(start_ts) = CURDATE();

-- If limit exceeded, disable carrier
UPDATE carriers SET enabled = 0 WHERE id = 3;
```

**Destination blacklist:**

```kamailio
# Block premium rate numbers
if ($rU =~ "^1900" || $rU =~ "^1976") {
    xlog("L_WARN", "Blocked premium rate number: $rU\n");
    sl_send_reply("403", "Forbidden Destination");
    exit;
}
```

### SIP Message Validation

```kamailio
# Sanity checks
if (!sanity_check("1511", "7")) {
    xlog("L_WARN", "Sanity check failed from $si\n");
    sl_send_reply("400", "Bad Request");
    exit;
}

# Check for SQL injection attempts in headers
if ($hdr(User-Agent) =~ "(\x27|\x22)|(--|;)|(\x23)") {
    xlog("L_WARN", "Potential SQL injection attempt from $si\n");
    sl_send_reply("400", "Bad Request");
    exit;
}
```

---

## Database Security

### MySQL Security Hardening

**1. Remove test databases and users:**

```sql
DROP DATABASE IF EXISTS test;
DELETE FROM mysql.user WHERE User='';
DELETE FROM mysql.user WHERE User='root' AND Host NOT IN ('localhost', '127.0.0.1', '::1');
FLUSH PRIVILEGES;
```

**2. Create dedicated users with minimal privileges:**

```sql
-- Routing app user (read/write)
CREATE USER 'routing'@'%' IDENTIFIED BY 'strong_password_here';
GRANT SELECT, INSERT, UPDATE, DELETE ON routing.* TO 'routing'@'%';

-- Read-only user for reporting
CREATE USER 'routing_ro'@'%' IDENTIFIED BY 'readonly_password';
GRANT SELECT ON routing.* TO 'routing_ro'@'%';

FLUSH PRIVILEGES;
```

**3. Enable SSL/TLS for connections:**

```cnf
[mysqld]
require_secure_transport=ON
ssl-ca=/etc/mysql/certs/ca-cert.pem
ssl-cert=/etc/mysql/certs/server-cert.pem
ssl-key=/etc/mysql/certs/server-key.pem
```

**4. Enable audit logging:**

```cnf
[mysqld]
plugin-load-add=audit_log.so
audit_log_file=/var/log/mysql/audit.log
audit_log_format=JSON
audit_log_policy=ALL
```

### Redis Security

**1. Require password:**

```conf
requirepass strong_redis_password_here
```

**2. Disable dangerous commands:**

```conf
rename-command FLUSHDB ""
rename-command FLUSHALL ""
rename-command CONFIG ""
rename-command SHUTDOWN ""
```

**3. Bind to specific interface:**

```conf
bind 127.0.0.1 10.0.2.5
protected-mode yes
```

---

## API Security

### Rate Limiting

**Nginx rate limiting (in front of Admin API):**

```nginx
http {
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    
    server {
        location /api/ {
            limit_req zone=api burst=20 nodelay;
            proxy_pass http://admin-api:8000;
        }
    }
}
```

**Application-level (FastAPI):**

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.get("/api/v1/carriers")
@limiter.limit("60/minute")
async def list_carriers(request: Request):
    ...
```

### Input Validation

```python
from pydantic import BaseModel, Field, validator

class CarrierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    sip_uri: str = Field(..., regex=r'^sip:[a-zA-Z0-9\.\-]+:\d+$')
    priority: int = Field(..., ge=0, le=200)
    
    @validator('name')
    def name_must_not_contain_sql(cls, v):
        if any(c in v for c in ["'", '"', ';', '--', '/*', '*/']):
            raise ValueError('Invalid characters in name')
        return v
```

### CORS Configuration

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://admin.routing.company.com",
        "https://routing.company.com"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    max_age=3600
)
```

---

## Monitoring & Logging

### Audit Logging

All security-relevant events must be logged:

- Failed authentication attempts
- Carrier enable/disable actions
- Configuration changes
- Abnormal traffic patterns
- Rate limit violations

**Implementation:**

```python
def log_security_event(event_type: str, details: dict, request: Request):
    logger.warning(
        "SECURITY_EVENT",
        extra={
            "event_type": event_type,
            "ip_address": request.client.host,
            "user_agent": request.headers.get("user-agent"),
            "timestamp": datetime.utcnow().isoformat(),
            **details
        }
    )
```

### Security Monitoring Alerts

**Prometheus alert rules:**

```yaml
- alert: HighFailedAuthRate
  expr: rate(auth_failures_total[5m]) > 10
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High rate of failed authentication attempts"

- alert: UnauthorizedAccessAttempt
  expr: unauthorized_access_total > 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Unauthorized access attempt detected"
```

### Log Retention

| Log Type | Retention Period | Storage Location |
|----------|------------------|------------------|
| Application logs | 30 days | ELK Stack |
| Audit logs | 1 year | S3/Archive |
| Database logs | 90 days | MySQL logs |
| Security events | 1 year | SIEM |
| Call detail records | 2 years | Archive DB |

---

## Compliance

### GDPR / Data Privacy

**Personal data handling:**

- Call-ID: Pseudonymized
- Phone numbers: Encrypted at rest
- Call recordings: Encrypted, access logged

**Data retention:**

```sql
-- Anonymize old call events
UPDATE call_events 
SET from_user = 'ANONYMIZED', 
    to_user = 'ANONYMIZED'
WHERE start_ts < DATE_SUB(NOW(), INTERVAL 2 YEAR);
```

### PCI-DSS (if handling card data)

**NOT APPLICABLE** - This system does not handle payment card data.

If payment processing is added:
- Implement PCI-DSS SAQ D requirements
- Separate network segments
- Enable tokenization for card data
- Regular vulnerability scans

### SOC 2 / ISO 27001

**Access Controls:**
- [x] Multi-factor authentication for admin access
- [x] Role-based access control
- [x] Audit logging of all changes

**Encryption:**
- [x] Data in transit (TLS 1.3)
- [x] Data at rest (encrypted volumes)
- [x] Key rotation procedures

**Monitoring:**
- [x] 24/7 security monitoring
- [x] Intrusion detection
- [x] Vulnerability scanning

---

## Incident Response

### Security Incident Response Plan

**1. Detection**
- Monitor security alerts
- Review logs daily
- Track anomalous patterns

**2. Containment**
- Isolate affected systems
- Block malicious IPs
- Disable compromised accounts

**3. Investigation**
- Collect logs and evidence
- Determine scope and impact
- Identify root cause

**4. Remediation**
- Patch vulnerabilities
- Rotate compromised credentials
- Update firewall rules

**5. Recovery**
- Restore from backups if needed
- Verify system integrity
- Resume normal operations

**6. Post-Incident**
- Document findings
- Update security controls
- Conduct lessons learned

### Emergency Contacts

| Role | Contact | Escalation Time |
|------|---------|-----------------|
| Security Team | security@company.com | Immediate |
| On-Call SRE | +1-XXX-XXX-XXXX | < 15 minutes |
| CISO | +1-XXX-XXX-XXXX | < 1 hour |
| Legal | legal@company.com | < 2 hours |

### Incident Severity Levels

| Level | Description | Response Time | Example |
|-------|-------------|---------------|---------|
| P0 | Critical | Immediate | Active breach, data exfiltration |
| P1 | High | < 15 min | Brute force attack, DDoS |
| P2 | Medium | < 1 hour | Suspicious activity, policy violation |
| P3 | Low | < 24 hours | Minor vulnerability, informational |

---

## Security Checklist

### Pre-Production

- [ ] All default passwords changed
- [ ] Secrets stored in Vault/KMS
- [ ] TLS certificates installed
- [ ] Firewall rules configured
- [ ] Network segmentation implemented
- [ ] Authentication enabled
- [ ] Rate limiting configured
- [ ] Audit logging enabled
- [ ] Monitoring alerts configured
- [ ] Backup and DR tested
- [ ] Security scan completed
- [ ] Penetration test passed
- [ ] Runbook documented
- [ ] Team trained on security procedures

### Monthly Security Tasks

- [ ] Review access logs
- [ ] Check for failed auth attempts
- [ ] Verify backup integrity
- [ ] Update security patches
- [ ] Review firewall rules
- [ ] Rotate credentials
- [ ] Test disaster recovery
- [ ] Security awareness training

---

**Document Version:** 1.0  
**Last Updated:** 2025-11-25  
**Next Review:** 2026-01-25  
**Owner:** Security Team
