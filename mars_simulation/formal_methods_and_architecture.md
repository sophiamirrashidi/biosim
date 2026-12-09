# Formal Methods Mindset, System Modeling & Redundancy Design

Companion context to `problem_and_requirements_context.md` and `implementation_context.md`.

---

## 1. How Formal Methods Reinforced Our Approach and Thinking

Rather than treating formal methods as a post-hoc check on a finished controller, each course technique directly shaped how we decomposed and debugged the system:

1. **Separating *What* from *How* (Requirements Engineering, Lecture 6):**
   - Early prototypes detected faults without defining what "safe" or "timely" meant. Writing `sensor_safety_requirements.md` and `safety/requirements.py` forced us to classify every property into **hard safety** (`SSR-01..05, 21, 22, 24`), **hard liveness/timing** (`SSR-10..14, 23, 25`), and **soft performance** (`SSR-20, 30`), and to separate *requirements* from *protocols* (`P1`–`P6`).
2. **Timed Quantitative Margin via STL (Lecture 7):**
   - Threshold checks cannot express bounded recovery deadlines (`SSR-23`: back above `15 °C` within `2 h` and held `6 h`) or detection deadlines (`SSR-10..14`: `1 / 4 / 6 / 24` ticks).
   - STL's **robustness $\rho$** turned pass/fail into a continuous distance-to-violation, giving `OnlineMonitor` prefix verdicts and giving the falsifier a smooth search objective.
3. **Formalizing Input Preconditions (`DETECT_MIN`):**
   - Running falsification without preconditions flagged `0.5 °C` temperature bias and `0.09 ppm/tick` $\text{CO}_2$ drift—signals smaller than baseline noise (`σ_T = 0.15 °C`, `σ_model = 0.25 °C`). That forced explicit I/O preconditions (`DETECT_MIN`) for detection while `SSR-01..05` still bound any sub-threshold plant impact.
4. **Non-Zeno Hybrid Automaton Design (Lecture 3):**
   - Modeling `FailSafeSupervisor` as a 4-mode hybrid automaton (`NOMINAL → DEGRADED → SAFE_HOLD → EMERGENCY`) immediately highlighted chattering (`H7`) and Zeno switching risks.
   - Enforcing **immediate escalation** paired with **one-level-at-a-time de-escalation after `clear_ticks = 6` calm ticks** rules out Zeno executions (verified by `test_mode_switching_is_non_zeno_under_a_flickering_fault`).
5. **Discrete-Time CBF Over Heuristic Overrides (Lectures 8 & 10):**
   - Instead of hardcoding an arbitrary backup wattage, we solved the discrete-time barrier condition $h(T^+) \ge (1 - \gamma)h(T)$ for $h(T) = T - 16\,^\circ\text{C}$, $\gamma = 0.5$ on the exact 1-hour thermal solution, using the worst-case $T_{\text{ext}}$ over the tick (sound over-approximation).
   - This gave a closed-form power law proving `{T >= 16 °C}` is forward-invariant (checked over a `-121..+20 °C` grid) with `9 °C` of margin above `7 °C` (`SSR-01`).
6. **Falsification as a Bug-Finding Design Loop (`scripts/sensor_safety_check.py`):**
   - Automated search over fault schedules revealed five real design issues that manual unit tests missed:
     1. **`HSR-01` (`F-1`):** A stuck-open $\text{CO}_2$ valve reaches `16,873 ppm` regardless of software → allocated to a hardware isolation valve.
     2. **`HSR-02` (`F-2`):** `80–90%` heater degradation slipped past the `0.80` ratio and misblamed the temp sensor → tightened to `0.95`.
     3. **`SAFE_HOLD` clamp fix:** Replacing HVAC with model feedforward overheated the cabin to `27.6 °C`; clamping within `±150 W` fixed it.
     4. **`600 W` probe current:** Setting a burned-out heater to `0 W` hid the burnout from `AtmosphereTemperatureMonitor` (`> 500 W` check), causing mode chatter.
     5. **`F-3` discovery (`seed 2`):** Revealed that `AtmosphereTemperatureMonitor` skips its temp bias check while reporting `heater_burnout`.

---

## 2. Three Layers of Redundancy in Our System Model

```mermaid
flowchart TB
    PLANT["Physical Plant (Ground Truth)<br/>BioSim 2.0.0 + Thermal ODE<br/>(truth-only keys stripped)"]
    SENS["Sensor & Fault Layer<br/>0.5 h lag, noise, NDIR cross-sens,<br/>bias / drift / stuck / dropout"]
    L1["LAYER 1: Analytical Redundancy (Monitors)<br/>• ThermalEst vs gh.temp_C → fused_temp_C<br/>• GasEst (P/T) vs gh.co2_ppm → fused_co2_ppm<br/>• ReservoirEst vs rz sensor → rz.level_L<br/>• crop_draw vs PPF (LampMonitor)<br/>• SlowChannelMonitor (O2, P)"]
    CTRL["Nominal Performance Controllers<br/>HVAC (22 °C + radiator) | Irrigation (≥5 L)<br/>Lighting v2 (age-aware) | CO2 Hold"]
    L2["LAYER 2: Structural & Resource Redundancy<br/>• PowerBudgetSupervisor (5 kWh reserve: Heat→Lamps→Recycler)<br/>• SensorGuard (5 model-free gates + LKG fallback)"]
    L3["LAYER 3: Functional & Hardware Simplex (FailSafeSupervisor)<br/>4-Mode Non-Zeno Automaton: NOMINAL ⇄ DEGRADED ⇄ SAFE_HOLD ⇄ EMERGENCY<br/>• P4 Heat Redundancy: LEDs (15.2 kW, 90% heat) via Discrete CBF + 600 W probe<br/>• P2 CO2 Redundancy: Crop-uptake hold + 2000 ppm interlock + HSR-01 valve<br/>• P3 ±150 W FF clamp | P5 Overheat cap | P6 Command sanitizer"]
    ACT["Actuator Fault Layer & 1-Tick REST Boundary<br/>(stuck, efficiency, bias, dropout) → acts at k + 1"]
    VER["Formal Assurance Loop<br/>JSONL Logs → STL Evaluator / OnlineMonitor (SSR-01..30) → Falsifier"]

    PLANT -->|truth| SENS -->|y_k| L1 -->|obs + fused + flags| CTRL -->|u_perf| L2 -->|budgeted u, health| L3 -->|u_safe| ACT -->|applied u_k| PLANT
    ACT -.->|logs| VER
    L3 -.->|mode history| VER
```

- **Visual diagram (high-res SVG & PNG for slides/report):** `mars_simulation/figures/system_architecture_redundancy.svg`
