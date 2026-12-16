# Phase 10 — Tracking and operator workspace

This is an incremental, local-only source release based on Phase 9 RC4. The original NEXBOT landing, pinned UR5e simulator, nearby raised cube, physics, E-stop/reset, owner lease, frame freshness, collision checks, experiment formats and replay are retained. No hardware robot transport is included.

## Operator account
- On a fresh installation launch the experience and create **one local operator** (username 3–40 ASCII letters/digits/period/dash/underscore, password 8–128 characters). No default password, email, cloud provider or remote account.
- Returning users sign in; the local SQLite account survives application restarts. Passwords are salted PBKDF2-HMAC-SHA256 hashes; the session is a random HttpOnly, SameSite=Strict cookie, in-memory server-side, limited to 12 hours. Restart of the backend or another sign-in revokes the old session. Robot and experiments require the session; the independent robot lease/token is still required for commands.
- Sign out disarms and invalidates the account session. An authenticated command already in flight may complete before release; subsequent commands cannot renew a revoked session. The connection watchdog and owner release remain active. Logout and navigation never reset a latched E-stop.
- This is a single-user localhost system, not multi-tenant identity management. Local OS users/processes with access to this folder are inside the trust boundary; never expose the HTTP service on a network. There is no remote password recovery. Keep a safe backup of your operator database and experiment data. Do not share runtime data or password.
- Use http://127.0.0.1:3000 (recommended). localhost is also supported but has its own host cookie. Do not mix both URLs during a control session.

## Control
1. Launch → sign in → Robot control. Wait for Online/READY and a visible UR5e. If E-stop is latched, Reset and wait for READY; resetting never arms.
2. Select Gesture and start the camera. Auto tries GPU in the worker, falling back to CPU on initialization failure. If inference stops after startup, motion stops and the UI requests a camera restart with CPU. Try 640×480 first. The selected engine is shown, not assumed.
3. Select the model's handedness label, not the mirrored screen side. Default depth is Tilt compensated. Keep the hand clearly visible, still and relaxed; Calibrate, then Arm.
4. Single hand: relaxed/open steers; fist closes and holds; open palm opens and waits for jaw completion before steering. After a hold the anchor rebases to the actual TCP.
5. Optional dual hand: selected hand steers; make a fist with it to clutch, reposition it, then relax to rebase. The other hand pinches thumb/index to close the gripper; separate them to open. Neither hand may disappear while armed. A gripper command still holds translation while issued. Confirm acknowledgement.
6. Optional Wrist orientation: activate before calibration, choose 30°, 45° (default when enabled), or 60°. The 2° command step cap and backend IK/collision checks remain. A reachable rotation is not guaranteed; try 30° or position-only for tight tasks.
7. Disarm before changing any setup. Select Phase 9 baseline to restore the previous apparent-size proxy and target interpolation (capture scheduler still uses the new engine). Recalibration is necessary.
8. Brief loss holds; after 600 ms loss, explicit recalibration/rearm is required. Two consistent, high-confidence fresh frames are needed for rebase after a hold. Section changes or leaving the tab disarm. Check the Last hold/fault reason rather than repeatedly resetting.

## On-device acceptance
The browser Tracking lab is a **non-commanding** camera test. It runs the two depth algorithms on identical frames. Keep only one hand visible. Each run lasts 10 seconds and exports only measured aggregate JSON (no video or landmark files).

| Test | Procedure | Review |
|---|---|---|
| Stationary | Hold palm still for 10s | Valid frames, inference p95, gap p95, palm RMS in pixels, depth RMS |
| Wrist rotation | Slowly tilt/roll palm at fixed physical distance | Compare paired legacy vs corrected RMS; smaller is better only if depth is fixed |
| CPU vs Auto | Repeat both tests at same lighting, resolution and hand distance | Compare actual engine,FPS, p95 times, valid % |
| Live movement | Use the same camera, sensitivity, operator, station and task; test baseline and corrected (disarm/recalibrate between modes) | Smoothness, depth drift, rejected IK, loss/hold count, capture-availability to rendered motion p95 |
| Picking | Reset; record ten nominal pick-and-place attempts per mode; keep export files and mode in filenames | Count successes, interruptions, holds, placement time. Desired ≥9/10 (not a claimed result) |
| Safety | Remove steering hand for >600 ms; remove second hand in dual mode; change tab, sign out, disconnect, press E-stop | No blind re-arm, stale motion or cleared E-stop; reset requires explicit arm |

Do not compare a run with poor visibility or fewer than 30 paired frames. Log hardware, room lighting, delegate, camera resolution, and which algorithm/range you used. Browser callback-to-motion timing is an estimate from frame availability to observed render, not device exposure-to-display scanout. Depth RMS is relative log-depth, not a metric distance error.

## Implementation references
Independent implementation, based on the engineering ideas reviewed from:
- https://github.com/advaithdasu/hand-control-robot — foreshortening, latest-frame capture, clutch and timing.
- https://github.com/Hypothalmuss/hand-teleop — independent steering/gripper roles and repeated webcam teleoperation trials.
- https://github.com/casiez/OneEuroFilter — velocity-adaptive filtering concept; the existing KINETIQ stabilizer is retained rather than stacking filters.
No external teleoperation source or physics engine was copied or substituted. The prior MediaPipe dependency and external assets remain pinned.

## Automated verification
setup-kinetiq.cmd downloads/generates vendor assets, WASM and the model, installs dependencies, then invokes verify-phase10.ps1. verify-kinetiq.cmd repeats all preceding regression gates plus the Phase 10 depth, pinch, bound and benchmark tests. Run only with both services stopped. See the release validation report for the checks performed in the packaging environment; live Windows/camera acceptance is separate.
