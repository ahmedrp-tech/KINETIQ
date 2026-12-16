"""Independent homogeneous-transform FK for a compiled hinge-only TCP chain.
Uses model constants, not MuJoCo's runtime FK/Jacobian functions. Not an independent
manufacturer model, and deliberately refuses unsupported joint topology.
"""
import numpy as np


def rotation(axis, angle):
    axis=np.asarray(axis,dtype=float); n=np.linalg.norm(axis)
    if not np.isfinite(n) or n<1e-12: raise ValueError('Invalid rotation axis')
    x,y,z=axis/n
    k=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+np.sin(angle)*k+(1-np.cos(angle))*(k@k)


def quaternion_matrix(q):
    q=np.asarray(q,dtype=float); norm=np.linalg.norm(q)
    if not np.isfinite(norm) or norm<1e-12: raise ValueError('Invalid quaternion')
    w,x,y,z=q/norm
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def transform(position, rotation_matrix=None):
    result=np.eye(4); result[:3,3]=position
    if rotation_matrix is not None: result[:3,:3]=rotation_matrix
    return result


def fk_site(model,qpos,site):
    import mujoco
    chain=[]; body=int(model.site_bodyid[site])
    while body!=0:
        chain.append(body); body=int(model.body_parentid[body])
    t=np.eye(4)
    for body in reversed(chain):
        t=t@transform(model.body_pos[body],quaternion_matrix(model.body_quat[body]))
        count=int(model.body_jntnum[body]); first=int(model.body_jntadr[body])
        if count>1: raise ValueError('Reference supports at most one hinge per body')
        if count:
            j=first
            if model.jnt_type[j]!=mujoco.mjtJoint.mjJNT_HINGE: raise ValueError('Reference requires hinge-only TCP chain')
            anchor=model.jnt_pos[j]; idx=int(model.jnt_qposadr[j]); angle=qpos[idx]-model.qpos0[idx]
            t=t@transform(anchor,rotation(model.jnt_axis[j],angle))@transform(-anchor)
    return t@transform(model.site_pos[site],quaternion_matrix(model.site_quat[site]))
