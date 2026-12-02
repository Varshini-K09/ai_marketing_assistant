# tests/test_scoring.py
import pytest

import settings_audit as cfg
from seo_analyzer.scoring import overall_score


def metrics(**scores):
    return [{"name": n, "score": s} for n, s in scores.items()]


ALL_100 = dict(title_meta=100, broken_links=100, structured_data=100, headings=100, ai_crawler_access=100)


def test_all_perfect_scores_give_100_and_grade_a():
    r = overall_score(metrics(**ALL_100))
    assert r["score"] == 100 and r["grade"] == "A"


def test_weights_are_applied():
    # title_meta carries 25 of 100 points, so scoring 0 there costs exactly 25
    r = overall_score(metrics(**{**ALL_100, "title_meta": 0}))
    assert r["score"] == 100 - cfg.WEIGHTS["title_meta"]


def test_metric_without_a_score_is_excluded_and_weights_are_rescaled():
    r = overall_score(metrics(**{**ALL_100, "headings": None}))
    assert r["score"] == 100                                   # not dragged down by the unmeasured metric
    assert r["excluded_metrics"] == ["headings"]
    assert sum(b["effective_weight"] for b in r["breakdown"].values()) == pytest.approx(100, abs=0.5)


def test_nothing_measurable_gives_no_score():
    r = overall_score(metrics(**{k: None for k in ALL_100}))
    assert r["score"] is None and r["grade"] is None