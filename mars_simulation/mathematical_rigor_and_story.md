# Mathematical Rigor, Formal Proofs & Narrative Backbone

This document fleshes out the exact mathematical derivations, guarantees, and story arc connecting every formal method in `mars_simulation/` for `presentation.tex` and `FINAL_ 513 Presentation (with notes).pptx`.

---

## 1. The Cohesive Story Arc (One Thread End-to-End)

1. **Setting & Crisis:** An uncrewed `10 m²` Martian lettuce greenhouse (`672 h` cycle, `3–22` light-minute Earth lag) faces `-120 °C` nights and `~6%` solar dust storms. Upstream NASA BioSim 2.0.0 had a 2008 bug (`MathUtils.exp` returned `|a|`) preventing crop transpiration, lacked thermal dynamics, and hid the shelf reservoir.
2. **Why It's Hard:** Observations are corrupted and delayed (`1 h` REST actuation lag vs. `35.1 h` thermal time constant); lighting, cabin heat, and battery drain are coupled (`90%` of lamp power is heat); cooling to hold `18–25 °C` dumps heat needed during storms; and the fault space cannot be enumerated.
3. **Formalization Before Design:** We stated safety in Signal Temporal Logic (`SSR-01..30`) with quantitative robustness $\rho$, forcing explicit noise-floor preconditions (`DETECT_MIN`).
4. **Defense-in-Depth Architecture:** Analytical redundancy (CUSUM + model fusion) isolates faults; structural redundancy (`SensorGuard` + `PowerBudgetSupervisor`) enforces plausibility and priority; a 4-mode non-Zeno Simplex supervisor (`FailSafeSupervisor`) guarantees safety via a discrete-time Control Barrier Function (`P4`) and mass-balance holds (`P2`, `P3`).
5. **Falsification as Design Discovery:** Automated search over fault schedules uncovered `HSR-01` (hardware CO₂ valve), `HSR-02` (`0.95` heater threshold), `600 W` probe current, `SAFE_HOLD` clamping, and open finding `F-3`, dropping counterexamples from `94` (OFF) to `0` on live BioSim.

---

## 2. Exact Mathematical Formulations & Guarantees

### A. Discrete-Time Plant with 1-Tick Actuation Delay (`interface/loop.py`, `interface/plant.py`)
At hourly step $k \in \{0, 1, \dots, T-1\}$ ($\Delta t = 3600\text{ s}$):
$$x_{k+1} = f\big(x_k,\; u^{\text{app}}_k,\; w_k,\; f^{\text{act}}_k\big), \qquad y_k = h(x_k) + f^{\text{sens}}_k$$
where $u^{\text{app}}_k = \mathcal{A}(u_k, f^{\text{act}}_k)$ passes through the actuator fault layer and acts over $[k, k+1]$—so a command computed from $y_k$ shows up in state $x_{k+1}$. Truth keys (`gh.temp_truth_C`, `crop.s0.reservoir_L`, `faults.active`) are stripped before controllers run.

### B. Exact Thermal Discretization (`thermal/model.py`)
The lumped cabin ODE is:
$$C_{\text{th}} \frac{dT}{dt} = Q_{\text{in}} - UA_{\text{eff}}(T, T_{\text{ext}}, u_{\text{rad}})\,\big(T - T_{\text{ext}}(t)\big)$$
with $Q_{\text{in}} = 0.90\,P_{\text{lamp}} + 1.00\,P_{\text{heater}}$, $C_{\text{th}} = 1{,}771{,}225\text{ J/K}$, $UA = 14.0\text{ W/K}$, and one-way radiator conductance:
$$UA_{\text{eff}} = \begin{cases} UA + \mathrm{clip}(u_{\text{rad}}, 0, 1)\,UA_{\text{rad}}, & T > T_{\text{ext}} \\ UA, & T \le T_{\text{ext}} \end{cases}$$
Holding inputs constant over $\Delta t = 3600\text{ s}$ gives the **exact analytical discrete step** (zero numerical integration error):
$$T_{k+1} = T_{\text{eq}} + (T_k - T_{\text{eq}})\,d, \qquad d = \exp\!\left(-\frac{UA_{\text{eff}}\,\Delta t}{C_{\text{th}}}\right) \approx 0.9719 \text{ (radiator closed)}, \qquad T_{\text{eq}} = T_{\text{ext}} + \frac{Q_{\text{in}}}{UA_{\text{eff}}}.$$

### C. Two-Sided CUSUM Residual Detection & Inverse-Variance Fusion (`estimators/thermal.py`)
For channel innovation $r_k = y_k - \hat{y}_k$ (where $\hat{y}_k$ includes first-order probe lag $\alpha = 1 - e^{-1/\tau}$, $\tau = 0.5\text{ h}$):
- **Combined noise spread:** $\sigma_{\text{spread}} = \sqrt{\sigma_{\text{sens}}^2 + \sigma_{\text{model}}^2}$ (for temperature: $\sqrt{0.15^2 + 0.25^2} \approx 0.2915\,^\circ\text{C}$).
- **Two-sided Page–Hinkley / CUSUM recurrence** with reference slack $\kappa = \delta_{\text{shift}} / 2$ ($0.5\,^\circ\text{C}$ for temp) and threshold $h = h_\sigma \sigma_{\text{spread}}$ ($4 \times 0.2915 \approx 1.166\,^\circ\text{C}$):
  $$g^+_k = \max\big(0,\; g^+_{k-1} + r_k - \kappa\big), \qquad g^-_k = \max\big(0,\; g^-_{k-1} - r_k - \kappa\big)$$
  An offset/drift alarm latches whenever $\max(g^+_k, g^-_k) > h$ and clears only after $|r_k| < 2\sigma_{\text{spread}}$ for `clear_ticks = 24` consecutive steps.
- **Why `DETECT_MIN` is mathematically necessary:** Any constant bias $|b| \le \kappa = 0.5\,^\circ\text{C}$ yields negative expected drift $E[r_k - \kappa] \le 0$ in $g^\pm_k$, so CUSUM cannot reliably cross $h$ without false alarms (`SSR-20`). Hence `DETECT_MIN` ($\ge 2.0\,^\circ\text{C}$ bias, $\ge 0.1\,^\circ\text{C/tick}$ drift) is the exact input pre-condition on `SSR-10`, while `SSR-01..05` bound sub-threshold errors.
- **Minimum-variance fusion (when sensor & model are healthy):**
  $$w = \frac{\sigma_{\text{model}}^2}{\sigma_{\text{sens}}^2 + \sigma_{\text{model}}^2}, \qquad \hat{T}_{\text{fused},k} = w\,y_k + (1 - w)\,\hat{T}_k$$
  falling back cleanly to $\hat{T}_k$ when the sensor is flagged.

### D. Quantitative STL Semantics (`safety/stl.py`, `safety/requirements.py`)
For discrete trace $s = (s_0, \dots, s_{T})$:
$$\rho(f(s) \ge 0, t) = \begin{cases} -\infty & \text{if } s_t \text{ is missing/NaN} \\ f(s_t) & \text{otherwise} \end{cases}$$
$$\rho(\neg\varphi, t) = -\rho(\varphi, t), \qquad \rho(\varphi \land \psi, t) = \min\big(\rho(\varphi, t), \rho(\psi, t)\big), \qquad \rho(\square_{[a,b]}\varphi, t) = \min_{t' \in [t+a, \min(t+b, T)]} \rho(\varphi, t')$$
Missing readings evaluate to $-\infty$ so unknown state is conservatively treated as unsafe (`OnlineMonitor` holds prefix verdicts until future windows close).

### E. 4-Mode Non-Zeno Hybrid Automaton (`FailSafeSupervisor`, `safety/failsafe.py`)
Ordered discrete modes $Q = \{0:\text{NOMINAL},\; 1:\text{DEGRADED},\; 2:\text{SAFE\_HOLD},\; 3:\text{EMERGENCY}\}$ with target guard $q^*(y_k, h_k) \in Q$:
$$q_{k+1}, c_{k+1} = \begin{cases} \big(q^*_k,\; 0\big), & \text{if } q^*_k \ge q_k \quad\text{(immediate escalation)} \\ \big(q_k - 1,\; 0\big), & \text{if } q^*_k < q_k \;\land\; c_k + 1 \ge \tau_{\text{dwell}} \quad (\tau_{\text{dwell}} = 6) \\ \big(q_k,\; c_k + 1\big), & \text{if } q^*_k < q_k \;\land\; c_k + 1 < \tau_{\text{dwell}} \end{cases}$$
- **Non-Zeno Theorem:** Every upward jump is bounded by $|Q|-1 = 3$ steps without an intervening downward step; every downward step requires $\tau_{\text{dwell}} = 6$ consecutive ticks below $q_k$. Therefore, over any finite horizon $T$ ticks, the total number of mode switches is strictly finite (and downward switches satisfy $\Delta t_{\text{down}} \ge 6\text{ h}$), preventing Zeno chattering under arbitrary flickering fault flags (`test_mode_switching_is_non_zeno_under_a_flickering_fault`).

### F. Discrete-Time Control Barrier Function (`P4`, `cbf_min_heat_W`)
Define the safe thermal set $\mathcal{C} = \{T \in \mathbb{R} \mid h(T) \ge 0\}$ with barrier $h(T) = T - T_{\text{floor}}$ ($T_{\text{floor}} = 16.0\,^\circ\text{C}$, leaving a $9\,^\circ\text{C}$ safety margin above `SSR-01`'s $7.0\,^\circ\text{C}$ cliff).

We require the discrete-time exponential CBF condition with decay factor $\gamma \in (0, 1]$ ($\gamma = 0.5$):
$$h(T_{k+1}) \ge (1 - \gamma)\,h(T_k) \iff T_{k+1} \ge T_{\text{floor}} + (1 - \gamma)(T_k - T_{\text{floor}}) =: T_{\text{target}}$$
During `P4` (`EMERGENCY` cold), the radiator is capped so it never steals required heat ($u_{\text{rad}} = 0$ until $Q_{\text{in}} > Q_{\text{need}}$). Substituting the exact discrete thermal step $T_{k+1} = T_{\text{eq}} + (T_k - T_{\text{eq}})d$ with $T_{\text{eq}} = T_{\text{ext}} + Q / UA$:
$$\left(T_{\text{ext}} + \frac{Q}{UA}\right)(1 - d) + d\,T_k \ge T_{\text{target}}$$
Solving for $Q$ and over-approximating the time-varying Martian exterior over $[k, k+1]$ by $T_{\text{ext,worst}} = \min\big(T_{\text{ext}}(k), T_{\text{ext}}(k+1)\big)$:
$$Q_{\text{CBF}}(T_k, T_{\text{ext,worst}}) = UA \left( \frac{T_{\text{floor}} + (1 - \gamma)(T_k - T_{\text{floor}}) - d\,T_k}{1 - d} - T_{\text{ext,worst}} \right)$$
Commanding backup lamp power $P_{\text{lamp}} \ge \frac{1}{0.90}\max(0, Q_{\text{CBF}} - \hat{Q}_{\text{heater}})$ yields:
1. **Forward Invariance:** If $T_k \ge 16\,^\circ\text{C}$, then $h(T_{k+1}) \ge 0.5\,h(T_k) \ge 0 \implies T_{k+1} \in \mathcal{C}$ for every Martian exterior temperature $T_{\text{ext}} \in [-121, +20]\,^\circ\text{C}$.
2. **Geometric Recovery:** If $T_k < 16\,^\circ\text{C}$, the deficit $16 - T_k$ halves every hour: $16 - T_{k+n} \le 0.5^n(16 - T_k)$.
3. **Explicit Assumptions:** Holds whenever $(C_{\text{th}}, UA)$ match the plant, $\hat{T}_k$ tracks $T_k$, and lamp capacity/battery can deliver $Q_{\text{CBF}}/0.90$ (worst case at $T=16\,^\circ\text{C}, T_{\text{ext}}=-120.15\,^\circ\text{C}$ requires $Q_{\text{CBF}} = 1{,}906\text{ W} \implies 2{,}118\text{ W}$ electrical vs. $15{,}200\text{ W}$ shelf limit).

### G. STL Falsification Problem (`scripts/sensor_safety_check.py`)
Parameterize a 1- or 2-fault schedule $\theta \in \Theta$ (`target`, `kind`, `magnitude`, `start ∈ [200, 400]`, `duration ∈ [6, 96]`). Minimize the sign-preserving squashed worst robustness across all hard requirements $\mathcal{R}_{\text{hard}}$:
$$\min_{\theta \in \Theta}\; J(\theta) = \min_{r \in \mathcal{R}_{\text{hard}}} \tanh\!\big(\rho(\varphi_r,\; \mathrm{run}(\pi, \theta))\big)$$
*(Squashing via $\tanh$ prevents large-unit margins like `85,000 Wh` battery from masking small-unit margins like `0.015` $\text{O}_2$ while preserving the violation sign $J(\theta) < 0 \iff \exists r:\rho < 0$.)* Solved via $N$ uniform random samples followed by $L$ Gaussian/integer local perturbations around the lowest-$J(\theta)$ sample.
