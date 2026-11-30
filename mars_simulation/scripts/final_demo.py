"""Final presentation demo: heater burnout on the Mars greenhouse, with and without the fail-safe.

The heater dies at tick 300 for 72 h (stuck at 0 W). Both runs use the same sensors, monitor,
controllers and fault; the only difference is safety.FailSafeSupervisor. The cabin temperature
comes from the thermal model in HybridPlant, so the Mars night cold is real in both runs.

    python scripts/final_demo.py            # live BioSim on localhost:8009
    python scripts/final_demo.py --fake     # FakePlant, no server
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from interface import BioSimClient, BioSimPlant, Fault  # noqa: E402
from interface.plant import FakePlant, HybridPlant  # noqa: E402
from safety.harness import run_scenario  # noqa: E402
from safety.requirements import evaluate  # noqa: E402

START, LENGTH, N_TICKS = 300, 72, 460
SAFE_MIN_C, SAFE_MAX_C = 7.0, 32.0
BURNOUT = [Fault(tick=START, kind="stuck", target="cmd.heater_W", params={"value": 0.0}, duration=LENGTH)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8009")
    ap.add_argument("--fake", action="store_true")
    args = ap.parse_args()

    if args.fake:
        make_plant = lambda: HybridPlant(plant=FakePlant(), sync_biosim_temperature=False)  # noqa: E731
    else:
        make_plant = lambda: HybridPlant(plant=BioSimPlant(BioSimClient(args.url)))  # noqa: E731

    runs = {}
    for label, failsafe in (("without fail-safe", False), ("with fail-safe", True)):
        print(f"running {label} ...", flush=True)
        records, fs = run_scenario(BURNOUT, n_ticks=N_TICKS, failsafe=failsafe, make_plant=make_plant)
        runs[label] = (records, fs)

    off, _ = runs["without fail-safe"]
    on, fs = runs["with fail-safe"]
    temp = lambda r: r["truth"]["gh.temp_truth_C"]  # noqa: E731
    lamps = lambda r: r["applied"].get("cmd.crop_power_W", 0.0)  # noqa: E731

    print(f"\nHeater burnout from tick {START} to {START + LENGTH}. Safe cabin range {SAFE_MIN_C:g}-{SAFE_MAX_C:g} °C.\n")
    print(f"{'tick':>5}  {'no fail-safe °C':>15}  {'fail-safe °C':>12}  {'mode':>10}  {'lamps W':>8}")
    for i in list(range(START - 4, START + LENGTH + 12, 4)):
        if i >= len(on):
            break
        mode = fs.history.get(on[i]["tick"], {}).get("mode", "") if fs else ""
        print(f"{on[i]['tick']:5d}  {temp(off[i]):15.1f}  {temp(on[i]):12.1f}  {mode:>10}  {lamps(on[i]):8.0f}")

    print()
    for label, (records, sup) in runs.items():
        temps = [temp(r) for r in records]
        safe = SAFE_MIN_C <= min(temps) and max(temps) <= SAFE_MAX_C
        failed = [r.req.id for r in evaluate(records, sup) if not r.passed]
        print(f"{label:18s} cabin {min(temps):6.1f} .. {max(temps):5.1f} °C   "
              f"{'SAFE' if safe else 'UNSAFE'}   requirements failed: {', '.join(failed) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
