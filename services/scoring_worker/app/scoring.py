from __future__ import annotations

from dataclasses import dataclass

from .config import WeightConfig, WindowConfig


@dataclass
class MetricWindow:
    calls: int
    answered: int
    duration: int
    errors: int

    @property
    def asr(self) -> float:
        if self.calls == 0:
            return 0.0
        return self.answered / self.calls

    @property
    def acd(self) -> float:
        if self.answered == 0:
            return 0.0
        return self.duration / max(self.answered, 1)

    @property
    def fail_rate(self) -> float:
        if self.calls == 0:
            return 0.0
        return self.errors / self.calls


def normalize_metrics(window: MetricWindow) -> dict[str, float]:
    norm_asr = window.asr
    norm_acd = min(window.acd / 120.0, 1.0)
    norm_fail = min(window.fail_rate, 1.0)
    return {
        "norm_asr": norm_asr,
        "norm_acd": norm_acd,
        "norm_fail": norm_fail,
    }


def compute_score(
    window: MetricWindow,
    priority: int,
    weights: WeightConfig,
) -> float:
    metrics = normalize_metrics(window)
    norm_priority = min(priority / 100.0, 2.0)
    score = (
        weights.w_asr * metrics["norm_asr"]
        + weights.w_acd * metrics["norm_acd"]
        - weights.w_fail * metrics["norm_fail"]
        + weights.w_priority * norm_priority
    )
    return round(score, 2)


def blend_scores(
    short_score: float,
    long_score: float,
    windows: WindowConfig,
) -> float:
    return round(windows.alpha * short_score + (1 - windows.alpha) * long_score, 2)
