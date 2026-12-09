# Experimental Results, Analysis & Limitations Context

Companion context to `problem_and_requirements_context.md`, `implementation_context.md`, and `formal_methods_and_architecture.md`. All live BioSim numbers below were verified against the rebuilt `biosim-biosim-server-1` Docker container (plus `results/light_experiment.md`, `results/storm_run.md`, and `safety/README.md`).

---

## 1. Automated Verification Summary

- **`pytest` (offline):** **`293 passed, 4 deselected, 1 xfailed`** (`1.52 s`)
- **`pytest -m live` (Docker BioSim):** **`4 passed`** (`0.13 s`)
- **Resolved software gaps (now passing, previously `xfail`):**
  1. `test_dust_storm_on_solar_array_is_detected` — `PowerWaterMonitor` (`estimators/power_water.py`) flags `"solar_degraded"` via clear-sky irradiance residual.
  2. `test_water_recycler_failure_is_detected` — `PowerWaterMonitor` flags `"recycler_failure"` / `"recycler_degraded"` from draw vs. command and Dirty/Potable yield.
  3. `test_temperature_bias_during_heater_burnout_is_detected` (`F-3`) — `AtmosphereTemperatureMonitor` replays `ThermalEstimator` with measured `power.heater_draw` & `power.crop_draw`, preserving bias detection and model fallback during burnout and lamp efficiency faults.
- **Remaining strict `xfail` (1 hardware co-design boundary):**
  1. `test_co2_injector_stuck_open_is_contained` (`F-1` / `HSR-01`, requires series hardware isolation valve)

---

## 2. Quantitative Results & What They Tell Us

### A. Heater Burnout & Fail-Safe Demo (`scripts/final_demo.py`, Live BioSim)
Fault: heater stuck at `0 W` from tick `300` for `72 h` (`460`-tick run, safe range `7–32 °C`).

| Configuration | Cabin Temp Range | Verdict | STL Requirements Failed |
|---|---|---|---|
| **Without `FailSafeSupervisor`** | **`-4.8 .. 27.7 °C`** | UNSAFE | `SSR-01, SSR-22, SSR-23, SSR-30` |
| **With `FailSafeSupervisor`** | **`20.5 .. 25.0 °C`** | **SAFE** | **none** |

- **Takeaway:** Fault detection alone does not save the crop—without `FailSafeSupervisor`, the monitor catches the burnout within 1 h but the cabin freezes below `7 °C` on Martian night. With `FailSafeSupervisor`, the automaton enters `EMERGENCY` within `4 h` and the discrete-time CBF drives the crop lamps up to `~2.2 kW` (`2238 W` max) at night (`< 15%` of `15.2 kW` ceiling), keeping the cabin inside the nominal growth band.

### B. Atmosphere & Temperature Fault Detection (`scripts/atmosphere_fault_check.py`, Live BioSim)
Faults injected ticks `30..59` (`100`-tick runs). With `FailSafeSupervisor` (default): **8/8 PASS** (`0` false alarms before or after clearing).

| Scenario | Caught After | Sensed RMS | Fused RMS | True Temp Range | Result |
|---|---:|---:|---:|---|---|
| `nominal` | — | `0.18 °C` | `0.13 °C` | `21.1..24.8 °C` | **PASS** |
| `temp dropout` | `0 h` | `0.17 °C` | `0.11 °C` | `21.2..24.7 °C` | **PASS** |
| `temp stuck` | `1 h` | `0.51 °C` | `0.11 °C` | `21.2..24.7 °C` | **PASS** |
| `temp bias +3.5 °C` | `0 h` | `1.92 °C` | `0.11 °C` | `21.1..24.7 °C` | **PASS** |
| `temp bias -12 °C` | `0 h` | `6.58 °C` | **`0.11 °C`** | `21.1..24.7 °C` | **PASS** |
| `temp drift +0.15 °C/tick` | `6 h` | `1.47 °C` | `0.17 °C` | `21.1..24.7 °C` | **PASS** |
| `heater burnout` | `1 h` | `0.19 °C` | `0.15 °C` | `20.9..27.1 °C` | **PASS** (`1.4..24.9 °C` **FAIL** with `--no-failsafe`) |
| `CO2 bias +150 ppm` | `0 h` | `0.18 °C` | `0.13 °C` | `21.1..24.8 °C` | **PASS** |

- **Takeaway:** CUSUM residuals + inverse-variance fusion isolate `-12 °C` sensor bias instantaneously (`0 h`), shrinking closed-loop estimation error from `6.58 °C` RMS to `0.11 °C` RMS with zero false alarms.

### C. Water Loop & Root-Zone Monitoring (`scripts/water_check.py`, `scripts/root_zone_check.py`, Live BioSim)
- **Nominal cycle (`water_check.py`, `700` ticks):** `35.52 kg` harvest, `136.7 L` drawn, reservoir min `4.79 L` (end `15.90 L`), potable min `943.7 L`, `80.4 L` recycled, RH held `0.700–0.763`, `ReservoirEstimator` RMS **`0.498 L`** (worst `-2.957 L` at tick `699`).
- **Root-zone faults (`root_zone_check.py`, `1000` ticks, faults `300..419`):** All 7 scenarios pass with `0` alarms outside the fault window; combined RMS **`0.089 L`** (sensor `0.098 L`, estimate `1.359 L` over full 1000 ticks including post-harvest). Detection delays: `bias +3 L` (`0 h`), `dropout` (`0 h`), `estimator degraded` (`0 h`), `bias -2 L` (`1 h`), `stuck` (`1 h`), `drift +0.05 L/tick` (`25 h`).
- **Takeaway:** Holding a `24 h / ≥5 L` buffer instead of a full `500 L` bed minimizes leak/error exposure while mutual sensor–estimator cross-checking survives failures on either side.

### D. Photobiology & Dust Storms (`results/light_experiment.md`, `scripts/storm_run.py`, Live BioSim)
- **Light response (`light_experiment.py`):** Harvest drops nonlinearly with PPF: `100% → 32.8 kg`, `90% → 25.0 kg`, `75% → 14.4 kg` (**>50% loss**), `50% → 4.2 kg`, `25% → 0.4 kg`, `10% → ~0 kg` (`1/2` died), `0% → 0 kg` (`2/2` died). A `72 h` blackout costs **`42%`** yield at tick `100` (`19.1 kg`), `22%` at tick `336` (`25.6 kg`), and only **`5%`** at tick `550` (`31.2 kg`).
- **Full-system dust storms (`storm_run.py`, `700` ticks, live BioSim on 2026-12-06 + `results/storm_run.md`):**

| Scenario | Harvest | PPF | Dark h | Heater Short h | Battery Min | Temp Range |
|---|---:|---:|---:|---:|---:|---|
| `baseline` (no storm) | `32.6 kg` | `295` | `0` | `0` | `95.3 kWh` | `21.2–24.7 °C` |
| `storm-early-fixed` (`14 d`) | `32.0 kg` | `295` | `0` | `0` | `9.9 kWh` *(10.6 in Nov 30)* | `21.0–28.3 °C` |
| `storm-early-ctl` (`14 d`, v2) | `31.5 kg` | `288` | `0` | `0` | `14.9 kWh` *(13.9 in Nov 30)* | `21.1–28.3 °C` |
| `storm-late-fixed` (`14 d`) | `30.7 kg` | `295` | `0` | `0` | `24.3 kWh` *(23.7 in Nov 30)* | `21.2–28.3 °C` |
| `storm-late-ctl` (`14 d`, v2) | `31.3 kg` | `287` | `0` | `0` | `32.4 kWh` *(31.4 in Nov 30)* | `21.2–28.3 °C` |
| `lamp+sensor-faults` | `32.5 kg` | `295` | `0` | `0` | `95.3 kWh` | `21.2–24.7 °C` |
| `storm-early` (`21 d`, `storm_run.md`) | `16.9 kg` | `221` | `146` | `146` | `5.0 kWh` | `-17.8–28.3 °C` |

- **Takeaways from storm & light experiments:**
  1. **Radiator + storm mode:** Adding the radiator raised fault-free harvest from `29.7` to `32.6 kg` (`21.2–24.7 °C`), and raising the storm cooling setpoint to `29 °C` banked daytime heat to eliminate `14–34 h` of night heater starvation in `14-day` storms.
  2. **Lighting v1 → v2:** Dimming on raw battery charge (v1) lost `3.5 kg` in storms the battery could ride out, and dimming while heating saved only `~10%` power because the heater replaced `90%` lamp heat. Controller v2 dims on remaining battery hours *only while the heater is idle* and saves `5–8 kWh` minimum battery margin at almost no yield penalty.
  3. **Lamp vs. PAR fault isolation:** `70%` lamp degradation is caught in `2 h` and compensated to `295.1` PPF; `-15` PAR sensor bias is caught in `0 h` without disturbing the lamps.

### E. STL Scenarios, Falsification & Unified Loop (`safety/README.md`, `sensor_safety_check.py`, `unified_system_demo.py`)
- **17 closed-loop fault scenarios (`test_sensor_safety_requirements.py`):** All 17 pass with `FailSafeSupervisor` (without it, `CO2 -400 ppm` hits `1589 ppm` failing `SSR-22`, and `CO2 dropout` starves to `0 ppm`).
- **Falsification (`sensor_safety_check.py`):**
  - Fail-safe OFF (`seed 1`, `150 + 20`): **94 counterexamples** (worst `-9.6 °C`, `SSR-01 ρ = -16.6`).
  - Fail-safe ON (`seeds 1–4`, `150 + 20` each, offline after `F-3` fix): **0 counterexamples** (`SSR-01` tightest `+3.868 °C` seed 1, `+3.876 °C` seed 2, `+4.124 °C` seed 3, `+3.977 °C` seed 4).
  - Fail-safe ON (`--live` BioSim `15 + 5`): **0 counterexamples** (tightest `SSR-01` margin `+4.019 °C`).
- **Unified multi-subsystem demo (`scripts/unified_system_demo.py`, `200` ticks, 5 faults):**
  - **Offline (`FakePlant`):** **13/13** applicable STL requirements pass (`21.3–24.4 °C`, battery min `192.7 kWh`).
  - **Live BioSim (after `ReservoirEstimator` Dirty-Water-Store balance fix):** **13/13** applicable STL requirements pass (`SSR-25` passes `+0.500`, returning cleanly to `NOMINAL` by tick `150`).

---

## 3. Remaining Limitations & Failure Cases (Scoping, Physics & Research Gaps)

1. **`HSR-01` / `F-1` (Stuck-open $\text{CO}_2$ valve):** Software cannot stop a physically stuck-open injector (`16,873 ppm` in simulation); requires a normally-closed hardware isolation valve (`1` remaining strict `xfail`).
2. **Storms exceeding `~14` days (`21-day` runs):** The `200 kWh` battery hits its `5 kWh` reserve (`SSR-04` at `10 kWh` is also touched in `storm-early-fixed` at `9.9 kWh`), starving the heater (`146–153 h`) and freezing the cabin (`-17.8 °C`). No reduced storm heating setpoint (`15–17 °C`) or RTG baseload is modeled yet.
3. **Sub-noise indistinguishability & modeling scope:** Biases below CUSUM slack $\kappa$ (`DETECT_MIN`) are bounded via STL margins rather than flagged; the cabin uses a single lumped node (`C_th`, `UA`) with an idealized `0 W` fault-free Python radiator, uncrewed lettuce bed only, and sub-hour electrical relays deferred to hardware.
4. **Formal research gaps:** Synthesizing adaptive CBFs under uncertain thermal parameters $(C_{\text{th}}, UA)$ and proving compositional STL properties (beyond bounded falsification) across coupled biological–thermal dynamics.

---

## 4. Resolved Software Fixes & Future Hardware / Research Work

| Item | Status / Proposed Direction | Where It Lives |
|---|---|---|
| **Closed (`F-3` & `power.crop_draw`):** Temp bias during heater burnout & lamp efficiency drops | **Implemented & verified:** `AtmosphereTemperatureMonitor` replays `ThermalEstimator` with measured `power.heater_draw` & `power.crop_draw`; all seeds `1–4` (`+3.87 °C`) & live falsifier (`+4.02 °C`) find `0` counterexamples. | `estimators/thermal.py` |
| **Closed (Solar & Recycler FDIR):** `Solar_Array` storm & `Water_Recycler` failure | **Implemented & verified:** `PowerWaterMonitor` (`solar_degraded`, `recycler_failure`/`degraded`) resolves both `xfail`s cleanly. | `estimators/power_water.py`, `tests/test_fault_requirements.py` |
| **Closed (Live RH drift / `SSR-25`):** BioSim `Dehumidifier` stale rate & signed vapor balance | **Implemented & verified:** `ReservoirEstimator` uses `Dirty_Water_Store` mass balance (`dirty - _prev_dirty + rec`) + signed vapor delta; `unified_system_demo.py --live` now passes `13/13` STL specs. | `estimators/water.py` |
| **Future (`HSR-01` / `F-1`):** Stuck-open $\text{CO}_2$ valve (`16,873 ppm`) | Wire a normally-closed hardware solenoid isolation valve in series with `CO2_Injector` driven by `FailSafeSupervisor`'s `2000 ppm` / `co2_injector_stuck_open` interlock. | `safety/failsafe.py`, `actuators/atmosphere.py` |
| **Future (`>14 d` storms & radiator/compressor scope):** | Add battery-aware storm thermal setback (`15–16 °C`), RTG baseload, radiator pump/louver faults, `MarsAtmosphereCompressorModel` plumbing into `CO2_Store`, and interval-parameter CBF proofs. | `controllers/hvac.py`, `thermal/compressor.py`, `scripts/sensor_safety_check.py` |
