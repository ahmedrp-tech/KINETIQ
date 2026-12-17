# Start Here

Earlier phase instructions are kept for engineering history only. This release
is installed with the scripts in the repository root, and README.md is the
supported entry point.

1. Check the requirements in README.md: Windows 10/11 x64, Python 3.11 x64 with the `py` launcher, Node.js 26 x64 with npm, Git on PATH, and a Chromium-based browser with webcam and WebGL support.
2. Clone the repository and enter the project folder: `git clone https://github.com/ahmedrp-tech/KINETIQ.git` then `Set-Location KINETIQ`.
3. Stop any older KINETIQ instance first. Ports 3000 and 8000 must be free.
4. From the project root, the folder that contains the four `.cmd` files, run setup once with Internet access: `.\setup-kinetiq.cmd`.
5. When setup finishes, start the application with `.\start-kinetiq.cmd` and open http://127.0.0.1:3000.
6. Select **Launch experience**, create the local operator account on first launch, then open **Robot control** and wait for **Online** and **READY**.
7. To shut down, disarm and finish any recording, then run `.\stop-kinetiq.cmd`.

See README.md for the full operator guide, docs/PHASE10.md for live acceptance,
docs/PHASE10_VALIDATION.md for the automated validation and CREDITS.md for
third-party attribution.
