# Start Here — Phase 1

1. Extract this package to a short path such as `C:\Projects\KINETIQ`.
2. Open PowerShell in the project root.
3. Run:
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\scripts\doctor.ps1
   .\scripts\capture-environment.ps1
   .\scripts\setup.ps1
   ```
4. Run frontend quality checks:
   ```powershell
   npm run lint
   npm run typecheck
   npm run build
   ```
5. Run backend tests:
   ```powershell
   Push-Location services\backend
& (Join-Path (Get-Location).Path "..\..\.venv\Scripts\python.exe") -m pytest tests
Pop-Location
   ```
6. Run the unloaded baseline benchmark before starting the app:
   ```powershell
   .\scripts\run-benchmark.ps1 -DurationSeconds 12 -Runs 3 -OutputPath "reports\benchmark\baseline.json"
   ```
7. Start services:
   ```powershell
   .\scripts\start.ps1
   ```
8. Keep the browser open. In a second PowerShell window, run the combined-load benchmark:
   ```powershell
   .\scripts\run-benchmark.ps1 -DurationSeconds 12 -Runs 3 -OutputPath "reports\benchmark\combined-load.json"
   ```
9. Stop services:
   ```powershell
   .\scripts\stop.ps1
   ```

Do not move to Phase 2 until `PHASE1_ACCEPTANCE.md` is complete. In particular, confirm the contact fixture is observed and the exact Menagerie SHA has been saved.
