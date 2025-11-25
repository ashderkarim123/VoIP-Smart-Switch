from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

EVENTS_PROCESSED = Counter(
    "icrs_call_events_processed_total",
    "Total call events processed",
    labelnames=("status",),
)

EVENT_PUBLISH_ERRORS = Counter(
    "icrs_event_publish_errors_total",
    "Total failed publishes from Kamailio",
)

SCORING_RUN_DURATION = Histogram(
    "icrs_scoring_run_duration_seconds",
    "Duration of a scoring computation cycle"
)

CARRIER_SCORE_GAUGE = Gauge(
    "icrs_carrier_score",
    "Latest blended carrier score",
    labelnames=("carrier_id", "carrier_name"),
)
