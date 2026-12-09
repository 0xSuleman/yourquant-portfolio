---
title: VWAP session research
---

# Test the VWAP hypothesis before automating it

This earlier research compared five price and session rules on Binance ENA perpetuals using 15-minute candles. The rules covered inner and outer VWAP band re-entry, VWAP recapture, session range reclaim and session breakout. The research used training, validation and later periods and kept the failed baselines visible.

**All five unfiltered three-hour baselines had negative mean net R in each evaluation period.** The 2.01σ re-entry averaged −0.129R in training, −0.157R in validation and −0.146R in the later period. A separate flow and recovery study did not pass its preset validation gate. This case study demonstrates how to evaluate a rule before committing to automation.

![Historical study comparison of tested VWAP and session strategy families](assets/vwap-research.png)

*Historical research output. The chart summarizes the earlier Python study. The companion Pine strategy uses TradingView's broker emulator, different fill assumptions and loaded chart history.*

## Run the existing Pine strategy

Open **BINANCE:ENAUSDT.P** on standard **15-minute** candles. Paste the [existing VWAP Session Lab strategy](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/ena-vwap-session-lab.pine) in Pine Editor and select a signal family and available date range. Its defaults use 0.05% per fill, four ticks of slippage and limit penetration of one tick. The native Pine version excludes funding and flow filters. TradingView's compiler returned zero errors and warnings for this version on December 9, 2026.

The VWAP bands use the weighted candle-midpoint calculation from **VWAP Stdev Bands v2 Mod** by TheYangGuizi, based on SandroTurriate's VWAP. The strategy and test study apply separate entry and exit rules. The published file retains MPL 2.0.

[Portfolio](./)
