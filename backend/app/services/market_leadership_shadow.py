"""Research-only CAN SLIM market leadership indicators.

All inputs are point-in-time daily bars in chronological order. No network calls,
orders, production score mutations, or vendor-specific dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Mapping, Sequence


@dataclass(frozen=True)
class Bar:
    close: float
    volume: float
    high: float
    low: float


def sma(values: Sequence[float], period: int) -> float | None:
    return mean(values[-period:]) if len(values) >= period else None


def ema(values: Sequence[float], period: int) -> float | None:
    if len(values) < period:
        return None
    value = mean(values[:period])
    alpha = 2 / (period + 1)
    for price in values[period:]:
        value = alpha * price + (1 - alpha) * value
    return value


def relative_strength(stock: Sequence[Bar], benchmark: Sequence[Bar], lookback: int = 63) -> float | None:
    """Relative price performance, NOT an IBD proprietary 1-99 RS rating."""
    if len(stock) <= lookback or len(benchmark) <= lookback:
        return None
    if min(stock[-lookback-1].close, benchmark[-lookback-1].close) <= 0:
        return None
    return stock[-1].close / stock[-lookback-1].close - benchmark[-1].close / benchmark[-lookback-1].close


def accumulation_distribution(bars: Sequence[Bar], window: int = 20) -> dict:
    """Volume-confirmed up/down days; descriptive proxy, not institutional trade proof."""
    if len(bars) < window + 1:
        return {"available": False, "up_days": None, "down_days": None, "net": None}
    up = down = 0
    for previous, current in zip(bars[-window-1:-1], bars[-window:]):
        if previous.close <= 0 or previous.volume <= 0:
            continue
        if current.close > previous.close and current.volume > previous.volume:
            up += 1
        if current.close < previous.close and current.volume > previous.volume:
            down += 1
    return {"available": True, "up_days": up, "down_days": down, "net": up - down}


def distribution_days(bars: Sequence[Bar], window: int = 25, decline: float = 0.002) -> dict:
    """Simplified distribution proxy; not an official IBD distribution-day count.

    Uses rolling prior-day volume and >=0.2% decline, no aging/reclassification.
    """
    if len(bars) < window + 1:
        return {"available": False, "count": None}
    count = sum(
        current.close <= previous.close * (1 - decline) and current.volume > previous.volume
        for previous, current in zip(bars[-window-1:-1], bars[-window:])
        if previous.close > 0
    )
    return {"available": True, "count": count}


def follow_through_candidates(bars: Sequence[Bar], rally_start_index: int | None,
                              thresholds: Sequence[float] = (0.0125, 0.015)) -> dict:
    """Candidate FTD flags only: day >=4, gain and volume above previous day.

    Rally-start identification and subsequent confirmation/invalidation remain external.
    """
    if rally_start_index is None or rally_start_index < 0 or len(bars) < 2:
        return {"available": False, "flags": {}}
    index = len(bars) - 1
    if index - rally_start_index < 3 or bars[-2].close <= 0:
        return {"available": True, "flags": {str(t): False for t in thresholds}}
    gain = bars[-1].close / bars[-2].close - 1
    volume_up = bars[-1].volume > bars[-2].volume
    return {"available": True, "flags": {str(t): bool(volume_up and gain >= t) for t in thresholds}}


def stock_snapshot(stock: Sequence[Bar], benchmark: Sequence[Bar]) -> dict:
    closes = [b.close for b in stock]
    return {
        "methodology_version": "market_leadership_shadow_v1",
        "research_only": True,
        "ema21": ema(closes, 21),
        "sma50": sma(closes, 50),
        "sma200": sma(closes, 200),
        "relative_performance_63d": relative_strength(stock, benchmark),
        "accumulation_proxy": accumulation_distribution(stock),
        "volume_ratio_50d": (stock[-1].volume / mean([b.volume for b in stock[-51:-1]])
                             if len(stock) >= 51 and mean([b.volume for b in stock[-51:-1]]) > 0 else None),
        "pivot_20d_prior_high": max((b.high for b in stock[-21:-1]), default=None)
                                if len(stock) >= 21 else None,
    }


def industry_leaders(stocks: Mapping[str, Sequence[Bar]], groups: Mapping[str, str],
                     benchmark: Sequence[Bar]) -> list[dict]:
    """Equal-weight symbol relative performance by industry; no survivorship adjustment."""
    grouped: dict[str, list[float]] = {}
    for symbol, bars in stocks.items():
        rs = relative_strength(bars, benchmark)
        if rs is not None and symbol in groups:
            grouped.setdefault(groups[symbol], []).append(rs)
    return sorted(
        ({"industry": group, "mean_relative_performance_63d": mean(scores),
          "coverage": len(scores)} for group, scores in grouped.items()),
        key=lambda item: (-item["mean_relative_performance_63d"], item["industry"]),
    )
