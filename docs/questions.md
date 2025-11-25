## Outstanding Questions for Stakeholders

1. **Geo-aware routing:** Which carriers/POPs need preferential routing per geography? Provide DID ranges or source campaigns if applicable.
2. **Cost-awareness:** Should scoring incorporate cost per minute or per call? Supply rate decks or weighting guidance.
3. **Regulatory constraints:** Any recording, consent, DNC, or data residency requirements by country/state? Clarify retention periods.
4. **Security / Secrets:** Preferred secret store (Vault, AWS/GCP secrets, HashiCorp Boundary) and rotation cadence?
5. **Carrier onboarding SLA:** Expected lead time and validation steps when adding/removing carriers?
6. **Vicidial integration specifics:** Number of dialer clusters, SIP transport preferences, TLS/SRTP requirements, and codec set?
7. **CI/CD tooling:** Existing pipelines (GitHub Actions, GitLab CI, Jenkins) to integrate with for automated tests & deployments?

Please update this file or raise issues so defaults can be adjusted before production hardening.
