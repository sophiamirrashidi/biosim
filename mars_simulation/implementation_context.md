# System Implementation & How We Modeled Each Factor

Companion context to `problem_and_requirements_context.md` for the CSCI 513 Final Report and Presentation.

---

## 1. Closed-Loop Pipeline (`interface/loop.py`, `interface/plant.py`)

Every hourly tick follows one strict causal order:
```
BioSim + Thermal ODE (truth)
  ─[strip TRUTH_ONLY_KEYS]─▶ Sensor layers (lag, noise, cross-sensitivity, faults)
  ─▶ Monitors (fault flags, fused estimates)
  ─▶ Controllers (HVAC, Irrigation, Lighting, CO2 hold)
  ─▶ Supervisors (PowerBudgetSupervisor → FailSafeSupervisor)
  ─▶ MonitorInLoop.supervisor (steps monitor models with final certified commands)
  ─▶ Actuator layers (stuck, efficiency, bias, dropout)
  ─▶ BioSim REST (/consumers, /temperature, /tick) ──▶ acts at k + 1
```
- **`HybridPlant` (`interface/plant.py`):** Wraps either `BioSimPlant` (live Docker Java server via REST) or `FakePlant` (deterministic offline twin), steps `GreenhouseThermalModel`, and pushes cabin temperature back to BioSim so crop biology responds via $\eta_T(T)$.
- **BioSim Java Patches (`src/`):** Fixed `MathUtils.exp` (`|a|` → $e^a$) restoring crop transpiration; added mutable environment temperature + REST endpoint (`SimEnvironment.java`, `SimulationController.java`); added $\eta_T(T)$ crop coupling (`Plant.java`); harmonized vapor saturation & added `targetRelativeHumidity="0.7"` (`Dehumidifier.java`); exposed `waterLevel`/`waterCapacity` and `lampEfficacy` (`Shelf.java`).

---

## 2. How Physical, Sensor & Fault Factors Were Modeled

### A. Thermal Energy Balance (`thermal/model.py`)
$$C_{\text{th}} \frac{dT_{\text{in}}}{dt} = 0.90\,P_{\text{lamp}} + 1.00\,P_{\text{heater}} - \big(UA + u\,UA_{\text{rad}}\big)\big(T_{\text{in}} - T_{\text{ext}}(t)\big)$$
- **Exact 1-tick integration:** Uses closed-form exponential relaxation $T^+ = T_{\text{eq}} + (T - T_{\text{eq}})e^{-(UA_{\text{eff}}/C_{\text{th}})\Delta t}$ with $T_{\text{eq}} = T_{\text{ext}} + Q/UA_{\text{eff}}$ for unconditional stability at $\Delta t = 1\text{ h}$.
- **One-way radiator:** $UA_{\text{eff}} = UA + u\,UA_{\text{rad}}$ only when $T_{\text{in}} > T_{\text{ext}}$ (radiator cannot pump heat inward from a warmer exterior).

### B. Sensor Imperfections & Faults (`sensors/`)
- **Atmosphere (`sensors/atmosphere.py`):**
  - *Thermal probe lag:* First-order filter $T_{\text{lag},k} = T_{\text{lag},k-1} + (1 - e^{-1/\tau})(T_{\text{true},k} - T_{\text{lag},k-1})$ with $\tau = 0.5\text{ h}$.
  - *NDIR $\text{CO}_2$ thermal cross-sensitivity:* Adds $+5.0\text{ ppm/}^\circ\text{C} \times (T_{\text{true}} - 22.0\,^\circ\text{C})$ before fault injection.
  - *Baseline noise:* $\sigma_T = 0.15\,^\circ\text{C}$, $\sigma_{\text{CO}_2} = 5.0\text{ ppm}$, $\sigma_{\text{O}_2} = 0.0005$, $\sigma_P = 0.1\text{ kPa}$.
- **Root Zone (`sensors/root_zone.py`) & PAR (`sensors/light.py`):** Baseline noise $\sigma_{\text{rz}} = 0.1\text{ L}$ (clipped `[0, 500]`) and $\sigma_{\text{PAR}} = 1.5\text{ }\mu\text{mol/m}^2/\text{s}$ (clipped `[0, 4000]`).
- **Unified 5-fault model on all channels:** `noise` ($\sigma^2_{\text{tot}} = \sigma_{\text{base}}^2 + \sigma_{\text{fault}}^2$), `bias` ($+\text{offset}$), `drift` ($+\text{rate} \cdot \Delta k$), `stuck` (holds last reported value), `dropout` (`None`).

### C. Actuator Faults (`actuators/atmosphere.py`, `actuators/lighting.py`)
- Models `dropout` (`0`), `stuck` (fixed `value`, e.g., `0.0` for heater burnout or `0.5` for stuck-open $\text{CO}_2$ valve), `efficiency` (multiplicative factor in `[0, 1]`), and `bias` (`+offset`, clamped to limits) on `cmd.heater_W`, `cmd.co2_inject_mol`, `cmd.isru_co2_mol`, and `cmd.crop_power_W`.

---

## 3. Estimators, Monitors & Fault Isolation (`estimators/`)

1. **`AtmosphereTemperatureMonitor` (`estimators/thermal.py`):**
   - Runs `ThermalEstimator` (mirroring `GreenhouseThermalModel` + `0.5 h` lag) and `AtmosphereGasEstimator` (`2050 mol` scaled by $P/T$, using measured `co2.injected_mol` and `crop.s0.co2_inhaled_mol` when available so errors do not integrate).
   - **Actuator fault isolation (exact power/flow checks):** Flags `heater_burnout` (`cmd > 500 W`, `draw < 10 W`), `heater_degraded` (`10 <= draw < ratio * cmd`, set to `0.95` in `safety/harness.py`), `heater_stuck_on`, `co2_injector_blocked`, and `co2_injector_stuck_open`.
   - **Sensor fault detection:** `dropout` (`None`), `stuck` (`stuck_ticks = 3` identical values), and two-sided CUSUM ($g^\pm_k = \max(0, g^\pm_{k-1} \pm r_k - \text{shift}/2)$ above threshold $h = h_\sigma \sqrt{\sigma_{\text{sens}}^2 + \sigma_{\text{model}}^2}$). Uses inverse-variance fusion (`fused_temp_C`, `fused_co2_ppm`) when healthy and model fallback when faulty.
   - **`SlowChannelMonitor` (`O2`, `pressure`):** Tracks an adaptive EMA reference (`alpha = 0.2`) frozen when CUSUM is nonzero or latched so biases are not absorbed.
2. **`ReservoirEstimator` & `RootZoneMonitor` (`estimators/water.py`, `estimators/root_zone.py`):**
   - `ReservoirEstimator` estimates `uptake = max(0, Δvapor * 0.018 + dehum) + 0.61 * co2_inhaled`, snapping to exact `R - draw` on full refills.
   - `RootZoneMonitor` cross-checks sensor vs. estimate with CUSUM + `36 h` post-harvest hold & `12 h` residual re-zeroing (`est_offset`), outputting inverse-variance fused `rz.level_L`.
3. **`LampMonitor` (`estimators/lamp.py`):**
   - Separates **lamp hardware faults** (`power.crop_draw` vs. asked `W`, $>5\%$ for 2 ticks, paused below `20 kWh`) from **PAR sensor faults** (`crop.s0.ppf_delivered` vs. `delivered_ppf(draw)` via `RootZoneMonitor`).

---

## 4. Nominal Controllers & Resource Arbitration (`controllers/`, `supervisors/`)

- **`HVACTemperatureController` (`controllers/hvac.py`):**
  - Heating (`22 °C`): hull-loss feedforward $UA(T_{\text{set}} - T_{\text{ext}}) - 0.9 P_{\text{lamp}}$ + PI (`kp=300, ki=10`) with conditional anti-windup, operating on `fused_temp_C`.
  - Cooling (`23.5 °C` nominal, `29 °C` storm mode when 25-tick solar peak `< 5 kW` or battery `< 80 kWh`): P-only radiator opening $u = Q_{\text{cool}} / (UA_{\text{rad}}(T - T_{\text{ext}}))$ (no integral, preventing windup during fail-safe overrides).
- **`IrrigationController` (`controllers/irrigation.py`):** Holds a `max(5 L, 24 h * u_avg)` buffer using `RootZoneMonitor`'s fused level and runs `Water_Recycler` on `water.dirty_L`.
- **`LightingController` (`controllers/lighting.py`):**
  - Estimates remaining battery hours over a `24 h` drain window; compares against crop-age horizons (`48 h` young `<40%`, `96 h` mid `<75%`, `168 h` late) to switch `FULL (1.0) → REDUCED (0.75) → SURVIVAL (0.30)` with `12 h` hysteresis—**and dims only when the heater is idle** (`<= 50 W`).
  - Compensates weak lamps via `1 / ratio` capped at `max_gain = 1.5` (from `24/16` fixture headroom).
- **`PowerBudgetSupervisor` (`supervisors/power.py`):** Allocates available `(battery - reserve_Wh) / 1 h` strictly in priority order: `cmd.heater_W → cmd.crop_power_W → cmd.recycler_power_W`.

---

## 5. Formal Safety Layer & Falsification (`safety/`, `scripts/sensor_safety_check.py`)

- **STL Engine (`safety/stl.py`):** Discrete-time quantitative robustness $\rho(\varphi, s)$ over bounded `G[a,b]`, `F[a,b]`, `Until[a,b]`, treating missing values as $-\infty$ (unknown = unsafe); includes `OnlineMonitor` for streaming prefix verdicts.
- **`SensorGuard` (`safety/failsafe.py`):** 5-gate plausibility check per channel (`numeric/finite`, `lo <= v <= hi`, `|v - prev| <= max_step * gap`, no monitor flag, `age <= stale_ticks`), maintaining last-known-good (`LKG`) values.
- **4-Mode Non-Zeno Hybrid Automaton (`FailSafeSupervisor`):**
  - Modes: `NOMINAL → DEGRADED → SAFE_HOLD → EMERGENCY`. Escalation is immediate; de-escalation steps down **1 level at a time** only after `clear_ticks = 6` consecutive calm ticks (proving non-Zeno behavior).
  - Protocols: `P1` fused/estimated substitution; `P2` $\text{CO}_2$ mass-balance hold (`u_co2 = uptake`) + `2000 ppm` interlock; `P3` clamp heater/radiator within `±150 W` of model feedforward; `P4` CBF backup lamp heating + `600 W` heater probe current; `P5` overheat lamp cap + full radiator; `P6` `COMMAND_KEYS` sanitization (`NaN`/`inf` → safe min).
- **Discrete-Time CBF (`cbf_min_heat_W`):** With $h(T) = T - 16\,^\circ\text{C}$, enforces $h(T^+) \ge (1 - \gamma)h(T)$ ($\gamma = 0.5$) against worst-case $T_{\text{ext,worst}} = \min(T_{\text{ext}}(k), T_{\text{ext}}(k+1))$:
  $$Q \ge UA \left( \frac{T_{\text{floor}} + (1 - \gamma)(T - T_{\text{floor}}) - d\,T}{1 - d} - T_{\text{ext,worst}} \right), \quad d = e^{-UA\,\Delta t / C_{\text{th}}}$$
- **Falsification (`scripts/sensor_safety_check.py`):** Parameterizes 1–2 fault schedules (`target, kind, magnitude, start, duration`) and minimizes $\min \tanh(\rho)$ across hard STL specs using `N` random samples + `L` stochastic hill-climbing perturbations.
