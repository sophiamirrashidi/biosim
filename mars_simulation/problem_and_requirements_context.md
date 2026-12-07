# Problem Formulation & Requirements Rationale

Reference context for the CSCI 513 Final Report (`presentation.tex`) and Presentation (`FINAL_ 513 Presentation (with notes).pptx`). Every parameter and bound below comes directly from the codebase and `configs/mars_lettuce.biosim`.

---

## 1. System & Physical Plant Constants (Where the Numbers Come From)

| Quantity | Value | Source | Why this number |
|---|---|---|---|
| Simulation tick $\Delta t$ | `1 h` (`3600 s`) | `configs/mars_lettuce.biosim` (`tickLength="1"`) | BioSim's crop model assumes hourly steps; REST commands take effect 1 tick later: $x(k+1) = f(x(k), u(k-1))$. |
| Crop cycle $T_{\text{cycle}}$ | `672 h` (`28 days`) | `Plant.java` (`harvest_interval = 28`), `mars_lettuce.biosim` | Standard BioSim lettuce maturity cycle on a `10 m²` shelf (`295.14 µmol/m²/s` PPF needed). |
| LED lamp scaling | `4.05 µmol/J`, `729 W` full light | `mars_lettuce.biosim`, `bindings.LED_PPF_PER_W` | `2.7 µmol/J` LED fixtures scaled by `24/16` (`= 4.05`) because `Lettuce.java` already applies a `16 h` photoperiod internally (`295.14 * 10 / 4.05 ≈ 729 W`). |
| Cabin volume & air moles | `50,000 L` (`50 m³`), `~2050 mol` | `mars_lettuce.biosim`, `interface/plant.py` | Ideal gas at `101 kPa`, `~295 K`: $PV/RT \approx 2050\text{ mol}$, so `1 ppm` $\approx 0.00205\text{ mol}$ $\text{CO}_2$. |
| Thermal capacitance $C_{\text{th}}$ | `1,771,225 J/K` (`1.77 MJ/K`) | `thermal/model.py` | Lumped heat capacity of habitat shell, cabin air, and water stores. |
| Hull conductance $UA$ | `14.0 W/K` | `thermal/model.py` | Gives open-loop thermal time constant $\tau = C_{\text{th}}/UA \approx 35.1\text{ h}$; night hull loss at `22 °C` vs `-120 °C` is `~1.99 kW`. |
| Radiator conductance $UA_{\text{rad}}$ | `200 W/K` (`u in [0,1]`) | `thermal/model.py` | Sized to dump `~650 W` of daytime lamp heat at the warmest exterior hour (`+20 °C`) when cooling above `23.5 °C`. |
| Lamp & heater heat fractions | `0.90` (lamps), `1.00` (heater) | `thermal/model.py` | `90%` of electrical lamp power becomes cabin heat; `15.2 kW` max shelf power gives `~7×` headroom over `~2 kW` night hull loss. |
| Mars exterior $T_{\text{ext}}(t)$ | `-120.15` to `+19.85 °C`, `24.65 h` sol | `thermal/model.py` | $T_{\text{ext}}(t) = -50.15 + 70.0\cos\!\big(\frac{2\pi}{24.65}(t - 14.0)\big)$ (`153 K` night trough to `293 K` afternoon peak at `14:00`). |
| Actuator ceilings | Heater `5 kW`, Lamps `20 kW` (`15.2 kW` shelf), $\text{CO}_2$ `5 mol/h`, Water `200 L/h`, Recycler `1540 W` | `interface/schema.py`, `mars_lettuce.biosim` | Enforced by `maxFlowRates` in XML; REST cannot raise them. |
| Energy & water stores | Battery `200 kWh` (start `100 kWh`), Solar `20 kW` peak; Potable `1000 L`, $\text{CO}_2$ `200 mol` | `mars_lettuce.biosim` | Severe dust storm (`4× SEVERE_MALF` on `Solar_Array`) cuts solar to `~6%`. |

---

## 2. Formal Problem Statement (Solution-Free)

- **Plant & Uncertainty:** Discrete hourly dynamics $x(k+1) = f(x(k), u(k-1), w(k), f_{\text{act}}(k))$, where $w(k)$ is the Martian diurnal thermal/solar cycle and $f_{\text{act}}$ are actuator/plant faults (`heater` burnout/degraded, $\text{CO}_2$ injector stuck/blocked, `lamp` efficiency, `Solar_Array` storm).
- **Partial Observation:** Policy $\pi$ sees only $y(k) = h(x(k)) + f_{\text{sens}}(k)$ (corrupted by `0.5 h` probe lag, Gaussian noise, NDIR temperature cross-sensitivity `5 ppm/°C`, and sensor faults: `bias`, `drift`, `stuck`, `dropout`, `noise`), never truth $x(k)$ (`gh.temp_truth_C`, `crop.s0.reservoir_L`, `faults.active` are stripped via `TRUTH_ONLY_KEYS`).
- **Objective:** Find a causal policy $u(k) = \pi(y(0..k))$ respecting `COMMAND_KEYS` bounds such that
  $$\forall f \in F:\quad \mathrm{run}(\pi, f) \models \varphi_{\text{hard}}$$
  while maximizing soft performance (`18–25 °C` growth band and lettuce yield) when healthy or power-limited.
- **Assumptions:** Known lumped thermal parameters ($C_{\text{th}}, UA, UA_{\text{rad}}$); `1–2` simultaneous faults; detection deadlines apply to faults above the noise-floor precondition `DETECT_MIN`; radiator is idealized (`0 W` draw, no faults).

---

## 3. Why We Chose Each Requirement & Numerical Bound (`safety/requirements.py`)

### System-Level Hard Safety ("Nothing bad ever happens")
1. **`SSR-01`: $\square_{[0,T]}\,(7.0\,^\circ\text{C} \le T \le 32.0\,^\circ\text{C})$**
   - **Origin:** Exact edges of `CRITICAL_LOW` (`< 7 °C`) and `CRITICAL_HIGH` (`> 32 °C`) in `interface/sensors.py` (`temp_alarm_band`).
   - **Why:** Sits cleanly inside `Plant.java`'s biological kill/zero-efficiency limits (`0 °C` freezing and `35 °C` heat limit in `calculateThermalEfficiency`), giving a `7 °C` / `3 °C` safety buffer before total crop death.
2. **`SSR-02`: $\square_{[0,T]}\,(\text{CO}_2 \le 5000\text{ ppm})$**
   - **Origin & Why:** Standard occupational/spacecraft 8-hour crew exposure ceiling (`0.5%` $\text{CO}_2$), protecting crew during maintenance while staying well above the `1200 ppm` crop enrichment setpoint.
3. **`SSR-03`: $\square_{[0,T]}\,(0.195 \le \text{O}_2 \le 0.235 \;\land\; P \ge 65\text{ kPa})$**
   - **Origin & Why:** Brackets `21%` (`0.21`) ambient $\text{O}_2$ between hypoxia (`< 19.5%`) and flammability/fire hazard (`> 23.5%`); `65 kPa` is the minimum habitable pressure floor (`101 kPa` nominal).
4. **`SSR-04`: $\square_{[0,T]}\,(E_{\text{battery}} \ge 10\text{ kWh})$**
   - **Origin & Why:** `10 kWh` reserves ~`5 hours` of worst-case `~2 kW` Martian night heating before battery blackout. *(Note: `PowerBudgetSupervisor` enforces a lower hard load-shedding cutoff at `5 kWh`, so `10 kWh` acts as the stricter STL safety margin.)*
5. **`SSR-05`: $\lozenge_{[0,24]}(\text{rz} \ge 2\text{ L}) \;\land\; \square_{[24,T]}(\text{rz} \ge 2\text{ L})$**
   - **Origin & Why:** The lettuce bed reservoir starts empty (`0 L` at tick 0), so `F[0,24]` allows 1 sol (`24 h`) to prime it; `2.0 L` is the dry-out floor underneath `IrrigationController`'s `5.0 L` minimum target buffer.

### Function & Timing Level: Detection & Preconditions (`SSR-10..14`)
$$\square\,\big(\text{fault}_{ch} \implies \lozenge_{[0, d_{\text{kind}}]}\,\text{flag}_{ch}\big)$$
- **Deadlines $d_{\text{kind}}$:**
  - `dropout: 1 tick` — missing (`None`) reading is immediate.
  - `stuck: 4 ticks` — matches `stuck_ticks = 3` consecutive identical samples needed to avoid flagging slow-moving healthy signals.
  - `bias: 6 ticks` — allows the two-sided CUSUM statistic to accumulate above threshold $h$ (`4–5` noise spreads) without false alarms (`SSR-20`).
  - `drift: 24 ticks` (~1 sol) — a ramp starts small and needs several hours to cross the noise floor and integrate to $h$.
- **Input Precondition (`DETECT_MIN`):**
  - `temp`: `2.0 °C` bias / `0.1 °C/tick` drift (`temp_sensor_sigma = 0.15 °C`, `temp_model_sigma = 0.25 °C`).
  - `CO2`: `150 ppm` / `5 ppm/tick`; `O2`: `0.01` / `0.001`; `pressure`: `2.0 kPa` / `0.2 kPa/tick`; `rz`: `2.0 L` / `0.1 L/tick`.
  - **Why:** Falsification without this precondition flagged `0.5 °C` temp bias and `0.09 ppm/tick` $\text{CO}_2$ drift—physically indistinguishable from nominal sensor/model noise. Sub-threshold faults are tolerated and their plant impact is still bounded by `SSR-01..05`.

### Subsystem Safety, Liveness, Security & Soft Performance (`SSR-20..30`)
- **`SSR-21` (`mode >= DEGRADED` within `1 tick`):** Prevents controllers from acting on a known-faulty sensor for even one extra hourly step.
- **`SSR-22` (`co2_untrusted -> u_co2 <= crop_uptake`):** Mass-balance hold—cannot raise concentration (`SSR-02`) and cannot starve the crop.
- **`SSR-23` (`heater_fault -> F[0,2] G[0,6] T >= 15 °C`):** `15 °C` sits comfortably inside `[7, 32] °C` (`WARNING_LOW` is `16 °C`); `2 h` covers 1 tick to detect burnout + 1 tick REST delay; `6 h` hold prevents momentary spikes from counting as recovery.
- **`SSR-24` (command sanity / security):** Every applied command is finite (`not NaN/inf`) and within `COMMAND_KEYS` bounds.
- **`SSR-25` (`fault_cleared -> F[0,30] (mode = NOMINAL or fault)`):** `30 h` = `24` ticks for the monitor's CUSUM calm window (`clear_ticks = 24`) + `6` ticks for `FailSafeSupervisor`'s dwell timer (`clear_ticks = 6` to step down cleanly without Zeno chattering).
- **`SSR-20` & `SSR-30` (soft performance):** Zero false alarms when healthy; stay in `18–25 °C` around `T_OPT = 22 °C` when fault-free.

### Key Derived Design Numbers (Found via Physics & Falsification)
- **CBF Floor `T_floor = 16.0 °C`, $\gamma = 0.5$ (`safety/failsafe.py`):** `16 °C` (`WARNING_LOW`) leaves a `9 °C` buffer above `7 °C` (`SSR-01`) to absorb mismatch in $C_{\text{th}}/UA$, and $\gamma = 0.5$ guarantees `{T >= 16}` is forward-invariant (while halving any excursion below `16 °C` per tick) under worst-case $T_{\text{ext}}$ across the tick.
- **Heater probe `600 W` (`P4`) & `heater_degraded_ratio = 0.95` (`HSR-02`):** Setting the failed heater to `0 W` hid burnout from `AtmosphereTemperatureMonitor` (which checks `cmd > 500 W`), causing flag chattering; `600 W` keeps burnout observable and recovery detectable. Raising the degradation ratio from `0.80` to `0.95` fixed falsifier finding `F-2` (`80–90%` heater loss previously went unflagged and blamed the temp sensor).
- **Hardware isolation valve (`HSR-01` / `F-1`):** Falsification confirmed a stuck-open $\text{CO}_2$ valve reaches `16,873 ppm` regardless of software commands (`SSR-02` uncontainable in software).

---

## 4. Explicit Assumptions & What We Did Not Model

### A. Thermal & Radiator Assumptions (`thermal/model.py`, `README.md`)
- **Single-node lumped cabin:** Assumes uniform cabin air/shell temperature (no spatial gradients, airflow stratification, or leaf microclimate) and fixed, known $C_{\text{th}} = 1{,}771{,}225\text{ J/K}$ and $UA = 14.0\text{ W/K}$.
- **Piecewise-constant hourly inputs:** Thermal ODE integration holds $T_{\text{ext}}$, $P_{\text{lamp}}$, $P_{\text{heater}}$, and $u_{\text{rad}}$ constant over each `1 h` tick (the CBF conservatively uses the colder of tick $k$ and $k+1$ for $T_{\text{ext}}$).
- **No biogenic/evaporative heat term coupled:** `biogenic_power_W` defaults to `0.0` in `HybridPlant`; latent transpiration cooling is not subtracted from the thermal energy balance.
- **Idealized radiator (`cmd.radiator_frac`):** Modeled only in Python (not inside BioSim), draws **0 W** electrical power (no pump/louver draw), has **no actuator faults** (cannot stick open at night or closed in the day), and never pumps heat inward when $T_{\text{in}} \le T_{\text{ext}}$.
- **Storms don't alter $T_{\text{ext}}(t)$:** Dust storms only reduce `Solar_Array` generation; Mars exterior temperature still follows the clear-sky diurnal cosine wave.

### B. Biological, Atmospheric & Hardware-Loop Omissions
- **Uncrewed single-shelf habitat:** One `10 m²` lettuce bed only (`runTillCrewDeath="false"`), with **no crew** respiration ($\text{O}_2$/$\text{CO}_2$/humidity), airlock cycling, or hull leaks.
- **Open $\text{CO}_2$ supply & passive $\text{O}_2$/pressure:** `MarsAtmosphereCompressorModel` (`thermal/compressor.py`) is standalone and not piped into BioSim's `CO2_Store` (`200 mol`, which empties around tick `1140` in a second crop cycle). There is no active $\text{O}_2$ scrubber/vent or $\text{N}_2$ makeup controller.
- **No light/temperature growth modeling in `FakePlant`:** `FakePlant` models fitted gas/water rates only; it keeps $\text{O}_2$ and pressure constant (`SSR-03` trivial offline) and does not vary biomass yield with light (`storm_run.py --fake` always yields `35.5 kg`).
- **Crop death is invisible over REST:** BioSim's `Plant.kill()` resets the shelf before REST reads it (`results/light_experiment.md`), so runtime monitors cannot observe crop death from `obs`.
- **Single-shelf, leak-free vapor balance (`estimators/water.py`):** `ReservoirEstimator` assumes only crop transpiration and `Dehumidifier` move cabin water vapor and clips negative vapor deltas with `max(0, ...)`.

### C. Fault-Space & Verification Boundaries (`safety/README.md`, `test_fault_requirements.py`)
- **Bounded concurrency & noise preconditions:** Assumes `1–2` concurrent faults and evaluates detection deadlines (`SSR-10..14`) only above `DETECT_MIN`.
- **Unmodeled / unmonitored fault channels:**
  - No Python-side fault detectors for `Solar_Array` dust storms or permanent `Water_Recycler` failures (2 strict `xfail`s in `test_fault_requirements.py`).
  - `water_power_sensors.py` is unit-tested only and not wired into `FailSafeSupervisor` or falsification.
  - Concurrent temperature bias during heater burnout (`F-3`) is unflagged by `AtmosphereTemperatureMonitor` (`xfail`, though `SSR-01` still holds).
  - Hardware isolation valve (`HSR-01`) for a stuck-open $\text{CO}_2$ injector (`F-1`) is allocated to hardware, not simulated as an independent valve.
- **Bounded falsification scope:** `sensor_safety_check.py` searches over atmosphere sensors + `cmd.heater_W` (not root-zone, PAR/lamps, radiator, solar, or recycler), and falsification finds counterexamples rather than proving global absence.
- **Energy exhaustion beyond ~14-day storms:** The CBF guarantee assumes adequate electrical power (`~1.9 kW` needed at `-120 °C`). In `21-day` dust storms, the `200 kWh` battery hits its `5 kWh` cutoff, starving both heater and lamps and freezing the cabin (`-17.8 °C`).

