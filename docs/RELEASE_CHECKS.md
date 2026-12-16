# RC4 source release verification — 2026-12-16

Validated in a clean source-directory copy in the Linux build environment,
using Node 24.24.0, npm 11.21.3 and Python 3.12.16. The intended target remains
Windows, Node 26 x64 and Python 3.11 x64 as specified by setup.

| Check | Result |
|---|---|
| Fresh npm ci (no existing node_modules in test directory) | PASS |
| ESLint, TypeScript typecheck from a fresh .next state, Next.js production build | PASS |
| Release regression tests | 3 passed |
| Landing static tests (including Credits) | 4 passed |
| NEXBOT mocked-runtime lifecycle | 4 passed |
| Gesture regression | 15 passed |
| Stability filter | 5 passed |
| Backend tests | 72 passed, 7 skipped, 2 deselected |
| Chromium desktop (1440 x 900) | PASS: Credits opens/closes, two correct links, Escape, focus return, workspace/home navigation |
| Chromium mobile (390 x 844) | PASS: Credits opens/closes, links, focus, no horizontal overflow |
| Chromium blocked scene request | PASS: local poster and active launch action |
| ZIP CRC and entry SHA-256 integrity, clean extraction | Verified during packaging |

The backend test subset used the same MuJoCo and NumPy versions as the Windows
constraints (3.17.0 and 2.4.6) with Python 3.12 and available Linux test
dependencies. The existing GLB snapshot was copied into the test directory for
the visual-asset check; the archive does not redistribute it. Seven tests
requiring the pinned robot model were skipped, and two model tests that gate on
the lock file instead of the actual vendor directory were explicitly deselected.
The lock and all tests remain in the package. Full model, webcam and live
Windows acceptance must run after setup retrieves the pinned assets. No new
physical or timing performance claims are made.

The user had confirmed live NEXBOT playback for RC3. RC4 does not change the
scene URL, runtime, poster, camera-control code, protocol or backend. Live CDN
playback was not independently confirmed in this Linux environment; reduced
motion and blocked-network browser paths were verified. The full Windows
PowerShell setup has not been executed here; use setup-kinetiq.cmd on target
Windows and follow the verification scripts. Third-party runtime dependencies,
UR5e assets and hand model are installed or generated at first setup. The
archive does not bundle an OS-specific environment or user experiment data.
