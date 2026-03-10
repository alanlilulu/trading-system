from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd

from config import (
    BENCHMARK,
    COMMISSION_BPS,
    FAST_LOOKBACK,
    INITIAL_CAPITAL,
    MARKET_REGIME_MA,
    MIN_PRICE,
    REBALANCE_FREQUENCY,
    SLOW_LOOKBACK,
    STOP_LOSS_PCT,
    TOP_N,
    TREND_MA,
    USE_MARKET_REGIME_FILTER,
)
from strategy import compute_indicators, market_regime_ok, rank_universe


@dataclass
class Position:
    shares: float
    entry_price: float


def run_backtest(close: pd.DataFrame, benchmark_close: pd.Series):
    indicators = compute_indicators(close, FAST_LOOKBACK, SLOW_LOOKBACK, TREND_MA)
    rebalance_dates = set(pd.date_range(close.index.min(), close.index.max(), freq=REBALANCE_FREQUENCY))

    cash = INITIAL_CAPITAL
    positions: dict[str, Position] = {}
    equity_curve = []
    trades = []

    for date in close.index:
        prices = close.loc[date].dropna()
        if prices.empty:
            continue

        # Stop loss checks
        to_exit = []
        for ticker, pos in positions.items():
            if ticker in prices.index and prices[ticker] <= pos.entry_price * (1 - STOP_LOSS_PCT):
                to_exit.append(ticker)
        for ticker in to_exit:
            px = prices[ticker]
            pos = positions.pop(ticker)
            proceeds = pos.shares * px
            cost = proceeds * COMMISSION_BPS / 10000
            cash += proceeds - cost
            trades.append({'date': date, 'ticker': ticker, 'side': 'SELL_STOP', 'price': px, 'shares': pos.shares, 'cash_after': cash})

        # Weekly rebalance
        if date in rebalance_dates:
            regime_ok = True
            if USE_MARKET_REGIME_FILTER:
                regime_ok = market_regime_ok(benchmark_close, MARKET_REGIME_MA, date)

            target_names = []
            if regime_ok:
                target_names = rank_universe(
                    prices,
                    indicators['ma'].loc[date],
                    indicators['fast'].loc[date],
                    indicators['slow'].loc[date],
                    MIN_PRICE,
                    TOP_N,
                )

            # sell names not in target
            for ticker in list(positions.keys()):
                if ticker not in target_names and ticker in prices.index:
                    px = prices[ticker]
                    pos = positions.pop(ticker)
                    proceeds = pos.shares * px
                    cost = proceeds * COMMISSION_BPS / 10000
                    cash += proceeds - cost
                    trades.append({'date': date, 'ticker': ticker, 'side': 'SELL_REBAL', 'price': px, 'shares': pos.shares, 'cash_after': cash})

            portfolio_value = cash + sum(pos.shares * prices.get(t, pos.entry_price) for t, pos in positions.items())
            current_names = [t for t in positions.keys() if t in prices.index]
            missing = [t for t in target_names if t not in current_names]
            if missing:
                target_weight = 1.0 / max(len(target_names), 1)
                for ticker in missing:
                    px = prices.get(ticker)
                    if pd.isna(px) or px <= 0:
                        continue
                    budget = portfolio_value * target_weight
                    shares = budget / px
                    cost = budget * COMMISSION_BPS / 10000
                    if cash >= budget + cost:
                        cash -= budget + cost
                        positions[ticker] = Position(shares=shares, entry_price=px)
                        trades.append({'date': date, 'ticker': ticker, 'side': 'BUY', 'price': px, 'shares': shares, 'cash_after': cash})

        equity = cash + sum(pos.shares * prices.get(t, pos.entry_price) for t, pos in positions.items())
        equity_curve.append({'date': date, 'equity': equity, 'cash': cash, 'positions': len(positions)})

    return pd.DataFrame(equity_curve), pd.DataFrame(trades)


def summarize_performance(equity_curve: pd.DataFrame) -> dict:
    ec = equity_curve.copy().set_index('date')
    rets = ec['equity'].pct_change().dropna()
    total_return = ec['equity'].iloc[-1] / ec['equity'].iloc[0] - 1
    annualized_return = (1 + total_return) ** (252 / max(len(rets), 1)) - 1 if len(rets) > 0 else 0.0
    vol = rets.std() * (252 ** 0.5) if len(rets) > 1 else 0.0
    sharpe = (rets.mean() / rets.std()) * (252 ** 0.5) if len(rets) > 1 and rets.std() > 0 else 0.0
    running_max = ec['equity'].cummax()
    drawdown = ec['equity'] / running_max - 1
    max_drawdown = drawdown.min()
    return {
        'final_equity': float(ec['equity'].iloc[-1]),
        'total_return_pct': float(total_return * 100),
        'annualized_return_pct': float(annualized_return * 100),
        'annualized_vol_pct': float(vol * 100),
        'sharpe': float(sharpe),
        'max_drawdown_pct': float(max_drawdown * 100),
    }


def save_outputs(equity_curve: pd.DataFrame, trades: pd.DataFrame, outdir: str = 'outputs'):
    Path(outdir).mkdir(exist_ok=True)
    equity_curve.to_csv(Path(outdir) / 'equity_curve.csv', index=False)
    trades.to_csv(Path(outdir) / 'trades.csv', index=False)
