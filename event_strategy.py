from __future__ import annotations

import pandas as pd


def market_regime_ok(benchmark_close: pd.Series, regime_ma: int, date) -> bool:
    hist = benchmark_close.loc[:date].dropna()
    if len(hist) < regime_ma:
        return False
    return hist.iloc[-1] > hist.rolling(regime_ma).mean().iloc[-1]


def compute_event_candidates(open_px: pd.DataFrame, close_px: pd.DataFrame, volume: pd.DataFrame, trend_ma: int):
    prev_close = close_px.shift(1)
    gap = open_px / prev_close - 1
    avg_volume_20 = volume.rolling(20).mean()
    avg_dollar_vol_20 = (close_px * volume).rolling(20).mean()
    above_trend = close_px > close_px.rolling(trend_ma).mean()
    return {
        'gap': gap,
        'avg_volume_20': avg_volume_20,
        'avg_dollar_vol_20': avg_dollar_vol_20,
        'above_trend': above_trend,
    }


def rank_event_longs(date, open_row, close_row, volume_row, ind, min_price, min_dollar_volume, gap_threshold_pct, volume_spike_mult, max_names):
    gap = ind['gap'].loc[date]
    avg_vol = ind['avg_volume_20'].loc[date]
    adv = ind['avg_dollar_vol_20'].loc[date]
    trend = ind['above_trend'].loc[date]

    common = open_row.dropna().index
    common = common.intersection(close_row.dropna().index).intersection(volume_row.dropna().index)
    common = common.intersection(gap.dropna().index).intersection(avg_vol.dropna().index).intersection(adv.dropna().index).intersection(trend.dropna().index)

    scores = {}
    for t in common:
        if close_row[t] < min_price:
            continue
        if adv[t] < min_dollar_volume:
            continue
        if not trend[t]:
            continue
        if gap[t] < gap_threshold_pct:
            continue
        if avg_vol[t] <= 0 or volume_row[t] < avg_vol[t] * volume_spike_mult:
            continue
        scores[t] = 0.7 * gap[t] + 0.3 * (volume_row[t] / avg_vol[t] - 1)
    score = pd.Series(scores, dtype=float)
    if score.empty:
        return []
    return list(score.sort_values(ascending=False).head(max_names).index)
