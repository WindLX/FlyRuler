"""四元数与方向余弦矩阵：姿态构造、互换、运算和向量旋转。

运行：``python packages/fly_ruler/examples/std/rotation.py
[--backend numpy|casadi|jax]``，默认跑 casadi。
预期：打印「旋转函数验证通过（casadi）：Quaternion 与 RotationMatrix 的全部公开方法；
RPY=[0.31, -0.42, 0.23] rad，向量=[2.0, -3.0, 4.0]」。

示例用 SciPy 的姿态对象作为独立参考逐项核对 ``fly_ruler_std.libs.rotation``，
因此运行环境需要 SciPy。四元数统一为 scalar-first [w, x, y, z]，
角度单位是 rad，角速度是机体系分量。
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime import BuildValue, RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.libs.rotation import Quaternion, RotationMatrix
from scipy.spatial.transform import Rotation as SciRotation

# 三个后端共用同一份系统声明，编译目标由命令行选择。
type BackendName = Literal["numpy", "casadi", "jax"]


@fr.system
def RotationFunctions() -> None:
    """导出两个姿态表示的全部公开运算。

    四元数用 scalar-first `[w,x,y,z]`，RPY 为弧度并表示
    `Rz(psi) Ry(theta) Rx(phi)` 的 BODY→NED 主动旋转；角速度是机体系 rad/s。
    姿态旋转要求单位四元数和有效 SO(3) 矩阵；单独展示归一化/求逆时另用非单位四元数。
    """
    # 输入都声明在根作用域。q 与 q2 是单位四元数，q_nonunit 专门用于
    # 归一化与求逆；matrix 是有效 SO(3) 矩阵，omega 是机体系角速度。
    q = fr.input("q", (4,), description="scalar-first 单位四元数")
    q2 = fr.input("q2", (4,), description="scalar-first 单位四元数")
    q_nonunit = fr.input(
        "q_nonunit", (4,), description="用于归一化与求逆的非单位四元数"
    )
    rpy = fr.input("rpy", (3,), unit="rad")
    matrix = fr.input("matrix", (3, 3))
    vector = fr.input("vector", (3,))
    omega = fr.input("omega", (3,), unit="rad/s")
    # 一次导出两个姿态表示的全部公开运算，下面按导出名逐项核对。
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
    model: RuntimeInstance[ArrayT],
    inputs: Mapping[str, np.ndarray],
    names: tuple[str, ...],
    matrix_names: set[str],
) -> dict[str, np.ndarray]:
    # 把 {路径: 数值} 映射整理成 build 需要的字典。
    build_values: dict[str | VariableInfo, BuildValue[ArrayT]] = {}
    for path, value in inputs.items():
        build_values[path] = value
    # 纯代数环节，无状态；参数取声明默认值。
    u = model.u.build(build_values)
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    # by="path" 取出 Root:: 前缀的结果；matrix_names 里的导出量按 (3,3)
    # 还原矩阵形状，其余展平成一维。
    values = model.y.read(result.y, by="path")
    return {
        name: model.to_numpy(values[f"Root::{name}"]).reshape(
            (3, 3) if name in matrix_names else (-1,)
        )
        for name in names
    }


def run(backend: BackendName, output: Path) -> None:
    # JAX 需要显式选 CPU 平台并打开 64 位；关闭预分配避免示例占满设备内存。
    if backend == "jax":
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )

    # OperationContext(cache="refresh") 强制每次重新编译，便于观察完整编译链路。
    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=output / "cache", cache="refresh")
    declaration = RotationFunctions.build("Root")
    # 取一组三个分量都非零的常规欧拉角，避开万向节死角。
    rpy = np.array([0.31, -0.42, 0.23])
    # 第二组欧拉角只用于验证四元数乘积与姿态复合一致。
    rpy2 = np.array([-0.17, 0.28, 0.51])
    # SciPy 的 from_euler("xyz", rpy) 表示按 x→y→z 的 extrinsic 序列旋转，
    # 等价于 Rz(psi) Ry(theta) Rx(phi)，与本库 BODY→NED 的约定一致。
    reference_rotation = SciRotation.from_euler("xyz", rpy)
    reference_rotation2 = SciRotation.from_euler("xyz", rpy2)
    # SciPy 返回的四元数是 scalar-last [x, y, z, w]，这里重排成 scalar-first。
    q_xyzw = reference_rotation.as_quat()
    q = q_xyzw[[3, 0, 1, 2]]
    q2_xyzw = reference_rotation2.as_quat()
    q2 = q2_xyzw[[3, 0, 1, 2]]
    # 同一姿态的方向余弦矩阵，作为库输出的独立参考。
    matrix = reference_rotation.as_matrix()
    # 待旋转的向量与机体系角速度，分量都取非零值。
    vector = np.array([2.0, -3.0, 4.0])
    omega = np.array([0.2, -0.4, 0.3])
    # 把单位四元数放大 2.5 倍，用于验证归一化与求逆对非单位输入的处理。
    q_nonunit = q * 2.5
    # 通过完整路径绑定输入。
    inputs = {
        "Root::q": q,
        "Root::q2": q2,
        "Root::q_nonunit": q_nonunit,
        "Root::rpy": rpy,
        "Root::matrix": matrix,
        "Root::vector": vector,
        "Root::omega": omega,
    }
    # 这些导出量是 3×3 矩阵，读数时按矩阵形状还原。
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
    # 需要读出的导出名。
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
    # 按后端选择编译目标；三个分支共用同一份 builder 与输入。
    if backend == "numpy":
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.numpy,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
            matrix_names,
        )
    elif backend == "casadi":
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.casadi,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
            matrix_names,
        )
    else:
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.jax,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
            matrix_names,
        )

    # 单位四元数为 [1, 0, 0, 0]，归一化应还原 q，共轭即虚部取反，
    # 非单位四元数的逆等于共轭除以模长平方。
    np.testing.assert_array_equal(numeric["q_identity"], [1.0, 0.0, 0.0, 0.0])
    np.testing.assert_allclose(numeric["q_normalized"], q, atol=1e-12)
    np.testing.assert_allclose(numeric["q_conjugate"], q * [1.0, -1.0, -1.0, -1.0])
    np.testing.assert_allclose(
        numeric["q_inverse"],
        q_nonunit * [1.0, -1.0, -1.0, -1.0] / np.dot(q_nonunit, q_nonunit),
    )
    # 四元数与矩阵、欧拉角之间的互换都应回到 SciPy 的参考值。
    np.testing.assert_allclose(numeric["q_to_matrix"], matrix, atol=1e-12)
    np.testing.assert_allclose(numeric["q_rotated"], matrix @ vector, atol=1e-12)
    np.testing.assert_allclose(numeric["q_to_euler"], rpy, atol=1e-12)
    np.testing.assert_allclose(numeric["q_from_euler"], q, atol=1e-12)
    # from_matrix 会把 w 规范到非负，比较前先对 q 做同样的规范化。
    canonical_q = q if q[0] >= 0.0 else -q
    np.testing.assert_allclose(numeric["q_from_matrix"], canonical_q, atol=1e-12)
    # Hamilton 乘积与 SciPy 的姿态复合只允许整体差一个符号，
    # 因为 q 与 -q 表示同一姿态，所以比较点积的绝对值。
    product_xyzw = (reference_rotation * reference_rotation2).as_quat()
    product_scalar_first = product_xyzw[[3, 0, 1, 2]]
    if abs(float(np.dot(numeric["q_product"], product_scalar_first))) < 1.0 - 1e-12:
        raise AssertionError("四元数 Hamilton 乘积与独立姿态复合不一致")
    # 四元数导数 q̇ = 0.5·[−ω·q_v, w·ω + q_v×ω]，其中 q_v 是虚部三元组。
    expected_q_dot = (
        0.5 * np.r_[-np.dot(q[1:], omega), q[0] * omega + np.cross(q[1:], omega)]
    )
    np.testing.assert_allclose(numeric["q_derivative"], expected_q_dot, atol=1e-12)

    # 单位矩阵；正交矩阵的转置等于逆，两者都与 SciPy 矩阵一致。
    np.testing.assert_array_equal(numeric["matrix_identity"], np.eye(3))
    np.testing.assert_allclose(numeric["matrix_transpose"], matrix.T, atol=1e-12)
    np.testing.assert_allclose(numeric["matrix_inverse"], matrix.T, atol=1e-12)
    # matrix_product 传入的是 matrix 与 from_euler(rpy) 的乘积；本例两者相同，
    # 因此期望值就是 matrix @ matrix。
    np.testing.assert_allclose(numeric["matrix_product"], matrix @ matrix, atol=1e-12)
    # 角速度的反对称矩阵 [ω]×，矩阵导数满足 Ṙ = R·[ω]×。
    skew = np.array(
        [
            [0.0, -omega[2], omega[1]],
            [omega[2], 0.0, -omega[0]],
            [-omega[1], omega[0], 0.0],
        ]
    )
    np.testing.assert_allclose(numeric["matrix_derivative"], matrix @ skew, atol=1e-12)
    # 矩阵直接旋转向量，与四元数旋转的结果相同。
    np.testing.assert_allclose(numeric["matrix_rotated"], matrix @ vector, atol=1e-12)
    # 欧拉角、四元数与矩阵三种表示互转一致，且都规范到 w ≥ 0。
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
        "--backend", choices=("numpy", "casadi", "jax"), default="casadi"
    )
    parser.add_argument("--output", type=Path, help="编译缓存目录；省略时自动清理")
    args = parser.parse_args()
    # --output 存在时保留编译缓存，否则用临时目录承接并在退出时清理。
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-rotation-") as temporary:
        run(args.backend, Path(temporary))


if __name__ == "__main__":
    main()
