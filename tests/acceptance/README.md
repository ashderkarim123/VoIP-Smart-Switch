# Acceptance & Verification Plan

A full automated acceptance harness (SIPp + Python assertions) will live here. For the PoC milestone, reference `docs/testing/poc-guide.md` for manual validation and the SIPp commands under `scripts/sipp/`. The final delivery will expand this document with:
- Automated SIPp runners (baseline, stress, failure) with pass/fail thresholds.
- Scoring worker regression suite comparing dispatcher flags before/after metrics shocks.
- Latency measurement scripts (routing decision, media setup) with exported CSV results.
