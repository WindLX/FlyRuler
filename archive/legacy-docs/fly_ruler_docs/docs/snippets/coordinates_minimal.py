import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.coordinates import (
    aero_to_body_vel,
    body_to_ned,
    body_vel_to_aero,
    ned_to_body,
)


@fr.system
def Coordinates() -> None:
    uvw = fr.input("uvw", (3,))
    quat_body_to_ned = fr.input("quat_body_to_ned", (4,))
    tas, alpha, beta = body_vel_to_aero(uvw)
    reconstructed_uvw = aero_to_body_vel(tas, alpha, beta)
    velocity_ned = body_to_ned(quat_body_to_ned, uvw)
    recovered_uvw = ned_to_body(quat_body_to_ned, velocity_ned)
    fr.export(
        tas=tas,
        alpha=alpha,
        beta=beta,
        reconstructed_uvw=reconstructed_uvw,
        recovered_uvw=recovered_uvw,
    )


model = fr.Compiler(fr.CompilerSpec(backend=fr.backends.numpy)).compile(
    Coordinates(name="Root")
)
u = model.u.build(
    {
        "Root::uvw": np.array([100.0, 10.0, -5.0]),
        "Root::quat_body_to_ned": np.array([1.0, 0.0, 0.0, 0.0]),
    }
)
_, _, y, _ = model.continuous_fn(
    0.0, model.x.build(), model.xd.build(), u, model.p.build()
)
result = model.y.read(y)
np.testing.assert_allclose(result["reconstructed_uvw"], [100.0, 10.0, -5.0])
np.testing.assert_allclose(result["recovered_uvw"], [100.0, 10.0, -5.0])
