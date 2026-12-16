# Credits and third-party assets

## Landing scene — NEXBOT
- Work: **NEXBOT – robot character concept**, by **aximoris**.
- Original: https://community.spline.design/file/615b9422-9985-43f6-8593-d7d7bc3b0be1
- License: Creative Commons Attribution 4.0 International — https://creativecommons.org/licenses/by/4.0/
- Published scene: https://prod.spline.design/kZDDjO5HuC9GJUM2/scene.splinecode
- Integration reference: https://21st.dev/@serafimcloud/components/splite

The published scene is embedded via Spline Runtime; KINETIQ's surrounding
interface and event integration are separate. The local fallback is a cropped
still of the NEXBOT from the reference recording, not a live 3D asset.
The landing Credits button opens the attribution and license links.

## UR5e and hand tracking
The UR5e model comes from Google DeepMind MuJoCo Menagerie, fetched at the
revision recorded in vendor/menagerie.lock.json. Setup retains the original
model license and notices and generates the GLB locally. MediaPipe Tasks Vision
is installed via the npm lock and its hand landmarker model is retrieved from
the source URL recorded in scripts/setup-release.ps1. Dependency versions
are in package-lock.json and scripts/windows-constraints.txt.

## Phase 10 engineering references
- https://github.com/advaithdasu/hand-control-robot (depth compensation and latest-frame capture).
- https://github.com/Hypothalmuss/hand-teleop (clutch and two-hand control, evaluation methodology).
- https://github.com/casiez/OneEuroFilter (adaptive-filter design).
Phase 10 implements these concepts independently; no source from these projects was vendored.
