from app.services.market_leadership_shadow import (
    Bar, accumulation_distribution, distribution_days, follow_through_candidates,
    industry_leaders, relative_strength, stock_snapshot,
)


def bars(n, drift=1.0):
    return [Bar(100 + i * drift, 1000 + (i % 3) * 100, 101 + i * drift, 99 + i * drift)
            for i in range(n)]


def test_missing_history_is_explicit():
    result = stock_snapshot(bars(10), bars(10))
    assert result["sma50"] is None
    assert result["relative_performance_63d"] is None
    assert result["research_only"] is True
    assert distribution_days(bars(10))["available"] is False


def test_relative_strength_and_industry_ranking():
    benchmark = bars(70, 0.1)
    assert relative_strength(bars(70, 1), benchmark) > 0
    leaders = industry_leaders({"A": bars(70, 1), "B": bars(70, 0.2)},
                               {"A": "Strong", "B": "Weak"}, benchmark)
    assert leaders[0]["industry"] == "Strong"


def test_follow_through_day_four_and_thresholds():
    series = [Bar(100, 1000, 101, 99)] * 3 + [Bar(101.3, 2000, 102, 100)]
    flags = follow_through_candidates(series, 0)["flags"]
    assert flags["0.0125"] is True
    assert flags["0.015"] is False
    assert follow_through_candidates(series[:3], 0)["flags"]["0.0125"] is False


def test_accumulation_is_descriptive_only():
    result = accumulation_distribution(bars(25))
    assert result["available"] is True
    assert isinstance(result["net"], int)
