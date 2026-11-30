"""Radiator (cmd.radiator_frac): thermal model, HVAC control and fail-safe protocols."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from controllers import HVACTemperatureController
from safety.failsafe import FailSafeSupervisor
from thermal.model import GreenhouseThermalModel


def obs(temp_C, t_ext_C, lamp_W=729.0, **over):
    o = {"gh.temp_C": temp_C, "mars.temp_ext_C": t_ext_C, "power.crop_draw": lamp_W, "power.store_level": 1e5,
         "time.tick": 0, "time.hour_of_day": 14.0, "gh.co2_ppm": 1200.0, "gh.o2_frac": 0.21,
         "gh.pressure_kPa": 101.0, "temp_faults": [], "co2_faults": [], "o2_faults": [],
         "pressure_faults": [], "actuator_faults": [], "power.heater_draw": 0.0}
    o.update(over)
    return o


def test_radiator_cools_but_never_below_the_exterior():
    hot = GreenhouseThermalModel(initial_temp_C=30.0)
    shut = GreenhouseThermalModel(initial_temp_C=30.0)
    hour = GreenhouseThermalModel.PEAK_HOUR
    for _ in range(200):
        hot.step(hour, lamp_power_W=0.0, heater_power_W=0.0, radiator_frac=1.0)
        shut.step(hour, lamp_power_W=0.0, heater_power_W=0.0)
    t_ext = hot.outside_temp_C(hour)
    assert hot.temp_C < shut.temp_C
    assert hot.temp_C >= t_ext - 1e-9


def test_radiator_does_nothing_when_the_exterior_is_warmer():
    assert GreenhouseThermalModel.effective_ua(10.0, 15.0, 1.0) == GreenhouseThermalModel.UA


def test_full_light_holds_the_growth_band_at_the_warmest_hour():
    # 0.9 x 729 W of lamp heat, exterior at its +19.85 C peak: the hull alone can't shed it
    m = GreenhouseThermalModel(initial_temp_C=22.0)
    hvac = HVACTemperatureController()
    hour = GreenhouseThermalModel.PEAK_HOUR
    for _ in range(48):
        cmd = hvac(obs(m.temp_C, m.outside_temp_C(hour)))
        m.step(hour, 729.0, cmd["cmd.heater_W"], radiator_frac=cmd["cmd.radiator_frac"])
    assert 18.0 <= m.temp_C <= 25.0


def test_hvac_never_heats_and_cools_at_once():
    hvac = HVACTemperatureController()
    for temp, t_ext in [(26.0, 15.0), (22.0, -100.0), (18.0, 0.0), (23.0, 19.0)]:
        cmd = hvac(obs(temp, t_ext))
        assert not (cmd["cmd.heater_W"] > 0.0 and cmd["cmd.radiator_frac"] > 0.0)
        assert 0.0 <= cmd["cmd.radiator_frac"] <= 1.0


def test_hvac_opens_radiator_on_surplus_heat_only():
    assert HVACTemperatureController()(obs(26.0, 15.0))["cmd.radiator_frac"] > 0.0
    assert HVACTemperatureController()(obs(22.0, -100.0))["cmd.radiator_frac"] == 0.0


def _fs(o, cmds):
    return FailSafeSupervisor()(o, {"c": dict(cmds)}, SimpleNamespace(tick=0, active_faults=[]))


def test_failsafe_limits_radiator_to_heat_the_barrier_does_not_need():
    out = _fs(obs(20.0, -100.0, fused_temp_C=20.0, actuator_faults=["heater_burnout"], **{"time.hour_of_day": 3.0}),
              {"cmd.heater_W": 5000.0, "cmd.crop_power_W": 200.0, "cmd.radiator_frac": 0.8})
    assert out["cmd.radiator_frac"] == 0.0


def test_failsafe_opens_radiator_on_overheat():
    out = _fs(obs(31.0, 0.0, fused_temp_C=31.0), {"cmd.heater_W": 3000.0, "cmd.crop_power_W": 10000.0,
                                                    "cmd.radiator_frac": 0.0})
    assert out["cmd.radiator_frac"] == 1.0 and out["cmd.heater_W"] == 0.0
    assert out["cmd.crop_power_W"] < 10000.0


def test_safe_hold_radiator_follows_feedforward_without_a_temperature():
    t_ext = 10.0
    out = _fs(obs(None, t_ext, temp_faults=["dropout"]),
              {"cmd.heater_W": 0.0, "cmd.crop_power_W": 729.0, "cmd.radiator_frac": 1.0})
    surplus = 0.9 * 729.0 - 14.0 * (23.5 - t_ext)
    assert out["cmd.radiator_frac"] == pytest.approx(surplus / (200.0 * (23.5 - t_ext)))


def test_storm_mode_banks_heat_instead_of_cooling():
    # 26 C at the warm hour: normally the radiator opens; after a sol with no solar peak it stays
    # shut up to 29 C so the cabin carries the heat into the night
    clear, storm = HVACTemperatureController(), HVACTemperatureController()
    for _ in range(25):
        clear(obs(22.0, 15.0, **{"power.solar_out": 18000.0}))
        storm(obs(22.0, 15.0, **{"power.solar_out": 1000.0}))
    assert clear(obs(26.0, 15.0, **{"power.solar_out": 18000.0}))["cmd.radiator_frac"] > 0.0
    assert storm(obs(26.0, 15.0, **{"power.solar_out": 1000.0}))["cmd.radiator_frac"] == 0.0
    assert storm(obs(31.0, 15.0, **{"power.solar_out": 1000.0}))["cmd.radiator_frac"] > 0.0


def test_low_battery_also_triggers_storm_mode():
    hvac = HVACTemperatureController()
    assert hvac(obs(26.0, 15.0, **{"power.store_level": 50000.0}))["cmd.radiator_frac"] == 0.0
