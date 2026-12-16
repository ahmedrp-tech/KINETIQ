# Phase 10 release validation — 16 December 2026

## Automated checks performed on the release source
| Check | Result |
|---|---|
| ESLint | Passed |
| TypeScript strict typecheck | Passed |
| Next.js 16.5.1 production build (Node 24.24.0) | Passed |
| Backend tests (Linux, Python 3.12.16; test dependencies available locally) | 77 passed, 7 skipped, 2 deselected |
| Original gesture and stability tests | 20 passed |
| New Phase 10 tracking tests | 8 passed |
| Landing asset and release tests | 7 passed |
| NEXBOT lifecycle tests | 4 passed |
| Browser UI, 1440×900 and 390×844 | Passed; no page errors or horizontal overflow |
| Synthetic browser camera — single hand | CLOSE/OPEN acknowledgements and prolonged loss disarm passed |
| Synthetic browser camera — dual hand | Independent pinch, steering fist clutch, OPEN/CLOSE and loss of second hand disarm passed |
| Synthetic benchmark | 10-second run, 200/200 paired frames, exported JSON; legacy RMS 0.13636, corrected RMS 0.03248 relative log-depth units (fixture only) |

The browser tests used the real production frontend, real FastAPI account and WebSocket endpoints, and a deterministic Safety worker fixture, without real robot motion. The camera integration test used Chromium's fake camera stream and injected synthetic landmarks in place of MediaPipe inference. The above numbers are **not real webcam accuracy, GPU latency, or pick-and-place success measurements**.

The two deselected backend tests require the pinned Menagerie source; the seven skipped tests also require that model. The generated visual asset integrity test was run using the compiled UR5e GLB from the previous release. The Windows setup fetches the exact pinned model, generates assets, and runs all verification gates without deselection. The current execution environment does not contain the pinned model tree or the downloaded hand task file. Windows, real MediaPipe inference/delegate, live physical simulation and actual camera pick/place acceptance are therefore **pending**, not certified. Complete the acceptance in PHASE10.md on your machine.

## Preservation
Byte comparisons against Phase 9 RC4 confirmed no edits to the MuJoCo physics worker, robotics/IK implementation, UR5e model policy, Three.js robot viewer, task layout, NEXBOT scene loader, dependency lock or protocol schemas. Authentication guards were added to the control and experiment API boundaries; the existing independent owner/token and safety checks remain intact. Changes to the workspace are intentional (navigation disarms and releases tracking; the controls/experiments remain available).

## Package contents
Complete source release, clean data directory, no personal credentials, no node_modules, venv, build output, vendor checkout, model/WASM downloads, or generated GLB. The supplied setup script retrieves/generates these assets; keep the working Phase 9 directory as a separate rollback option. The source ZIP has a SHA256SUMS.txt manifest.
