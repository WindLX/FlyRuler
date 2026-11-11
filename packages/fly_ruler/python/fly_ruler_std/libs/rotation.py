"""Signal 优先的四元数与旋转矩阵工具。

所有函数构造 FlyRuler `Signal` 表达式，供 `@fr.block` 声明使用；四元数按
scalar-first 顺序存储为 `[w, x, y, z]`。RPY (rad) 表示机体系到 NED 的
`Rz(psi) Ry(theta) Rx(phi)` 主动旋转。四元数姿态操作假设单位四元数；角速度为机体系分量。
"""

from __future__ import annotations

from fly_ruler_core import api as fr
from fly_ruler_core.api.types import Signal


class Quaternion:
    """四元数运算的静态方法集合，供 `@fr.block` 声明使用。"""

    @staticmethod
    def identity() -> Signal:
        """单位四元数 `[1, 0, 0, 0]`。

        Returns:
            单位四元数 (4,)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Attitude():
                fr.output("quat_unit", Quaternion.identity(), dim=(4,))
            ```
        """
        return fr.math.vector([1.0, 0.0, 0.0, 0.0])

    @staticmethod
    def normalize(q: Signal) -> Signal:
        """把非零四元数归一化为单位长度。

        零四元数没有物理姿态，本函数不为其提供静默回退值。

        Args:
            q: 待归一化的四元数 (4, scalar-first)。

        Returns:
            单位四元数 (4,)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Attitude():
                quat = fr.input("quat", (4,))
                fr.output("quat_unit", Quaternion.normalize(quat), dim=(4,))
            ```
        """
        return q / fr.math.norm(q)

    @staticmethod
    def conjugate(q: Signal) -> Signal:
        """计算四元数共轭 `[w, -x, -y, -z]`。

        Args:
            q: 输入四元数 (4, scalar-first)。

        Returns:
            共轭四元数 (4, scalar-first)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def InverseRotation():
                quat = fr.input("quat", (4,))
                fr.output("quat_conj", Quaternion.conjugate(quat), dim=(4,))
            ```
        """
        return fr.math.vector([q[0], -q[1], -q[2], -q[3]])

    @staticmethod
    def multiply(q1: Signal, q2: Signal) -> Signal:
        """计算 Hamilton 乘积 `q1 ⊗ q2`。

        Args:
            q1: 左乘四元数 (4, scalar-first)。
            q2: 右乘四元数 (4, scalar-first)。

        Returns:
            乘积四元数 (4, scalar-first)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Compose():
                q1 = fr.input("q1", (4,))
                q2 = fr.input("q2", (4,))
                fr.output("q12", Quaternion.multiply(q1, q2), dim=(4,))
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

    @staticmethod
    def inverse(q: Signal) -> Signal:
        """计算四元数逆 `q^{-1} = q^* / ||q||^2`。

        Args:
            q: 非零输入四元数 (4, scalar-first)。

        Returns:
            逆四元数 (4, scalar-first)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def InverseRotation():
                quat = fr.input("quat", (4,))
                fr.output("quat_inv", Quaternion.inverse(quat), dim=(4,))
            ```
        """
        return Quaternion.conjugate(q) / fr.math.norm(q) ** 2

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
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Kinematics():
                quat = fr.input("quat", (4,))
                omega = fr.input("omega", (3,), unit="rad/s")
                fr.output("quat_dot", Quaternion.derivative(quat, omega), dim=(4,))
            ```
        """
        omega_quat: Signal = fr.math.vector([0.0, omega[0], omega[1], omega[2]])
        return Quaternion.multiply(q, omega_quat) * 0.5

    @staticmethod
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
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def ToBody():
                q_ab = fr.input("q_ab", (4,))
                v_a = fr.input("v_a", (3,))
                fr.output("v_b", Quaternion.rotate_vector(q_ab, v_a), dim=(3,))
            ```
        """
        u: Signal = q_ab[1:4]
        s: Signal = q_ab[0]
        uv: Signal = fr.math.cross(u, v_a)
        uuv: Signal = fr.math.cross(u, uv)
        return v_a + (uv * s + uuv) * 2.0

    @staticmethod
    def from_euler(rpy: Signal) -> Signal:
        """把 Roll-Pitch-Yaw 角 (rad) 转为四元数 (scalar-first)。

        Args:
            rpy: Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 `[phi, theta, psi]`。

        Returns:
            单位四元数 (4, scalar-first)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Attitude():
                rpy = fr.input("rpy", (3,), unit="rad")
                fr.output("quat", Quaternion.from_euler(rpy), dim=(4,))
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

    @staticmethod
    def to_euler(q: Signal) -> Signal:
        """把四元数 (scalar-first) 转为 Roll-Pitch-Yaw 角 (rad)。

        Args:
            q: 单位输入四元数 (4, scalar-first)。

        Returns:
            Roll-Pitch-Yaw 角 (3,) (rad)。

        Note:
            返回 RPY 主值。俯仰 ±π/2 时欧拉角表示不唯一，Jacobian 奇异；梯度类算法
            应使用四元数或旋转矩阵。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def EulerAngles():
                quat = fr.input("quat", (4,))
                fr.output("rpy", Quaternion.to_euler(quat), dim=(3,), unit="rad")
            ```
        """
        q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
        phi: Signal = fr.math.atan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
        theta: Signal = fr.math.asin(fr.math.clip(2 * (q0 * q2 - q3 * q1), -1.0, 1.0))
        psi: Signal = fr.math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
        return fr.math.vector([phi, theta, psi])

    @staticmethod
    def from_matrix(dcm: Signal) -> Signal:
        """把旋转矩阵 (3×3) 转为四元数 (scalar-first)。

        Args:
            dcm: 旋转矩阵 (3, 3)。

        Returns:
            单位四元数 (4, scalar-first)。

        Note:
            输入必须是有效 SO(3) 矩阵。由对角线元素可得
            `c_w = 1 + tr(R)`、`c_x = 1 + R00 - R11 - R22`、
            `c_y = 1 - R00 + R11 - R22`、`c_z = 1 - R00 - R11 + R22`，分别等于
            `4w²`、`4x²`、`4y²`、`4z²`。算法选择最大候选分量，再由矩阵的对称/反对称
            元素求出其余分量，从而避免在半转附近除以趋近于零的分量。输出符号规范为
            `w >= 0`；当 `w == 0` 时，`x/y/z` 中首个非零分量为正。符号切换边界不保证
            连续或可导，候选最大值切换处也不保证可导。该稳定分支法与 [Shepperd (1978)](https://ntrs.nasa.gov/citations/19780048191)
            摘要描述的矩阵转四元数算法思路一致；符号规范可参照
            [SciPy `as_quat`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.transform.Rotation.as_quat.html)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Attitude():
                dcm = fr.input("dcm", (3, 3))
                fr.output("quat", Quaternion.from_matrix(dcm), dim=(4,))
            ```
        """
        m = fr.math.reshape(dcm, (9,))
        w2 = 1.0 + m[0] + m[4] + m[8]
        x2 = 1.0 + m[0] - m[4] - m[8]
        y2 = 1.0 - m[0] + m[4] - m[8]
        z2 = 1.0 - m[0] - m[4] + m[8]

        choose_w = fr.math.logic_and(
            fr.math.greater_equal(w2, x2),
            fr.math.logic_and(
                fr.math.greater_equal(w2, y2), fr.math.greater_equal(w2, z2)
            ),
        )
        choose_x = fr.math.logic_and(
            fr.math.logic_not(choose_w),
            fr.math.logic_and(
                fr.math.greater_equal(x2, y2), fr.math.greater_equal(x2, z2)
            ),
        )
        choose_y = fr.math.logic_and(
            fr.math.logic_not(fr.math.logic_or(choose_w, choose_x)),
            fr.math.greater_equal(y2, z2),
        )
        choose_z = fr.math.logic_not(
            fr.math.logic_or(fr.math.logic_or(choose_w, choose_x), choose_y)
        )

        # Backends may evaluate both if_else branches; guard inactive roots and
        # divisors so backend AD never sees sqrt(0) or division by zero there.
        sw = fr.math.sqrt(fr.math.if_else(choose_w, w2, 1.0))
        sx = fr.math.sqrt(fr.math.if_else(choose_x, x2, 1.0))
        sy = fr.math.sqrt(fr.math.if_else(choose_y, y2, 1.0))
        sz = fr.math.sqrt(fr.math.if_else(choose_z, z2, 1.0))
        qw = fr.math.vector(
            [
                sw * 0.5,
                (m[7] - m[5]) / (2.0 * sw),
                (m[2] - m[6]) / (2.0 * sw),
                (m[3] - m[1]) / (2.0 * sw),
            ]
        )
        qx = fr.math.vector(
            [
                (m[7] - m[5]) / (2.0 * sx),
                sx * 0.5,
                (m[3] + m[1]) / (2.0 * sx),
                (m[2] + m[6]) / (2.0 * sx),
            ]
        )
        qy = fr.math.vector(
            [
                (m[2] - m[6]) / (2.0 * sy),
                (m[3] + m[1]) / (2.0 * sy),
                sy * 0.5,
                (m[7] + m[5]) / (2.0 * sy),
            ]
        )
        qz = fr.math.vector(
            [
                (m[3] - m[1]) / (2.0 * sz),
                (m[2] + m[6]) / (2.0 * sz),
                (m[7] + m[5]) / (2.0 * sz),
                sz * 0.5,
            ]
        )
        q = fr.math.if_else(
            choose_w,
            qw,
            fr.math.if_else(choose_x, qx, fr.math.if_else(choose_y, qy, qz)),
        )
        w_negative = fr.math.less_than(q[0], 0.0)
        w_positive = fr.math.greater_than(q[0], 0.0)
        w_zero = fr.math.logic_not(fr.math.logic_or(w_negative, w_positive))
        x_negative = fr.math.less_than(q[1], 0.0)
        x_positive = fr.math.greater_than(q[1], 0.0)
        x_zero = fr.math.logic_not(fr.math.logic_or(x_negative, x_positive))
        y_negative = fr.math.less_than(q[2], 0.0)
        y_positive = fr.math.greater_than(q[2], 0.0)
        y_zero = fr.math.logic_not(fr.math.logic_or(y_negative, y_positive))
        z_negative = fr.math.less_than(q[3], 0.0)
        lexicographically_negative = fr.math.logic_or(
            x_negative,
            fr.math.logic_and(
                x_zero,
                fr.math.logic_or(y_negative, fr.math.logic_and(y_zero, z_negative)),
            ),
        )
        flip_sign = fr.math.logic_or(
            w_negative, fr.math.logic_and(w_zero, lexicographically_negative)
        )
        return fr.math.if_else(flip_sign, -q, q)

    @staticmethod
    def to_matrix(q: Signal) -> Signal:
        """把四元数 (scalar-first) 转为旋转矩阵 (3×3)。

        Args:
            q: 单位输入四元数 (4, scalar-first)。

        Returns:
            旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def BodyToNed():
                quat = fr.input("quat", (4,))
                fr.output("dcm", Quaternion.to_matrix(quat), dim=(3, 3))
            ```
        """
        q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
        return fr.math.matrix(
            [
                [
                    1 - 2 * (q2**2 + q3**2),
                    2 * (q1 * q2 - q0 * q3),
                    2 * (q1 * q3 + q0 * q2),
                ],
                [
                    2 * (q1 * q2 + q0 * q3),
                    1 - 2 * (q1**2 + q3**2),
                    2 * (q2 * q3 - q0 * q1),
                ],
                [
                    2 * (q1 * q3 - q0 * q2),
                    2 * (q2 * q3 + q0 * q1),
                    1 - 2 * (q1**2 + q2**2),
                ],
            ]
        )


class RotationMatrix:
    """旋转矩阵运算的静态方法集合，供 `@fr.block` 声明使用。"""

    @staticmethod
    def identity() -> Signal:
        """单位旋转矩阵。

        Returns:
            单位旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def Identity():
                fr.output("dcm_unit", RotationMatrix.identity(), dim=(3, 3))
            ```
        """
        return fr.math.matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])

    @staticmethod
    def transpose(rotation_matrix: Signal) -> Signal:
        """计算旋转矩阵的转置。

        Args:
            rotation_matrix: 旋转矩阵 (3, 3)。

        Returns:
            转置旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def Transpose():
                dcm = fr.input("dcm", (3, 3))
                fr.output("dcm_T", RotationMatrix.transpose(dcm), dim=(3, 3))
            ```
        """
        return fr.math.transpose(rotation_matrix)

    @staticmethod
    def inverse(rotation_matrix: Signal) -> Signal:
        """计算旋转矩阵的逆。

        Args:
            rotation_matrix: 旋转矩阵 (3, 3)。

        Returns:
            逆旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def Inverse():
                dcm = fr.input("dcm", (3, 3))
                fr.output("dcm_inv", RotationMatrix.inverse(dcm), dim=(3, 3))
            ```
        """
        return RotationMatrix.transpose(rotation_matrix)

    @staticmethod
    def multiply(rotation_matrix1: Signal, rotation_matrix2: Signal) -> Signal:
        """计算旋转矩阵乘积。

        Args:
            rotation_matrix1: 左乘旋转矩阵 (3, 3)。
            rotation_matrix2: 右乘旋转矩阵 (3, 3)。

        Returns:
            乘积旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def Compose():
                dcm1 = fr.input("dcm1", (3, 3))
                dcm2 = fr.input("dcm2", (3, 3))
                fr.output("dcm12", RotationMatrix.multiply(dcm1, dcm2), dim=(3, 3))
            ```
        """
        return rotation_matrix1 @ rotation_matrix2

    @staticmethod
    def derivative(rotation_matrix: Signal, omega: Signal) -> Signal:
        """计算旋转矩阵运动学导数 `R_dot = R * skew(omega)`。

        Args:
            rotation_matrix: 当前姿态旋转矩阵 (3, 3)。
            omega: 机体系角速度 (3,) (rad/s)。

        Returns:
            旋转矩阵导数 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def Kinematics():
                dcm = fr.input("dcm", (3, 3))
                omega = fr.input("omega", (3,), unit="rad/s")
                fr.output("dcm_dot", RotationMatrix.derivative(dcm, omega), dim=(3, 3))
            ```
        """
        skew_omega: Signal = fr.math.matrix(
            [
                [0.0, -omega[2], omega[1]],
                [omega[2], 0.0, -omega[0]],
                [-omega[1], omega[0], 0.0],
            ]
        )
        return rotation_matrix @ skew_omega

    @staticmethod
    def rotate_vector(rotation_matrix: Signal, vector: Signal) -> Signal:
        """用机体系到 NED 的旋转矩阵旋转向量。

        Args:
            rotation_matrix: 机体系到 NED 的旋转矩阵 (3, 3)。
            vector: 机体系中的向量 (3,)。

        Returns:
            NED 系中的向量 (3,)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def RotateVector():
                dcm = fr.input("dcm", (3, 3))
                vec = fr.input("vec", (3,))
                fr.output("rotated", RotationMatrix.rotate_vector(dcm, vec), dim=(3,))
            ```
        """
        return rotation_matrix @ vector

    @staticmethod
    def from_euler(rpy: Signal) -> Signal:
        """把 Roll-Pitch-Yaw 角 (rad) 转为机体系到 NED 的旋转矩阵。

        Args:
            rpy: Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 `[phi, theta, psi]`。

        Returns:
            机体系到 NED 的旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def BodyToNed():
                rpy = fr.input("rpy", (3,), unit="rad")
                fr.output("dcm", RotationMatrix.from_euler(rpy), dim=(3, 3))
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

    @staticmethod
    def to_euler(rotation_matrix: Signal) -> Signal:
        """把机体系到 NED 的旋转矩阵转为 Roll-Pitch-Yaw 角 (rad)。

        Args:
            rotation_matrix: 机体系到 NED 的旋转矩阵 (3, 3)。

        Returns:
            Roll-Pitch-Yaw 角 (3,) (rad)。

        Note:
            返回 RPY 主值。俯仰 ±π/2 时欧拉角表示不唯一，Jacobian 奇异；梯度类算法
            应使用四元数或旋转矩阵。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def EulerAngles():
                dcm = fr.input("dcm", (3, 3))
                fr.output("rpy", RotationMatrix.to_euler(dcm), dim=(3,), unit="rad")
            ```
        """
        flat = fr.math.reshape(rotation_matrix, (9,))
        phi = fr.math.atan2(flat[7], flat[8])
        theta = fr.math.asin(fr.math.clip(-flat[6], -1.0, 1.0))
        psi = fr.math.atan2(flat[3], flat[0])
        return fr.math.vector([phi, theta, psi])

    @staticmethod
    def from_quaternion(q: Signal) -> Signal:
        """把四元数 (scalar-first) 转为机体系到 NED 的旋转矩阵。

        Args:
            q: 输入四元数 (4, scalar-first)。

        Returns:
            机体系到 NED 的旋转矩阵 (3, 3)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import RotationMatrix

            @fr.block
            def BodyToNed():
                quat = fr.input("quat", (4,))
                fr.output("dcm", RotationMatrix.from_quaternion(quat), dim=(3, 3))
            ```
        """
        return Quaternion.to_matrix(q)

    @staticmethod
    def to_quaternion(rotation_matrix: Signal) -> Signal:
        """把机体系到 NED 的旋转矩阵转为四元数 (scalar-first)。

        Args:
            rotation_matrix: 机体系到 NED 的旋转矩阵 (3, 3)。

        Returns:
            单位四元数 (4, scalar-first)。

        Examples:
            ```python
            from fly_ruler_core import api as fr
            from fly_ruler_std.libs.rotation import Quaternion

            @fr.block
            def Attitude():
                dcm = fr.input("dcm", (3, 3))
                fr.output("quat", RotationMatrix.to_quaternion(dcm), dim=(4,))
            ```
        """
        return Quaternion.from_matrix(rotation_matrix)


__all__ = [
    "Quaternion",
    "RotationMatrix",
]
