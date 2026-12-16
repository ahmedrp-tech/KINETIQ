# Phase 1 Benchmark Method

## Why this benchmark exists
A simulator loop benchmark on an empty scene is not representative. The harness loads the pinned UR5e scene and adds a simple fixed contact proxy overlapping a UR5e wrist collision geometry at the home pose. It compares Thread and Process with the same model and fixed 4 ms timestep.

## Unloaded baseline
Run before starting the web/API processes:
```powershell
.\scripts\run-benchmark.ps1 -DurationSeconds 12 -Runs 3 -OutputPath "reports\benchmark\baseline.json"
```

## Combined application load
1. Run `..\scripts\start.ps1`.
2. Keep the browser workspace open and let it render.
3. In a second PowerShell window run:
```powershell
.\scripts\run-benchmark.ps1 -DurationSeconds 12 -Runs 3 -OutputPath "reports\benchmark\combined-load.json"
```
4. Compare both reports.

## Interpret carefully
- `contact_fixture_observed` must be true; otherwise the run is not a valid contact-loaded comparison.
- The fixture is a Phase 1 timing proxy, not the final parallel-jaw gripper.
- Compare all repetitions, not only the mean.
- Inspect P95/P99/max lateness and missed deadlines; average Hz alone is insufficient.
- Record CPU, memory, machine state, browser state, power mode, and background load.
- Process overhead includes IPC/serialization in the actual worker design; the starter harness reports the worker-side simulation loop and is an initial comparison. Before final ADR sign-off, extend the measurement to include the production command/state IPC path if the Process candidate wins.
- Repeat in Phase 8 with the final gripper and object contacts.
