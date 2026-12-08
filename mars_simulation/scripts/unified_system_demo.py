#!/usr/bin/env python3
"""Unified Mars Greenhouse CPS Demonstration: All Subsystems Cooperating.

Integrates the full stack on main through interface.loop.run():
1. Atmosphere & Thermal: HVACTemperatureController + AtmosphereSensorLayer +
   AtmosphereTemperatureMonitor (CUSUM + fused_temp_C + heater/CO2 diagnostics)
2. Water & Root Zone: IrrigationController(root_zone_monitor=RootZoneMonitor()) +
   RootZoneSensorLayer + RootZoneMonitor diagnostics in obs (rz.faults)
3. Lighting & Power: LightingController + LightSensorLayer + LightingActuatorLayer +
   PowerBudgetSupervisor(reserve_Wh=10000.0)
4. Formal Fail-Safe & STL Verification: FailSafeSupervisor (SensorGuard, 4-mode non-Zeno
   automaton, protocols P1-P6, discrete-time CBF) + safety.requirements.evaluate()

Usage:
    python scripts/unified_system_demo.py          # Offline HybridPlant(FakePlant)
    python scripts/unified_system_demo.py --live   # Live BioSim server on localhost:8009
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from actuators import (  # noqa: E402
    LAMP_KEY,
    AtmosphereActuatorLayer,
    LightingActuatorLayer,
    chain_actuator_layers,
)
from controllers import (  # noqa: E402
    HVACTemperatureController,
    IrrigationController,
    LightingController,
)
from estimators import (  # noqa: E402
    AtmosphereTemperatureMonitor,
    MonitorInLoop,
    PowerWaterMonitor,
    PowerWaterMonitorInLoop,
    ReservoirEstimator,
    RootZoneMonitor,
)
from interface import (  # noqa: E402
    BioSimClient,
    BioSimPlant,
    FakePlant,
    Fault,
    TickLogger,
    run,
)
from interface.plant import HybridPlant  # noqa: E402
from safety import FailSafeSupervisor  # noqa: E402
from safety.requirements import evaluate, report  # noqa: E402
from sensors import (  # noqa: E402
    AtmosphereSensorLayer,
    LightSensorLayer,
    RootZoneSensorLayer,
    chain_sensor_layers,
    light_key,
)
from supervisors import PowerBudgetSupervisor  # noqa: E402


def hold_co2(obs: Dict[str, Any]) -> Dict[str, float]:
    """Proportional CO2 hold near 1200 ppm (does not touch lamp power)."""
    co2 = obs.get("gh.co2_ppm")
    mol = 0.0 if co2 is None else (1200.0 - float(co2)) * 1e-6 * 2050.0
    return {"cmd.co2_inject_mol": max(0.0, min(5.0, mol))}


class RootZoneMonitorInLoop:
    """Publishes rz.faults and rz.level_L into obs before FailSafeSupervisor runs."""

    def __init__(self, inner_supervisor):
        self.inner = inner_supervisor
        self.est = ReservoirEstimator()
        self.mon = RootZoneMonitor()
        self._last_cap = 0.0

    def sensor_layer(self, obs: Dict[str, Any], ctx) -> Dict[str, Any]:
        e = self.est.update(obs, self._last_cap)
        rz = self.mon.update(
            obs.get("crop.s0.root_zone_L"),
            e,
            obs.get("gh.co2_ppm"),
            obs.get("crop.biomass_store_kg"),
        )
        return {**obs, **rz}

    def supervisor(self, obs: Dict[str, Any], per_controller: Dict[str, Dict[str, float]], ctx) -> Dict[str, float]:
        commands = self.inner(obs, per_controller, ctx)
        self._last_cap = float(commands.get("cmd.crop_water_L", 0.0))
        return commands


def build_faults() -> List[Fault]:
    """Compound multi-subsystem fault schedule across CO2, root zone, heater, solar, and PAR."""
    return [
        Fault(tick=25, kind="bias", target="gh.co2_ppm", params={"offset": -400.0}, duration=30),
        Fault(tick=40, kind="dropout", target="crop.s0.root_zone_L", duration=35),
        Fault(tick=70, kind="stuck", target="cmd.heater_W", params={"value": 0.0}, duration=50),
        Fault(tick=85, kind="malfunction", target="Solar_Array",
              params={"intensity": "SEVERE_MALF", "length": "PERMANENT_MALF"}, duration=35),
        Fault(tick=135, kind="bias", target=light_key(0), params={"offset": -15.0}, duration=30),
    ]


def run_unified_demo(live: bool = False, url: str = "http://localhost:8009", ticks: int = 200) -> int:
    if live:
        plant = HybridPlant(plant=BioSimPlant(BioSimClient(url)))
        backend = f"Live BioSim ({url})"
    else:
        plant = HybridPlant(plant=FakePlant(), sync_biosim_temperature=False)
        backend = "Offline HybridPlant(FakePlant)"

    power_sup = PowerBudgetSupervisor(reserve_Wh=10000.0)
    fs = FailSafeSupervisor(inner_supervisor=power_sup)
    pw_loop = PowerWaterMonitorInLoop(PowerWaterMonitor(), inner_supervisor=fs)
    rz_loop = RootZoneMonitorInLoop(inner_supervisor=pw_loop.supervisor)
    monitor = AtmosphereTemperatureMonitor(
        temp_sensor_sigma_C=0.15,
        temp_model_sigma_C=0.25,
        temp_shift_C=1.0,
        temp_h_sigmas=4.0,
        heater_degraded_ratio=0.95,
    )
    atmo_loop = MonitorInLoop(monitor, inner_supervisor=rz_loop.supervisor)

    sensor_layer = chain_sensor_layers(
        AtmosphereSensorLayer(seed=42),
        RootZoneSensorLayer(seed=42),
        LightSensorLayer(seed=42),
        atmo_loop.sensor_layer,
        rz_loop.sensor_layer,
        pw_loop.sensor_layer,
    )
    actuator_layer = chain_actuator_layers(AtmosphereActuatorLayer(), LightingActuatorLayer())

    controllers = {
        "hvac": HVACTemperatureController(setpoint_C=22.0),
        "irrigation": IrrigationController(root_zone_monitor=RootZoneMonitor()),
        "lighting": LightingController(),
        "co2": hold_co2,
    }

    faults = build_faults()
    log = TickLogger()
    run(
        plant,
        controllers,
        ticks,
        sensor_layer=sensor_layer,
        supervisor=atmo_loop.supervisor,
        actuator_layer=actuator_layer,
        fault_schedule=faults,
        logger=log,
    )

    print("=" * 84)
    print(f"UNIFIED MARS GREENHOUSE CPS DEMO | {backend} | {ticks} ticks")
    print("=" * 84)
    print(f"{'tick':>5}  {'T_ext':>7}  {'T_true':>7}  {'CO2':>7}  {'rz_L':>6}  {'batt_kWh':>8}  {'lamps_W':>7}  {'mode':>10}")
    sample_ticks = sorted(set(range(0, ticks, 15)) | {25, 40, 70, 85, 100, 120, 135, 165, ticks - 1})
    for t in sample_ticks:
        if t >= len(log.records):
            continue
        r = log.records[t]
        tr = r["truth"]
        mode = fs.history.get(r["tick"], {}).get("mode", "")
        print(
            f"{r['tick']:5d}  {tr['mars.temp_ext_C']:7.1f}  {tr['gh.temp_truth_C']:7.1f}  "
            f"{tr['gh.co2_ppm']:7.0f}  {tr['crop.s0.reservoir_L']:6.2f}  "
            f"{tr['power.store_level'] / 1000.0:8.1f}  {r['applied'].get(LAMP_KEY, 0.0):7.0f}  {mode:>10}"
        )

    results = evaluate(log.records, fs)
    print("\n" + report(results))
    failed = [r for r in results if r.applicable and not r.passed]
    passed = sum(1 for r in results if r.applicable and r.passed)
    total = sum(1 for r in results if r.applicable)
    print(f"\nSummary: {passed}/{total} applicable STL requirements passed.")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Unified Mars Habitat CPS Demonstration")
    ap.add_argument("--live", action="store_true", help="Run against live BioSim server")
    ap.add_argument("--url", default="http://localhost:8009", help="BioSim server URL")
    ap.add_argument("--ticks", type=int, default=200, help="Ticks to simulate (default: 200)")
    args = ap.parse_args()
    return run_unified_demo(live=args.live, url=args.url, ticks=args.ticks)


if __name__ == "__main__":
    sys.exit(main())
