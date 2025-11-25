# Security Checklist - Vicidial Routing Switch

## Secret Management

### Current Implementation (PoC)
- Secrets stored in Kubernetes Secrets (base64 encoded)
- Database passwords in environment variables
- RabbitMQ credentials in environment variables

### Production Recommendations

1. **Use HashiCorp Vault**:
   ```yaml
   # Example Vault integration
   vault:
     enabled: true
     address: "https://vault.example.com:8200"
     authMethod: "kubernetes"
     secrets:
       - path: "secret/vicidial-routing/mysql"
         keys: ["root-password", "user-password"]
       - path: "secret/vicidial-routing/rabbitmq"
         keys: ["admin-password"]
   ```

2. **Use External Secrets Operator**:
   - Install External Secrets Operator
   - Create SecretStore pointing to Vault
   - Create ExternalSecret resources
   - Reference in deployments

3. **Rotate Secrets Regularly**:
   - MySQL passwords: Every 90 days
   - RabbitMQ passwords: Every 90 days
   - TLS certificates: Before expiration

## TLS/SRTP Configuration

### SIP TLS

**Kamailio TLS Configuration:**
```kamailio
# Enable TLS listener
listen=tls:0.0.0.0:5061

# TLS configuration
modparam("tls", "config", "/etc/kamailio/tls.cfg")
```

**TLS Certificate Management:**
- Use Let's Encrypt for public endpoints
- Use internal CA for internal communication
- Rotate certificates before expiration
- Monitor certificate expiration (Prometheus alert)

### SRTP (Secure RTP)

**RTPEngine SRTP Configuration:**
```conf
[rtpengine]
srtp-only = true
dtls-cert = /etc/rtpengine/cert.pem
dtls-key = /etc/rtpengine/key.pem
```

**Requirements:**
- Enable SRTP where carriers support it
- Use DTLS for WebRTC endpoints
- Monitor SRTP usage in metrics

## Network Security

### Firewall Rules

**Required Ports:**
- SIP UDP/TCP: 5060 (restrict source IPs)
- SIP TLS: 5061 (restrict source IPs)
- RTP: 10000-20000 UDP (restrict to carrier IPs)
- Admin API: 8000 (restrict to internal/VPN)
- Admin UI: 80/443 (restrict to internal/VPN)

**Network Policies (Kubernetes):**
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: kamailio-policy
spec:
  podSelector:
    matchLabels:
      component: kamailio
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: vicidial
    ports:
    - protocol: UDP
      port: 5060
    - protocol: TCP
      port: 5060
  egress:
  - to:
    - podSelector:
        matchLabels:
          component: carriers
    ports:
    - protocol: UDP
      port: 5060
```

### DDoS Protection

1. **Rate Limiting**:
   - Implement rate limiting in Kamailio
   - Use fail2ban for IP blocking
   - Configure carrier-level rate limits

2. **Traffic Filtering**:
   - Use WAF for Admin UI/API
   - Implement IP whitelisting for carriers
   - Monitor for suspicious patterns

## Authentication & Authorization

### Admin UI/API

**Current (PoC):**
- No authentication (for PoC only)

**Production Requirements:**
1. **Implement OAuth2/OIDC**:
   ```python
   # Example FastAPI OAuth2
   from fastapi.security import OAuth2PasswordBearer
   oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
   ```

2. **RBAC (Role-Based Access Control)**:
   - Admin: Full access
   - Operator: Read-only, enable/disable carriers
   - Viewer: Read-only access

3. **Session Management**:
   - Use secure cookies
   - Implement session timeout
   - Log all authentication events

### Database Access

1. **Principle of Least Privilege**:
   - Application users: SELECT, INSERT, UPDATE only
   - No DROP, ALTER, CREATE privileges
   - Separate read-only user for reporting

2. **Connection Encryption**:
   - Use TLS for MySQL connections
   - Verify certificates

## Audit Logging

### Admin Actions

All admin actions logged in `admin_audit_log` table:
- User ID
- Action (create, update, delete, enable, disable)
- Resource type and ID
- Old and new values
- IP address
- Timestamp

### Call Events

Call events logged in `call_events` table:
- Call ID
- Carrier ID
- SIP codes and reasons
- Timestamps
- Duration

### Compliance

- **Retention**: 90 days (configurable)
- **Access**: Restricted to security team
- **Export**: For compliance audits

## Data Protection

### Encryption at Rest

1. **Database Encryption**:
   - Enable MySQL encryption at rest
   - Use encrypted volumes in Kubernetes

2. **Redis Encryption**:
   - Use Redis AUTH
   - Encrypt sensitive data before storing

3. **Backup Encryption**:
   - Encrypt database backups
   - Store backups in encrypted storage

### Encryption in Transit

1. **TLS for SIP**: Where supported
2. **SRTP for Media**: Where supported
3. **HTTPS for Admin**: Always required
4. **Database Connections**: TLS required

## Vulnerability Management

### Regular Updates

1. **Container Images**:
   - Scan for vulnerabilities
   - Update base images regularly
   - Use specific tags (not `latest`)

2. **Dependencies**:
   - Regular security audits
   - Update Python packages
   - Update Node.js packages

3. **OS Packages**:
   - Regular security updates
   - Use minimal base images

### Security Scanning

1. **Container Scanning**:
   ```bash
   # Use Trivy or similar
   trivy image vicidial-routing-scoring-worker:latest
   ```

2. **Dependency Scanning**:
   ```bash
   # Python
   safety check
   
   # Node.js
   npm audit
   ```

3. **Code Scanning**:
   - Use SAST tools (SonarQube, etc.)
   - Review pull requests
   - Regular code audits

## Compliance

### PCI DSS (if handling payment data)
- Not applicable (voice routing only)

### GDPR (if handling EU data)
- Implement data retention policies
- Provide data export capabilities
- Implement right to deletion

### HIPAA (if handling healthcare data)
- Encrypt all data in transit and at rest
- Implement access controls
- Audit logging required
- Business Associate Agreements with carriers

### SOC 2
- Implement controls for security, availability, confidentiality
- Regular audits
- Documented procedures

## Incident Response

### Security Incident Procedure

1. **Detection**:
   - Monitor security alerts
   - Review audit logs
   - Check for anomalies

2. **Response**:
   - Isolate affected systems
   - Preserve logs
   - Notify security team
   - Document incident

3. **Recovery**:
   - Patch vulnerabilities
   - Restore from clean backups
   - Verify system integrity
   - Resume operations

4. **Post-Incident**:
   - Root cause analysis
   - Update procedures
   - Improve monitoring
   - Lessons learned

## Security Checklist Summary

- [ ] Secrets stored in Vault (not Kubernetes Secrets)
- [ ] TLS enabled for SIP trunks (where supported)
- [ ] SRTP enabled for media (where supported)
- [ ] HTTPS enabled for Admin UI/API
- [ ] OAuth2/OIDC implemented for Admin UI
- [ ] RBAC implemented
- [ ] Network policies configured
- [ ] Firewall rules restrict access
- [ ] Rate limiting implemented
- [ ] Audit logging enabled
- [ ] Database encryption at rest
- [ ] Backup encryption enabled
- [ ] Regular security scans
- [ ] Dependencies updated
- [ ] Incident response plan documented
- [ ] Compliance requirements met

## Regular Security Tasks

### Weekly
- Review security alerts
- Check for dependency updates
- Review audit logs

### Monthly
- Security scanning
- Review access logs
- Update security documentation

### Quarterly
- Security audit
- Penetration testing (if applicable)
- Review and update procedures
- Rotate secrets

### Annually
- Full security assessment
- Compliance audit
- Update security policies
