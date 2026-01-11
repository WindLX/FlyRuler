from enum import Enum
from typing import Type

from fly_ruler_core.core import Symbol, MathBackend


class RotationType(Enum):
    QUATERNION = "quat"
    DCM = "dcm"
    EULER = "euler"


class Quaternion:
    """
    四元数数学工具集。
    约定: 标量在前 [w, x, y, z]。
    """

    @staticmethod
    def identity(backend: Type[MathBackend[Symbol]]) -> Symbol:
        """返回单位四元数 [1, 0, 0, 0]"""
        return backend.vector([1.0, 0.0, 0.0, 0.0])

    @staticmethod
    def normalize(backend: Type[MathBackend[Symbol]], q: Symbol) -> Symbol:
        """归一化: q / ||q||"""
        norm = backend.norm(q)
        return q / (norm + 1e-9)

    @staticmethod
    def conjugate(backend: Type[MathBackend[Symbol]], q: Symbol) -> Symbol:
        """共轭 (逆旋转): [w, -x, -y, -z]"""
        # q = [w, x, y, z]
        w = q[0]
        xyz = q[1:4]
        # 注意：这里使用 vector 构建，后端无关
        return backend.vector([w, -xyz[0], -xyz[1], -xyz[2]])

    @staticmethod
    def multiply(
        backend: Type[MathBackend[Symbol]],
        q1: Symbol,
        q2: Symbol,
    ) -> Symbol:
        """四元数乘法: q = q1 * q2"""
        w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
        w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]

        w = w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2
        x = w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2
        y = w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2
        z = w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2

        return backend.vector([w, x, y, z])

    @staticmethod
    def derivative(
        backend: Type[MathBackend[Symbol]],
        q: Symbol,
        omega: Symbol,
    ) -> Symbol:
        """四元数导数: 0.5 * q * [0, omega]"""
        omega_quat = backend.vector([0.0, omega[0], omega[1], omega[2]])
        q_dot = Quaternion.multiply(backend, q, omega_quat)
        return q_dot * 0.5

    @staticmethod
    def rotate_vector(
        backend: Type[MathBackend[Symbol]],
        q_ab: Symbol,
        v_a: Symbol,
    ) -> Symbol:
        """
        使用四元数旋转向量。

        定义:
            如果 q_ab 表示从坐标系 A 到 B 的旋转 (Frame Transform)，
            并且 v_a 是 A 系下的向量，
            则返回 v_b (B 系下的向量)。

            公式: v_b = q_ab* * v_a * q_ab (被动旋转/坐标变换)
            或者是: v_b = rotate(conj(q_ab), v_a)

        注意:
            航空航天通常定义 q_bn 为 Body 到 NED 的旋转。
            若输入 q_bn, v_b (机体轴向量)，求 v_n (NED轴向量):
            v_n = q_bn * v_b * q_bn* (取决于四元数乘法定义的顺序)

            这里我们使用标准数学定义:
            v_rotated = q * v * q_inv
            这通常对应 "Active Rotation" (把向量转个角度)。

            为了物理意义清晰，建议使用 coordinates.py 里的封装，
            这里只提供 "应用 q 到 v" 的数学原语。
        """
        # 提取向量部分
        u = q_ab[1:4]
        s = q_ab[0]

        # Rodrigues' rotation formula 变体
        # v_new = v + 2*s*cross(u, v) + 2*cross(u, cross(u, v))
        uv = backend.cross(u, v_a)
        uuv = backend.cross(u, uv)

        return v_a + (uv * s + uuv) * 2.0

    @staticmethod
    def from_euler(backend: Type[MathBackend[Symbol]], rpy: Symbol) -> Symbol:
        """Euler (Z-Y-X) -> Quaternion"""
        phi, theta, psi = rpy[0], rpy[1], rpy[2]

        c_p = backend.cos(phi * 0.5)
        s_p = backend.sin(phi * 0.5)
        c_t = backend.cos(theta * 0.5)
        s_t = backend.sin(theta * 0.5)
        c_ps = backend.cos(psi * 0.5)
        s_ps = backend.sin(psi * 0.5)

        q0 = c_p * c_t * c_ps + s_p * s_t * s_ps
        q1 = s_p * c_t * c_ps - c_p * s_t * s_ps
        q2 = c_p * s_t * c_ps + s_p * c_t * s_ps
        q3 = c_p * c_t * s_ps - s_p * s_t * c_ps

        return backend.vector([q0, q1, q2, q3])

    @staticmethod
    def to_euler(backend: Type[MathBackend[Symbol]], q: Symbol) -> Symbol:
        """Quaternion -> Euler [roll, pitch, yaw]"""
        q0, q1, q2, q3 = q[0], q[1], q[2], q[3]

        sin_phi = 2.0 * (q0 * q1 + q2 * q3)
        cos_phi = 1.0 - 2.0 * (q1**2 + q2**2)
        phi = backend.atan2(sin_phi, cos_phi)

        sin_theta = 2.0 * (q0 * q2 - q3 * q1)
        theta = backend.asin(backend.clip(sin_theta, -1.0, 1.0))

        sin_psi = 2.0 * (q0 * q3 + q1 * q2)
        cos_psi = 1.0 - 2.0 * (q2**2 + q3**2)
        psi = backend.atan2(sin_psi, cos_psi)

        return backend.vector([phi, theta, psi])

    @staticmethod
    def to_dcm(backend: Type[MathBackend[Symbol]], q: Symbol) -> Symbol:
        """
        Quaternion -> Direction Cosine Matrix (DCM).

        Transformation Direction: A -> B (C_a_b)
        Relation: v_b = DCM @ v_a

        Args:
            q: Unit quaternion [w, x, y, z] (scalar first)
        """
        q0, q1, q2, q3 = q[0], q[1], q[2], q[3]

        # 预计算乘积，利用 CSE (Common Subexpression Elimination)
        # CasADi/JAX 会自动优化，但写出来更清晰
        q0q1 = q0 * q1
        q0q2 = q0 * q2
        q0q3 = q0 * q3
        q1q2 = q1 * q2
        q1q3 = q1 * q3
        q2q3 = q2 * q3

        # 使用 1 - 2(...) 形式，通常计算量略少
        # 前提: q 必须近似归一化 (FlyRuler 保证了这一点)
        dcm00 = 1.0 - 2.0 * (q2**2 + q3**2)
        dcm01 = 2.0 * (q1q2 - q0q3)
        dcm02 = 2.0 * (q1q3 + q0q2)

        dcm10 = 2.0 * (q1q2 + q0q3)
        dcm11 = 1.0 - 2.0 * (q1**2 + q3**2)
        dcm12 = 2.0 * (q2q3 - q0q1)

        dcm20 = 2.0 * (q1q3 - q0q2)
        dcm21 = 2.0 * (q2q3 + q0q1)
        dcm22 = 1.0 - 2.0 * (q1**2 + q2**2)

        return backend.matrix(
            [
                [dcm00, dcm01, dcm02],
                [dcm10, dcm11, dcm12],
                [dcm20, dcm21, dcm22],
            ]
        )
