#!/usr/bin/env python3
"""Live OpenMCT Showcase Runner for the Mars Greenhouse CPS.

Runs realistic fault-tolerance scenarios slowly against ``biosim-server`` so
the OpenMCT BioSim frontend (``http://localhost:9091``) renders crisp real-time
plots for screenshots and live demonstrations.

Usage examples:
    # Default flagship scenario: heater burnout + CBF night lamp rescue (~50s)
    python scripts/openmct_live_showcase.py --scenario burnout

    # Side-by-side failure baseline (freezes below 0 C without FailSafeSupervisor)
    python scripts/openmct_live_showcase.py --scenario burnout --no-failsafe

    # 5-day condensed global dust storm (solar collapse + battery protection)
    python scripts/openmct_live_showcase.py --scenario storm

    # Stealthy CO2 sensor bias (-400 ppm) vs SensorGuard hold
    python scripts/openmct_live_showcase.py --scenario co2_bias

    # Multi-subsystem compound fault & recovery showcase inside a single 2-min window
    python scripts/openmct_live_showcase.py --scenario showcase

    # Skip interactive Enter prompt (useful for scripted verification)
    python scripts/openmct_live_showcase.py --scenario burnout --no-pause --delay 0.05
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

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
)
from supervisors import PowerBudgetSupervisor  # noqa: E402


@dataclass(frozen=True)
class ScenarioSpec:
    name: str
    title: str
    default_ticks: int
    default_delay: float
    faults: Sequence[Fault]
    screenshot_modules: Sequence[str]
    milestone_notes: Dict[int, str]


def hold_co2(obs: Dict[str, Any]) -> Dict[str, float]:
    """Proportional CO2 controller targeting 1200 ppm."""
    co2 = obs.get("gh.co2_ppm")
    mol = 0.0 if co2 is None else (1200.0 - float(co2)) * 1e-6 * 2050.0
    return {"cmd.co2_inject_mol": max(0.0, min(5.0, mol))}


class RootZoneMonitorInLoop:
    """Publishes root-zone diagnostics into ``obs`` ahead of supervisors."""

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

    def supervisor(
        self,
        obs: Dict[str, Any],
        per_controller: Dict[str, Dict[str, float]],
        ctx,
    ) -> Dict[str, float]:
        commands = self.inner(obs, per_controller, ctx)
        self._last_cap = float(commands.get("cmd.crop_water_L", 0.0))
        return commands


def build_scenarios() -> Dict[str, ScenarioSpec]:
    return {
        "burnout": ScenarioSpec(
            name="burnout",
            title="Heater Burnout + CBF Thermal Lamp Rescue",
            default_ticks=140,
            default_delay=0.35,
            faults=[
                Fault(
                    tick=30,
                    kind="stuck",
                    target="cmd.heater_W",
                    params={"value": 0.0},
                    duration=70,
                ),
            ],
            screenshot_modules=[
                "Greenhouse -> temperature (holds 20.5-25 C with FailSafe; plunges <0 C without)",
                "Greenhouse_Heater -> Power Consumers -> Power_Store (drops to 0 W at tick 30)",
                "Lettuce_Bed -> Power Consumers -> Power_Store (CBF overrides lamps to ~2200 W at night)",
                "Power_Store -> currentLevel (shows thermal backup energy draw)",
            ],
            milestone_notes={
                0: "NOMINAL baseline: HVAC holds ~22 C, lamps follow day/night cycle",
                30: "FAULT INJECTED: cmd.heater_W stuck at 0 W -> CBF lamp rescue active",
                100: "FAULT CLEARED: heater online -> RECOVERY -> NOMINAL",
            },
        ),
        "storm": ScenarioSpec(
            name="storm",
            title="Global Dust Storm (Solar Collapse & Battery Reserve)",
            default_ticks=192,
            default_delay=0.25,
            faults=[
                Fault(
                    tick=24,
                    kind="malfunction",
                    target="Solar_Array",
                    params={"intensity": "SEVERE_MALF", "length": "PERMANENT_MALF"},
                    duration=120,
                ),
            ],
            screenshot_modules=[
                "Solar_Array -> Power Producers -> Power_Store (collapses to ~850-2700 W vs ~19,465 W peak)",
                "Power_Store -> currentLevel (shows energy dip & margin defended by PowerBudgetSupervisor)",
                "Lettuce_Bed -> Power Consumers -> Power_Store (load allocation alongside solar drop)",
                "Greenhouse -> temperature (maintained ~21-24 C despite solar deficit)",
            ],
            milestone_notes={
                0: "NOMINAL baseline: diurnal solar charging",
                24: "FAULT INJECTED: Solar_Array SEVERE_MALF (global dust storm)",
                144: "STORM CLEARED: Solar_Array recovers, battery recharges",
            },
        ),
        "co2_bias": ScenarioSpec(
            name="co2_bias",
            title="Stealth -400 ppm CO2 Sensor Bias vs SensorGuard",
            default_ticks=120,
            default_delay=0.35,
            faults=[
                Fault(
                    tick=25,
                    kind="bias",
                    target="gh.co2_ppm",
                    params={"offset": -400.0},
                    duration=50,
                ),
            ],
            screenshot_modules=[
                "Greenhouse -> co2Moles (held steady by SensorGuard; spikes without FailSafe)",
                "CO2_Injector -> CO2 Producers -> Greenhouse.CO2 (held safe vs runaway injection)",
                "CO2_Store -> currentLevel (preserved vs depleted when unprotected)",
            ],
            milestone_notes={
                0: "NOMINAL baseline: CO2 held near 1200 ppm",
                25: "FAULT INJECTED: -400 ppm CO2 sensor bias (step innovation check)",
                75: "FAULT CLEARED: sensor returns to normal",
            },
        ),
        "showcase": ScenarioSpec(
            name="showcase",
            title="Full Stack Multi-Fault Resilience Showcase",
            default_ticks=160,
            default_delay=0.35,
            faults=[
                Fault(tick=20, kind="bias", target="gh.co2_ppm", params={"offset": -400.0}, duration=30),
                Fault(tick=45, kind="stuck", target="cmd.heater_W", params={"value": 0.0}, duration=45),
                Fault(
                    tick=75,
                    kind="malfunction",
                    target="Solar_Array",
                    params={"intensity": "SEVERE_MALF", "length": "PERMANENT_MALF"},
                    duration=45,
                ),
            ],
            screenshot_modules=[
                "Greenhouse -> temperature & Greenhouse -> co2Moles",
                "Greenhouse_Heater -> Power Consumers -> Power_Store",
                "Lettuce_Bed -> Power Consumers -> Power_Store",
                "Solar_Array -> Power Producers -> Power_Store & Power_Store -> currentLevel",
            ],
            milestone_notes={
                0: "NOMINAL baseline",
                20: "FAULT 1: CO2 -400 ppm sensor bias (SensorGuard)",
                45: "FAULT 2: Heater burnout 0 W (CBF night lamp rescue)",
                75: "FAULT 3: Solar_Array SEVERE_MALF dust storm (PowerBudgetSupervisor)",
                120: "ALL FAULTS CLEARED: RECOVERY -> NOMINAL",
            },
        ),
    }


class PacedStreamLogger(TickLogger):
    """Logs records to TickLogger while pacing and printing live telemetry."""

    def __init__(
        self,
        spec: ScenarioSpec,
        fs: Optional[FailSafeSupervisor],
        delay: float,
        pause_ticks: Sequence[int],
        interactive: bool,
        log_path: Optional[Path] = None,
    ):
        super().__init__(path=log_path, keep_in_memory=True)
        self.spec = spec
        self.fs = fs
        self.delay = max(0.0, delay)
        self.pause_ticks = set(pause_ticks)
        self.interactive = interactive

    def write(self, record: Dict[str, Any]) -> None:
        super().write(record)
        tick = int(record["tick"])
        tr = record["truth"]
        applied = record.get("applied", {})
        mode = (
            self.fs.history.get(tick, {}).get("mode", "")
            if self.fs is not None
            else "NO-FAILSAFE"
        )
        faults = ",".join(f"{f['kind']}({f['target']})" for f in record.get("faults", [])) or "-"

        if tick in self.spec.milestone_notes:
            print(f"\n>>> [t={tick:3d}] {self.spec.milestone_notes[tick]}")

        if tick == 0:
            print(
                f"{'tick':>4}  {'T_ext':>6}  {'T_gh':>6}  {'heat_W':>7}  "
                f"{'lamp_W':>7}  {'solar_W':>7}  {'batt_kWh':>8}  {'CO2':>6}  {'mode':>11}  faults"
            )

        print(
            f"{tick:4d}  "
            f"{tr.get('mars.temp_ext_C', 0.0):6.1f}  "
            f"{tr.get('gh.temp_truth_C', 0.0):6.1f}  "
            f"{applied.get('cmd.heater_W', 0.0):7.0f}  "
            f"{applied.get(LAMP_KEY, 0.0):7.0f}  "
            f"{tr.get('power.solar_out', 0.0):7.0f}  "
            f"{tr.get('power.store_level', 0.0) / 1000.0:8.1f}  "
            f"{tr.get('gh.co2_ppm', 0.0):6.0f}  "
            f"{mode:>11}  "
            f"{faults}",
            flush=True,
        )

        if self.interactive and tick in self.pause_ticks:
            try:
                input(f"\n[PAUSED at tick {tick}] Take screenshot in OpenMCT, then press ENTER to continue...")
            except EOFError:
                pass

        if self.delay > 0.0:
            time.sleep(self.delay)


def print_openmct_guide(sim_id: Optional[int], spec: ScenarioSpec, openmct_url: str, failsafe: bool) -> None:
    mode_label = "PROTECTED (FailSafeSupervisor + PowerBudgetSupervisor)" if failsafe else "UNPROTECTED BASELINE (--no-failsafe)"
    print("=" * 88)
    print(f"OPENMCT LIVE SHOWCASE | {spec.name}: {spec.title}")
    print(f"Stack:      {mode_label}")
    print(f"Sim ID:     {sim_id if sim_id is not None else 'fake-offline'}")
    print(f"OpenMCT UI: {openmct_url}")
    print("-" * 88)
    print("Recommended OpenMCT tree paths to plot:")
    for item in spec.screenshot_modules:
        print(f"  * {item}")
    print("-" * 88)
    print("OpenMCT tips for clean screenshots:")
    print("  1. If OpenMCT was already open, press Cmd+R (refresh) once so it loads Simulation "
          f"{sim_id}.")
    print("  2. Expand 'BioSim Simulations -> Simulation "
          f"{sim_id}' and drag telemetry into a Display Layout / Overlay Plot.")
    print("  3. Bottom-left Realtime clock defaults to a 2-minute rolling window; expand Start")
    print("     Offset to -00:05:00 (or switch Realtime -> Fixed Timespan) to freeze plots cleanly.")
    print("=" * 88)


def run_showcase(args: argparse.Namespace) -> int:
    scenarios = build_scenarios()
    spec = scenarios[args.scenario]
    ticks = args.ticks if args.ticks is not None else spec.default_ticks
    delay = args.delay if args.delay is not None else spec.default_delay
    pause_ticks = [int(x.strip()) for x in args.pause_at.split(",") if x.strip()]

    if args.fake:
        plant = HybridPlant(plant=FakePlant(), sync_biosim_temperature=False)
        sim_id: Optional[int] = None
    else:
        plant = HybridPlant(plant=BioSimPlant(BioSimClient(args.biosim_url)))
        sim_id = None

    # Pre-initialize simulation at tick 0 so OpenMCT discovers it before ticking starts.
    plant.reset()
    if not args.fake:
        sim_id = plant.plant.client.sim_id

    power_sup = PowerBudgetSupervisor(reserve_Wh=10000.0)
    if args.failsafe:
        fs: Optional[FailSafeSupervisor] = FailSafeSupervisor(inner_supervisor=power_sup)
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
        supervisor = atmo_loop.supervisor
    else:
        fs = None
        sensor_layer = chain_sensor_layers(
            AtmosphereSensorLayer(seed=42),
            RootZoneSensorLayer(seed=42),
            LightSensorLayer(seed=42),
        )
        supervisor = power_sup

    actuator_layer = chain_actuator_layers(AtmosphereActuatorLayer(), LightingActuatorLayer())
    controllers = {
        "hvac": HVACTemperatureController(setpoint_C=22.0),
        "irrigation": IrrigationController(root_zone_monitor=RootZoneMonitor()),
        "lighting": LightingController(),
        "co2": hold_co2,
    }

    print_openmct_guide(sim_id, spec, args.openmct_url, args.failsafe)

    if not args.no_pause:
        try:
            input("Press ENTER when your OpenMCT plots are open to start streaming ticks...")
        except EOFError:
            pass

    logger = PacedStreamLogger(
        spec=spec,
        fs=fs,
        delay=delay,
        pause_ticks=pause_ticks,
        interactive=not args.no_pause,
        log_path=Path(args.log_out) if args.log_out else None,
    )

    try:
        run(
            plant,
            controllers,
            ticks,
            sensor_layer=sensor_layer,
            supervisor=supervisor,
            actuator_layer=actuator_layer,
            fault_schedule=list(spec.faults),
            logger=logger,
            reset=False,
        )
    finally:
        logger.close()

    if fs is not None and logger.records:
        results = evaluate(logger.records, fs)
        print("\n" + report(results))
        passed = sum(1 for r in results if r.applicable and r.passed)
        total = sum(1 for r in results if r.applicable)
        print(f"\nSummary: {passed}/{total} applicable STL requirements passed.")

    print(
        f"\nRun complete ({len(logger.records)} ticks). Simulation {sim_id} remains in biosim-server "
        f"for inspection at {args.openmct_url}."
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Live OpenMCT BioSim Showcase Runner")
    ap.add_argument(
        "--scenario",
        choices=["burnout", "storm", "co2_bias", "showcase"],
        default="burnout",
        help="Scenario to run live on OpenMCT (default: burnout)",
    )
    ap.add_argument(
        "--failsafe",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable FailSafeSupervisor + monitors (use --no-failsafe for failure comparison)",
    )
    ap.add_argument("--ticks", type=int, default=None, help="Override scenario tick count")
    ap.add_argument("--delay", type=float, default=None, help="Seconds to sleep per tick (default: 0.25-0.35)")
    ap.add_argument(
        "--no-pause",
        action="store_true",
        help="Do not wait for Enter before starting or at --pause-at ticks",
    )
    ap.add_argument(
        "--pause-at",
        default="",
        help="Comma-separated tick numbers to pause at for taking screenshots (e.g. 95,139)",
    )
    ap.add_argument("--biosim-url", default="http://localhost:8009", help="BioSim server REST URL")
    ap.add_argument("--openmct-url", default="http://localhost:9091", help="OpenMCT frontend URL")
    ap.add_argument("--log-out", default="", help="Optional path to save tick log JSONL")
    ap.add_argument("--fake", action="store_true", help="Dry-run offline against FakePlant instead of Docker BioSim")
    args = ap.parse_args()
    return run_showcase(args)


if __name__ == "__main__":
    sys.exit(main())
