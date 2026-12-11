"""Verify run coverage, execution ledgers and the two recorded selections."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd


PHASES = ("train", "validation", "later")
FIELDS = [
    "entry_ms", "exit_ms", "entry", "exit", "side", "quantity", "net_pnl",
    "risk_per_unit", "net_R", "fee_per_unit", "funding_per_unit",
    "equity_before", "equity_after",
]


def verify_ledger(path, row):
    if row.trades == 0:
        if path.read_text().strip():
            raise ValueError(f"Unexpected trades in {path.name}")
        return
    t = pd.read_csv(path, usecols=FIELDS)
    if len(t) != row.trades:
        raise ValueError(f"Trade count mismatch in {path.name}")
    net = t.side * (t.exit - t.entry) - t.fee_per_unit - t.funding_per_unit
    np.testing.assert_allclose(t.net_pnl, t.quantity * net, atol=1e-8)
    np.testing.assert_allclose(t.net_R, net / t.risk_per_unit, atol=1e-10)
    np.testing.assert_allclose(t.equity_after, t.equity_before + t.net_pnl, atol=1e-8)
    np.testing.assert_allclose(t.equity_before, np.r_[10000, t.equity_after.iloc[:-1]])
    np.testing.assert_allclose(t.net_pnl.sum(), row.return_pct * 100, atol=1e-8)
    np.testing.assert_allclose(t.net_R.mean(), row.mean_net_R, atol=1e-12)
    if (t.exit_ms < t.entry_ms).any() or (t.entry_ms.iloc[1:].to_numpy() < t.exit_ms.iloc[:-1]).any():
        raise ValueError(f"Trade ordering mismatch in {path.name}")


def verify_grid(results, prefix, protocol_file, selection_file, trade_prefix, total, pf):
    table = pd.read_csv(results / f"{prefix}-results.csv")
    configs = sorted(set(table.name))
    if len(configs) != total or sorted(zip(table.phase, table.name)) != sorted(product(PHASES, configs)):
        raise ValueError(f"Missing or duplicate {prefix} evaluation")
    receipt = json.loads((results / selection_file).read_text())
    assert receipt["protocol_sha256"] == sha256((results / protocol_file).read_bytes()).hexdigest()
    assert receipt["number_variants"] == total
    train = table[table.phase.eq("train")].set_index("name")
    val = table[table.phase.eq("validation")].set_index("name").reindex(train.index)
    passes = (train.trades >= 100) & (val.trades >= 50)
    passes &= (train.mean_net_R > 0) & (val.mean_net_R > 0) & (val.profit_factor >= pf)
    ranking = sorted([(float(v), n) for n, v in val.loc[passes, "mean_net_R"].items()], reverse=True)
    assert [name for _, name in ranking] == [name for _, name in receipt["eligible"]]
    assert receipt["selected"] == (ranking[0][1] if ranking else None)
    for row in table.itertuples(index=False):
        verify_ledger(results / f"{trade_prefix}-{row.phase}-{row.name}.csv", row)
    return {"configs": total, "runs": len(table), "eligible": len(ranking)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    r = args.results
    discovery = verify_grid(
        r, "discovery", "discovery-protocol.json", "discovery-selection-before-later.json",
        "discovery-trades", 90, 1.10,
    )
    flow = verify_grid(
        r, "flow-sequence", "flow-sequence-protocol.json", "flow-selection-before-later.json",
        "flow-trades", 64, 1.15,
    )
    costs = pd.read_csv(r / "cost-fixture.csv")
    expected = {"slippage_stress": (5, 5), "fee_and_slippage_stress": (10, 5), "low_fee_sensitivity": (2, 2)}
    assert sorted(zip(costs.phase, costs.scenario)) == sorted(product(PHASES, expected))
    for row in costs.itertuples(index=False):
        assert row.name == "outer201_full_ATR_absorb_12"
        assert (row.fee_bps, row.slippage_bps) == expected[row.scenario]
        verify_ledger(r / f"cost-trades-{row.phase}-{row.scenario}.csv", row)
    print(json.dumps({
        "discovery": discovery, "flow": flow, "cost_runs": len(costs),
        "total_runs": discovery["runs"] + flow["runs"] + len(costs),
    }, indent=2))


if __name__ == "__main__":
    main()
