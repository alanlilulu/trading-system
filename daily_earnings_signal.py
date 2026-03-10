from __future__ import annotations

from earnings_backtest import MIN_POST_EARNINGS_RETURN_PCT, MIN_SURPRISE_PCT, build_earnings_signal_table
from earnings_data import fetch_earnings_for_universe
from event_config import BENCHMARK, END_DATE, START_DATE, UNIVERSE, USE_MARKET_REGIME_FILTER, MARKET_REGIME_MA
from event_data import build_field_matrix, download_prices
from event_strategy import market_regime_ok


def main():
    tickers = sorted(set(UNIVERSE + [BENCHMARK]))
    raw = download_prices(tickers, START_DATE, END_DATE)
    close = build_field_matrix(raw, tickers, 'Close')
    open_px = build_field_matrix(raw, tickers, 'Open')
    benchmark = close[BENCHMARK].dropna()
    stock_close = close[[c for c in close.columns if c != BENCHMARK]].dropna(how='all')
    stock_open = open_px[[c for c in open_px.columns if c != BENCHMARK]].dropna(how='all')
    earnings = fetch_earnings_for_universe(UNIVERSE, limit=8)
    signal_table = build_earnings_signal_table(earnings, stock_open, stock_close)
    last_date = stock_close.index[-1]
    regime = market_regime_ok(benchmark, MARKET_REGIME_MA, last_date) if USE_MARKET_REGIME_FILTER else True
    day = signal_table[(signal_table['event_date'] == last_date) & (signal_table['surprise_pct'] >= MIN_SURPRISE_PCT) & (signal_table['post_earnings_return_pct'] >= MIN_POST_EARNINGS_RETURN_PCT)].sort_values(['surprise_pct', 'post_earnings_return_pct'], ascending=False)
    print('DATE', last_date.date())
    print('REGIME', 'RISK_ON' if regime else 'RISK_OFF')
    if (not regime) or day.empty:
        print('No real earnings-drift long candidates today.')
    else:
        for i, row in enumerate(day.itertuples(), start=1):
            print(f"{i}. {row.ticker} | surprise={row.surprise_pct:.2f}% | post_earnings_move={row.post_earnings_return_pct:.2f}% | close={row.close:.2f}")


if __name__ == '__main__':
    main()
