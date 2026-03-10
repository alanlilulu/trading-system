from __future__ import annotations

from event_config import BENCHMARK, END_DATE, START_DATE, UNIVERSE, MARKET_REGIME_MA, USE_MARKET_REGIME_FILTER, MIN_PRICE, MIN_DOLLAR_VOLUME, GAP_THRESHOLD_PCT, VOLUME_SPIKE_MULT, MAX_POSITIONS
from event_data import build_field_matrix, download_prices
from event_strategy import compute_event_candidates, market_regime_ok, rank_event_longs


def main():
    tickers = sorted(set(UNIVERSE + [BENCHMARK]))
    raw = download_prices(tickers, START_DATE, END_DATE)
    close = build_field_matrix(raw, tickers, 'Close')
    open_px = build_field_matrix(raw, tickers, 'Open')
    volume = build_field_matrix(raw, tickers, 'Volume')
    benchmark = close[BENCHMARK].dropna()
    stock_close = close[[c for c in close.columns if c != BENCHMARK]].dropna(how='all')
    stock_open = open_px[[c for c in open_px.columns if c != BENCHMARK]].dropna(how='all')
    stock_volume = volume[[c for c in volume.columns if c != BENCHMARK]].dropna(how='all')
    ind = compute_event_candidates(stock_open, stock_close, stock_volume, 50)
    last_date = stock_close.index[-1]
    regime = market_regime_ok(benchmark, MARKET_REGIME_MA, last_date) if USE_MARKET_REGIME_FILTER else True
    picks = rank_event_longs(last_date, stock_open.loc[last_date], stock_close.loc[last_date], stock_volume.loc[last_date], ind, MIN_PRICE, MIN_DOLLAR_VOLUME, GAP_THRESHOLD_PCT, VOLUME_SPIKE_MULT, MAX_POSITIONS) if regime else []
    print('DATE', last_date.date())
    print('REGIME', 'RISK_ON' if regime else 'RISK_OFF')
    if not picks:
        print('No event-driven long candidates today.')
    else:
        for i, t in enumerate(picks, start=1):
            gap = ind['gap'].loc[last_date, t] * 100
            print(f'{i}. {t} | close={stock_close.loc[last_date, t]:.2f} | gap={gap:.2f}%')


if __name__ == '__main__':
    main()
