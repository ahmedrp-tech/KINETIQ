from __future__ import annotations

import json
from pathlib import Path
import mujoco


JOINT_NAMES = [
    "shoulder_pan_joint",
    "shoulder_lift_joint",
    "elbow_joint",
    "wrist_1_joint",
    "wrist_2_joint",
    "wrist_3_joint",
]


def extract_limits(scene_path: Path) -> dict:
    model = mujoco.MjModel.from_xml_path(str(scene_path))
    joints = []
    for name in JOINT_NAMES:
        joint_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name)
        if joint_id < 0:
            raise RuntimeError(f"Required UR5e joint not found: {name}")
        joints.append({
            "name": name,
            "joint_id": int(joint_id),
            "type": int(model.jnt_type[joint_id]),
            "limited": bool(model.jnt_limited[joint_id]),
            "range_rad": (
                [float(x) for x in model.jnt_range[joint_id]]
                if model.jnt_limited[joint_id] else None
            ),
            "qpos_address": int(model.jnt_qposadr[joint_id]),
            "dof_address": int(model.jnt_dofadr[joint_id]),
        })

    actuators = []
    for actuator_id in range(model.nu):
        joint_id = int(model.actuator_trnid[actuator_id, 0])
        joint_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, joint_id)
        actuators.append({
            "actuator_id": actuator_id,
            "name": mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_ACTUATOR, actuator_id),
            "joint_name": joint_name,
            "control_limited": bool(model.actuator_ctrllimited[actuator_id]),
            "control_range": [float(x) for x in model.actuator_ctrlrange[actuator_id]],
            "force_limited": bool(model.actuator_forcelimited[actuator_id]),
            "force_range": [float(x) for x in model.actuator_forcerange[actuator_id]],
        })

    return {
        "model_name": "UR5e",
        "nq": int(model.nq),
        "nv": int(model.nv),
        "nu": int(model.nu),
        "joint_count": len(joints),
        "joints": joints,
        "actuators": actuators,
        "velocity_limit_source": "project-policy-not-defined-by-this-MJCF",
    }


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = extract_limits(args.scene)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
