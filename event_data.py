from __future__ import annotations

import pandas as pd
import yfinance as yf


def download_prices(tickers: list[str], start: str, end: str | None = None) -> pd.DataFrame:
    return yf.download(
        tickers=tickers,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        group_by='ticker',
        threads=True,
    )


def build_field_matrix(raw: pd.DataFrame, tickers: list[str], field: str) -> pd.DataFrame:
    out = {}
    for ticker in tickers:
        if ticker in raw.columns.get_level_values(0):
            out[ticker] = raw[(ticker, field)].copy()
    return pd.DataFrame(out).sort_index().dropna(how='all')
