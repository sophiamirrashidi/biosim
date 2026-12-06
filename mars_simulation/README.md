# mars_simulation

Python side of the Mars lettuce greenhouse project. BioSim (the Java server in this repo) is the plant. This folder holds the interface, configs, controllers and analysis. The Docker image doesn't include this folder.

This branch needs a **patched BioSim build** (see `plant_next_steps.md`, "BioSim patches"): it fixes a bug that stopped crops transpiring, makes the dehumidifier hold a humidity target, and reports the shelf reservoir. `BioSimPlant.reset()` refuses to run against an old build. Rebuild after pulling: `docker compose build`, or without Docker, `mvn -DskipTests package` with Java 21.

## Setup

```bash
# from the repo root
docker compose up --build biosim-server    # BioSim on localhost:8009
# or without Docker (Java 21 + Maven):
#   mvn -DskipTests package && java -jar target/biosim-2.0.0-jar-with-dependencies.jar

cd mars_simulation
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python scripts/smoke_test.py               # first check against the live server
python scripts/water_check.py              # one lettuce cycle with the irrigation controller
python scripts/atmosphere_fault_check.py   # temperature/CO2 fault scenarios, PASS/FAIL per scenario
python scripts/sensor_safety_check.py      # falsification against the sensor safety requirements
pytest                                     # offline tests (no server needed)
pytest -m live                             # tests against the live server
```

## Final demo

```bash
python scripts/final_demo.py               # live BioSim, about 5 s
python scripts/final_demo.py --fake        # no server
```

The heater burns out at tick 300 for 72 h. The run is done twice with the same sensors, monitor and controllers, once without `safety.FailSafeSupervisor` and once with it. Live BioSim, 2026-11-30:

| | Cabin temperature | Safety requirements failed |
|---|---|---|
| Without fail-safe | −4.8 .. 27.7 °C | SSR-01, SSR-22, SSR-23, SSR-30 |
| With fail-safe | 20.5 .. 25.0 °C | none |

With the fail-safe, the supervisor goes to EMERGENCY within 4 h and drives the lamps up to about 2.2 kW as backup heat at night, sized by the control barrier function.

## Temperature control

`HybridPlant` steps the thermal model: $C \, dT/dt = 0.9 P_{lamp} + P_{heater} - (UA + u \, UA_{rad})(T - T_{ext})$.

- **Heater** (`cmd.heater_W`, a BioSim power consumer) holds 22 °C.
- **Radiator** (`cmd.radiator_frac` = $u$ in [0, 1], thermal model only, no power draw) dumps cabin heat to the exterior at up to $UA_{rad}$ = 200 W/K. It can't cool below the exterior temperature. Without it, full LED light pushed the cabin to 29 °C on warm afternoons.
- **`HVACTemperatureController`** heats below 22 °C and opens the radiator above 23.5 °C. The gap lets the cabin keep some daytime lamp heat for the night.
- **Storm mode:** when the last sol's solar peak is under 5 kW or the battery is under 80 kWh, the radiator only opens above 29 °C. The cabin then banks the afternoon heat, and the battery doesn't have to pay for it at night.
- **Fail-safe:** P3 holds the radiator near its feedforward. P4 lets it shed only heat the barrier function doesn't need. P5 opens it fully.

## Status (2026-11-30)

`pytest`: 288 passed, 4 expected failures. `pytest -m live`: 4 passed. All `scripts/` run against live BioSim. With no faults, the cabin stays at 21.1–24.8 °C on live BioSim at full light.

Known limitations:

- **CO2 injector stuck open can't be stopped in software** (F-1). Allocated to a hardware isolation valve.
- **Temperature sensor bias during a heater burnout is not flagged** (F-3).
- **The radiator is idealized.** It draws no power and has no faults of its own yet.
- **Dust storms over about 14 days.** The battery reaches its reserve, the heater is starved, and the cabin freezes whatever the lamps or radiator do (`results/storm_run.md`). 14-day storms cause no heater shortfall.
- **`atmosphere_fault_check.py --no-failsafe` heater burnout fails by design.** With `FailSafeSupervisor` (default) all 8 scenarios pass; `--no-failsafe` reproduces the unshielded baseline. `final_demo.py` shows both side by side.

## Water and irrigation

The water loop: `Potable_Water_Store` (irrigation tank) → lettuce bed reservoir → transpired vapor → `Dehumidifier` (holds RH 0.7) → `Dirty_Water_Store` → `Water_Recycler` → back to the tank.

- **`estimators.ReservoirEstimator`** estimates the bed's reservoir level. BioSim hides it from controllers; the true value is the truth-only key `crop.s0.reservoir_L`. The estimate is uptake = transpiration (from the greenhouse vapor balance) + 0.61 L per mol of CO2 taken up. It gets an exact reading whenever the draw comes in under the cap.
- **`controllers.IrrigationController`** keeps a small buffer in the reservoir (24 h of uptake, at least 5 L) instead of keeping it full, and runs the recycler on whatever dirty water is waiting. It sets `cmd.crop_water_L` and `cmd.recycler_power_W`.

```python
from controllers import IrrigationController
run(BioSimPlant(), {"irrigation": IrrigationController(), ...}, n_ticks=700)
```

## How to use it

```python
from interface import BioSimPlant, FakePlant, Fault, TickLogger, run

def irrigation(obs):                       # gets a state dict, returns a command dict
    return {"cmd.crop_water_L": 2.0 if obs["water.grey_L"] > 100 else 0.0}

storm = Fault(tick=200, kind="malfunction", target="Solar_Array",
              params={"intensity": "SEVERE_MALF", "length": "PERMANENT_MALF"}, duration=72)

with TickLogger("logs/run.jsonl") as log:
    run(BioSimPlant(), {"irrigation": irrigation}, n_ticks=672,
        fault_schedule=[storm], logger=log)
```

Use `FakePlant()` in place of `BioSimPlant()` to work without the server. It has the same keys and toy dynamics.

## Using the client directly

Most code should go through `BioSimPlant` and `run()`. Use `BioSimClient` for debugging or for anything the state dict doesn't cover. It returns raw BioSim JSON. To get the flat state dict, use `bindings.to_state(client.state())`.

```python
from pathlib import Path
from interface import BioSimClient, Intensity, Length

client = BioSimClient("http://localhost:8009")
client.start(Path("configs/mars_lettuce.biosim").read_text())   # returns sim id
client.tick()                                                   # returns tick count
bed = client.module("Lettuce_Bed")                              # raw JSON for one module
client.set_consumer("Lettuce_Bed", "GreyWater", [5.0])
mid = client.add_malfunction("Solar_Array", Intensity.SEVERE, Length.PERMANENT)
client.clear_malfunction("Solar_Array", mid)
```

| Method | What it does |
|--------|--------------|
| `list_sims()` | ids of all sims on the server |
| `start(xml)` | starts a new sim and returns its id. The client then uses that sim. |
| `attach(sim_id)` | points the client at an existing sim |
| `tick()` | advances one tick and returns the tick count |
| `state()` | full raw state: `{"globals": ..., "modules": ...}` |
| `globals()` | globals only (`ticksGoneBy`, `tickLength`, ...) |
| `module(name)` | one module's consumers, producers, properties and malfunctions |
| `set_consumer(module, type, [rates], connections=None)` | sets `desiredFlowRates` on a consumer |
| `set_producer(module, type, [rates], connections=None)` | same, for a producer |
| `add_malfunction(module, intensity, length, tick=None)` | starts a malfunction now and returns its id. With `tick`, schedules it instead and returns `None`. |
| `malfunctions(module)` | lists a module's malfunctions |
| `clear_malfunction(module, id=None)` | clears one malfunction, or all of them if no id is given |

Notes:
- **Spell `type` exactly as the state JSON does** (`GreyWater`, `PotableWater`, `Power`, `CO2`). Lowercase fails.
- **Only desired rates can change.** `maxFlowRates` is fixed by the XML.
- **Errors:** a failed request raises `BioSimError`, which carries `.status` and BioSim's `.message`.

## The data each tick

```
BioSim JSON --bindings--> truth --(truth-only keys removed)--> sensor_layer --> obs
obs --> controllers --> supervisor --> actuator_layer --> applied --> BioSim (REST) --> tick
every stage is logged: truth, obs, commands (per controller), applied, active faults
```

| Hook | Signature | Default |
|------|-----------|---------|
| controller | `f(obs) -> {cmd_key: value}` | none |
| `sensor_layer` | `f(truth, ctx) -> obs` | pass-through |
| `supervisor` | `f(obs, {controller_name: cmds}, ctx) -> cmds` | merge, error if two controllers set the same key |
| `actuator_layer` | `f(cmds, ctx) -> applied` | pass-through |

`ctx.active_faults` lists the faults active this tick:
- `kind="malfunction"` faults are applied by BioSim itself.
- Any other kind (`"noise"`, `"dropout"`, `"stuck"`, ...) only has an effect if a sensor or actuator layer looks for it.

All faults go into the log, so detection can be scored against them.

## Files

| File | What it holds |
|------|---------------|
| `interface/schema.py` | Every state and command key with units. Start here. |
| `interface/bindings.py` | The only place that knows BioSim module names. Change it when the config changes. |
| `interface/client.py` | 1:1 REST wrapper (`BioSimClient`). |
| `interface/plant.py` | `BioSimPlant`, `FakePlant`, and `HybridPlant` (either one plus the Python thermal model). |
| `interface/loop.py` | `run()`, the per-tick pipeline. |
| `interface/log.py` | JSONL tick log, read by the dashboard and evaluation. |
| `configs/mars_lettuce.biosim` | Greenhouse, 10 m² lettuce, solar power, water loop with recycler, CO2 injector. |
| `estimators/water.py` | `ReservoirEstimator`, the hidden reservoir level from observable flows. |
| `controllers/irrigation.py` | `IrrigationController`, reservoir buffer and recycler. |
| `scripts/water_check.py` | Live check: one cycle, estimator scored against BioSim's true reservoir. |
| `scripts/atmosphere_fault_check.py` | Live check: one run per temperature/CO2/heater fault, scored for detection and cabin safety. Exits 1 if any scenario fails. `--fake` for FakePlant. |
| `plant_next_steps.md` | Open decisions for the thermal model and plant coupling. |
| `sensor_safety_requirements.md` | Sensor safety requirements (STL), hazard analysis and fail-safe protocols. |
| `safety/` | STL robustness monitor, the requirements as code, `SensorGuard` and `FailSafeSupervisor`. |
| `scripts/final_demo.py` | Final presentation demo: heater burnout with and without the fail-safe. |
| `scripts/sensor_safety_check.py` | Falsification search over fault schedules against the safety requirements. Exits 1 on a counterexample. |

## Things that will bite you

- **Temperature comes from `HybridPlant`.** BioSim has no thermal model of its own. `HybridPlant` steps ours and pushes the result to BioSim each tick, so the crop grows at that temperature. If the push fails (an old BioSim build without the temperature endpoint), the run stops instead of carrying on at a stale temperature.
- **Truth is truth.** `HybridPlant` puts the true cabin temperature in `gh.temp_C` and leaves BioSim's gas values alone. Sensor lag, noise and faults are added only by `sensors.AtmosphereSensorLayer`. `gh.temp_truth_C` is truth-only, so controllers can't read around a faulty sensor.
- **Commands act one tick later.** A command computed at tick $k$ shows up in the state at tick $k+1$.
- **The XML sets the command ceilings.** `maxFlowRates` in the config is the upper limit for each command, and REST can't raise it. `BioSimPlant.reset()` refuses to run if a ceiling is below the range in `schema.COMMAND_KEYS`.
- **Two settings in the config must stay.** `tickLength="1"` (the crop model assumes it) and `startPaused="true"` (otherwise BioSim ticks on its own). Both are checked at reset.
- **Restart the container now and then.** Every `reset()` starts a new sim on the server, and BioSim never frees old ones.
- **Some malfunctions are permanent no matter what.** A malfunction on `Water_Recycler`, `CO2_Injector` (any injector) or an RPCM sets its `maxFlowRates` to 0, and clearing the malfunction doesn't restore them. The module stays dead for the rest of the run, even with `TEMPORARY_MALF`.
- **Hold CO2 or the crop stops.** With `CO2_Store` at 200 mol and a simple 1200 ppm hold, the tank ran empty at tick 1140, in the second cycle. One cycle is fine.
