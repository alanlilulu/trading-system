# US Stock Strategy System

A local U.S. stock strategy system focused on **single-name equities**.

## What this project does
It now includes **two research strategies** for U.S. single-name equities:

### 1) Momentum rotation
- Downloads daily OHLCV data with `yfinance`
- Ranks a stock universe by medium-term momentum
- Applies a trend filter
- Rebalances weekly into the top N names

### 2) Event-driven continuation
- Uses **gap + volume spike** as a proxy for event / earnings surprise days
- Looks for names that gap up, trade above trend, and show unusual volume
- Holds for a short fixed window with stop-loss / take-profit rules
- Designed to approximate **post-event drift** research

Both strategies produce:
- trade log CSV
- equity curve CSV
- summary metrics in terminal

## Strategy ideas
### Momentum + trend-following
- Universe: configurable basket of U.S. stocks
- Signal: 20-day and 60-day returns
- Filter: price above 50-day moving average
- Regime: only take risk when SPY is above its 200-day moving average
- Rebalance: weekly

### Event-driven continuation
- Proxy event: overnight gap up + volume spike
- Filter: liquidity, trend, minimum price, optional market regime
- Exit: time stop, stop loss, or take profit
- Goal: test whether **post-surprise continuation** is tradable

This is a research starter, **not production trading infrastructure**.

## Setup
```bash
cd trading-system
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run_backtest.py
```

## Files
- `config.py` - strategy parameters
- `data.py` - market data download helpers
- `strategy.py` - signal generation and portfolio logic
- `backtest.py` - event-lite daily backtest loop
- `run_backtest.py` - entrypoint
- `outputs/` - generated CSV outputs

## Next steps
- Add transaction cost and slippage models
- Add fundamental or earnings-event filters
- Add paper trading broker adapter
- Add scheduler + daily signal generation
- Add dashboard / notebook analysis
