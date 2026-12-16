# Phase 5B — Tracking, gripper and experimental pose control

## Baseline
Increment A (`KINETIQ_Phase_5_Advanced_Hardening_Patch`) must already be applied. The installer verifies the exact existing files by SHA-256, backs up changes, and refuses mismatched sources. No dependency, vendor, model, camera or landing asset is replaced.

## Evidence from code review
- The previous open-palm classifier required all four fingers to pass very strict thresholds; a slightly bent pinky could leave a hand classified neutral. A grip was marked sent before the backend acknowledged it. A transient rejection could invalidate calibration and a queued grip could expire before dispatch. Those are concrete failure paths, not proof of which occurred on the user's camera.
- A 220 ms client disarm, 350 ms backend watchdog and instantaneous identity-jump disarm could interrupt normal movement. In addition, all gesture command refusals caused disarm. Runtime collision and measured velocity faults are separate and remain latched.
- The prior position-only IK never used the palm-roll diagnostic for physical orientation.

## Changes
- Unique primary hand: acquire at 0.75 handedness score; retain at 0.45 with time-dependent continuity; never substitute the opposite hand. A large discontinuity holds; require two consistent high-confidence frames before rebasing. Ambiguous identity holds. Camera stop disarms immediately.
- First invalid frame or 120 ms stalled frame triggers arm and jaw target hold. Client disarm at 600 ms; backend independently holds at 250 ms and disarms at 700 ms without fresh tracking. Connection lease remains 750 ms. Tracking packets use only new accepted fresh frames. Holds clear stale queued targets; reacquisition rebases from the measured TCP. Explicit arm after disarm/E-stop remains required. No safety-rated hardware claim.
- Open classification: at least 3 extended, zero strongly curled; close: at least 3 curled, zero extended; other shapes neutral. 140 ms dwell. Grip acknowledgment is based on a successful server response, not a send; rejected/expired jobs are not marked as successful. Holds take priority over targets. An acknowledged open palm can steer only once physical jaw travel is <=3 mm per jaw; fist holds while closed, neutral permits movement after rebasing. Backend uses 0 closure to open and 1 to close. Acknowledge means accepted, not physical success.
- Adaptive translation smoothing retains the per-sample 12 mm slew limit and existing calibrated workspace bounds. No change to compiled joint, force, velocity limits or collision fault behavior.
- Optional experimental wrist mode (default off): world-landmark orthogonal palm frame, scalar-first quaternion, relative 30-degree bound from current calibrated/rebased anchor, 2-degree max step, shortest-path interpolation. Sends actual pose targets to a 6D DLS solver with weighted rotational Jacobian, adaptive damping, bounded iterations, sampled path collision rejection, and 20 ms soft IK budget for gesture commands. This is not a motion planner or a hard real-time guarantee. MuJoCo remains authoritative. Position-only is retained. Camera depth remains an estimate and wrist rotation can affect depth proxy.
- UI includes finger counts, label score, grip acknowledgment, accepted closure, measured jaw travel, last hold/fault, IK status and orientation residual. Residual is last solver residual, not measured live pose error. Last fault is session-local, not persisted on disk.

## Local verification
Run `scripts\verify-phase5-advanced.ps1` from project root; it invokes the updated pure TypeScript regression tests and existing full lint/typecheck/build/backend/dependency/model verification. Expected local test count may differ with model availability. Do not proceed if a check fails.

In the patch creation environment: pure TypeScript compile and 15/15 Node regression tests passed; selected Python tests 20 passed, 2 skipped (missing pinned UR5e geometry), 1 deselected (older model integration test). Python syntax and workspace TSX transpilation passed. Full Next.js build/lint, physical MuJoCo execution, Windows PowerShell execution, camera, and end-to-end latency were not available. The two new physical tests are enabled when the pinned model is installed; they test a nearby FK-derived orientation target and empty-space physical close/reopen. Failure is diagnostic, not an instruction to disable tests.

## Live acceptance sequence
1. Stop the app and apply this patch. Run the verification script and restart. Confirm header `PHASE 5B`.
2. Manual mode: arm, click Close then Open, monitor jaw travel (close ~32 mm/jaw in empty space, open ~0 mm/jaw). If manual opening fails, investigate the physical gripper/actuator or fault before interpreting camera tests.
3. Disarm, switch to Gesture, start camera, select matching model hand, leave optional wrist off, calibrate, arm. Hold a fist for ~1 s; then open palm for ~1 s; repeat 10 times. Confirm `CLOSE acknowledged`, `OPEN acknowledged`, accepted closure and measured jaws change. Use an empty workspace; do not confuse grasp contact with actuator travel.
4. Move open palm left/right/up/down in the camera frame, shake moderately, stop, resume. Look for tracking stability, actual TCP motion, safe hold and smooth rebase. Brief loss should hold without automatic re-arm; sustained loss should disarm. Keep fingers and wrist visible, avoid workspace limits. Record `Last hold / fault` exactly if failure occurs. Do not suppress a collision or measured-velocity fault.
5. After position and gripper acceptance, disarm, enable experimental wrist mode, recalibrate, arm. Test small wrist rotations separately in each direction. Check actual wrist/robot pose and solver status; if pose IK rejects, switch back to position-only after disarming. Measure stability/latency before accepting Phase 5.
6. Verify E-stop remains latched, and reset does not arm. Camera stop and disconnect require explicit re-arm.

## Remaining
No live validation of exact disconnect cause, physical opening, or full 6D performance has been performed. Position/pose IK still executes in the simulation thread under the lock, with a soft deadline; independent scheduling, quantitative end-to-end timing, multi-hand identity edge cases and long-running tests remain open. Landing reference/design unchanged. Do not declare Phase 5 complete until Windows/live camera acceptance passes.
