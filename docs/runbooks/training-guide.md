## Operations Training Guide

### Audience
NOC/SRE teams responsible for day-2 operations of the intelligent call-routing switch.

### Modules
1. **Architecture overview** – Review `docs/architecture/architecture.md` and Grafana dashboards.
2. **Carrier lifecycle** – Demo Admin UI for create/update/override workflows, emphasise audit logging.
3. **Failover drills** – Run SIPp `error` scenario to trigger failover, observe Grafana + Alertmanager.
4. **Circuit breaker tuning** – Adjust `config/scoring-config.yaml` weights and redeploy scoring worker; understand Redis `cb:*` keys.
5. **Runbook exercises** – Walk through emergency disable, DB lag, and billing cap procedures.
6. **Security & compliance** – Review checklist, secret rotation, TLS verification, and DNC obligations.

### Hands-on Checklist
- [ ] Deploy PoC locally, verify SIP traffic path end-to-end.
- [ ] Modify carrier priority via Admin UI and confirm dispatcher flags update.
- [ ] Trigger scoring worker unit tests (`pytest services/scoring_worker/tests`).
- [ ] Rotate admin token and validate unauthorized access blocked.
- [ ] Restore system from backup snapshot (MySQL dump + Redis snapshot).

Capture screenshots/logs for each exercise and store in the ops wiki for future onboarding.
