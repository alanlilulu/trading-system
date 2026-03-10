from __future__ import annotations

from earnings_backtest import build_earnings_signal_table, run_earnings_backtest, save_outputs, summarize_performance
from earnings_data import fetch_earnings_for_universe
from event_config import BENCHMARK, END_DATE, START_DATE, UNIVERSE
from event_data import build_field_matrix, download_prices


def main():
    tickers = sorted(set(UNIVERSE + [BENCHMARK]))
    raw = download_prices(tickers, START_DATE, END_DATE)
    close = build_field_matrix(raw, tickers, 'Close')
    open_px = build_field_matrix(raw, tickers, 'Open')
    benchmark_close = close[BENCHMARK].dropna()
    stock_close = close[[c for c in close.columns if c != BENCHMARK]].dropna(how='all')
    stock_open = open_px[[c for c in open_px.columns if c != BENCHMARK]].dropna(how='all')

    earnings = fetch_earnings_for_universe(UNIVERSE, limit=24)
    signal_table = build_earnings_signal_table(earnings, stock_open, stock_close)
    equity_curve, trades = run_earnings_backtest(stock_close, benchmark_close, signal_table)
    save_outputs(equity_curve, trades)
    summary = summarize_performance(equity_curve)

    print('=== Earnings Drift Strategy Summary ===')
    for k, v in summary.items():
        print(f'{k}: {v:.2f}' if isinstance(v, float) else f'{k}: {v}')
    print(f'earnings events loaded: {len(earnings)}')
    print(f'signal rows: {len(signal_table)}')
    print(f'trades: {len(trades)}')
    print('outputs written to trading-system/outputs_earnings/')


if __name__ == '__main__':
    main()
