# Changelog

All notable changes to the Vicidial Routing Switch project will be documented in this file.

## [1.0.0] - Initial Release

### Added
- Complete Docker Compose PoC with all core services
- Kamailio SIP proxy configuration with dispatcher module
- Python scoring worker with RabbitMQ event consumption
- Redis minute-level bucket storage for metrics
- MySQL database schemas for carriers, events, and metrics
- Admin API (FastAPI) with carrier management endpoints
- Admin UI (React + Tailwind) for carrier management
- Prometheus and Grafana monitoring setup
- Kubernetes Helm charts for production deployment
- Comprehensive documentation (Architecture, Deployment, Runbook, Security)
- SIPp test scenarios and acceptance test suite
- Operational runbook and troubleshooting guide

### Features
- Intelligent carrier selection based on ASR, ACD, fail rates
- Per-call failover on unrecoverable SIP errors (403/503/603)
- Real-time score computation with configurable weights
- Circuit breaker for high fail rates
- Admin interface for carrier management
- Observability with Grafana dashboards and Prometheus alerts
- Horizontal scalability support (N+1 redundancy)

### Documentation
- Architecture diagram and explanation
- Quick Start guide
- Deployment guide (Docker Compose + Kubernetes)
- Operational runbook
- Security checklist
- Troubleshooting guide
- Acceptance criteria document

### Known Limitations (PoC)
- RTPEngine uses mock implementation (use real RTPEngine in production)
- Authentication simplified for PoC (implement OAuth2 in production)
- Secrets stored in environment variables (use Vault in production)
- TLS/SRTP configuration provided but not fully tested

### Next Steps for Production
- Implement HashiCorp Vault for secret management
- Enable TLS for all SIP trunks
- Implement OAuth2/OIDC for Admin UI
- Configure network policies and firewalls
- Set up log aggregation (ELK/EFK)
- Perform security audit
- Load test with production traffic patterns
