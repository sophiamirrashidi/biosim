# Clean 17-Slide Deck & Timed 10-Minute Presentation Script (Simple)

Designed directly around `CSCI_513_Project_Presentation_Rubric.pdf` (`1m Motivation / 2m Problem / 3m Solution & Formal Reasoning / 3m Results & Findings / 1m Challenges & Conclusion`), matching the 17-slide visual deck (`mars_simulation/slides/clean_slides.pdf`) in a concise, natural speaking style (**`9:40` total** across all 5 team members).

---

## Speaker & Timing Overview (`9:40` total — 20 s buffer under 10:00)

| Section (Rubric Target) | Slides | Speaker(s) | Time |
|---|---|---|---:|
| 1. Motivation (`~1 min`) | Slides 1–2 | **Sophia** | `0:55` |
| 2. Problem Definition (`~2 min`) | Slides 3–7 | **Sophia** (`1:40`) + **Ameya** (`0:25`) | `2:05` |
| 3. Solution & Formal Reasoning (`~3 min`) | Slides 8–12 | **Ameya** (`1:10`) + **Toni/Siddhant** (`0:35`) + **Daniel** (`1:10`) | `2:55` |
| 4. Results & Findings (`~3 min`) | Slides 13–16 | **Daniel** (`0:40`) + **Ameya** (`0:40`) + **Siddhant/Toni** (`0:45`) + **Daniel** (`0:40`) | `2:45` |
| 5. Challenges & Conclusion (`~1 min`) | Slide 17 | **Daniel** (or **Sophia**) | `1:00` |
| **Total** | **17 slides** | **All 5 students** | **`9:40`** |

---

## Slide-by-Slide Verbatim Script

### Slide 1 — Title (`Sophia`, `0:00 – 0:15`, `15 s`)
> "Hi everyone, we're Sophia, Ameya, Toni, Siddhant, and Daniel. Today we'll show how we used formal methods and runtime assurance to keep an autonomous Mars greenhouse alive when its sensors and hardware fail."

### Slide 2 — Motivation (`Sophia`, `0:15 – 0:55`, `40 s`)
> "Picture an uncrewed ten-square-meter lettuce greenhouse growing food on Mars before astronauts arrive. Outside, nights plunge to minus 120 degrees Celsius—dropping the cabin four degrees an hour—and dust storms cut sunlight to six percent for weeks. Even at a 1-hour control step, Earth cannot babysit this habitat: light delay alone reaches 44 minutes round-trip, plus communications blackouts. As you can see on the live telemetry here, when a night heater fails without autonomous protection, the crop freezes fast. NASA BioSim simulates the biology, but lacks Mars thermal physics and fault guarantees. So how do we guarantee autonomous survival when sensors and hardware fail?"

### Slide 3 — Farm Entities & Sensors (`Sophia`, `0:55 – 1:15`, `20 s`)
> "Here is the physical farm we control. Inside an insulated greenhouse cabin sits our hydroponic lettuce bed, supported by solar panels, battery storage, an electric heater, grow lights—where 90 percent of power turns into cabin heat—plus CO₂ injection and closed-loop water recycling. Our software only sees the blue sensor pills—not the hidden ground truth."

### Slide 4 — Problem (1/2): The Control Game (`Sophia`, `1:15 – 1:40`, `25 s`)
> "Formally, our problem is a delayed feedback game. Every hour, the plant advances with hidden true state, noisy and half-hour-delayed sensor readings, and one-hour-delayed actuator commands. Using only past observations, our causal policy must satisfy every hard safety invariant across one to two concurrent hardware or sensor faults above the noise floor, assuming known cabin heat parameters."

### Slide 5 — Problem (2/2): Hard STL Safety Requirements (`Sophia`, `1:40 – 2:05`, `25 s`)
> "This table lists our hard STL survival rules. Cabin temperature must stay between 7 and 32 degrees Celsius at all times so crops never freeze or scorch; gas and pressure stay crew-safe; battery never drops below 10 kilowatt-hours; root-zone water holds at least two liters; and after any heater loss, temperature must recover above 15 degrees within two hours. Only when healthy do we optimize lettuce yield."

### Slide 6 — Why a Simple Thermostat Fails (`Sophia`, `2:05 – 2:35`, `30 s`)
> "Four challenges make a simple thermostat fail. First, sensor bias and lag make a lying probe look like real cooling. Second, grow lights produce 90 percent waste heat, coupling power and temperature. Third, cooling for peak growth vents afternoon heat we need to survive dust storms. Finally, the continuous and combined fault space cannot be tested one scenario at a time. Over to Ameya."

### Slide 7 — Prior Work & Open Gap (`Ameya`, `2:35 – 3:00`, `25 s`)
> "Thanks Sophia. Existing tools solve pieces of this, but leave an open gap. NASA BioSim handles biology and resource flows well, yet lacks Mars thermal physics and runtime safety checks. Recent Simplex work like Bb-Simplex enforces safety barriers in microgrids, but assumes clean sensors and skips temporal logic verification. Our work bridges all three over noisy, delayed greenhouse dynamics."

### Slide 8 — System Architecture & Redundancy (`Ameya`, `3:00 – 3:35`, `35 s`)
> "Our architecture wraps the 1-hour BioSim and thermal loop with strict truth isolation and three layers of redundancy. First, Layer 1 cross-checks every noisy sensor against physics and mass-balance models. Nominal controllers then propose growth commands, which pass through Layer 2—power budgeting and sanity guards—and Layer 3, our hybrid fail-safe supervisor, before touching any actuator. Every run is verified against STL rules."

### Slide 9 — Layer 1: Physics Residuals & CUSUM (`Ameya`, `3:35 – 4:10`, `35 s`)
> "To separate a lying sensor from true cooling, Layer 1 runs exact 1-hour thermal and gas models alongside the plant. As this live drift test shows, normal sensor noise stays inside our deadband, keeping the CUSUM score flat at zero with zero false alarms. When a sensor drifts, CUSUM crosses its threshold in six hours—well inside our 24-hour STL limit—while power checks isolate broken actuators first. Over to Toni and Siddhant."

### Slide 10 — Coupled Water, Power & Lighting (`Toni` `0:15` + `Siddhant` `0:20`, `4:10 – 4:45`, `35 s`)
> **[Toni, 15s]:** "Because BioSim hides root-zone water from controllers, we estimate it from humidity and plant CO₂ uptake and hold a five-liter buffer. Sump probes cross-check this model, while our power supervisor reserves battery first for heating, then lighting, then water recycling."
> **[Siddhant, 20s]:** "On lighting, our tests showed early blackouts hurt lettuce yield eight times more than late ones. So our lighting controller dims only when the heater is idle, adapts to crop age and battery hours left, and cross-checks lamp power against light readings. Now Daniel will cover our Layer 3 fail-safe."

### Slide 11 — Layer 3: Non-Zeno Hybrid Automaton (`Daniel`, `4:45 – 5:20`, `35 s`)
> "Thanks Siddhant. Our Layer 3 supervisor uses four safety modes—nominal, degraded, safe-hold, and emergency—to avoid jerky actuator chatter. When a fault hits, it escalates immediately within one hour to protect safety deadlines. Stepping back down, however, requires six consecutive healthy hours per level, which makes switching flicker-free and mathematically non-Zeno across noisy fault flags."

### Slide 12 — Layer 3: Discrete-Time CBF (`Daniel`, `5:20 – 5:55`, `35 s`)
> "In emergency mode, our Control Barrier Function turns the grow lights—90 percent waste heat—into a backup heater. Requiring temperature to recover halfway toward 16 degrees each hour against worst-case night cold proves the cabin stays safely at or above 16 degrees. That takes just 2.12 kilowatts versus 15.2 available, while keeping a small probe current on the heater so burnout remains observable."

### Slide 13 — Results: Live Heater Burnout (`Daniel`, `5:55 – 6:35`, `40 s`)
> "Now let's look at live BioSim results. When we kill the main heater for 72 hours, the unprotected controller—in red—sees the failure but still freezes the cabin to minus 4.8 degrees, failing four STL specs. With our fail-safe in blue, the supervisor switches to emergency backup LED heating on Martian nights, holding 20.5 to 25 degrees with zero failures and a plus 7-degree safety margin."

### Slide 14 — Results: Atmosphere & CO2 Containment (`Ameya`, `6:35 – 7:15`, `40 s`)
> "Our atmosphere experiments show that sensor fusion cuts temperature error from 6.58 down to 0.11 degrees RMS under severe bias. During CO₂ sensor dropout, the unprotected baseline starves the crop to zero ppm, while our mass-balance hold keeps concentration steady. However, a physically stuck-open valve still pushes past 5000 ppm, proving why hardware needs an independent shutoff valve."

### Slide 15 — Results: Dust Storms & Water Loop (`Siddhant` `0:25` + `Toni` `0:20`, `7:15 – 8:00`, `45 s`)
> **[Siddhant, 25s]:** "Adding passive radiator cooling lifts nominal harvest from 29.7 to 32.6 kilograms. During 14-day dust storms, daytime heat banking and age-aware lighting maintain over 31 kilograms of lettuce with zero heating shortfalls and safe battery reserves. Only a 21-day storm drains the battery to its hardware cutoff."
> **[Toni, 20s]:** "Our irrigation loop grew 35.5 kilograms of lettuce while recycling 80.4 liters of water. Across seven fault tests, the estimator and sump cross-check caught every fault with zero false alarms and 0.089-liter accuracy."

### Slide 16 — Results: STL Falsification (`Daniel`, `8:00 – 8:40`, `40 s`)
> "Finally, we threw an automated STL falsifier across random and adversarial fault schedules to break our controller. Without the fail-safe, falsification finds dozens of crashes; with it active, violations drop to zero across all 293 offline and 4 live tests, keeping at least a plus 4.02-degree live margin. Falsification also directly uncovered our hardware valve boundary and a 95-percent heater degradation rule."

### Slide 17 — Challenges, Scope, Research Gaps & Takeaway (`Daniel`, `8:40 – 9:40`, `60 s`)
> "Our hardest engineering challenge was telling a lying temperature probe apart from true cooling across a 1-hour delay and coupled light-heat dynamics. Honestly scoping what remains: two physical walls stand out—a stuck-open CO₂ valve needs a hardware solenoid, and dust storms past 14 days outlast finite batteries without nuclear baseload. In modeling scope, we treated the cabin as one lumped node with an idealized radiator and deferred sub-hour relays to hardware. Three open research gaps remain: detecting subtle faults below sensor noise, adaptive barriers when thermal parameters shift, and compositional formal proofs across the full biological-thermal loop. Our key takeaway is simple: detecting faults isn't enough—physics models let us act safely, barriers prove invariance, and falsification reveals where software ends. Thank you!"

---

### Backup Slide (Q&A Only) — Live BioSim + OpenMCT Protected Telemetry (Slide 18)
- **Left (`burnoutprotected.png`):** Protected `burnout` run showing cabin holding `20.9–25.0 °C`, LED grow lamps automatically surging to `~2.24 kW` at night, and the `600 W` heater observability probe checking recovery.
- **Right (`scenarios.png`):** Simultaneous 3-fault `showcase` run surviving `-400 ppm` CO₂ bias, heater burnout, and a `50%` dust storm solar drop end-to-end on live OpenMCT.
