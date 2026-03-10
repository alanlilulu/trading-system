from __future__ import annotations

from data import build_close_matrix, download_prices
from backtest import run_backtest, save_outputs, summarize_performance
from config import BENCHMARK, END_DATE, START_DATE, UNIVERSE


def main():
    tickers = sorted(set(UNIVERSE + [BENCHMARK]))
    raw = download_prices(tickers, START_DATE, END_DATE)
    close = build_close_matrix(raw, tickers)
    benchmark_close = close[BENCHMARK].dropna()
    stock_close = close[[c for c in close.columns if c != BENCHMARK]].dropna(how='all')

    equity_curve, trades = run_backtest(stock_close, benchmark_close)
    save_outputs(equity_curve, trades)
    summary = summarize_performance(equity_curve)

    print('=== Strategy Summary ===')
    for k, v in summary.items():
        print(f'{k}: {v:.2f}' if isinstance(v, float) else f'{k}: {v}')
    print(f'trades: {len(trades)}')
    print('outputs written to trading-system/outputs/')


if __name__ == '__main__':
    main()
