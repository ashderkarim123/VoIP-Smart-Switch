from scoring_worker.config import WeightConfig
from scoring_worker.scoring import ScoreResult, blend_scores


def test_blend_scores_prefers_high_asr():
    cfg = WeightConfig()
    short = {"calls": 100, "answered": 60, "duration": 3600, "errors": 10}
    long = {"calls": 200, "answered": 120, "duration": 7000, "errors": 25}
    result = blend_scores(short, long, priority=80, cfg=cfg)
    assert isinstance(result, ScoreResult)
    assert result.score > 0
    assert 0 <= result.asr <= 1
    assert result.calls_total >= short["calls"]


def test_blend_scores_handles_zero_calls():
    cfg = WeightConfig()
    short = {"calls": 0, "answered": 0, "duration": 0, "errors": 0}
    long = {"calls": 0, "answered": 0, "duration": 0, "errors": 0}
    result = blend_scores(short, long, priority=50, cfg=cfg)
    assert result.score == 0
    assert result.asr == 0
