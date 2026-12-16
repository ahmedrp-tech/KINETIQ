# Phase 2 Windows acceptance — pending
1. Run setup-phase2.ps1; all Phase 1 tests plus new policy tests and real-model integration test must pass. No skipped real-model test on Windows.
2. Start app. Launch Experience must stay in the same browser tab. UR5e status must be READY, with 6 real joint positions and visible proxy viewer. No automatic movement.
3. Arm, move J1 by a few degrees; verify measured joint position and 3D geometry change, then test J2–J6 individually (wrist axes indicate J6 rotation). Observe measured velocity and targets.
4. E-stop during motion: mode ESTOP, step counter freezes, sliders disabled; wait, verify no movement. Reset returns READY/home, remains disarmed; explicit arm required. Home while armed uses slew-limited setpoint. Disarm freezes simulation.
5. Close tab while armed; reopen, launch, verify READY (or ESTOP if latched), no auto-arm. For a stalled connection, lease expiry disarms after 750 ms. No stale targets should execute after reconnect.
6. Diagnostics in same tab; check Phase 1 read-only endpoints remain unchanged.
7. Review runtime counters during several minutes of movement; repeat performance profiling with active viewer. Verify no unexplained faults or excessive overruns. Record measured application latency separately from Phase 1 proxy benchmark.
8. NEXBOT scene export is not supplied; landing is intentionally a temporary dark typographic design. Final integration remains pending correct scene export and attribution verification. Phase 3A supplies actual robot visual meshes, not the proxy cylinders.

Simulation-only: pause freezes physics; reset can reposition the simulated arm. No physical hardware, collision planner, Cartesian IK, webcam or gripper are implemented in this patch. No safety certification. The velocity policy is a conservative project choice, not a manufacturer limit.
