# Phase 1 Start Status — 15 December 2026

## Prepared
- Windows-native monorepo scaffold created.
- Next.js workspace configured under `apps/web`.
- Tailwind CSS v4 and shadcn/ui component conventions configured.
- FastAPI service created with health/status endpoints.
- WebSocket protocol v1 subset created with exact Origin/Host policy, handshake, sequence checks, and clock ping/pong.
- UR5e Menagerie fetch-and-pin script created. The exact SHA is captured on the first actual Windows clone and written to `vendor/menagerie.lock.json`.
- Compiled UR5e joint/actuator limit extraction script created.
- Thread/Process benchmark harness created for the real UR5e model with a contact proxy and bounded catch-up.
- Windows setup/start/stop/doctor scripts created.

## Checks executed in the available build environment
- Python source syntax compilation: PASS.
- FastAPI/backend tests: 7 passed.
- Package archive structure: generated.

## Not yet executed
- No Windows workstation has been accessed from this session.
- Node/npm dependency installation and Next.js build have not been run on the user's Windows machine.
- MuJoCo is not installed in the build environment used for this package; therefore the UR5e model compilation, contact fixture, and Thread/Process benchmark have not been executed here.
- The Menagerie full SHA and file hashes are intentionally not fabricated; the Windows fetch script records them from the actual checkout.

## Next required action on Windows
Extract the ZIP to a short path, run `scripts/doctor.ps1`, then `scripts/capture-environment.ps1`, then `scripts/setup.ps1`. Review generated model limits and the Menagerie lock before running tests and the benchmark. Phase 1 remains in progress until its acceptance checklist is complete.
