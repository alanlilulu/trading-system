from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd

from event_config import (
    COMMISSION_BPS,
    GAP_THRESHOLD_PCT,
    HOLD_DAYS,
    INITIAL_CAPITAL,
    MARKET_REGIME_MA,
    MAX_NEW_POSITIONS_PER_DAY,
    MAX_POSITIONS,
    MIN_DOLLAR_VOLUME,
    MIN_PRICE,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    USE_MARKET_REGIME_FILTER,
    VOLUME_SPIKE_MULT,
    TREND_MA,
)
from event_strategy import compute_event_candidates, market_regime_ok, rank_event_longs


@dataclass
class Position:
    shares: float
    entry_price: float
    entry_date: pd.Timestamp
    hold_days: int = 0


def run_event_backtest(open_px: pd.DataFrame, close_px: pd.DataFrame, volume: pd.DataFrame, benchmark_close: pd.Series):
    indicators = compute_event_candidates(open_px, close_px, volume, TREND_MA)
    cash = INITIAL_CAPITAL
    positions: dict[str, Position] = {}
    trades = []
    equity_curve = []

    for date in close_px.index:
        close_row = close_px.loc[date].dropna()
        open_row = open_px.loc[date].dropna() if date in open_px.index else pd.Series(dtype=float)
        volume_row = volume.loc[date].dropna() if date in volume.index else pd.Series(dtype=float)
        if close_row.empty:
            continue

        # manage open positions
        exits = []
        for t, pos in positions.items():
            if t not in close_row.index:
                continue
            px = close_row[t]
            pos.hold_days += 1
            if px <= pos.entry_price * (1 - STOP_LOSS_PCT):
                exits.append((t, 'SELL_STOP', px))
            elif px >= pos.entry_price * (1 + TAKE_PROFIT_PCT):
                exits.append((t, 'SELL_TP', px))
            elif pos.hold_days >= HOLD_DAYS:
                exits.append((t, 'SELL_TIME', px))

        for t, side, px in exits:
            if t not in positions:
                continue
            pos = positions.pop(t)
            proceeds = pos.shares * px
            cost = proceeds * COMMISSION_BPS / 10000
            cash += proceeds - cost
            trades.append({'date': date, 'ticker': t, 'side': side, 'price': px, 'shares': pos.shares, 'cash_after': cash})

        regime_ok = True
        if USE_MARKET_REGIME_FILTER:
            regime_ok = market_regime_ok(benchmark_close, MARKET_REGIME_MA, date)

        available_slots = max(0, MAX_POSITIONS - len(positions))
        if regime_ok and available_slots > 0 and not open_row.empty and not volume_row.empty:
            candidates = rank_event_longs(
                date,
                open_row,
                close_row,
                volume_row,
                indicators,
                MIN_PRICE,
                MIN_DOLLAR_VOLUME,
                GAP_THRESHOLD_PCT,
                VOLUME_SPIKE_MULT,
                min(available_slots, MAX_NEW_POSITIONS_PER_DAY),
            )
            portfolio_value = cash + sum(pos.shares * close_row.get(t, pos.entry_price) for t, pos in positions.items())
            slots = max(1, min(len(candidates), available_slots)) if candidates else 0
            for t in candidates:
                if t in positions or t not in close_row.index:
                    continue
                budget = portfolio_value / max(MAX_POSITIONS, 1)
                px = close_row[t]
                shares = budget / px
                cost = budget * COMMISSION_BPS / 10000
                if cash >= budget + cost:
                    cash -= budget + cost
                    positions[t] = Position(shares=shares, entry_price=px, entry_date=date)
                    trades.append({'date': date, 'ticker': t, 'side': 'BUY_EVENT', 'price': px, 'shares': shares, 'cash_after': cash})

        equity = cash + sum(pos.shares * close_row.get(t, pos.entry_price) for t, pos in positions.items())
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
    return {
        'final_equity': float(ec['equity'].iloc[-1]),
        'total_return_pct': float(total_return * 100),
        'annualized_return_pct': float(annualized_return * 100),
        'annualized_vol_pct': float(vol * 100),
        'sharpe': float(sharpe),
        'max_drawdown_pct': float(drawdown.min() * 100),
    }


def save_outputs(equity_curve: pd.DataFrame, trades: pd.DataFrame, outdir: str = 'outputs_event'):
    Path(outdir).mkdir(exist_ok=True)
    equity_curve.to_csv(Path(outdir) / 'equity_curve.csv', index=False)
    trades.to_csv(Path(outdir) / 'trades.csv', index=False)
