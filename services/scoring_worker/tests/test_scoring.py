import pytest

from app.scoring import MetricWindow, blend_scores, compute_score, normalize_metrics
from app.config import WeightConfig, WindowConfig


def test_normalize_metrics_zero_calls():
    window = MetricWindow(calls=0, answered=0, duration=0, errors=0)
    metrics = normalize_metrics(window)
    assert metrics["norm_asr"] == 0
    assert metrics["norm_acd"] == 0
    assert metrics["norm_fail"] == 0


def test_compute_score_basic():
    window = MetricWindow(calls=100, answered=60, duration=3600, errors=10)
    weights = WeightConfig()
    score = compute_score(window, priority=120, weights=weights)
    assert score > 0


def test_blend_scores():
    windows = WindowConfig(alpha=0.7, short_minutes=5, long_minutes=60)
    assert blend_scores(80, 20, windows) == pytest.approx(62.0)
