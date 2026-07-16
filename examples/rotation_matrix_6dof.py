"""Integrate a rigid body whose SO3 attitude is stored as a rotation matrix."""

from typing import cast

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.blocks.physics import RigidBody6DOFConfig, RigidBody6DOFMatrix


@fr.system
def RigidBodySystem():
    force = fr.input("force", (3,))
    moment = fr.input("moment", (3,))
    body = RigidBody6DOFMatrix(
        RigidBody6DOFConfig(enable_geodetic_output=False), name="body"
    )
    force >> body.force_body
    moment >> body.moment_body
    fr.export(rotation_matrix=body.rotation_matrix_out, euler=body.euler_angles)


model: fr.CompiledModel = fr.Compiler(
    fr.CompilerSpec(integrator="rk4", so3_integrator="rkmk", dt=0.01)
).compile(cast(fr.PyIrBuilder, RigidBodySystem()))
x = model.x.build(
    {
        "Root.body::rotation_matrix": np.eye(3),
        "Root.body::omega_body": np.array([0.1, -0.2, 0.3]),
    }
)
xd = model.xd.build()
u = model.u.build({"Root::force": np.zeros(3), "Root::moment": np.zeros(3)})
p = model.p.build()

for step in range(100):
    x, xd, _, _ = model.discrete_fn(step * model.dt, x, xd, u, p)

rotation_matrix = model.x.read(x)["rotation_matrix"]
print(rotation_matrix)
orthogonality_error = np.linalg.norm(rotation_matrix.T @ rotation_matrix - np.eye(3))
print("orthogonality error:", orthogonality_error)
print("determinant:", np.linalg.det(rotation_matrix))
