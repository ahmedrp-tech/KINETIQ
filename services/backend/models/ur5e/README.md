# UR5e Model Metadata

The upstream Menagerie clone is stored under `vendor/mujoco_menagerie` and ignored by Git. The exact source SHA is committed in `vendor/menagerie.lock.json`. The generated compiled joint/actuator metadata is stored here after `setup.ps1` runs.

Do not edit upstream MJCF files in place. Phase 2 should create project-owned derived scene files separately while preserving the pinned upstream source.
