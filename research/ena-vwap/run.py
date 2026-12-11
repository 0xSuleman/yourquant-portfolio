"""Run the committed ENA protocol in a new working directory."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdir", type=Path, help="empty directory for inputs and generated results")
    parser.add_argument("--original-cache", type=Path, help="local trusted October cache, verified before use")
    args = parser.parse_args()
    root = args.workdir.resolve()
    if root.exists() and any(root.iterdir()):
        parser.error("workdir must be empty")
    cache, results = root / "cache", root / "results"
    cache.mkdir(parents=True)
    results.mkdir()
    env = {**os.environ, "YOURQUANT_ENA_RUN_ROOT": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    for protocol in sorted((HERE / "protocols").glob("*.json")):
        shutil.copyfile(protocol, results / protocol.name)

    if args.original_cache:
        receipts = json.loads((HERE / "original-cache-sha256.json").read_text())
        for name, expected in receipts.items():
            source = args.original_cache / name
            with source.open("rb") as handle:
                digest = file_digest(handle, "sha256").hexdigest()
            if digest != expected:
                raise ValueError(f"Original-cache fingerprint mismatch for {name}")
            shutil.copyfile(source, cache / name)
    else:
        subprocess.run([sys.executable, str(HERE / "prepare.py")], check=True, env=env)

    subprocess.run(
        [sys.executable, "-c", "from research import features; features()"],
        check=True, cwd=HERE, env=env,
    )
    for script in ("discover_strategy.py", "find_flow_alpha.py", "cost_fixture.py"):
        subprocess.run([sys.executable, str(HERE / script)], check=True, env=env)
    print(f"Generated results: {results}")


if __name__ == "__main__":
    main()
