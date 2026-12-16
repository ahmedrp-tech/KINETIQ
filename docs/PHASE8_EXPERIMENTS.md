# Phase 8A — Physical experiments and evidence

This increment preserves the exact Phase 7A runtime, motion commands, safety, gripper, gesture filters, pinned model and generated visual assets. The new observation is read-only and derived from compiled MuJoCo geom IDs, free-joint velocities and body pose. No object attachment, forced transform, scripted teleport or automatic re-arm is added. The only physical object is still the existing 40 mm orange cube (35 g). The raised station is static collision-enabled geometry; the violet ring marks the destination on the lower tray. The narrow pickup post elevates the cube 55 mm above that tray so the jaws have clearance.

## User workflow

1. Stop the application. Apply the patch. Run `scripts/verify-phase8.ps1`.
2. Start and launch the workspace. For a physical trial select Control, or Simulation for manual operation. Disarm and Reset to the nominal initial pose; wait for READY and Reset Complete. Calibrate if using gesture mode. Do not arm yet.
3. Select **Easy pick & place**, **Precision placement**, or **Free teleoperation**. Click **Start recording**. Recording starts while READY so the initial scene can be checked. Then Arm. Move via manual joint controls, existing Cartesian commands or calibrated gestures (optional experimental orientation). Approach the cube with open jaws, close, lift, carry toward the violet ring, open, and allow the cube to settle. Work slowly; if a pose is rejected, use a feasible orientation or nearby target. If ESTOP occurs, preserve the failure result. Reset only after the recording finalizes.
4. On a verified placement, the trial finalizes automatically. You can also stop manually. A sustained fault, lost owner, stale snapshot, disarm before completion or reset interrupts/ends the trial. Recordings are limited to 120 wall-clock seconds. Free teleoperation records but has no placement success score.
5. Disarm, open **Experiments**. View saved results, Replay with play/pause and scrubber, recorded TCP trail, CSV or compressed JSONL export. Replay displays recorded physics poses, never issues motion commands and cannot arm from the Experiments page. It is not deterministic resimulation. Files require the same visual asset commit to render.
6. Restart the application and verify that the history remains. SQLite metadata: `data/kinetiq.db`, table `phase8_experiments`. Full samples: `data/experiments/<uuid>/samples.jsonl.gz`. A process crash marks unfinished rows interrupted; a partial temporary gzip is not offered as finalized evidence. No camera images, landmarks or session tokens are stored.

## Physical success definition (conservative sampled evidence)

- Cube and tray positions are derived from the exact compiled home TCP and tool axes; scene reset and simulation time near zero are required. The cube begins approximately 75–140 mm in front of the gripper depending on tool angle; destination is 90 mm beside it. Nominal XY tolerance 40 mm; precision 25 mm.
- Both gripper pads must contact the physical cube for at least 0.10 s simulated time. Lift at least 50 mm relative to initial z while in bilateral contact and off the pickup post, tray and floor. Transfer at least 55 mm horizontally while lifted at least 30 mm with bilateral contact.
- Both pads released; cube in contact with the raised destination tray, at its expected height, within target tolerance, linear speed under 0.025 m/s and angular speed under 0.25 rad/s for at least 0.40 simulated seconds. All stages must occur in order. E-stop/fault or detected reset invalidates the attempt. Contact gaps over 150 ms reset dwell counters. Sampled observations at nominal 20 Hz are not continuous force certification.
- Perform **10 consecutive nominal attempts** from the same initial configuration; save all attempts, including unsuccessful/interrupted ones, report successes / 10. Do not cherry-pick. Objective >= 9/10 is a target, not an achieved result. The UI counts all armed nominal attempts and interrupted/error attempts for the easy raised layout in its persistent aggregate; previous layouts remain separately counted; compare the exact ten run IDs for a specific acceptance campaign.

## Acceptance checklist

- Baseline Phase 7 verification, live manual + gesture + wrist + gripper + ESTOP/Reset regression.
- Free recording while READY then armed: 20 Hz approximate sample rate; no motion without an explicit control command.
- Fault/connection loss and reset terminate safely; original protection remains in force. History retains unsuccessful trials.
- Export CSV rows and JSONL frame count match metadata. Restart, replay and compare with screen recording. No camera raw data.
- Real cube pick/place 10 trials; precision scenario separately. Report actual success rate, failed stage, max lift, duration, and collision diagnoses.
- Run optional `scripts/verify-phase8.ps1 -Benchmark` with application stopped. It alternates thread/process order, uses the compiled gripper and cube (support contact), records timing and transport with the existing benchmark loop. Scope is standalone and excludes browser, recording and IK workload. Compare against Phase 1 and record the decision; do not change architecture purely because one run is faster. Combined live load and grasp-contact benchmark still required.

## Limitations / Phase 8 remaining work

This is Phase 8A, not a certified or fully accepted Phase 8 release. The model is simulation-only. Multi-object scene selection, varying mass/friction, additional worktable/obstacle scenarios, autonomous multi-stage pick-and-place, object sorting and full combined-load/grasp-contact rebenchmark are not delivered in this increment. The existing manual/gesture and planned waypoint controls perform the task; no automatic grasp planner is claimed. Independent analytic IK validation from Phase 6 remains open. No change to the agreed NEXBOT landing design. Full Windows frontend build, actual MuJoCo grasp success, browser replay and benchmark results are pending on the target machine.

## Easy raised layout update

Use the Task camera to frame the raised pickup post and neighboring target; camera changes do not alter hand mapping. The initial arm pose, gesture calibration, watchdogs, IK limits and collision rules remain unchanged. The shelf and post have physical contacts; only their direct contact with the cube is allowed. The real floor cannot count as successful placement. Older recordings remain separate, with their own transforms and goals. Reset restores the cube to the post. Verify pinned-model home clearance, pickup support, and live grasp/release on Windows before acceptance. This change was designed from the compiled home transform, not a screen-coordinate approximation.
