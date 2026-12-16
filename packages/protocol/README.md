# KINETIQ Protocol v1.0 — Phase 1 subset

Phase 1 accepts only `client_hello`, `clock_ping`, and `ping`. Robot motion commands are intentionally absent. Phase 2 extends the protocol only after the Safety Supervisor is implemented and tested.

Every envelope contains:
- `protocol_version`
- `type`
- `session_id`
- `seq`
- `timestamp_ms`
- `payload`

Transport is JSON text over WebSocket at `/ws/control`. Continuous robot targets later use latest-value semantics; discrete events later use acknowledged bounded queues.
