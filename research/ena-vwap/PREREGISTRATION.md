# ENA VWAP rerun registration

Registered on 11 December 2026 before executing the rerun. The earlier results, the two protocol files, and the selection receipts already existed. This registration fixes the replay of that work. The later period is a chronological check on previously studied data.

## Hypothesis and data

Can any of the archived 15-minute VWAP and session rules for Binance USD-M ENAUSDT perpetual survive the recorded training and validation thresholds after fees, slippage and funding? A separate check asks how one previously identified flow variant changes under fixed execution costs.

Use the original cleaned Binance snapshot and the same archived Python signal and fill logic. Signals become available at the 15-minute close. The simulator uses the next open, native one-minute price paths, one-tick target penetration, stop-first handling inside an ambiguous minute, and actual settled funding. Base fees are 5 basis points per fill. Adverse slippage is 2 basis points with a minimum of one tick. Each phase starts with simulated equity of 10,000 USDT, 0.5% planned risk and a 1× notional cap.

All ranges use UTC, with an inclusive start and exclusive end.

| Phase | Start | End |
| --- | --- | --- |
| Training | 2024-05-01 00:00 | 2026-01-01 00:00 |
| Validation | 2026-01-01 00:00 | 2026-07-01 00:00 |
| Later check | 2026-07-01 00:00 | 2026-10-31 00:00 |

The archived engine uses a three-hour embargo at the beginning and end of every phase. Discovery applies an additional right-edge restriction to six hours before the end for its maximum six-hour hold. Flow uses the engine's three-hour right edge.

## Gates fixed before rerun

| Experiment | Distinct configurations | Required training trades | Required validation trades | Mean net R | Minimum validation profit factor |
| --- | ---: | ---: | ---: | --- | ---: |
| Discovery | 90 | 100 | 50 | Greater than zero in training and validation | 1.10 |
| Flow and recovery | 64 | 100 | 50 | Greater than zero in training and validation | 1.15 |

Discovery spans five signal families, three holds and six contexts. Flow spans two families, two targets, two stops, four contexts and two holds. Run all configurations across all three phases, including zero-trade rows. Rank eligible configurations by validation mean net R and write the choice before the later-phase runs. With no qualifying configuration, publish the failure and leave the selection empty.

## Cost fixture and run count

Use the previously examined flow variant `outer201_full_ATR_absorb_12`. Its rule, admission threshold, stop, target and planned R denominator stay fixed. Take the base-case row from the main flow grid. Rerun the same variant under three execution scenarios in every phase.

| Scenario | Fee per fill | Adverse slippage |
| --- | ---: | ---: |
| Slippage stress | 5 bp | 5 bp |
| Fee and slippage stress | 10 bp | 5 bp |
| Low fee sensitivity | 2 bp | 2 bp |

The denominator is 154 strategy configurations across two experiments. The expected execution count is 270 discovery evaluations plus 192 flow evaluations plus 9 cost-sensitivity evaluations, for 471 total. Diagnostics and reproducibility checks are recorded separately from this strategy count. The older sweep, dynamic work, and their own sensitivities are separate experiments.

Publish both complete grids, the recorded gate decisions, the cost fixture, and the archived protocol receipts. Compare the rerun with the original saved tables and report mismatches without adjusting the gate. A finish with zero survivors is a completed result.

The ledger format follows [Ayan Jain’s public method](https://github.com/Finance-broski/graveyard/blob/main/METHOD.md). The ENA rules and evidence belong to this portfolio.
