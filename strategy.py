from __future__ import annotations

import pandas as pd


def compute_indicators(close: pd.DataFrame, fast_lb: int, slow_lb: int, trend_ma: int) -> dict[str, pd.DataFrame]:
    returns_fast = close / close.shift(fast_lb) - 1
    returns_slow = close / close.shift(slow_lb) - 1
    trend = close / close.rolling(trend_ma).mean() - 1
    return {
        'fast': returns_fast,
        'slow': returns_slow,
        'trend': trend,
        'ma': close.rolling(trend_ma).mean(),
    }


def rank_universe(close_row: pd.Series, ma_row: pd.Series, fast_row: pd.Series, slow_row: pd.Series, min_price: float, top_n: int) -> list[str]:
    eligible = (close_row > min_price) & (close_row > ma_row)
    score = (0.4 * fast_row) + (0.6 * slow_row)
    score = score[eligible].dropna().sort_values(ascending=False)
    return list(score.head(top_n).index)


def market_regime_ok(benchmark_close: pd.Series, regime_ma: int, date) -> bool:
    hist = benchmark_close.loc[:date].dropna()
    if len(hist) < regime_ma:
        return False
    ma = hist.rolling(regime_ma).mean().iloc[-1]
    return hist.iloc[-1] > ma
