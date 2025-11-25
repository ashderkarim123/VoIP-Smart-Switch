from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict

from .config import WeightConfig


log = logging.getLogger(__name__)


@dataclass
class ScoreResult:
    score: float
    short_score: float
    long_score: float
    asr: float
    acd: float
    fail_rate: float
    calls_total: int
    calls_answered: int
    calls_failed: int


def _normalize(priority: int) -> float:
    return max(min(priority / 100.0, 1.0), 0.0)


def _window_score(stats: Dict[str, float], priority: int, cfg: WeightConfig) -> tuple[float, Dict[str, float]]:
    calls = max(stats.get("calls", 0), 0)
    answered = max(stats.get("answered", 0), 0)
    duration = max(stats.get("duration", 0), 0)
    errors = max(stats.get("errors", 0), 0)
    asr = (answered / calls) if calls else 0.0
    acd = (duration / answered) if answered else 0.0
    fail_rate = (errors / calls) if calls else 0.0

    norm_asr = max(min(asr, 1.0), 0.0)
    norm_acd = min(acd / 120.0, 1.0)
    norm_fail = min(fail_rate, 1.0)
    norm_priority = _normalize(priority)

    weighted = (
        cfg.w_asr * norm_asr
        + cfg.w_acd * norm_acd
        - cfg.w_fail * norm_fail
        + cfg.w_priority * norm_priority
    )
    normalized = max(weighted / 100.0, 0.0)
    metrics = {
        "asr": asr,
        "acd": acd,
        "fail_rate": fail_rate,
        "calls_total": calls,
        "calls_answered": answered,
        "calls_failed": errors,
    }
    return normalized, metrics


def blend_scores(short_stats: Dict[str, float], long_stats: Dict[str, float], priority: int, cfg: WeightConfig) -> ScoreResult:
    short_score, short_metrics = _window_score(short_stats, priority, cfg)
    long_score, long_metrics = _window_score(long_stats, priority, cfg)
    alpha = max(min(cfg.smoothing_alpha, 1.0), 0.0)
    beta = max(min(cfg.long_window_weight, 1.0), 0.0)
    blended = alpha * short_score + (1 - alpha) * ((1 - beta) * short_score + beta * long_score)
    merged_metrics = {
        key: short_metrics.get(key, 0)
        for key in short_metrics
    }
    # prefer long-window counts if higher
    for key, value in long_metrics.items():
        merged_metrics[key] = max(value, merged_metrics.get(key, 0))
    return ScoreResult(
        score=round(blended, 4),
        short_score=round(short_score, 4),
        long_score=round(long_score, 4),
        asr=round(merged_metrics["asr"], 4),
        acd=round(merged_metrics["acd"], 2),
        fail_rate=round(merged_metrics["fail_rate"], 4),
        calls_total=int(merged_metrics["calls_total"]),
        calls_answered=int(merged_metrics["calls_answered"]),
        calls_failed=int(merged_metrics["calls_failed"]),
    )
