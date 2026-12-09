---
title: Script library
description: Source and installation notes for 14 TradingView Pine scripts and 11 MetaTrader 5 indicators and Expert Advisors.
---

# Trading script library

**14 TradingView scripts · 11 MetaTrader 5 scripts**

Download the source, choose a script to inspect, or run an example with your own chart data. The library contains more than 1,000 lines of Pine and more than 1,300 lines of MQL5, including the shared MT5 risk engine.

- [Download all Pine source files](assets/yourquant-pine-suite.zip)
- [Download MT5 source and compiled EX5 files](assets/yourquant-mt5-suite.zip)
- [Compare execution costs in the browser Replay Lab](lab.html#cost-study)

## TradingView Pine

### Indicators and alerts

- **[Donchian Close Alerts](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/donchian-alerts.pine)**. Confirms a close outside the prior channel and emits a JSON event ID based on symbol, timeframe, bar and direction.
- **[Confirmed Trend Matrix](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/confirmed-trend-matrix.pine)**. Compares three completed higher timeframes using EMA slope and ATR-normalized distance. Use it on a chart timeframe below all three configured context periods.
- **[Anchored VWAP Reclaims](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/anchored-vwap-reclaims.pine)**. Computes weighted mean and dispersion with a day, week, month or manual anchor. Alerts require a close back inside the outer band.
- **[Previous Day Sweep Map](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/previous-day-sweep-map.pine)**. Maps prior daily levels on an intraday chart, checks ATR-based penetration and rejection, and flags bars that touch both sides.
- **[Volatility Compression Lab](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/volatility-compression-lab.pine)**. Tracks Bollinger bandwidth and ATR percentiles. A release requires a minimum compression run, a time limit and an optional price break.
- **[Confirmed Market Structure](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/confirmed-structure-ledger.pine)**. Marks when a confirmed swing becomes known and when a subsequent close breaks it. Keeps a bounded history of annotated breaks.
- **[Relative Strength Benchmark](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/indicators/relative-strength-benchmark.pine)**. Normalizes the log price ratio against a chosen benchmark and flags unmatched bars. Use instruments with overlapping sessions.

### Strategies and research

- **[Cohort Attribution Lab](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/strategies/cohort-attribution-lab.pine)**. Tags each order by its signal window, tallies costs and trade outcomes, and reconciles closed-trade P&L to the platform total. Use its earlier-only and later-only modes for independent-account comparisons. The combined mode shares account equity, and changing the dates does not create a genuinely unseen sample.
- **[Donchian Breakout Replay](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/donchian-strategy.pine)**. Uses the alert indicator's exact channel trigger, models next-bar entry, and puts ATR brackets around the simulated fill.
- **[Opening Range Execution](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/strategies/opening-range-execution.pine)**. Validates the complete opening range, limits entry to one signal per session and submits a scheduled flatten. Use 5-minute candles for the default 09:30–10:00 New York range. A flatten requires usable chart bars at or after the chosen time.
- **[Robust Median Reversion](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/strategies/robust-location-reversion.pine)**. Builds median and MAD bands using the same preceding observation window. Applies an ADX filter and supports a median exit, target, stop and maximum hold.
- **[HTF Breakout Scale-Out](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/strategies/htf-breakout-scaleout.pine)**. Pairs an intraday breakout with confirmed higher timeframe trend and slope, then places two simulated profit targets with a shared risk distance. Choose a size that can support partial exits.
- **[ATR-Risk Trend Model](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/strategies/atr-risk-budget-trend.pine)**. Sizes simulated Supertrend reversals using tick size, contract size and account currency. Applies a notional cap and a trailing stop that only tightens.
- **[ENA VWAP Session Lab](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/ena-vwap-session-lab.pine)**. Compares five rule families on standard 15-minute Binance ENA perpetual candles. The [research case study](research.html) documents the earlier Python evaluation and its failed baselines.

### Run a Pine script

Open a chart in TradingView and paste one complete `.pine` file into Pine Editor. Select **Add to chart**. You can review a strategy under **Strategy Tester**, or create an indicator alert from a condition it exposes. Recreate TradingView alerts after changing settings or source. Start with ordinary candles and review the script's data, timeframe, session and cost assumptions before comparing results.

The multi-timeframe examples use the completed higher timeframe pattern in [TradingView’s other data and timeframes docs](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/). A TradingView signal marker and a simulated broker fill can occur on different bars.

## MetaTrader 5

### Chart indicators

- **[Session Range Map](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Indicators/YQSessionRangeMap.mq5)**. Tracks an opening range in broker server time and only plots the high, low and midpoint after all required closed candles have arrived. Default setup is M15 with an 08:00–08:30 range.
- **[Anchored VWAP](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Indicators/YQAnchoredVWAP.mq5)**. Supports day, week, month and fixed anchors with weighted online variance. Choose real volume only on a feed that supplies it. Tick count is the default.
- **[Donchian Close Map](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Indicators/YQDonchianCloseMap.mq5)**. Plots the prior range and confirmed close markers. An optional alert latches to the last closed bar and suppresses alerts from historical reloads.
- **[Trend Regime](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Indicators/YQTrendRegime.mq5)**. Combines EMA separation, slope and directional movement. Color indicates agreement above the ADX threshold; the raw score remains visible.
- **[Realized Volatility Rank](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Indicators/YQRealizedVolatilityRank.mq5)**. Estimates per-bar log-return dispersion and ranks it against prior observations. It shows compression and expansion thresholds and handles ties explicitly.

### Expert Advisors

- **[EMA/RSI Pullback](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/YourQuantPullback.mq5)**. Combines EMA direction, an RSI recovery and ATR exits. Includes its own size and order checks.
- **[Channel Breakout](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Experts/YQChannelBreakout.mq5)**. Compares the close to two consecutive prior-channel states. Filters on range width and optional relative tick volume.
- **[CCI Confirmation](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Experts/YQCCIConfirmation.mq5)**. Waits for a CCI threshold recovery and a separate price confirmation candle. Can require the confirmation to clear the trigger candle’s extreme.
- **[Bollinger Re-Entry](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Experts/YQBollingerReEntry.mq5)**. Requires a return inside the band in a low-ADX regime. Minimum range and maximum candle-body filters limit the setups it evaluates.
- **[Opening Range](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Experts/YQOpeningRange.mq5)**. Validates broker-time M15 range data and accepts only the first eligible break during that day's configured entry period. Position exits use the risk engine's bracket or holding limit.
- **[Context MACD](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/Experts/YQContextMACD.mq5)**. Checks a completed MACD cross against a higher timeframe EMA regime that was available at the signal candle's close. Skips stale context.

The five new EAs share the [tester risk engine](https://github.com/0xSuleman/yourquant-portfolio/blob/main/metatrader/YourQuantTester.mqh). It checks existing exposure, spread, stop distance, lot increments and margin. It also tracks elapsed bars, daily entry counts and account equity. Each skipped or rejected order records a reason in the tester log. The equity lock stops new entries after a threshold; it does not close positions or guarantee a maximum realized loss.

### Run an MT5 example

1. In MT5, open **File → Open Data Folder** and extract the MT5 ZIP there so the archive's `MQL5` tree merges with the existing folder.
2. Refresh the Navigator or restart MT5. The indicators appear under **Indicators → YourQuant**. The new EAs appear under **Expert Advisors → YourQuant → Experts**.
3. Run an EA from **View → Strategy Tester**. Select a broker symbol with usable history and keep the default M15 signal frame for the first run. Examine the Journal for skips, margin or volume constraints, and test results. Set the appropriate broker server timezone for the opening range.
4. To edit an EA, open its `.mq5` file in MetaEditor and leave `YourQuantTester.mqh` in the parent folder. The included EX5 files target x64 MetaTrader 5.

The EA examples initialize only in Strategy Tester. The chart indicators can run in an ordinary MT5 chart and have no order placement. MetaTrader sources use the [MQL5 CopyBuffer reference](https://www.mql5.com/en/docs/series/copybuffer) and [OrderCalcProfit reference](https://www.mql5.com/en/docs/trading/ordercalcprofit) for indicator alignment and stop-size estimates.

## Verification and scope

TradingView's Pine compiler accepted all 14 scripts with no errors or warnings. MetaEditor built all 11 MT5 entries with no errors or warnings. Those checks verify compilation. Each strategy still needs a runtime backtest with stated symbol, timeframe, history, fills and costs before evaluating outcomes. No live orders or profitability results are shown for the new suite.

YourQuant source is published under the [MIT License](https://github.com/0xSuleman/yourquant-portfolio/blob/main/LICENSE). The existing ENA VWAP script retains [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/) and its prior research attribution.
