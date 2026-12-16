# Phase 3B first integration increment
Simulation only. Position-only DLS, bounded iterations, sampled collision rejection, two force-limited slide actuators and free rigid cube. No attachment/weld or animated grasp. Tool is a generic experimental model, not commercial hardware.

- [ ] Windows model compilation, Phase 2 regression, asset checks.
- [ ] Verify original visual IDs match extended model in browser.
- [ ] Move TCP nearby; verify actual error after settling. Reject out-of-workspace target.
- [ ] Both jaws move symmetrically; test bilateral frictional grasp, lift, release; no fake attach.
- [ ] Collision and E-stop response, reset/disarm/disconnect.
- [ ] Record actual runtime rate and IK scheduling overhead; bounded solve currently runs on physics thread and can cause a deadline overrun. Move solving off the loop if measured unacceptable.
- [ ] Test multiple reach targets and explicit self-collision scenarios.
- [ ] Phase 3A browser transform checks and final report.

Known limits: position only, no global motion planning, no continuous collision proof, no guaranteed pick/place success yet, simple cube on floor, no final NEXBOT scene.
