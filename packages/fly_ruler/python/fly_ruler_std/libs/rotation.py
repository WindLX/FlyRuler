"""Signal 优先的四元数与旋转矩阵工具。

所有函数构造 FlyRuler `Signal` 表达式，供 `@fr.block` 声明使用；四元数按
scalar-first 顺序存储为 `[w, x, y, z]`，欧拉角约定为弧度。
"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_core import Signal


def normalize(q: Signal) -> Signal:
    """把非零四元数归一化为单位长度。

    零四元数没有物理姿态，本函数不为其提供静默回退值。

    Args:
        q: 待归一化的四元数 (4, scalar-first)。

    Returns:
        单位四元数 (4,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import normalize

        @fr.block
        def Attitude():
            quat = fr.input("quat", (4,))
            fr.output("quat_unit", normalize(quat), dim=(4,))
        ```
    """
    return q / fr.math.norm(q)


def conjugate(q: Signal) -> Signal:
    """计算四元数共轭 `[w, -x, -y, -z]`。

    Args:
        q: 输入四元数 (4, scalar-first)。

    Returns:
        共轭四元数 (4, scalar-first)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import conjugate

        @fr.block
        def InverseRotation():
            quat = fr.input("quat", (4,))
            fr.output("quat_conj", conjugate(quat), dim=(4,))
        ```
    """
    return fr.math.vector([q[0], -q[1], -q[2], -q[3]])


def multiply(q1: Signal, q2: Signal) -> Signal:
    """计算 Hamilton 乘积 `q1 ⊗ q2`。

    Args:
        q1: 左乘四元数 (4, scalar-first)。
        q2: 右乘四元数 (4, scalar-first)。

    Returns:
        乘积四元数 (4, scalar-first)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import multiply

        @fr.block
        def Compose():
            q1 = fr.input("q1", (4,))
            q2 = fr.input("q2", (4,))
            fr.output("q12", multiply(q1, q2), dim=(4,))
        ```
    """
    w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
    w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]
    return fr.math.vector(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def rotate_vector(q_ab: Signal, v_a: Signal) -> Signal:
    """
    用四元数 `q_ab` 把向量从 A 系旋转到 B 系。

    等价于 `v_b = q_ab ⊗ [0, v_a] ⊗ q_ab^*`。

    Args:
        q_ab: A 系到 B 系的旋转四元数 (4, scalar-first)。
        v_a: A 系中的向量 (3,)。

    Returns:
        B 系中的向量 (3,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import rotate_vector

        @fr.block
        def ToBody():
            q_ab = fr.input("q_ab", (4,))
            v_a = fr.input("v_a", (3,))
            fr.output("v_b", rotate_vector(q_ab, v_a), dim=(3,))
        ```
    """
    u: Signal = q_ab[1:4]
    s: Signal = q_ab[0]
    uv: Signal = fr.math.cross(u, v_a)
    uuv: Signal = fr.math.cross(u, uv)
    return v_a + (uv * s + uuv) * 2.0


def euler_to_quat(rpy: Signal) -> Signal:
    """把 Roll-Pitch-Yaw 角 (rad) 转为四元数 (scalar-first)。

    Args:
        rpy: Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 `[phi, theta, psi]`。

    Returns:
        单位四元数 (4, scalar-first)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import euler_to_quat

        @fr.block
        def Attitude():
            rpy = fr.input("rpy", (3,), unit="rad")
            fr.output("quat", euler_to_quat(rpy), dim=(4,))
        ```
    """
    phi, theta, psi = rpy[0], rpy[1], rpy[2]
    cp: Signal = fr.math.cos(phi * 0.5)
    sp: Signal = fr.math.sin(phi * 0.5)
    ct: Signal = fr.math.cos(theta * 0.5)
    st: Signal = fr.math.sin(theta * 0.5)
    cy: Signal = fr.math.cos(psi * 0.5)
    sy: Signal = fr.math.sin(psi * 0.5)
    return fr.math.vector(
        [
            cp * ct * cy + sp * st * sy,
            sp * ct * cy - cp * st * sy,
            cp * st * cy + sp * ct * sy,
            cp * ct * sy - sp * st * cy,
        ]
    )


def quat_to_euler(q: Signal) -> Signal:
    """把四元数 (scalar-first) 转为 Roll-Pitch-Yaw 角 (rad)。

    Args:
        q: 输入四元数 (4, scalar-first)。

    Returns:
        Roll-Pitch-Yaw 角 (3,) (rad)。

    Note:
        欧拉角在俯仰 ±π/2 处存在不可消除的奇异 Jacobian；梯度类算法应直接
        使用四元数或 DCM。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import quat_to_euler

        @fr.block
        def EulerAngles():
            quat = fr.input("quat", (4,))
            fr.output("rpy", quat_to_euler(quat), dim=(3,), unit="rad")
        ```
    """
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    phi: Signal = fr.math.atan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
    theta: Signal = fr.math.asin(fr.math.clip(2 * (q0 * q2 - q3 * q1), -1.0, 1.0))
    psi: Signal = fr.math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
    return fr.math.vector([phi, theta, psi])


def quat_to_dcm(q: Signal) -> Signal:
    """把四元数 (scalar-first) 转为方向余弦矩阵 (3×3)。

    Args:
        q: 输入四元数 (4, scalar-first)。

    Returns:
        方向余弦矩阵 (3, 3)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import quat_to_dcm

        @fr.block
        def BodyToNed():
            quat = fr.input("quat", (4,))
            fr.output("dcm", quat_to_dcm(quat), dim=(3, 3))
        ```
    """
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    return fr.math.matrix(
        [
            [1 - 2 * (q2**2 + q3**2), 2 * (q1 * q2 - q0 * q3), 2 * (q1 * q3 + q0 * q2)],
            [2 * (q1 * q2 + q0 * q3), 1 - 2 * (q1**2 + q3**2), 2 * (q2 * q3 - q0 * q1)],
            [2 * (q1 * q3 - q0 * q2), 2 * (q2 * q3 + q0 * q1), 1 - 2 * (q1**2 + q2**2)],
        ]
    )


class Quaternion:
    """四元数运算的静态方法集合，供 `@fr.block` 声明使用。"""

    identity = staticmethod(lambda: fr.math.vector([1.0, 0.0, 0.0, 0.0]))
    """单位四元数 `[1, 0, 0, 0]`。"""
    normalize = staticmethod(normalize)
    """把非零四元数归一化为单位长度。"""
    conjugate = staticmethod(conjugate)
    """计算四元数共轭 `[w, -x, -y, -z]`。"""
    multiply = staticmethod(multiply)
    """计算 Hamilton 乘积 `q1 ⊗ q2`。"""
    rotate_vector = staticmethod(rotate_vector)
    """用四元数把向量从一个坐标系旋转到另一个坐标系。"""
    from_euler = staticmethod(euler_to_quat)
    """把 Roll-Pitch-Yaw 角 (rad) 转为四元数 (scalar-first)。"""
    to_euler = staticmethod(quat_to_euler)
    """把四元数 (scalar-first) 转为 Roll-Pitch-Yaw 角 (rad)。"""
    to_dcm = staticmethod(quat_to_dcm)
    """把四元数 (scalar-first) 转为方向余弦矩阵 (3×3)。"""

    @staticmethod
    def derivative(q: Signal, omega: Signal) -> Signal:
        """
        计算四元数运动学导数 `q_dot = 0.5 * q ⊗ [0, omega]`。

        Args:
            q: 当前姿态四元数 (4, scalar-first)。
            omega: 机体系角速度 (3,) (rad/s)。

        Returns:
            四元数导数 (4, scalar-first)。

        Examples:
            ```python
            import fly_ruler_core as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Kinematics():
                quat = fr.input("quat", (4,))
                omega = fr.input("omega", (3,), unit="rad/s")
                fr.output("quat_dot", Quaternion.derivative(quat, omega), dim=(4,))
            ```
        """
        omega_quat: Signal = fr.math.vector([0.0, omega[0], omega[1], omega[2]])
        return multiply(q, omega_quat) * 0.5


def euler_to_matrix(rpy: Signal) -> Signal:
    """把 Roll-Pitch-Yaw 角 (rad) 转为机体系到 NED 的旋转矩阵。

    Args:
        rpy: Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 `[phi, theta, psi]`。

    Returns:
        机体系到 NED 的旋转矩阵 (3, 3)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import euler_to_matrix

        @fr.block
        def BodyToNed():
            rpy = fr.input("rpy", (3,), unit="rad")
            fr.output("dcm", euler_to_matrix(rpy), dim=(3, 3))
        ```
    """
    phi, theta, psi = rpy[0], rpy[1], rpy[2]
    cp, sp = fr.math.cos(phi), fr.math.sin(phi)
    ct, st = fr.math.cos(theta), fr.math.sin(theta)
    cy, sy = fr.math.cos(psi), fr.math.sin(psi)
    return fr.math.matrix(
        [
            [ct * cy, sp * st * cy - cp * sy, cp * st * cy + sp * sy],
            [ct * sy, sp * st * sy + cp * cy, cp * st * sy - sp * cy],
            [-st, sp * ct, cp * ct],
        ]
    )


def matrix_to_euler(rotation_matrix: Signal) -> Signal:
    """把机体系到 NED 的旋转矩阵转为 Roll-Pitch-Yaw 角 (rad)。

    Args:
        rotation_matrix: 机体系到 NED 的旋转矩阵 (3, 3)。

    Returns:
        Roll-Pitch-Yaw 角 (3,) (rad)。

    Note:
        欧拉角在俯仰 ±π/2 处存在不可消除的奇异 Jacobian。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import matrix_to_euler

        @fr.block
        def EulerAngles():
            dcm = fr.input("dcm", (3, 3))
            fr.output("rpy", matrix_to_euler(dcm), dim=(3,), unit="rad")
        ```
    """
    flat = fr.math.reshape(rotation_matrix, (9,))
    phi = fr.math.atan2(flat[7], flat[8])
    theta = fr.math.asin(fr.math.clip(-flat[6], -1.0, 1.0))
    psi = fr.math.atan2(flat[3], flat[0])
    return fr.math.vector([phi, theta, psi])


def matrix_rotate_vector(rotation_matrix: Signal, vector: Signal) -> Signal:
    """用机体系到 NED 的旋转矩阵旋转向量。

    Args:
        rotation_matrix: 机体系到 NED 的旋转矩阵 (3, 3)。
        vector: 机体系中的向量 (3,)。

    Returns:
        NED 系中的向量 (3,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.rotation import matrix_rotate_vector

        @fr.block
        def RotateVector():
            dcm = fr.input("dcm", (3, 3))
            vec = fr.input("vec", (3,))
            fr.output("rotated", matrix_rotate_vector(dcm, vec), dim=(3,))
        ```
    """
    return rotation_matrix @ vector


class RotationMatrix:
    """旋转矩阵运算的静态方法集合，供 `@fr.block` 声明使用。"""

    identity = staticmethod(
        lambda: fr.math.matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    )
    """3×3 单位矩阵。"""
    from_euler = staticmethod(euler_to_matrix)
    """把 Roll-Pitch-Yaw 角 (rad) 转为机体系到 NED 的旋转矩阵。"""
    to_euler = staticmethod(matrix_to_euler)
    """把机体系到 NED 的旋转矩阵转为 Roll-Pitch-Yaw 角 (rad)。"""
    rotate_vector = staticmethod(matrix_rotate_vector)
    """用机体系到 NED 的旋转矩阵旋转向量。"""


__all__ = [
    "normalize",
    "conjugate",
    "multiply",
    "rotate_vector",
    "euler_to_quat",
    "quat_to_euler",
    "quat_to_dcm",
    "Quaternion",
    "euler_to_matrix",
    "matrix_to_euler",
    "matrix_rotate_vector",
    "RotationMatrix",
]
