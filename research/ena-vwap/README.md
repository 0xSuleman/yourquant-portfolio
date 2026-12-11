# ENA VWAP rerun

**Zero of 154 configurations passed their selection gate.** This rerun reproduces two October 2026 experiments on Binance USD-M ENAUSDT perpetual data. The December registration fixed the inputs, gates and number of runs before execution. All three historical windows had already been studied. [Pre-run registration at commit `39b1a55`](https://github.com/0xSuleman/yourquant-portfolio/blob/39b1a55a8c6510cacbc44900c2f7bd91cf3746f1/research/ena-vwap/PREREGISTRATION.md)

## Dates and results

All dates are at 00:00 UTC. The start is inclusive and the end is exclusive.

| Phase | Start | End |
| --- | --- | --- |
| Training | 2024-05-01 | 2026-01-01 |
| Validation | 2026-01-01 | 2026-07-01 |
| Later check | 2026-07-01 | 2026-10-31 |

Both grids required at least 100 training trades, 50 validation trades, and strictly positive mean net R in training and validation. Discovery required validation profit factor of at least 1.10. Flow and recovery required 1.15. The runners wrote the eligibility decisions before running the later window. [Original discovery protocol](protocols/discovery-protocol.json) · [Original flow protocol](protocols/flow-sequence-protocol.json)

| Experiment | Strategy configurations | Evaluations | Eligible |
| --- | ---: | ---: | ---: |
| [Discovery](results/discovery-results.csv) | 90 | 270 | 0 |
| [Flow and recovery](results/flow-sequence-results.csv) | 64 | 192 | 0 |
| [Execution-cost checks](results/cost-fixture.csv) | One already counted above | 9 | |
| Total | 154 | 471 | 0 |

The rerun reproduced all 462 archived grid rows, including zero-trade runs, and the nine cost checks. Both recorded selections were empty. [Discovery selection](results/discovery-selection-before-later.json) · [Flow selection](results/flow-selection-before-later.json) · [Run receipt and SHA-256 hashes](results/run-receipt.json)

## Cost fixture

The archived `outer201_full_ATR_absorb_12` flow variant kept its signal, stop, target and planned R denominator across all four scenarios. It took 111 training trades, 36 validation trades and 28 later trades in each scenario. Its base validation profit factor was 1.080. Both that and the validation trade count fell below the flow gate.

| Fee per fill / adverse slippage | Training mean net R | Validation mean net R | Later mean net R |
| --- | ---: | ---: | ---: |
| 5 / 2 bp (base) | +0.112 | +0.041 | +0.159 |
| 5 / 5 bp | +0.068 | −0.019 | +0.098 |
| 10 / 5 bp | −0.024 | −0.136 | −0.024 |
| 2 / 2 bp | +0.168 | +0.111 | +0.232 |

Fifteen-minute signals enter at the next open. The simulator uses native one-minute price paths, one-tick target penetration, stop-first handling when both levels are touched in a minute, and settled funding. The model applies a one-tick minimum to adverse slippage. Queue position and market depth are outside the model. [Fixture metrics](results/cost-fixture.csv) · [700 trade records including the base run](results/cost-fixture-trades.csv)

## Reproduce

Run these commands from this directory using Python 3.12.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
yq_ena_run_dir=$(mktemp -d)
.venv/bin/python run.py "$yq_ena_run_dir"
.venv/bin/python verify.py "$yq_ena_run_dir/results"
YOURQUANT_ENA_RUN_ROOT="$yq_ena_run_dir" .venv/bin/python -m unittest discover -s . -p 'test_research.py'
```

The data builder downloads public Binance archives and checks them against the recorded hashes. Public REST data fills archive gaps and supplies five recorded repair intervals and funding history. The published rerun used the fingerprinted October input snapshot. A separate rebuild from those same cached archives and live REST matched the October inputs on the fields used by the simulator. All 17 timing and execution tests passed. [Archive manifest](binance-archives.json) · [Original input fingerprints](original-cache-sha256.json) · [Binance data documentation](https://github.com/binance/binance-public-data/)

The selection record follows [Ayan Jain’s public Graveyard method](https://github.com/Finance-broski/graveyard/blob/main/METHOD.md). [Portfolio case study](https://0xsuleman.github.io/yourquant-portfolio/research.html)
