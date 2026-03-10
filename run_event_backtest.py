from __future__ import annotations

from event_backtest import run_event_backtest, save_outputs, summarize_performance
from event_config import BENCHMARK, END_DATE, START_DATE, UNIVERSE
from event_data import build_field_matrix, download_prices


def main():
    tickers = sorted(set(UNIVERSE + [BENCHMARK]))
    raw = download_prices(tickers, START_DATE, END_DATE)
    close = build_field_matrix(raw, tickers, 'Close')
    open_px = build_field_matrix(raw, tickers, 'Open')
    volume = build_field_matrix(raw, tickers, 'Volume')

    benchmark_close = close[BENCHMARK].dropna()
    stock_close = close[[c for c in close.columns if c != BENCHMARK]].dropna(how='all')
    stock_open = open_px[[c for c in open_px.columns if c != BENCHMARK]].dropna(how='all')
    stock_volume = volume[[c for c in volume.columns if c != BENCHMARK]].dropna(how='all')

    equity_curve, trades = run_event_backtest(stock_open, stock_close, stock_volume, benchmark_close)
    save_outputs(equity_curve, trades)
    summary = summarize_performance(equity_curve)

    print('=== Event Strategy Summary ===')
    for k, v in summary.items():
        print(f'{k}: {v:.2f}' if isinstance(v, float) else f'{k}: {v}')
    print(f'trades: {len(trades)}')
    print('outputs written to trading-system/outputs_event/')


if __name__ == '__main__':
    main()
