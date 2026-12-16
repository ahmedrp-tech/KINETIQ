# Phase 1 Acceptance Checklist

## Foundation
- [ ] `doctor.ps1` output saved under `reports/environment/`.
- [ ] Node 26.x LTS and Python 3.11 x64 verified.
- [ ] `setup.ps1` completes without errors.
- [ ] `npm run build`, `npm run lint`, `npm run typecheck` pass.
- [ ] `pytest` passes.
- [ ] `/api/health` and `/api/system/status` return expected payloads.
- [ ] WebSocket handshake works from exact allowed origin.
- [ ] WebSocket rejects untrusted origin.
- [ ] Protocol sequence ordering and clock ping/pong tested.
- [ ] `npm install` lockfile and Python frozen environment lock saved.

## Model pin and validation
- [ ] Menagerie clone recorded in `vendor/menagerie.lock.json`.
- [ ] Full 40-character SHA captured from actual Git clone.
- [ ] UR5e `LICENSE`, README, CHANGELOG preserved.
- [ ] UR5e scene compiles on Windows.
- [ ] Six expected joints found in compiled model.
- [ ] `data/ur5e_compiled_limits.json` generated.
- [ ] Project velocity policy remains separate and is not inferred from MJCF.

## Benchmark
- [ ] Thread and Process benchmark run with same model/version/config.
- [ ] Contact fixture observed (`max_contacts > 0`) or fixture corrected before decision.
- [ ] Three repetitions per mode, alternating order.
- [ ] Benchmark repeated under combined frontend/backend load.
- [ ] P50/P95/P99/max lateness and step duration reviewed.
- [ ] Missed/skipped deadlines reviewed.
- [ ] Achieved rate reviewed.
- [ ] CPU/memory and Process IPC overhead recorded.
- [ ] `ADR-004-physics-worker.md` updated with evidence and selected execution model.

## Phase boundary
- [ ] No robot motion endpoint exposed in Phase 1.
- [ ] No direct UI-to-simulator command path.
- [ ] Phase 1 report and machine fingerprint saved.
- [ ] Git commit/tag created.
