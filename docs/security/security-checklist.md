## Security Checklist

### Secrets & Access
- Store SIP creds, DB passwords, and API tokens in Vault or cloud KMS; mount via CSI driver in k8s.
- Rotate RabbitMQ + MySQL credentials quarterly (automation via Vault dynamic secrets).
- Enforce RBAC on Admin API (OIDC / SSO). Replace static `X-Admin-Token` before go-live.

### Transport Security
- Enable TLS listeners on Kamailio (`tls.cfg`), RTPEngine DTLS for SRTP, and SIP TLS trunks where carriers support it.
- Use `srtp-tag=force` and `media-encryption=srtp` for regulated geos.
- Terminate Admin UI/API over HTTPS (Ingress with cert-manager).

### Rate Limiting & Abuse
- Implement per-source IP SIP rate limiting via Kamailio `pike`/`htable`.
- Enable `maxfwd` and `sanity_check` (already configured) to block malformed SIP.
- Add API rate limiting (e.g., nginx ingress annotations) for Admin endpoints.

### Compliance
- Log admin actions into `audit_logs`; replicate to SIEM.
- Enforce DNC and consent rules upstream in Vicidial; store evidence of opt-in.
- Apply data retention: purge `call_events` older than 12 months (or local regulation).

### Hardening
- Run containers as non-root (future TODO for Kamailio/RTPEngine images).
- Apply `seccomp`/`AppArmor` profiles and read-only root FS where possible.
- Keep OS packages patched; automate via CI/CD rebuilds.

### Monitoring & Alerting
- Alerts defined in `monitoring/alert-rules.yml` for ASR drops, fail spikes, and scoring lag.
- Add GuardDuty/WAF alerts for suspicious SIP floods.
