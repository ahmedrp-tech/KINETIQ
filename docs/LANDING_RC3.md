# Phase 9 — NEXBOT landing integration (RC3 / RC4 Credits)

The landing now loads the **published original NEXBOT Spline scene** used by the
21st.dev demonstration, rather than the locally modelled RC1 mesh or RC2
rendered pose sequence.

- Creator: aximoris — NEXBOT - robot character concept.
- Source: https://community.spline.design/file/615b9422-9985-43f6-8593-d7d7bc3b0be1
- Scene licence: https://creativecommons.org/licenses/by/4.0/ (CC BY 4.0).
- Published scene used by the demo:
  https://prod.spline.design/kZDDjO5HuC9GJUM2/scene.splinecode
- Reference integration: https://21st.dev/@serafimcloud/components/splite
- Runtime: locked @splinetool/runtime 1.12.52, installed through npm ci.
- Local fallback: a cropped still of the NEXBOT from the user-provided reference
  video, with the surrounding reference UI excluded. It is not a live 3D model.

The runtime starts only on the landing. It preserves the scene's authored
interactions and enables global pointer events; the canvas becomes visible only
after load and two animation frames. A timeout, network failure, context loss
or reduced-motion preference leaves the poster visible without preventing
access to the control dashboard. The original scene file is not bundled;
Internet access to Spline is required for live animation. Runtime teardown and
load cancellation occur on entry to the workspace; visibility changes pause
rendering. No camera, robot protocol, physics, database, gripper, calibration
or safety implementation was replaced. The KINETIQ logo returns to the landing.

## Local acceptance
1. Stop any older KINETIQ instance. Extract the consolidated RC4 source package and run setup-kinetiq.cmd.
2. Start with start-kinetiq.cmd; open http://127.0.0.1:3000.
3. On a supported connected browser wait for the 3D scene, move the mouse across
   the entire page, and verify that it is the reference design responding.
4. Open Credits, verify the original and license links, close with Close or Escape. Launch experience, click KINETIQ to return; repeat to verify cleanup.
5. Disconnect the network (keep localhost online) and reload; the poster
   should remain visible and Launch experience should still work.
6. In DevTools, the .portrait data-scene attribute is "ready" when the
   runtime has loaded; "still" indicates the local fallback.

Static tests and mocked-runtime lifecycle checks are included. Live Spline CDN
availability, actual visual layout of the external canvas and GPU frame rate
must be confirmed in a real connected browser on the target computer.
