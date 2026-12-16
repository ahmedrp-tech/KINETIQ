# KINETIQ | Phase 9 · Complete Windows source release (RC4)

Simulation only. Use a short writable directory, for example D:\KINETIQ9. Keep the application on loopback. Node 26 x64, npm, Python 3.11 x64 with py launcher, Git and Windows PowerShell are the reference environment.

## Existing installation
This is a consolidated source release, not a patch. Stop the old instance and
extract the complete archive in a separate directory. Do not overwrite your
existing project or database. The old folder is your backup.

## New installation
Extract the complete Windows source package. Run setup-kinetiq.cmd once with internet access. It creates a venv, uses the supplied Windows constraints and npm lock, retrieves the pinned Menagerie revision, exports the UR5e GLB, copies MediaPipe WASM and downloads the hand model. Setup includes verification. No prebuilt executable, local database or camera recordings are bundled. Use start-kinetiq.cmd on subsequent runs and stop-kinetiq.cmd after disarming and finishing recordings. Run verify-kinetiq.cmd again after changes or use of the development server. Production and dev share .next and must never run together.

## Demo and manual acceptance
1. Launch at http://127.0.0.1:3000. Move the pointer across the portrait. Open Credits and confirm both attribution links; close with Close or Escape. Test Launch experience and returning by clicking the KINETIQ logo three times. Check that the landing canvas unmounts and the active lab connects only once. Verify at desktop and mobile widths, with reduced motion and with camera permission denied.
2. In Control, select Task and Reset while disarmed. Wait for READY. Confirm the cube sits on the small post and the violet target is 9 cm away. Test manual control before camera control. In gesture mode calibrate the selected hand, then start recording while READY and explicitly Arm.
3. Close around the cube, lift 5 cm or more, transfer toward the adjacent ring, release and wait for stable placement. Confirm both contacts and the recorded stages. Disarm, open Experiments, replay, export and reopen after restarting. Record the latest 10 consecutive nominal attempts, including failures.
4. Test hand loss, tab hiding, E-STOP and Reset. Ensure the arm never rearms automatically. Capture failure diagnostics. Avoid bypassing failed checks.
5. With services stopped run scripts/verify-phase9.ps1 -Benchmark for the separate thread/process benchmark. The existing benchmark uses synthetic commands. Use Diagnostics during actual webcam operation for latency, delivered frame rate and physics timing. Reference targets are 24–30 inference FPS, 250 Hz physics, camera-to-render p95 at most 150 ms, at least 9/10 nominal pickups. Record measured results separately. Camera-to-render delay is distinct from WebSocket RTT.

## Evidence and rollback
reports/phase9/release.json records the build ID, asset hashes and last 10 eligible current-layout attempts. Null indicates insufficient evidence. Re-run .venv\Scripts\python.exe scripts\phase9.py report after trials. The report alone cannot certify the build or the camera. Logs are under data/logs. On verification failure save the first error. To return to an earlier version, stop this instance and reopen your retained old project folder. Databases are separate.

## Assets and scope
The landing uses the original NEXBOT Spline scene published by aximoris under CC BY 4.0. The Credits dialog links to the original and license. Internet is required for interactive Spline rendering; a bundled cropped still provides fallback/reduced-motion mode. See CREDITS.md and docs/LANDING_RC3.md. The physics viewer skips hidden frames and limits repaint frequency independently of physics and hand sampling. No physical robot is connected.
The setup obtains the upstream UR5e license, README and changelog in vendor/mujoco_menagerie/universal_robots_ur5e at the revision in vendor/menagerie.lock.json. Retain these notices and review redistribution terms before publishing. MediaPipe model source is the version 1 URL in scripts/setup-release.ps1. Other dependency versions and origins are in package-lock.json, scripts/windows-constraints.txt and pyproject.toml.

## Historical RC1 validation record
The build workspace ran Node 24 with type stripping for the two pure gesture test suites (15 + 5 passing), 10 directly invoked backend tests (health, control stability, gesture mode and visual asset checks using the supplied GLB), 3 release tests, Python bytecode compilation, scene JavaScript syntax checking, archive CRC and SHA-256 checks, and source-hash matching against both Phase 8 variants. No benchmark numbers are claimed. Windows PowerShell execution, Next production build, full pytest, MuJoCo model loading and actual browser/camera trials remain pending on the target system. The source package reconstructs the supplied engineering snapshot with subsequent phase patches. It regenerates visual assets during setup.

## RC4 scope
Consolidates the prior RC3 build and replaces the two visible credit links with one accessible Credits dialog. Backend, motion, protocol and safety source are retained unchanged. See docs/RELEASE_CHECKS.md for this package validation.
