# YourQuant | Trading software portfolio

I turn written trading rules into TradingView alerts, reproducible strategy tests, and MetaTrader 5 Expert Advisors. Each example includes editable source and the rules needed to review it.

[Browse the script library](https://0xsuleman.github.io/yourquant-portfolio/scripts.html). It includes 14 Pine scripts and 11 MT5 programs, editable source, and compiled EX5 downloads.

| What you need | Example | Evidence |
| --- | --- | --- |
| Alerts that agree with the chart | [Donchian Close Alerts](docs/tradingview.md#confirmed-alerts) | Pine v6 compiler check and a stable alert ID for each confirmed bar |
| A strategy that uses the indicator's signals | [Donchian Breakout Replay](docs/tradingview.md#companion-strategy) | Same channel rule, explicit next-bar fills, ATR brackets and transaction costs |
| Review how the model handles fills and costs | [Interactive Strategy Replay Lab](https://0xsuleman.github.io/yourquant-portfolio/lab.html) | Seeded OHLC scenarios, trade ledger, stop-gap and dual-touch policies, cost sensitivity and CSV export |
| An EA with risk controls and diagnostics | [EMA/RSI Pullback EA](docs/metatrader.md) | Editable MQL5, MetaEditor binary and Strategy Tester instructions |
| Evidence before automating a hypothesis | [ENA VWAP Session Study](docs/research.md) | Exact UTC splits, committed gates, 154 configurations, [complete rerun and cost fixture](research/ena-vwap) |
| Multi-timeframe chart workflows | [Fenie](https://github.com/0xSuleman/Fenie) | Existing public TradingView extension |

[Browse the portfolio](https://0xsuleman.github.io/yourquant-portfolio/) · [Buyer demand and project selection](docs/market-research.md)

These are independent engineering examples. Backtests are simulations. The MT5 Expert Advisors run in Strategy Tester.

## Source use

The YourQuant source is available under the [MIT License](LICENSE). The existing ENA strategy retains its [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/) terms. The research writeup credits the VWAP calculation it builds on.
