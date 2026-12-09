---
title: MetaTrader 5 pullback EA
---

# Turn an EMA/RSI pullback into an MT5 test

[Browse the script library](scripts.html) for the full MetaTrader 5 suite and download.

I built an Expert Advisor around a 20/50 EMA trend filter and 14-period RSI. In an uptrend, RSI crossing above 45 on a completed bar is the long trigger. In a downtrend, crossing below 55 is the short trigger. The EA evaluates once when the next bar's data is available.

- [Editable MQL5 source](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/YourQuantPullback.mq5)
- [Compiled EX5](https://github.com/0xSuleman/yourquant-portfolio/raw/refs/heads/main/metatrader/YourQuantPullback.ex5)
- Stop based on ATR and broker minimum distance. Take profit is a multiple of the rounded stop distance, subject to that same minimum.
- Position size uses estimated stop loss in account currency, capped and rounded down to lot increments. Spread and existing positions can block entry. The journal records trade rejections and skipped signals.
- The EA checks for the Strategy Tester environment during initialization. Quoted stop risk excludes commissions, gap risk and fill slippage.

## Reproduce

Open **File → Open Data Folder** in MT5, place the EA under **MQL5/Experts**, compile with MetaEditor or use the supplied executable, and refresh the Navigator. Open **View → Strategy Tester**, select the EA and EURUSD M15, and choose a period with broker history and **Every tick based on real ticks**. Review the Journal for rejections and spread or volume guards. For a controlled comparison, keep the symbol, period, deposit, spread model and data source fixed.

MetaEditor generated the published EX5 on December 9, 2026. A [public MetaTrader gold history lookup](https://www.metatrader.com/en/symbols/xauusd) used the MetaTrader market data MCP during research. Broker history and symbol limits for a specific EA simulation come from the MT5 terminal.

[MT5 Strategy Tester documentation](https://www.mql5.com/en/docs/runtime/testing) · [Portfolio](./)
