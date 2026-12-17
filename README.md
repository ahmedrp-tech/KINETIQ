<div align="center">
  <img src="docs/assets/kinetiq-mark.svg" width="72" height="72" alt="KINETIQ K logo">
  <h1>KINETIQ</h1>
  <p><strong>Vision-based robotic arm teleoperation</strong></p>
  <p>Control a simulated UR5e with your hands, using an ordinary webcam.</p>
  <p><strong>10 Phases</strong> · Windows x64 · Local-first · Simulation only</p>
  <p>
    <a href="#quick-start">Quick start</a> &nbsp;·&nbsp;
    <a href="#gesture-control">Gesture guide</a> &nbsp;·&nbsp;
    <a href="#pick-and-place">Pick &amp; place</a> &nbsp;·&nbsp;
    <a href="#architecture">Architecture</a> &nbsp;·&nbsp;
    <a href="#troubleshooting">Troubleshooting</a>
  </p>
</div>

![KINETIQ Phase 10 workspace showing a UR5e, raised pickup station, manual joint controls and safety state READY](docs/assets/workspace.webp)

*Actual Phase 10 workspace capture from a local Windows session. The robot is in READY, before explicit arming.*

## Overview

**KINETIQ** is a computer-vision and robotics simulation project that translates webcam-observed hand movements into bounded commands for a six-axis UR5e robotic arm. It combines interactive 3D visualization, live hand tracking, inverse kinematics, physics-based grasping, safety supervision and experimental recording in a single local web application.

The project explores natural human–robot interaction without requiring a physical robot, motion gloves or external tracking hardware. The rendered robot follows the authoritative MuJoCo simulation state; the gripper interacts with a physical simulated cube rather than attaching it visually or teleporting it.

> **Scope:** educational and research simulation. KINETIQ does not connect to a physical UR5e and is not a certified industrial robot controller.

## Features

| Area | Capabilities |
|---|---|
| Robot control | Manual six-joint and Cartesian target control, webcam gesture control, single- and dual-hand operation |
| Computer vision | MediaPipe hand landmarks, tilt-compensated relative depth, adaptive stabilization, GPU/CPU inference selection |
| Robotics | Forward/inverse kinematics, optional bounded wrist orientation, joint and collision checks, home planning |
| Simulation | MuJoCo UR5e physics, parallel-jaw gripper, raised pickup post and nearby placement target |
| Experiments | Pick-and-place, precision placement and free teleoperation; record, review, replay and export results |
| Tracking lab | Side-by-side depth algorithm evaluation using identical camera frames; measured aggregate JSON export |
| User workspace | Local operator registration/sign-in, persistent experiment history, sidebar navigation and diagnostics |
| Safety supervision | Explicit Arm, Disarm, software E-stop, validated Reset, command freshness and connection/tracking watchdogs |

## Quick start

### 1. Requirements

| Requirement | Recommended configuration |
|---|---|
| Operating system | Windows 10/11 x64 |
| Python | Python 3.11 x64, with the Windows `py` launcher |
| Node.js | Node.js 26 x64 (the source pins 26.13.0) with npm |
| Version control | Git available on PATH |
| Browser | Current Chromium-based browser with webcam permission and WebGL support |
| Camera | Built-in or USB webcam; start with 640 × 480 |
| Network | Internet access for the first setup and the live Spline landing scene |

A dedicated GPU is optional. Camera **Auto** mode attempts GPU inference, with CPU fallback on initialization failure. Use CPU mode if the selected engine is unstable.

### 2. Get the source

Clone the GitHub repository and enter the project folder:

```powershell
git clone https://github.com/ahmedrp-tech/KINETIQ.git
Set-Location KINETIQ
```

The project root is the folder that contains `setup-kinetiq.cmd`, `start-kinetiq.cmd`, `stop-kinetiq.cmd`, `verify-kinetiq.cmd`, `apps` and `services`. Run every command below from that folder.

Before setup, stop any older KINETIQ instance and close its browser tabs. Ports 3000 and 8000 must be free.

### 3. First-time installation

```powershell
.\setup-kinetiq.cmd
```

The setup creates the local Python environment, installs locked npm and Python dependencies, fetches the pinned UR5e model, generates its GLB visualization, downloads the hand landmark model and prepares the WASM runtime. It also runs verification and builds the frontend.

Wait for successful completion before launching the application.

### 4. Launch, sign in and open the workspace

```powershell
.\start-kinetiq.cmd
```

Open **[http://127.0.0.1:3000](http://127.0.0.1:3000)** if the browser does not open automatically.

1. Select **Launch experience** on the landing page.
2. Create the local operator account on the first launch, or sign in with your existing credentials.
3. Open **Robot control**.
4. Wait for **Online** and **READY**. The robot and pickup station should be visible.

The app has one operator account on the device, stored locally in SQLite. There are no default credentials or cloud registration. Use the same loopback address each session; do not mix `localhost` with `127.0.0.1` while controlling the robot.

### 5. Daily commands

| Command (from the project root) | Purpose |
|---|---|
| `.\start-kinetiq.cmd` | Start backend and production frontend |
| `.\stop-kinetiq.cmd` | Stop the application after disarming and finishing recordings |
| `.\verify-kinetiq.cmd` | Re-run automated verification and build; stop both services first |
| `.\setup-kinetiq.cmd` | First-time setup, or reinstall/rebuild missing dependencies and assets |

Setup normally runs once. For subsequent sessions, use the start command directly.

## Workspace

| Page | Purpose |
|---|---|
| **Robot control** | Manual or gesture teleoperation; live robot, gripper, safety state and experiment controls |
| **Simulation** | Inspect the robot and environment; manual controls and physical experiment workflow |
| **Experiments** | Review recorded outcomes, replay sampled transforms, inspect TCP paths and export data |
| **Tracking lab** | Evaluate camera tracking and relative-depth algorithms without commanding the robot |
| **Diagnostics** | Inspect connection health, latest faults, timing summaries, runtime counters and safety events |

Use the **Perspective**, **Front**, **Side**, **Top** and **Task** camera views to inspect the robot and cube. **Task** is particularly useful for pickup clearance. These viewer controls do not change hand-to-robot mapping.

## Gesture control

### Recommended initial configuration

| Setting | Start with |
|---|---|
| Control mode | Gesture |
| Control | Single hand (open / fist) |
| Steering hand | Right (or the actual model-detected label for your chosen hand) |
| Depth | Tilt compensated |
| Engine | Auto (GPU → CPU fallback); CPU if needed |
| Resolution | 640 × 480 |
| Sensitivity | 1.0× |
| Wrist orientation (6D IK) | Off for the first pickup; optionally enable later |

### Calibrate and arm

1. While the robot is disarmed, select **Gesture**, choose the settings above and select **Start camera**.
2. Allow webcam access. Keep your entire steering hand visible, including the wrist; your face does not need to be in the frame. Use even lighting from the front; avoid bright backlighting.
3. Hold an open or relaxed palm comfortably in front of the camera, keeping it still for a moment. Check the detected hand label, not the mirrored position on the screen.
4. Select **Calibrate hand** and wait until the UI confirms calibration.
5. Press **Arm**. Make small, slow movements and observe the simulated tool center point (TCP).
6. Disarm and recalibrate before changing the gesture scheme, steering hand, depth mode or wrist configuration.

### The three single-hand poses

![Illustrated Open, Fist and Neutral hand poses: fully open palm, closed fist and two extended fingers](docs/assets/gesture-guide.png)

*Illustrative hand-pose guide. OPEN, FIST and NEUTRAL are the states used by the current Phase 10 control logic; recognition must be confirmed by the live label.*

| Pose | How to make it | Gripper | Robot translation |
|---|---|---|---|
| **OPEN** | Extend the fingers and show a flat palm | Opens/releases | Moves after OPEN is acknowledged and the jaws have opened |
| **FIST** | Curl the fingers into a closed fist | Closes/grips | Holds position while the fist is maintained |
| **NEUTRAL** | Extend only index and middle fingers; keep ring and little fingers bent (V sign), or use a clearly relaxed intermediate pose | Retains the last accepted grip state during normal tracking | Moves, including while carrying a gripped cube |

**Important:** A fist deliberately holds translation in the current release. To carry the cube without releasing it, change from **FIST** to **NEUTRAL** after the CLOSE acknowledgement. Do not open all fingers until you are ready to release.

The V sign is a practical candidate for NEUTRAL, not a separately trained gesture class. Confirm that the live pose reports `neutral` / **Position tracking**. After a hold, the mapping rebases to the actual TCP, so move your hand from its new position.

### Optional dual-hand control

Disarm before selecting **Two hands (steer / pinch)** and restart the camera if needed, then recalibrate and arm.

- The selected steering hand controls position and optional wrist orientation. A steering fist acts as a clutch: release it to rebase.
- The other hand controls the gripper using thumb–index pinch to close and separation to open.
- Wait for the gripper acknowledgement before continuing movement. Both hands must remain reliably visible while armed.

### Motion and wrist orientation

Move the steering hand in small, deliberate steps. Move laterally to steer across the scene, vertically to lift/lower, and toward/away from the camera to command relative depth. Monocular depth is an estimate rather than a calibrated metric camera distance.

For orientation control, disarm, enable **Wrist orientation (6D IK)**, choose 30°, 45° or 60°, recalibrate and arm. Start with 30° when experimenting with wrist rotation. The requested pose remains subject to the robot's reachable workspace, IK limits and collision checks.

## Pick and place

The orange cube begins on a raised pickup post near the home gripper. The violet ring marks the destination on the adjacent lower tray.

| Step | Pose / action | Expected result |
|---|---|---|
| 1. Prepare | Reset while disarmed; calibrate; Arm | Robot READY before arming, cube on its post |
| 2. Approach | **OPEN** | Jaws open; steer gently until the cube is between the pads |
| 3. Grasp | **FIST** | Translation held; wait for `CLOSE acknowledged` |
| 4. Lift | **NEUTRAL** (V sign) | Grip stays closed; raise the cube clear of the post |
| 5. Transfer | Maintain **NEUTRAL** | Carry it toward the violet destination ring |
| 6. Release | **OPEN** | Jaws open; let the cube settle on the target tray |
| 7. Finish | Move away with open palm, then Disarm | Safe end of the session |

Keep the gripper clear of the pickup post and tray. Do not push the cube or jaws into the platform. If a collision is reported, inspect the reason and reset only once you understand the issue. Contact between the gripper pads and the cube is allowed; contact between a pad and the pickup post is not.

### Record an experiment

For a scored attempt, **start recording while READY**, after Reset and calibration, but before pressing Arm. Choose **Easy pick & place**, **Precision placement**, or **Free teleoperation**. Complete the same sequence above.

A successful scored placement is based on sampled MuJoCo physics evidence: bilateral gripper contact, lift, transfer, release and stable placement on the assigned tray. Free teleoperation records movement without awarding placement success. Failed and interrupted trials remain part of the experimental record.

After recording finishes, disarm and open **Experiments** to review the run, replay the recorded robot poses or export CSV and compressed JSONL samples. Replay is read-only playback, not a new physics simulation or an autonomous robot command.

## Safety and recovery

| State | Meaning |
|---|---|
| READY | Connected and disarmed; explicit Arm required |
| ARMED | Authorized to execute validated motion commands |
| Holding | Motion temporarily paused while grip or tracking is being resolved |
| ESTOP | Software emergency stop is latched; physics paused until a validated Reset |
| FAULT | Runtime or measured joint-limit/speed failure; inspect diagnostics and restart the service if required |

The backend enforces control ownership, joint limits, command freshness and collision policy. A brief tracking loss holds movement; sustained loss (around 600 ms in the client) disarms and requires explicit recalibration/rearm. Navigation away from control, tab changes and connection loss can disarm. Reset never arms the robot.

Use the red **E-STOP** button when you need to stop simulated motion immediately. Do not disable collision checks or watchdogs to make a demonstration easier. If the UI shows a past `Last hold / fault` or `Last contact`, check the current READY/ARMED/ESTOP state as well; the last diagnostic event may remain visible after reset.

## Architecture

```mermaid
flowchart LR
    A[Webcam] --> B[MediaPipe Hand Landmarker]
    B --> C[Pose classification and calibration]
    C --> D[Depth compensation and stabilization]
    D --> E[Gesture commands]
    M[Manual controls] --> F[FastAPI WebSocket]
    E --> F
    F --> G[Control ownership and safety gate]
    G --> H[IK and bounded motion]
    H --> I[MuJoCo UR5e physics]
    I --> J[Authoritative state snapshots]
    J --> K[Three.js robot viewer]
    J --> L[Experiment recording]
    L --> P[(Local experiment data)]
    Q[Local sign-in] --> R[Authentication API]
    R --> S[(Local operator SQLite)]
```

- **Frontend:** Next.js 16, React, TypeScript and Tailwind CSS; Three.js renders the compiled UR5e meshes and scene from simulation snapshots.
- **Vision:** MediaPipe Tasks Vision runs locally in the browser, normally via a worker. Gesture classification, calibration, compensated depth, adaptive filtering and bounded target mapping generate the control requests.
- **Backend:** FastAPI and WebSockets supervise ownership, validate requests, distribute snapshots and expose authenticated experiment endpoints.
- **Robotics and physics:** Python, NumPy and MuJoCo handle kinematics, joint bounds, collision checks, the gripper and physical contact with the cube.
- **Persistence:** local SQLite databases store account and experiment metadata; compressed JSONL files store sampled experiment states. Camera images and hand landmarks are not saved by the experiment recorder.

### Technology stack

| Layer | Technology |
|---|---|
| Web application | Next.js 16.5.1, React 19, TypeScript, Tailwind CSS |
| 3D visualization | Three.js 0.180.0, compiled UR5e GLB, Spline Runtime landing scene |
| Hand inference | MediaPipe Tasks Vision 0.10.21 |
| API and real-time transport | Python 3.11, FastAPI, Uvicorn, WebSockets |
| Robotics simulation | MuJoCo, NumPy, pinned MuJoCo Menagerie UR5e assets |
| Storage | SQLite, gzip-compressed JSONL |
| Verification | Pytest, Node test runner, ESLint, TypeScript, production build |

Version locks and the setup scripts, rather than the abbreviated table, define the repeatable installation.

### Repository structure

```text
KINETIQ/
├── apps/web/              # Frontend, vision workers, robot viewer and UI
├── services/backend/       # FastAPI, simulation worker, IK and safety
├── packages/protocol/      # Shared protocol definitions
├── vendor/                 # Pinned model source metadata
├── scripts/                # Setup, asset generation, verification and startup
├── tests/                  # Source and frontend regression tests
├── docs/                   # Phase documentation and README images
├── reports/                # Generated verification and benchmark reports (git-ignored)
├── data/                   # Local runtime data (not shared)
├── .node-version           # Node.js version pin (26.13.0)
├── .python-version         # Python version pin (3.11.18)
├── setup-kinetiq.cmd
├── start-kinetiq.cmd
├── stop-kinetiq.cmd
└── verify-kinetiq.cmd
```

## Evaluation and validation

Phase 10 retains the previous depth proxy as **Phase 9 baseline** and adds **Tilt compensated** for comparison. In **Tracking lab**, run the 10-second stationary and wrist-rotation tests under the same lighting, camera distance, camera resolution and engine.

Review valid-frame percentage, inference timing, frame gaps, palm jitter and relative depth RMS. Export the measured aggregate JSON. For tilt testing, hold physical distance constant; a lower relative-depth RMS is meaningful only under controlled conditions. The Tracking lab does not arm or command the robot.

For practical evaluation, perform ten consecutive nominal pick-and-place attempts under the same conditions, retaining unsuccessful attempts. Report completion rate, interruptions and placement time. A desired completion rate of at least 9/10 is a **target**, not a published measured result.

### Release verification

| Automated check in packaging environment | Result |
|---|---|
| Backend tests | 77 passed; 7 skipped; 2 deselected (pinned model required) |
| Original + Phase 10 tracking/stability tests | 28 passed |
| Landing/release and NEXBOT lifecycle tests | 11 passed |
| ESLint, TypeScript and Next.js production build | Passed |
| Browser UI, account and synthetic gesture integration | Passed in fixture-based checks |

These results are from the [Phase 10 validation report](docs/PHASE10_VALIDATION.md), not a claim of real-world webcam accuracy or industrial safety. The operator subsequently reported that the gesture workflow was working on the target machine; a controlled live benchmark and recorded ten-trial campaign are separate acceptance steps.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Setup cannot find a command | Verify Python 3.11, Node.js/npm and Git are installed and accessible from a new PowerShell window |
| A script is not recognized | Check that PowerShell is in the folder containing the four root `.cmd` files |
| Ports 3000 or 8000 are occupied | Stop the previous KINETIQ instance before starting the new one |
| Robot is not visible or build assets are missing | Complete setup successfully; inspect backend and frontend logs |
| Camera cannot start | Allow browser permission; close other camera applications; try CPU at 640 × 480 |
| Calibration is rejected | Keep one selected hand fully visible and still; verify its handedness label |
| Robot will not move after gripping | A closed fist holds translation. Use the NEUTRAL/V pose and wait for motion rebase |
| Hand rotation causes unwanted depth motion | Select Tilt compensated, use a frontal palm and recalibrate |
| Wrist motion is rejected | Use a smaller wrist range or position-only control; check IK diagnostics |
| Unexpected contact | Inspect Last contact. Use Task/Side view to identify the colliding geometries before Reset |
| Robot stopped after losing tracking | Reacquire the hand, recalibrate as required and explicitly Arm |
| Sign-in issue | Use the same host address and existing local account; the backend must be running |

Read the latest diagnostics from PowerShell in the project root:

```powershell
Get-Content .\data\logs\backend.err.log -Tail 80
Get-Content .\data\logs\backend.out.log -Tail 50
Get-Content .\data\logs\frontend.err.log -Tail 50
Get-Content .\data\logs\frontend.out.log -Tail 50
```

## Documentation and attribution

- [Phase 10 — operator workspace, tracking and acceptance](docs/PHASE10.md)
- [Phase 10 validation and outstanding device checks](docs/PHASE10_VALIDATION.md)
- [Phase 8 experiments and physical scoring](docs/PHASE8_EXPERIMENTS.md)
- [Phase 7 real-time safety](docs/PHASE7_REALTIME_SAFETY.md)
- [Landing scene integration](docs/LANDING_RC3.md)
- [Third-party credits and sources](CREDITS.md)

KINETIQ uses the pinned UR5e model from MuJoCo Menagerie, MediaPipe Tasks Vision for hand inference, Three.js and Spline Runtime. The **NEXBOT** landing scene is by **aximoris**, licensed under **CC BY 4.0**; attribution, source and license links remain in the application's Credits dialog and the repository credits. The Phase 10 tracking concepts are independently implemented with engineering references documented in CREDITS.md.

Keep third-party copyright notices and license terms when redistributing their assets.

## License

KINETIQ's own source and documentation are released under the [MIT License](LICENSE), © 2026 Ahmed Sameh Ibrahim.

Third-party assets keep their own terms: the UR5e model from MuJoCo Menagerie, MediaPipe Tasks Vision, Three.js and the CC BY 4.0 NEXBOT landing scene are attributed with their licenses in [CREDITS.md](CREDITS.md).

## Contributors

- [**Ahmed Sameh Ibrahim**](https://github.com/ahmedrp-tech)
- [**Rana Rabee Ismail**](https://github.com/ranarabea)

Contribution history: [repository contributors graph](https://github.com/ahmedrp-tech/KINETIQ/graphs/contributors).

---

<div align="center">
  <strong>KINETIQ</strong> · Computer vision meets robotics.
</div>
