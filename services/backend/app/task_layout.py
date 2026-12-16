"""Simulation-only near-gripper layout, derived from the pinned model's home pose."""
import math

LAYOUT_ID = 'easy-raised-home-v1'
# Deterministic example for isolated scoring tests; live values come from the compiled model.
CUBE_START = (.52, -.12, .42)
GOAL_XY = (.52, -.03)
MIN_TRANSFER = .055
NOMINAL_TOLERANCE = .04
PRECISION_TOLERANCE = .025
TRANSFER = .09
CUBE_HALF = .02
PLATFORM_HALF_HEIGHT = .012
PICKUP_HEIGHT = .055


def task_layout(cube_start=CUBE_START, goal_xy=GOAL_XY):
    return {'id': LAYOUT_ID, 'cube_start': tuple(cube_start), 'goal_xy': tuple(goal_xy),
            'surface_z': float(cube_start[2]) - .022 - PICKUP_HEIGHT,
            'min_transfer_m': MIN_TRANSFER, 'nominal_tolerance_m': NOMINAL_TOLERANCE,
            'precision_tolerance_m': PRECISION_TOLERANCE}


def near_home_layout(tcp, rotation):
    """Return a cube beyond the open jaws, with an adjacent physical support.
    rotation columns are world directions of the tool's local x/y/z axes.
    Keep the shelf below the actual lowest open-tool corner, not below the robot base.
    """
    import numpy as np
    tcp = np.asarray(tcp, dtype=float)
    rotation = np.asarray(rotation, dtype=float).reshape(3, 3)
    forward = rotation[:, 2]
    pos = tcp + .075 * forward
    # Open jaws at +/-43 mm, pads 8/22/35 mm half sizes, all relative to TCP.
    # Include the palm (center 63 mm behind TCP, 45/35/18 mm half sizes).
    r = rotation[2]
    jaw_bottom = tcp[2] - .043*abs(r[0]) - float(np.abs(r) @ [.008,.022,.035])
    palm_bottom = tcp[2] - .063*r[2] - float(np.abs(r) @ [.045,.035,.018])
    pos[2] = min(pos[2], jaw_bottom - .012 + .022, palm_bottom - .012 + .022)
    # Use the world horizontal axis most perpendicular to the tool's forward direction.
    axis = int(abs(forward[1]) < abs(forward[0]))
    goal = pos[:2].copy()
    goal[axis] += TRANSFER if pos[axis] >= 0 else -TRANSFER
    half = [.055,.055,PLATFORM_HALF_HEIGHT]
    half[axis] += TRANSFER/2
    top = float(pos[2])-.022-PICKUP_HEIGHT
    center = (*((pos[:2]+goal)/2),top-PLATFORM_HALF_HEIGHT)
    if top <= .04 or not math.isfinite(top) or np.linalg.norm(pos-tcp) > .14:
        raise ValueError('Home tool pose cannot support an easy raised task safely')
    return task_layout(pos.tolist(), goal.tolist()), tuple(center), tuple(half)
