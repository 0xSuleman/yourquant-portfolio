"""Rerun the registered variant at three additional execution-cost settings."""
import json

import pandas as pd

from research import CACHE, OUT, Simulator, Variant, stats


def main():
    bars = pd.read_pickle(CACHE / "features.pkl")
    candidates = pd.read_pickle(CACHE / "flow-sequence-candidates.pkl")
    funding = pd.DataFrame(json.loads((CACHE / "funding.json").read_text()))
    funding.index = pd.to_datetime(funding.fundingTime.astype("int64"), unit="ms", utc=True)
    funding = funding.sort_index()
    sim = Simulator(bars, candidates, funding)
    sim.c = candidates[
        candidates.family.eq("outer201") & candidates.target_mode.eq("full")
        & candidates.stop_mode.eq("ATR") & candidates.absorb_then_reclaim
    ]
    variant = Variant("outer201_full_ATR_absorb_12", hold=12, min_rr=0.5, veto=False)
    protocol = json.loads((OUT / "flow-sequence-protocol.json").read_text())
    scenarios = [
        ("slippage_stress", 5, 5),
        ("fee_and_slippage_stress", 10, 5),
        ("low_fee_sensitivity", 2, 2),
    ]
    rows = []
    for phase, bounds in protocol["windows"].items():
        for scenario, fee, slippage in scenarios:
            trades = sim.run(variant, *bounds, fee=fee / 10_000, slippage=slippage / 10_000)
            trades.to_csv(OUT / f"cost-trades-{phase}-{scenario}.csv", index=False)
            rows.append({
                "phase": phase, "name": variant.name, "scenario": scenario,
                "fee_bps": fee, "slippage_bps": slippage, **stats(trades),
            })
    pd.DataFrame(rows).to_csv(OUT / "cost-fixture.csv", index=False)


if __name__ == "__main__":
    main()
