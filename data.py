from __future__ import annotations

import pandas as pd
import yfinance as yf


def download_prices(tickers: list[str], start: str, end: str | None = None) -> pd.DataFrame:
    data = yf.download(
        tickers=tickers,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        group_by='ticker',
        threads=True,
    )
    return data


def build_close_matrix(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    closes = {}
    for ticker in tickers:
        if ticker in raw.columns.get_level_values(0):
            series = raw[(ticker, 'Close')].copy()
            closes[ticker] = series
    df = pd.DataFrame(closes).sort_index()
    return df.dropna(how='all')


def build_volume_matrix(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    volumes = {}
    for ticker in tickers:
        if ticker in raw.columns.get_level_values(0):
            series = raw[(ticker, 'Volume')].copy()
            volumes[ticker] = series
    return pd.DataFrame(volumes).sort_index().dropna(how='all')
