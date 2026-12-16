# KINETIQ — Phase 7A: Runtime and Safety Hardening

**Baseline:** Phase 6A Advanced Robotics + Phase 5B tracking/gripper. Simulation only. This is an implementation increment pending the target workstation acceptance gates; it does not replace a safety-rated industrial controller.

## Engineering changes

- Keep the Phase 6 independent motion executor and its revision/scene checks. Reject superseded jobs; a gesture IK result must also meet the 150 ms server acceptance-to-result freshness bound. An exception in the motion worker latches FAULT, rather than applying partial output.
- Separate the 150 ms stale-physics/scheduling guard from the existing connection lease (750 ms) and tracking hold/disarm (250/700 ms backend; 120/600 ms frontend). If the physics loop wakes late or a motion request encounters a stale physics snapshot, require explicit re-arm. These are conservative software policies, not hard real-time guarantees. No collision, joint, actuator or E-stop limits have been relaxed.
- Check owner authentication even for E-stop; repeated E-stop preserves an existing latch cause, and a hard FAULT cannot be downgraded by E-stop. Reset is still separate from Arm, with Phase 6 home-pose validation. A subsequent socket close does not overwrite an already recorded stop diagnosis.
- The browser prioritizes E-stop over an outstanding ordinary acknowledgement; the server still receives messages in transport order. This reduces client queue delay but cannot guarantee immediate delivery if the server or transport stalls. The connection and tracking watchdogs remain active. Unexpected acknowledgement sequences and malformed commands close the session; bounded socket send/receive waits and end-of-session logs improve diagnosis.
- Tracking/move/grip requests carry a browser-reported frame age in milliseconds. Reject missing, nonfinite or >120 ms frame ages at the WebSocket boundary; the server also checks its own issued snapshot timestamp. Client-reported age is not a trusted hardware capture timestamp, and no cross-clock synchronization is claimed. A hidden browser tab queues safe disarm, clears pending targets and invalidates calibration; returning to it never auto-arms.
- Hand stabilizer: velocity-adaptive low-pass filtering (One Euro-style), cumulative stationary deadbands on normalized XY/log-scale, shortest-arc quaternion filtering and reset on discontinuity/rebase. Classification, hand identity checks and gripper debounce still use raw features. Existing coordinate mapping/sensitivity and physical gripper remain unchanged. Monocular depth is still approximate.
- Runtime monitoring: bounded 512-sample rolling windows for MuJoCo step time, scheduling lateness, IK and queue time; p50/p95/p99/max and steps in the last second; bounded 64-event ring and counters. Diagnostics displays the latest eight events, solver rejects/superseded jobs and trace coverage. Important fault/socket/reset messages also reach backend logs. Ring history is process-local, not a persistent experiment database.
- Browser latency instrumentation: correlate a sent gesture command sequence with a matching applied IK solution, observed joint displacement in the solution direction (threshold 0.0002 rad projected), and the first valid Three.js render call carrying that observation. Compute elapsed time with the browser monotonic clock starting at the frame capture scheduling timestamp. The 120-sample latency window measures a subset of moving IK requests; stationary, canceled, rejected, missed, and superseded samples are not counted. This is a proxy for capture-to-observed-render, not camera exposure-to-screen scanout, a proof of causality, or a guarantee that p95 is below 150 ms. Backend acceptance-to-observed-motion timing is also present in `motion_trace` for analysis.
- Viewer reports approximate visible render-call FPS; camera overlay no longer reallocates its canvas every frame. Camera stop is idempotent and cancels worker initialization; viewer unmount cancels asset fetches and animation. These lifecycle changes require browser/device tests for leak verification.
- Independent FK reference uses homogeneous transforms, quaternion rotation and Rodrigues' formula from compiled model constants (hinge-only chain). Pinned-model test compares 40 random configurations against MuJoCo. This is an independent computation path, not an independent manufacturer model or analytic IK oracle. Phase 6 finite-difference Jacobian checks remain in the full suite.

## Local verification evidence (packaging environment)

- Reconstructed exact source baseline from the uploaded engineering-review ZIP plus Phase 5 Advanced, Phase 5B and Phase 6 payloads in order.
- 54 backend tests passed, including fake-runtime WebSocket protocol, simulated 30-minute safety-state clock (not 30 minutes of live execution), stale-frame and timing guards, stop/reset behavior, bounded diagnostics and mathematical primitives.
- Five model-dependent tests skipped automatically; one model-dependent test deselected and one file containing a live-model test excluded. The first unfiltered run confirmed the latter two fail here because MuJoCo/pinned model assets are absent. No full-model test was claimed.
- 15 existing gesture tests + 5 new stability tests passed on Node; strict TypeScript compile of pure vision modules passed. TSX transpile/syntax checks for workspace, viewer and camera passed; Python compilation passed.
- No installed Next.js dependencies, MuJoCo or pinned Menagerie assets in this environment; no Windows PowerShell runtime, real webcam, browser/WebGL or full lint/typecheck/build run. Windows verification and live acceptance are mandatory.

## Windows verification and acceptance

Stop the running app. Apply only to the expected Phase 6 baseline using `Apply-Patch.ps1`; it validates payload/source hashes, existing project, and stopped ports before changes. Backups are stored under `.kinetiq-patch-backups`. Run `scripts\verify-phase7.ps1` for full previous and new checks, or `scripts\verify-phase7.ps1 -SoakSeconds 120` to also execute a standalone live MuJoCo nominal tiny-joint-motion soak and produce `reports/phase7/soak-*.json` with RSS, thread counts, runtime timing and final state. Use `-SoakSeconds 600` for longer evidence. The soak is not a combined frontend/camera benchmark, does not prove absence of memory leaks, and should not be run alongside the app.

After startup, use one browser tab. Do not move to Phase 8 until the following are checked on the target system:

| Test | Acceptance |
|---|---|
| Manual + Phase 6 | Joint sliders, Plan Home, Plan TCP Path, reset and physical jaws still work. |
| Gesture / wrist | Test position-only first, then bounded 6D with new calibration; no new unexplained disconnect, no unsafe motion. |
| Still hand | Hold for 5–10 s in several comfortable positions; record actual TCP drift, not just jitter in telemetry. |
| Gripper | Ten open/close cycles; verify actual jaw positions, not acknowledgement alone. |
| Temporary tracking loss | Hold briefly, rebase smoothly on valid recovery while still armed; no stale movement. |
| Sustained tracking loss / camera stop | Disarm and clear pending motion; re-calibrate and Arm explicitly. |
| E-stop | Five stop/reset/re-arm cycles, including while moving or executing a plan; no motion before explicit Arm. A refused reset displays its reason. |
| Disconnect/tab hide | Return requires explicit re-arm; no automatic motion. Check original stop cause in Diagnostics/Last stop and backend logs. |
| Combined live load | Run camera and moving robot for 5–10 minutes; record FPS, step rate, p95/p99 timing, skipped/overrun counts, trace coverage, and any faults. Targets: camera >=20 FPS, physics ~250 Hz when armed, render ~60 FPS, measured capture-to-render p95 <=150 ms where practical. Not asserted as achieved. |
| Standalone soak | Review reports for stop/fault, worker shutdown, timing and RSS trend; report real values. |
| Model math | Full Windows suite executes model-specific FK/Jacobian/IK tests; independent manufacturer-aligned analytic IK remains a separate validation item. |

The exact NEXBOT landing scene and workspace redesign remain Phase 9. Physical pick-and-place success, persistence/replay and integrated final benchmarking remain Phase 8/9. Keep the existing backups and installed dependencies; no new external dependency is required by this patch.
