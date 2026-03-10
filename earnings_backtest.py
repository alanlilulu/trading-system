from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd

from event_config import COMMISSION_BPS, HOLD_DAYS, INITIAL_CAPITAL, MARKET_REGIME_MA, MAX_NEW_POSITIONS_PER_DAY, MAX_POSITIONS, STOP_LOSS_PCT, TAKE_PROFIT_PCT, USE_MARKET_REGIME_FILTER
from event_strategy import market_regime_ok

MIN_SURPRISE_PCT = 3.0
MIN_POST_EARNINGS_RETURN_PCT = 2.0
MIN_PRICE = 10.0


@dataclass
class Position:
    shares: float
    entry_price: float
    entry_date: pd.Timestamp
    hold_days: int = 0


def build_earnings_signal_table(earnings_df: pd.DataFrame, open_px: pd.DataFrame, close_px: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in earnings_df.iterrows():
        ticker = r['ticker']
        event_date = pd.Timestamp(r['event_date'])
        if ticker not in close_px.columns or ticker not in open_px.columns:
            continue
        if event_date not in close_px.index:
            idx = close_px.index.searchsorted(event_date)
            if idx >= len(close_px.index):
                continue
            event_date = close_px.index[idx]
        try:
            prev_idx = close_px.index.get_loc(event_date) - 1
            if prev_idx < 0:
                continue
        except KeyError:
            continue
        prev_date = close_px.index[prev_idx]
        prev_close = close_px.at[prev_date, ticker]
        event_close = close_px.at[event_date, ticker]
        if pd.isna(prev_close) or pd.isna(event_close) or prev_close <= 0:
            continue
        post_ret = event_close / prev_close - 1
        rows.append({
            'ticker': ticker,
            'event_date': event_date,
            'surprise_pct': r.get('surprise_pct'),
            'post_earnings_return_pct': post_ret * 100,
            'close': event_close,
        })
    return pd.DataFrame(rows)


def run_earnings_backtest(close_px: pd.DataFrame, benchmark_close: pd.Series, signal_table: pd.DataFrame):
    cash = INITIAL_CAPITAL
    positions: dict[str, Position] = {}
    trades = []
    equity_curve = []
    events_by_day = {d: g.copy() for d, g in signal_table.groupby('event_date')}

    for date in close_px.index:
        close_row = close_px.loc[date].dropna()
        if close_row.empty:
            continue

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

        if regime_ok and date in events_by_day and len(positions) < MAX_POSITIONS:
            day_events = events_by_day[date].copy()
            day_events = day_events[
                (day_events['surprise_pct'] >= MIN_SURPRISE_PCT) &
                (day_events['post_earnings_return_pct'] >= MIN_POST_EARNINGS_RETURN_PCT) &
                (day_events['close'] >= MIN_PRICE)
            ].sort_values(['surprise_pct', 'post_earnings_return_pct'], ascending=False)
            candidates = list(day_events['ticker'].head(min(MAX_NEW_POSITIONS_PER_DAY, MAX_POSITIONS - len(positions))))
            portfolio_value = cash + sum(pos.shares * close_row.get(t, pos.entry_price) for t, pos in positions.items())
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
                    trades.append({'date': date, 'ticker': t, 'side': 'BUY_EARNINGS', 'price': px, 'shares': shares, 'cash_after': cash})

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


def save_outputs(equity_curve: pd.DataFrame, trades: pd.DataFrame, outdir: str = 'outputs_earnings'):
    Path(outdir).mkdir(exist_ok=True)
    equity_curve.to_csv(Path(outdir) / 'equity_curve.csv', index=False)
    trades.to_csv(Path(outdir) / 'trades.csv', index=False)
