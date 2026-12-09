---
title: TradingView alerts and strategy
---

# One signal rule for alerts and backtests

[Browse the script library](scripts.html) for the full TradingView suite and download.

I implemented a Donchian breakout as two Pine v6 scripts. The indicator marks the candle that actually confirmed the breakout. The companion strategy uses the same marker rule and models the fill separately.

[Open the interactive Replay Lab](lab.html) to inspect the same signal rule under synthetic trend, range, and gap scenarios. The lab includes its own documented order model and a downloadable ledger.

## Confirmed alerts

The channel uses the highs and lows of the preceding 20 bars. A long requires the close to cross above that prior channel high. A short requires a cross below the prior channel low. Both decisions wait for the bar to close, so an intrabar wick alone cannot generate a signal.

- [Indicator source](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/donchian-alerts.pine)
- Use a standard candlestick chart and add the indicator in Pine Editor.
- In TradingView, select an individual breakout condition for a readable alert, or select **Any alert() function call** to receive JSON. The event ID combines symbol, timeframe, bar open timestamp and side for downstream deduplication. Create a fresh alert after input changes.

![Illustrative alert artwork with a chart channel and entry markers](assets/02-indicator-alerts.png)

*Service illustration. The chart is a visual example rather than a screenshot of the Donchian script.*

## Companion strategy

- [Strategy source](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/donchian-strategy.pine)
- Add it to the same chart with the same lookback. Compare signal triangles by timestamp. The strategy skips entries while a position is open and can therefore show a signal triangle without a corresponding fill.
- Defaults are next available bar fills, 10% equity allocation, 0.05% commission per fill and two ticks of slippage. Each entry brackets its fill with a two ATR stop and a target at twice the stop distance. Tick rounding and the emulator's intrabar path can affect results.

![Illustrative strategy replay artwork showing entry and exit annotations](assets/03-strategy-backtest.png)

*Service illustration. Use TradingView Strategy Tester to reproduce a result for a specific symbol, timeframe and date range.*

Both scripts passed TradingView's Pine compiler with zero errors and zero warnings on December 9, 2026. This verifies compilation. Alert delivery and broker fills depend on the chosen setup.

[TradingView alert documentation](https://www.tradingview.com/pine-script-docs/concepts/alerts/) · [Portfolio](./)
