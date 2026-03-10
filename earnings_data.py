from __future__ import annotations

import pandas as pd
import yfinance as yf


def fetch_earnings_dates(ticker: str, limit: int = 24) -> pd.DataFrame:
    tk = yf.Ticker(ticker)
    df = tk.get_earnings_dates(limit=limit)
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=['ticker', 'earnings_date', 'eps_estimate', 'reported_eps', 'surprise_pct'])
    out = df.reset_index().rename(columns={'Earnings Date': 'earnings_date', 'EPS Estimate': 'eps_estimate', 'Reported EPS': 'reported_eps', 'Surprise(%)': 'surprise_pct'})
    out['ticker'] = ticker
    out['event_date'] = pd.to_datetime(out['earnings_date']).dt.tz_localize(None).dt.normalize()
    return out[['ticker', 'earnings_date', 'event_date', 'eps_estimate', 'reported_eps', 'surprise_pct']]


def fetch_earnings_for_universe(tickers: list[str], limit: int = 24) -> pd.DataFrame:
    parts = []
    for t in tickers:
        try:
            parts.append(fetch_earnings_dates(t, limit=limit))
        except Exception:
            continue
    if not parts:
        return pd.DataFrame(columns=['ticker', 'earnings_date', 'event_date', 'eps_estimate', 'reported_eps', 'surprise_pct'])
    return pd.concat(parts, ignore_index=True)
