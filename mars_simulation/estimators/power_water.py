"""Monitors for Solar_Array dust-storm attenuation and Water_Recycler failures."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from interface.loop import merge_commands

RECYCLER_MAX_W = 1540.0
RECYCLER_WATER_PER_TICK_L = 4.26
RECYCLER_W_PER_L = RECYCLER_MAX_W / RECYCLER_WATER_PER_TICK_L  # ~361.5 W / L


class PowerWaterMonitor:
    """Detects physical solar attenuation and water recycler failures from telemetry."""

    def __init__(
        self,
        solar_peak_W: float = 20000.0,
        light_max: float = 50000.0,
        solar_min_expected_W: float = 1000.0,
        solar_degraded_ratio: float = 0.93,
        recycler_min_cmd_W: float = 10.0,
        recycler_draw_ratio: float = 0.5,
        dirty_min_L: float = 0.1,
    ):
        self.solar_peak_W = float(solar_peak_W)
        self.light_max = float(light_max)
        self.solar_min_expected_W = float(solar_min_expected_W)
        self.solar_degraded_ratio = float(solar_degraded_ratio)
        self.recycler_min_cmd_W = float(recycler_min_cmd_W)
        self.recycler_draw_ratio = float(recycler_draw_ratio)
        self.dirty_min_L = float(dirty_min_L)
        self.reset()

    def reset(self) -> None:
        self._prev_light: Optional[float] = None
        self._prev_dirty: Optional[float] = None
        self._last_cmd_recycler: float = 0.0

    def update(self, obs: Dict[str, Any], commands: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        power_faults: List[str] = []
        water_faults: List[str] = []

        # 1. Solar Array: BioSim computes tick k solar from tick k-1's gh.light
        solar_out = obs.get("power.solar_out")
        if self._prev_light is not None and solar_out is not None and self.light_max > 0:
            expected_solar = self.solar_peak_W * (self._prev_light / self.light_max)
            if expected_solar >= self.solar_min_expected_W:
                if float(solar_out) < self.solar_degraded_ratio * expected_solar:
                    power_faults.append("solar_degraded")

        light_now = obs.get("gh.light")
        self._prev_light = float(light_now) if light_now is not None else None

        # 2. Water Recycler: compare delivered draw & recycled volume vs prior command
        power_store = float(obs.get("power.store_level", float("inf")))
        actual_draw = obs.get("power.recycler_draw")
        rec_L = obs.get("water.recycled_L")
        if self._last_cmd_recycler > self.recycler_min_cmd_W and power_store > max(1000.0, self._last_cmd_recycler):
            if actual_draw is not None and float(actual_draw) < self.recycler_draw_ratio * self._last_cmd_recycler:
                water_faults.append("recycler_failure")
            elif (
                actual_draw is not None
                and float(actual_draw) > 20.0
                and self._prev_dirty is not None
                and self._prev_dirty > self.dirty_min_L
                and rec_L is not None
            ):
                expected_L = min(self._prev_dirty, float(actual_draw) / RECYCLER_W_PER_L)
                if expected_L > 0.05 and float(rec_L) < 0.5 * expected_L:
                    water_faults.append("recycler_degraded")

        dirty_now = obs.get("water.dirty_L")
        self._prev_dirty = float(dirty_now) if dirty_now is not None else None

        if commands is not None:
            self.step_prediction(commands)

        return {"power_faults": power_faults, "water_faults": water_faults}

    def step_prediction(self, commands: Dict[str, float]) -> None:
        self._last_cmd_recycler = float(commands.get("cmd.recycler_power_W", 0.0))


class PowerWaterMonitorInLoop:
    """Wires PowerWaterMonitor into run() via sensor_layer and supervisor hooks."""

    def __init__(self, monitor: Optional[PowerWaterMonitor] = None, inner_supervisor=None):
        self.monitor = monitor or PowerWaterMonitor()
        self.inner_supervisor = inner_supervisor or merge_commands
        self.diag: Dict[int, Dict[str, Any]] = {}

    def sensor_layer(self, obs: Dict[str, Any], ctx) -> Dict[str, Any]:
        if not self.diag:
            self.monitor.reset()
        self.diag[ctx.tick] = self.monitor.update(obs)
        return {**obs, **self.diag[ctx.tick]}

    def supervisor(self, obs: Dict[str, Any], per_controller: Dict[str, Dict[str, float]], ctx) -> Dict[str, float]:
        commands = self.inner_supervisor(obs, per_controller, ctx)
        self.monitor.step_prediction(commands)
        return commands
