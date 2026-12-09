# Clean 16-Slide Deck & Timed 10-Minute Presentation Script

Designed directly around `CSCI_513_Project_Presentation_Rubric.pdf` (`1m Motivation / 2m Problem / 3m Solution & Formal Reasoning / 3m Results & Findings / 1m Challenges & Conclusion`), with clean, uncluttered slides (`mars_simulation/slides/clean_slides.pdf`) and a **`9:55` verbatim script** (~1,390 words across all 5 team members).

---

## Speaker & Timing Overview (`9:55` total — 5 s buffer under 10:00)

| Section (Rubric Target) | Slides | Speaker(s) | Time |
|---|---|---|---:|
| 1. Motivation (`~1 min`) | Slides 1–2 | **Sophia** | `0:55` |
| 2. Problem Definition (`~2 min`) | Slides 3–6 | **Sophia** (`1:35`) + **Ameya** (`0:30`) | `2:05` |
| 3. Solution & Formal Reasoning (`~3 min`) | Slides 7–11 | **Ameya** (`1:20`) + **Tony/Siddhant** (`0:35`) + **Daniel** (`1:05`) | `3:00` |
| 4. Results & Findings (`~3 min`) | Slides 12–15 | **Daniel** (`0:45`) + **Ameya** (`0:45`) + **Siddhant/Tony** (`0:45`) + **Daniel** (`0:40`) | `2:55` |
| 5. Challenges & Conclusion (`~1 min`) | Slide 16 | **Daniel** (or **Sophia**) | `1:00` |
| **Total** | **16 slides** | **All 5 students** | **`9:55`** |

---

## Slide-by-Slide Verbatim Script

### Slide 1 — Title (`Sophia`, `0:00 – 0:15`, `15 s`)
> "Hi everyone, we're Sophia, Ameya, Tony, Siddhant, and Daniel. Today we'll show how we used formal methods and runtime assurance to keep an autonomous Martian greenhouse alive when its sensors and hardware fail."

### Slide 2 — Motivation (`Sophia`, `0:15 – 0:55`, `40 s`)
> "Picture an uncrewed ten-square-meter hydroponic lettuce greenhouse pre-deploying food on Mars before crew land. Outside, surface temperatures plunge to minus 120 degrees Celsius every night, and dust storms cut solar power to 6 percent for weeks. Even though BioSim steps on a 1-hour boundary, Earth still cannot babysit it: round-trip speed-of-light delay alone reaches 44 minutes, Deep Space Network passes are intermittent, and solar conjunction brings days-long blackouts—while an unheated cabin loses roughly 4 degrees Celsius every hour. NASA BioSim models nominal crops, yet lacked Mars thermal balance, hid root-zone water, and gave no fault safety. So how do we guarantee autonomous survival at the 1-hour boundary when sensors and hardware fail?"

### Slide 3 — Farm Entities & Sensors (`Sophia`, `0:55 – 1:15`, `20 s`)
> "First, here is our physical farm. Inside a 50-cubic-meter cabin sits a 10-square-meter hydroponic lettuce bed fed by a solar-and-battery power bus, a 5-kilowatt heater, 20-kilowatt-max crop LEDs whose power turns 90 percent into heat, a $\text{CO}_2$ injector, and closed-loop water recycling. Every controller sits behind the bottom observation boundary—reading noisy, delayed temperature, $\text{CO}_2$, PAR light, and root-zone sump probes rather than hidden ground truth."

### Slide 4 — Problem Definition (`Sophia`, `1:15 – 1:50`, `35 s`)
> "Before discussing our solution, here is our precise problem definition. We have a 1-hour discrete-time plant integrating continuous thermal physics ($\tau = 35.1\text{ h} \gg 1\text{ h}$) with BioSim biology, leaving sub-second electrical relays to hardware. Commands act one hour later, and policy $\pi$ sees only corrupted observations $y_k$. Across sensor faults and actuator failures, $\pi$ must guarantee hard STL invariants $\varphi_{\text{hard}}$: cabin 7 to 32 degrees always, $\text{CO}_2$ below 5000 ppm, habitable $\text{O}_2$ and pressure, 10 kilowatt-hours battery margin, at least 2 liters in the root zone after priming, and recovery above 15 degrees within 2 hours of heater loss—assuming known $C_{\text{th}}, UA$ and one to two faults above noise."

### Slide 5 — Why This Problem Is Hard (`Sophia`, `1:50 – 2:30`, `40 s`)
> "Why isn't this just a standard thermostat? Four reasons. First, truth is hidden and lagged: a plus-3.5-degree sensor bias looks identical to real warming across a 1-hour actuation lag and a 35-hour thermal time constant. Second, everything is coupled: crop LEDs drive growth, 90 percent of their power becomes cabin heat, and all of it drains the battery—so dimming lamps while heating saves almost no net energy. Third, goals conflict: cooling to hold the 18-to-25-degree growth band throws away daytime heat a dust storm needs at night. Fourth, the continuous and combinatorial fault space cannot be brute-forced. I'll hand to Ameya for prior work gaps and our architecture."

### Slide 6 — Prior Work & Open Gap (`Ameya`, `2:30 – 3:00`, `30 s`)
> "Thanks Sophia. Before turning to our solution, notice why existing work leaves this gap open. NASA BioSim 2.0.0 is an established life-support simulator, yet it models terrestrial habitats without Mars thermal physics or runtime safety guarantees. Meanwhile, Damare et al.'s Bb-Simplex uses barrier certificates to keep microgrids safe, but assumes clean measurements and leaves temporal verification to future work. Closing this over noisy, delayed, coupled life-support physics is the open gap our architecture addresses."

### Slide 7 — System Architecture & Redundancy (`Ameya`, `3:00 – 3:40`, `40 s`)
> "This diagram shows how our hourly loop enforces strict truth-versus-observation isolation across three layers of redundancy. BioSim plus our thermal ODE steps ground truth, then strips truth-only keys before sensor faults are injected. Layer 1 is analytical redundancy: physics and mass-balance monitors cross-check every sensor. Nominal controllers propose performance commands, which pass through Layer 2—power budgeting and the model-free `SensorGuard`—and finally Layer 3, our Simplex `FailSafeSupervisor`, before hitting the 1-hour REST boundary. Every tick is logged and scored in STL."

### Slide 8 — Layer 1: Analytical Redundancy & CUSUM (`Ameya`, `3:40 – 4:20`, `40 s`)
> "To tell a lying sensor from a really cooling cabin, we run an exact 1-hour thermal model and a pressure-and-temperature-scaled gas balance in parallel with the plant. Notice why we used two-sided CUSUM on the residual $r_k$: as this live BioSim drift plot shows, healthy noise stays inside the slack $\kappa$, keeping the CUSUM statistic flat at zero for zero false alarms. Under a 0.15-degree-per-hour drift, CUSUM integrates cleanly across threshold $h$ in 6 hours—well inside our 24-hour STL deadline—while inverse-variance fusion holds cabin error near 0.17 degrees. Exact power and flow checks catch actuator failures first so sensors aren't blamed. That mathematical slack also gives us our `DETECT_MIN` noise preconditions. Over to Tony and Siddhant for water, power, and lighting."

### Slide 9 — Coupled Resource Subsystems (`Tony` `0:15` + `Siddhant` `0:20`, `4:20 – 4:55`, `35 s`)
> **[Tony, 15s]:** "BioSim hides the lettuce reservoir from controllers, so we estimate it from vapor balance and $\text{CO}_2$ uptake (`0.61` liters per mole) and hold a compact 5-liter buffer. A sump sensor and the estimator cross-check each other, while `PowerBudgetSupervisor` protects battery reserves by prioritizing heater first, then lamps, then water recycling."
> **[Siddhant, 20s]:** "In lighting, our experiments showed 75 percent light cuts yield in half, and early blackouts hurt 8 times more than late ones. So `LightingController` v2 dims on estimated battery hours remaining—sooner near harvest—and **only while the heater is idle**, while `LampMonitor` compares power draw against PAR readings to separate weak LEDs from biased light sensors. Now Daniel will explain the formal fail-safe."

### Slide 10 — Layer 3: Non-Zeno Hybrid Automaton (`Daniel`, `4:55 – 5:30`, `35 s`)
> "Thanks Siddhant. Our `FailSafeSupervisor` is a four-mode hybrid automaton: `NOMINAL`, `DEGRADED`, `SAFE_HOLD`, and `EMERGENCY`. Why a hybrid automaton with asymmetric dwell? Because if a noisy flag flickers every hour, naive switching chatters actuators. As this plot verifies, escalation is immediate—zero ticks—to guarantee timing requirements, while stepping down takes six consecutive calm ticks per level, making every trajectory provably non-Zeno. Across modes, protocols P1 through P6 substitute fused values, hold $\text{CO}_2$ at crop uptake, clamp `SAFE_HOLD` heater power within $\pm 150\text{ W}$ of model feedforward, and sanitize commands."

### Slide 11 — Layer 3: Discrete-Time CBF (`Daniel`, `5:30 – 6:00`, `30 s`)
> "In `EMERGENCY`, protocol P4 turns the crop LEDs—where 90 percent of power is heat—into a certified backup heater using a discrete-time Control Barrier Function. We define $h(T) = T - 16\,^\circ\text{C}$ and require $h(T^+) \ge 0.5\,h(T)$ against the coldest exterior temperature over the coming hour. On this phase map, that closed-form law proves the set $\{T \ge 16\,^\circ\text{C}\}$ is forward invariant—needing at most `2.12 kW` of our `15.2 kW` lamps at minus 120 degrees—and keeps a 600-watt probe current on the faulty heater so burnout stays observable."

### Slide 12 — Results: Live Heater Burnout Demo (`Daniel`, `6:00 – 6:45`, `45 s`)
> "Now let's look at what the experiments prove on live BioSim. In `final_demo.py`, we kill the primary heater for 72 hours at tick 300. Without the fail-safe—the red curve—the monitor flags burnout, yet the cabin freezes to minus 4.8 degrees, violating four STL requirements with robustness minus 11.8 degrees. With our fail-safe—the blue curve—the supervisor enters `EMERGENCY` within 4 hours, ramps lamps up to 2.24 kilowatts on Martian nights, and holds 20.5 to 25.0 degrees—zero violated requirements and a plus 7-degree safety margin."

### Slide 13 — Results: Atmosphere & CO2 Containment (`Ameya`, `6:45 – 7:30`, `45 s`)
> "The same pattern holds for atmosphere and gas faults. On live BioSim, all 8 scenarios in `atmosphere_fault_check.py` pass with zero false alarms; even a minus 12-degree sensor bias is caught instantaneously and fused down from 6.58 to 0.11 degrees RMS. On the left plot, a $\text{CO}_2$ sensor dropout normally starves the crop to zero ppm, and a minus 400 ppm bias over-injects to 1590 ppm; `P2` mass-balance hold keeps $\text{CO}_2$ steady near 1180 ppm. On the right, a physically stuck-open valve still climbs past 5000 ppm to 16,748 ppm—proving why software containment stops at hardware isolation valve `HSR-01`."

### Slide 14 — Results: Dust Storms & Water Loop (`Siddhant` `0:25` + `Tony` `0:20`, `7:30 – 8:15`, `45 s`)
> **[Siddhant, 25s]:** "In full-system dust storms, adding the radiator raised fault-free harvest from 29.7 to 32.6 kilograms. Raising the storm cooling setpoint to 29 degrees banks afternoon heat and eliminates night heater starvation in 14-day storms, while age-aware lighting delivers 31.3 to 31.5 kilograms with zero dark hours and higher battery reserves (`14.9–32.4 kWh`). Beyond 14 days, however, a 21-day storm hits our 5 kWh physical battery floor and freezes."
> **[Tony, 20s]:** "Across the water loop, fixing a 2008 `MathUtils.exp` bug in BioSim restored crop transpiration so the loop runs cleanly—delivering 35.5 kilograms while recycling 80.4 liters, and mutual cross-checking catches all seven root-zone fault scenarios with zero false alarms and 0.089-liter RMS accuracy."

### Slide 15 — Results: STL Falsification & Design Fixes (`Daniel`, `8:15 – 8:55`, `40 s`)
> "Finally, we attacked the full closed loop with optimization-based STL falsification. Without the fail-safe, seed 1 produced 60 to 94 counterexamples, plunging to minus 16.5 degrees. With the fail-safe, counterexamples dropped to zero across seeds 1 through 4 and live BioSim, preserving a plus 4.02-degree live margin. Even better, falsification directly drove our design: `HSR-02` tightened heater degradation detection from 80 to 95 percent, fixed `SAFE_HOLD` clamping, motivated our 600-watt probe current, resolved `F-3`, and established hardware isolation valve `HSR-01`."

### Slide 16 — Challenges, Scope, Research Gaps & Takeaway (`Daniel`, `8:55 – 9:55`, `60 s`)
> "Our hardest challenge was separating sensor faults from true thermal loss across a 1-hour actuation lag and tight lamp–heat–battery coupling. Looking honestly at what remains, we separate physical and modeling scope from open research gaps. Physically, a stuck-open $\text{CO}_2$ valve (`HSR-01`) needs a hardware shutoff solenoid, and dust storms beyond 14 days hit First-Law battery capacity limits requiring RTG baseload or larger storage. In scope, we modeled an uncrewed single-node cabin with an idealized fault-free radiator and deferred sub-hour relays to hardware. Finally, three open research problems remain: sub-noise signal limits below CUSUM slack, adaptive barrier functions under uncertain thermal parameters, and compositional proofs—beyond falsification—over coupled biological–thermal dynamics. Our takeaway is simple: detecting a fault isn't enough—you need physical models to act safely, barrier functions to prove invariance, and falsification to show where software ends. Thank you!"
