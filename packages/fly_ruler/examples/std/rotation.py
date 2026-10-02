"""四元数与方向余弦矩阵：姿态构造、互换、运算和向量旋转。"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.rotation import Quaternion, RotationMatrix
from scipy.spatial.transform import Rotation as SciRotation

type BackendName = Literal["numpy", "casadi", "jax"]


@fr.system
def RotationFunctions() -> None:
    """导出两个姿态表示的全部公开运算。

    四元数用 scalar-first `[w,x,y,z]`，RPY 为弧度并表示
    `Rz(psi) Ry(theta) Rx(phi)` 的 BODY→NED 主动旋转；角速度是机体系 rad/s。
    姿态旋转要求单位四元数和有效 SO(3) 矩阵；单独展示归一化/求逆时另用非单位四元数。
    """
    q = fr.input("q", (4,), description="scalar-first 单位四元数")
    q2 = fr.input("q2", (4,), description="scalar-first 单位四元数")
    q_nonunit = fr.input(
        "q_nonunit", (4,), description="用于归一化与求逆的非单位四元数"
    )
    rpy = fr.input("rpy", (3,), unit="rad")
    matrix = fr.input("matrix", (3, 3))
    vector = fr.input("vector", (3,))
    omega = fr.input("omega", (3,), unit="rad/s")
    fr.export(
        q_identity=Quaternion.identity(),
        q_normalized=Quaternion.normalize(q_nonunit),
        q_conjugate=Quaternion.conjugate(q),
        q_inverse=Quaternion.inverse(q_nonunit),
        q_product=Quaternion.multiply(q, q2),
        q_derivative=Quaternion.derivative(q, omega),
        q_rotated=Quaternion.rotate_vector(q, vector),
        q_from_euler=Quaternion.from_euler(rpy),
        q_to_euler=Quaternion.to_euler(q),
        q_from_matrix=Quaternion.from_matrix(matrix),
        q_to_matrix=Quaternion.to_matrix(q),
        matrix_identity=RotationMatrix.identity(),
        matrix_transpose=RotationMatrix.transpose(matrix),
        matrix_inverse=RotationMatrix.inverse(matrix),
        matrix_product=RotationMatrix.multiply(matrix, RotationMatrix.from_euler(rpy)),
        matrix_derivative=RotationMatrix.derivative(matrix, omega),
        matrix_rotated=RotationMatrix.rotate_vector(matrix, vector),
        matrix_from_euler=RotationMatrix.from_euler(rpy),
        matrix_to_euler=RotationMatrix.to_euler(matrix),
        matrix_from_quaternion=RotationMatrix.from_quaternion(q),
        matrix_to_quaternion=RotationMatrix.to_quaternion(matrix),
    )


def evaluate[ArrayT](
    model: fr.CompiledModel[ArrayT],
    inputs: Mapping[str, np.ndarray],
    names: tuple[str, ...],
    matrix_names: set[str],
) -> dict[str, np.ndarray]:
    build_values: dict[str | fr.VariableInfo, fr.BuildValue[ArrayT]] = {}
    for path, value in inputs.items():
        build_values[path] = value
    u = model.u.build(build_values)
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    values = model.y.read(result.y, by="path")
    return {
        name: model.to_numpy(values[f"Root::{name}"]).reshape(
            (3, 3) if name in matrix_names else (-1,)
        )
        for name in names
    }


def run(backend: BackendName, output: Path) -> None:
    if backend == "jax":
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )

    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=output / "cache", cache_policy="rebuild")
    )
    builder = RotationFunctions.build("Root")
    rpy = np.array([0.31, -0.42, 0.23])
    rpy2 = np.array([-0.17, 0.28, 0.51])
    reference_rotation = SciRotation.from_euler("xyz", rpy)
    reference_rotation2 = SciRotation.from_euler("xyz", rpy2)
    q_xyzw = reference_rotation.as_quat()
    q = q_xyzw[[3, 0, 1, 2]]
    q2_xyzw = reference_rotation2.as_quat()
    q2 = q2_xyzw[[3, 0, 1, 2]]
    matrix = reference_rotation.as_matrix()
    vector = np.array([2.0, -3.0, 4.0])
    omega = np.array([0.2, -0.4, 0.3])
    q_nonunit = q * 2.5
    inputs = {
        "Root::q": q,
        "Root::q2": q2,
        "Root::q_nonunit": q_nonunit,
        "Root::rpy": rpy,
        "Root::matrix": matrix,
        "Root::vector": vector,
        "Root::omega": omega,
    }
    matrix_names = {
        "q_to_matrix",
        "matrix_identity",
        "matrix_transpose",
        "matrix_inverse",
        "matrix_product",
        "matrix_derivative",
        "matrix_from_euler",
        "matrix_from_quaternion",
    }
    names = (
        "q_identity",
        "q_normalized",
        "q_conjugate",
        "q_inverse",
        "q_product",
        "q_derivative",
        "q_rotated",
        "q_from_euler",
        "q_to_euler",
        "q_from_matrix",
        "q_to_matrix",
        "matrix_identity",
        "matrix_transpose",
        "matrix_inverse",
        "matrix_product",
        "matrix_derivative",
        "matrix_rotated",
        "matrix_from_euler",
        "matrix_to_euler",
        "matrix_from_quaternion",
        "matrix_to_quaternion",
    )
    if backend == "numpy":
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.numpy),
            inputs,
            names,
            matrix_names,
        )
    elif backend == "casadi":
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.casadi),
            inputs,
            names,
            matrix_names,
        )
    else:
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.jax),
            inputs,
            names,
            matrix_names,
        )

    np.testing.assert_array_equal(numeric["q_identity"], [1.0, 0.0, 0.0, 0.0])
    np.testing.assert_allclose(numeric["q_normalized"], q, atol=1e-12)
    np.testing.assert_allclose(numeric["q_conjugate"], q * [1.0, -1.0, -1.0, -1.0])
    np.testing.assert_allclose(
        numeric["q_inverse"],
        q_nonunit * [1.0, -1.0, -1.0, -1.0] / np.dot(q_nonunit, q_nonunit),
    )
    np.testing.assert_allclose(numeric["q_to_matrix"], matrix, atol=1e-12)
    np.testing.assert_allclose(numeric["q_rotated"], matrix @ vector, atol=1e-12)
    np.testing.assert_allclose(numeric["q_to_euler"], rpy, atol=1e-12)
    np.testing.assert_allclose(numeric["q_from_euler"], q, atol=1e-12)
    canonical_q = q if q[0] >= 0.0 else -q
    np.testing.assert_allclose(numeric["q_from_matrix"], canonical_q, atol=1e-12)
    product_xyzw = (reference_rotation * reference_rotation2).as_quat()
    product_scalar_first = product_xyzw[[3, 0, 1, 2]]
    if abs(float(np.dot(numeric["q_product"], product_scalar_first))) < 1.0 - 1e-12:
        raise AssertionError("四元数 Hamilton 乘积与独立姿态复合不一致")
    expected_q_dot = (
        0.5 * np.r_[-np.dot(q[1:], omega), q[0] * omega + np.cross(q[1:], omega)]
    )
    np.testing.assert_allclose(numeric["q_derivative"], expected_q_dot, atol=1e-12)

    np.testing.assert_array_equal(numeric["matrix_identity"], np.eye(3))
    np.testing.assert_allclose(numeric["matrix_transpose"], matrix.T, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_inverse"], matrix.T, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_product"], matrix @ matrix, atol=1e-12)
    skew = np.array(
        [
            [0.0, -omega[2], omega[1]],
            [omega[2], 0.0, -omega[0]],
            [-omega[1], omega[0], 0.0],
        ]
    )
    np.testing.assert_allclose(numeric["matrix_derivative"], matrix @ skew, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_rotated"], matrix @ vector, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_from_euler"], matrix, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_to_euler"], rpy, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_from_quaternion"], matrix, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_to_quaternion"], canonical_q, atol=1e-12)
    print(
        f"旋转函数验证通过（{backend}）：Quaternion 与 RotationMatrix 的全部公开方法；"
        f"RPY={rpy.tolist()} rad，向量={vector.tolist()}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax"), default="numpy"
    )
    parser.add_argument("--output", type=Path, help="编译缓存目录；省略时自动清理")
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-rotation-") as temporary:
        run(args.backend, Path(temporary))


if __name__ == "__main__":
    main()
