---
title: ENA VWAP research
description: Exact UTC splits, pre-run selection gates, and the complete results from the ENA VWAP rerun.
---

# ENA VWAP session study

**None of the 154 strategy configurations passed.** The December 11 rerun reproduced 270 discovery evaluations, 192 flow and recovery evaluations, and 9 additional cost checks. It used Binance USD-M ENAUSDT perpetual data, 15-minute signals, and native one-minute execution paths. Every configuration appears in the published results, including runs with zero trades.

## Dates and selection gates

| Phase | UTC start, inclusive | UTC end, exclusive |
| --- | --- | --- |
| Training | May 1, 2024, 00:00 | January 1, 2026, 00:00 |
| Validation | January 1, 2026, 00:00 | July 1, 2026, 00:00 |
| Later check | July 1, 2026, 00:00 | October 31, 2026, 00:00 |

Both grids required at least 100 training trades, 50 validation trades, and positive mean net R in both periods. Minimum validation profit factor was **1.10 for discovery** and **1.15 for flow and recovery**. The runner recorded eligibility before evaluating the later period. Base execution used 5 bp fees per fill, 2 bp adverse slippage with a one-tick minimum, and historical funding.

The October study reused these historical periods across experiments. The December commit fixed the protocol before the rerun, after the October outcomes were already known. See the [pre-run commit](https://github.com/0xSuleman/yourquant-portfolio/blob/39b1a55a8c6510cacbc44900c2f7bd91cf3746f1/research/ena-vwap/PREREGISTRATION.md) and [run record](https://github.com/0xSuleman/yourquant-portfolio/tree/main/research/ena-vwap).

## Three-hour baselines

Mean net R per trade, using each rule without an entry context filter. One R is the planned loss per unit estimated when the signal closes.

| Rule | Training | Validation | Later |
| --- | ---: | ---: | ---: |
| 1.28σ re-entry | −0.159 | −0.230 | −0.099 |
| 2.01σ re-entry | −0.129 | −0.157 | −0.146 |
| VWAP recapture | −0.127 | −0.159 | −0.253 |
| Session reclaim | −0.204 | −0.071 | −0.154 |
| Session breakout | −0.070 | −0.182 | −0.188 |

![Original comparison of five VWAP and session rules](assets/vwap-research.png)

## Why the flow lead failed

The outer-band re-entry paired adverse taker flow with a final-five-minute recovery. It averaged **+0.041R** in validation, with **36 trades** and a profit factor of **1.080**. It missed both the trade-count and profit-factor thresholds. At **10 bp per fill and 5 bp slippage**, mean net R fell to **−0.136R** in validation. The execution stress kept the entry rules and planned R denominator fixed.

[Discovery results](https://github.com/0xSuleman/yourquant-portfolio/blob/main/research/ena-vwap/results/discovery-results.csv) · [Flow results](https://github.com/0xSuleman/yourquant-portfolio/blob/main/research/ena-vwap/results/flow-sequence-results.csv) · [Cost fixture and reproduction instructions](https://github.com/0xSuleman/yourquant-portfolio/tree/main/research/ena-vwap)

## Explore the companion Pine strategy

Open **BINANCE:ENAUSDT.P** on standard **15-minute** candles, then paste the [VWAP Session Lab strategy](https://github.com/0xSuleman/yourquant-portfolio/blob/main/tradingview/ena-vwap-session-lab.pine) into Pine Editor. The companion uses TradingView’s own broker emulator, available chart history, 0.05% fees per fill, four ticks of slippage, and one tick of limit penetration. It covers price and session signals. The Python rerun supplies the full flow, funding, and native one-minute execution research. TradingView reported zero compiler errors and warnings for the companion on December 9, 2026.

The VWAP bands use the weighted candle-midpoint calculation from **VWAP Stdev Bands v2 Mod** by TheYangGuizi, based on SandroTurriate’s VWAP. The published Pine file retains MPL 2.0.

[Portfolio](./)
