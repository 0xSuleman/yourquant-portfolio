"""Rebuild the original market inputs using public Binance endpoints."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path

import pandas as pd

from fetch_data import BASE, COLS, END, START, audit, funding, get, parse_zip, recover_gaps
from paths import CACHE, OUT


DATASETS = {
    ("klines", "ENAUSDT", "15m"): "ENAUSDT_15m",
    ("klines", "ENAUSDT", "1m"): "ENAUSDT_1m",
    ("klines", "BTCUSDT", "15m"): "BTCUSDT_15m",
    ("premiumIndexKlines", "ENAUSDT", "15m"): "ENA_premium",
}
HERE = Path(__file__).resolve().parent
API = "https://fapi.binance.com/fapi/v1"


def inputs():
    def download(receipt):
        relative = Path(receipt["path"])
        cache_path = CACHE / "raw" / relative
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if cache_path.exists():
            with cache_path.open("rb") as handle:
                digest = file_digest(handle, "sha256").hexdigest()
        else:
            response = get(f"{BASE}{relative.as_posix()}")
            response.raise_for_status()
            digest = sha256(response.content).hexdigest()
            if digest == receipt["sha256"]:
                cache_path.write_bytes(response.content)
        if digest != receipt["sha256"]:
            raise ValueError(f"Binance archive differs from the recorded snapshot: {relative}")
        return relative, cache_path

    receipts = json.loads((HERE / "binance-archives.json").read_text())
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(download, receipts))


def repairs(bars, interval):
    step = 60_000 if interval == "1m" else 900_000
    rows = []
    for timestamp in json.loads((HERE / "repair-intervals.json").read_text()):
        start = pd.Timestamp(timestamp).value // 1_000_000
        response = get(f"{API}/klines", {
            "symbol": "ENAUSDT", "interval": interval, "startTime": start,
            "endTime": start + 899_999, "limit": 15,
        })
        response.raise_for_status()
        patch = response.json()
        if [int(row[0]) for row in patch] != list(range(start, start + 900_000, step)):
            raise ValueError(f"Incomplete REST repair for {interval} at {timestamp}")
        rows.extend(patch)
    frame = pd.DataFrame(rows, columns=COLS).apply(pd.to_numeric)
    frame["time"] = pd.to_datetime(frame.time, unit="ms", utc=True)
    frame = frame.set_index("time")
    if not frame.index.isin(bars.index).all():
        raise ValueError(f"Missing archive ranges for {interval} repairs")
    bars.loc[frame.index, frame.columns] = frame
    return bars


def main():
    files = inputs()
    reports = []
    for (kind, symbol, interval), name in DATASETS.items():
        data = [parse_zip(path) for relative, path in files if relative.parts[1:4] == (kind, symbol, interval)]
        bars = pd.concat(data).sort_index()
        bars = bars[(bars.index >= START) & (bars.index < END)]
        bars, _ = recover_gaps(bars, kind, symbol, interval, name)
        if name in {"ENAUSDT_15m", "ENAUSDT_1m"}:
            bars = repairs(bars, interval)
        reports.append(audit(bars, "1min" if interval == "1m" else "15min", name))
        bars.to_pickle(CACHE / f"{name}.pkl")
    metrics = pd.concat([
        parse_zip(path, metrics=True) for relative, path in files if relative.parts[1] == "metrics"
    ]).sort_index()
    metrics = metrics[~metrics.index.duplicated(keep="last")]
    metrics = metrics[(metrics.index >= START) & (metrics.index < END)]
    metrics.to_pickle(CACHE / "metrics.pkl")
    reports.append({"name": "metrics", "rows": len(metrics)})
    reports.append({"name": "funding", "rows": len(funding())})
    (OUT / "rebuild-data-quality.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
