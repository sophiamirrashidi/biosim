"""Open-loop temperature experiment: how BioSim lettuce yield responds to cabin temperature.

Analogous to scripts/light_experiment.py. Holds lamps at full LED light (729 W), CO2 near
1200 ppm, and irrigation at 20 L/tick while holding BioSim's Greenhouse temperature constant at
each target setpoint for one 28-day cycle (700 ticks).

    python scripts/temperature_experiment.py [--url http://localhost:8009]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from interface import BioSimClient, BioSimPlant, FakePlant, TickLogger, bindings, run  # noqa: E402

TEMPS_C = (0.0, 5.0, 7.0, 10.0, 15.0, 18.0, 22.0, 25.0, 29.0, 32.0, 35.0)
N_TICKS = 700
FULL_W = bindings.full_light_W(10.0, 295.14)


def run_at_temp(url: str, temp_C: float, ticks: int = N_TICKS) -> float:
    """Returns harvest_kg for one lettuce cycle held at temp_C."""
    client = BioSimClient(url)
    plant = BioSimPlant(client)
    log = TickLogger()

    def ctrl(obs):
        mol = max(0.0, min(5.0, (1200.0 - obs["gh.co2_ppm"]) * 1e-6 * 2050.0))
        return {"cmd.crop_power_W": FULL_W, "cmd.crop_water_L": 20.0, "cmd.co2_inject_mol": mol}

    plant.reset()
    client.set_environment_temperature(bindings.GREENHOUSE, float(temp_C))
    # run() calls reset() by default, so pass reset=False after pinning temperature
    final = run(plant, {"atmo": ctrl}, ticks, logger=log, reset=False)

    truth = [r["truth"] for r in log.records]
    harvest_kg = 0.0
    for prev, cur in zip(truth, truth[1:]):
        if cur["crop.biomass_store_kg"] > prev["crop.biomass_store_kg"]:
            harvest_kg = cur["crop.biomass_store_kg"] - prev["crop.biomass_store_kg"]
            break
    if harvest_kg == 0.0:
        harvest_kg = float(final.get("crop.biomass_store_kg", 0.0))
    return harvest_kg


def sweep(url: str, temps: Tuple[float, ...] = TEMPS_C, ticks: int = N_TICKS) -> List[Tuple[float, float]]:
    return [(t, run_at_temp(url, t, ticks)) for t in temps]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8009")
    ap.add_argument("--ticks", type=int, default=N_TICKS)
    args = ap.parse_args()

    try:
        BioSimClient(args.url).list_sims()
    except Exception as e:
        print(f"Cannot reach BioSim at {args.url}: {e}\nStart it with: docker compose up biosim-server")
        return 1

    rows = sweep(args.url, TEMPS_C, args.ticks)
    peak = max(kg for _, kg in rows) or 1.0
    print(f"BioSim live temperature sweep ({args.ticks} ticks, full LED light, 1200 ppm CO2)\n")
    print(f"{'Temp (°C)':>10s}  {'Harvest (kg)':>12s}  {'% of Peak':>10s}  {'Band'}")
    for t, kg in rows:
        band = "growth (18–25)" if 18.0 <= t <= 25.0 else ("survival (7–32)" if 7.0 <= t <= 32.0 else "outside SSR-01")
        print(f"{t:10.1f}  {kg:12.2f}  {100.0 * kg / peak:9.1f}%  {band}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
