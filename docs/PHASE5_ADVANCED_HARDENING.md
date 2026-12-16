# Phase 5 — Advanced hardening, increment A (not a phase acceptance)

## Review of the supplied snapshot
- Phase 0: Rev 1.2 blueprint is supplied; its SHA256 differs from the historical checksum list (the list names a different filename). No integrity conclusion for the actual current archive follows from that list.
- Phase 1: workspace/npm and backend foundations, pinned model metadata, environment and benchmark reports. The historical Windows ADR records ~250 Hz, not a current combined end-to-end measurement.
- Phase 2: six-axis manual control, simulation thread, leases, explicit arm/reset, stop latch, rate and position limits. `Safety` is the command gate. `/ws/control` is the foundation diagnostics protocol, `/ws/robot/v1` is the actual robot control protocol; reconcile documentation later rather than remove an endpoint blindly.
- Phase 3A: GLB and manifest in the archive, Three.js mirrors MuJoCo geometry transforms. Browser-level transform validation not established. Viewer contains decorative floor/pedestal that must not be mistaken for physical geometry.
- Phase 3B: position-only DLS, custom two-jaw gripper, task cube, sampled path check. IK uses scratch MjData but is called synchronously under the physics/runtime lock. No verified repeatable grasp or full pose control.
- Phase 4: worker and main-thread camera fallback, local landmarks, labels, inference time/FPS; handedness score is not tracking confidence. Archive omits the installed MediaPipe task and WASM binaries. Local project is expected to retain them.
- Phase 5: implemented calibration/mapping, gesture mode, tracking lease, open/fist/neutral arbitration. Not accepted. The initial page is still a temporary letter-K hero, not NEXBOT. No persistence/replay or final scene found in active code.

## Findings and changes in this increment
| Finding in supplied source | Change / remaining limitation |
|---|---|
| A single missing/low-confidence/old observation invalidated calibration and disarmed. | First invalid observation requests hold and stops fresh tracking renewals; a frame stall requests hold after 140 ms; sustained age >220 ms disarms. Explicit camera stop, identity jump and reconnect require manual recalibration/re-arm. Server tracking lease remains 350 ms. These are client thresholds, not an industrial timing guarantee. |
| Wrist-to-fingertip distance in 2D made natural open/fist classification sensitive to viewing direction; any open/fist freezes position motion. | Use PIP/DIP articulation angles and world landmarks where supplied. Clearly relaxed fingers remain the movement pose. Open/fist still freeze and use the existing 180 ms debounce. Real-user thresholds need tuning. |
| Calibration measured movement against preceding frame, allowing slow drift. | Fixed stability anchor over calibration window, using XYZ-proxy feature distance. |
| Small fixed gains, dead-zone discontinuity, smoothing and slew may contribute to sluggish motion. | Continuous dead-zone, palm center/scale, adjustable 0.5–2.0 sensitivity, 25 Hz maximum gesture generation, bounded workspace and per-update target step. Test actual response; no changes to physical joint-speed policy. |
| Queued gesture tasks could use stale observations; polling could delay them. | Tag movement/grip tasks with capture time; discard stale/invalid tasks and cancel grip candidate when gesture changes. Keep explicit commands and tracking heartbeat prioritized. |
| No wrist orientation reaches backend; position IK cannot enforce a desired orientation. | Relative image-plane palm-roll diagnostic only, not robot motion. Phase 5B needs orthonormal world-landmark frame, handedness/mirroring convention, relative quaternion and bounded orientation IK with independent tests before enabling tool roll. |
| RTT is not camera-to-motion latency, and freshness token is not the state publication time. | Add actual snapshot publication age and last IK solve duration; show last sent TCP and requested-to-actual error. Full cross-clock end-to-end tracing remains open. |
| Camera and viewer switch to two columns only at XL. | Side-by-side earlier at md in gesture mode; full responsive workspace and collapsible panels still need browser testing/redesign. |
| Physics solve and network access share a lock. | Instrument only; do not claim this is the observed cause of disconnect without live timing logs. Later isolate IK behind a bounded latest-goal pipeline or prove current solve budget, preserving MuJoCo ownership and collision checks. |

## Landing reference — retained, not integrated
The supplied 9.6-second recording shows a near-black humanoid with reflective head, arm/head movement and a moving spotlight, alongside minimal text. It is a visual/interaction reference, not a 3D asset. The matching 21st Spline Scene component lists a NEXBOT community source (community file 615b9422-9985-43f6-8593-d7d7bc3b0be1) and a published scene URL. The component's MIT label does not establish rights to redistribute the scene. Verify original asset terms, author permission if needed, and approved export before bundling. Preserve the violet accent, full-screen hero, same-tab launch, reduced motion/fallback and unload scene on transition. Do not use the screen recording as a fake interactive 3D scene.

## Tests performed on the supplied source copy (Linux, Node 22 / Python 3.13)
- 8 pure gesture tests pass (TypeScript strict compile and Node test API).
- 22 selected backend tests pass, including the new telemetry contract test; these exercise safety, command validation, diagnostics and foundation WS, not real MuJoCo.
- TSX syntax transpilation: no syntax diagnostics; not a full project typecheck/lint/build.
- Python runtime module compiles.
- Not run: Windows PowerShell patch/verification, full frontend lint/typecheck/build (dependencies omitted), MuJoCo/model tests (vendor model and MuJoCo runtime absent), webcam, browser, physical grasp or final runtime benchmark. Therefore this is increment A for local validation, not a validated Phase 5 release.

## Windows acceptance
Run `scripts/verify-phase5-advanced.ps1`; fix any failed gate before running the demo. Start with no physical hardware. Select gesture mode and correct model hand, start camera, use a relaxed partly open pose and calibrate while READY, then arm. Observe X/Y/Z directions, use sensitivity at 1.0 before adjusting while disarmed, and verify open/fist controls gripper while holding position. Test normal return to neutral (no jumps); brief tracking loss must hold, sustained loss must disarm with no automatic arm. Check E-stop, reset, disconnection and manual control. Record live screen with pose/status, requested and actual TCP, last IK solve time, state age, RTT, frame age, FPS and backend reason. Test at least 5 minutes and repeated slow translations in each axis. Do not call this a 6D or industrial safety system. Before Phase 6, validate orientation control, camera-to-motion p95, browser transform alignment and the updated full test suite.
