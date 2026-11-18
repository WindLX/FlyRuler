"""外部给定大气风的坐标系转换。"""

import fly_ruler_core as fr

__all__ = ["ExternalWind"]


@fr.block
def ExternalWind() -> None:
    """用 body 到 NED 的 DCM 转置把 NED 风速转换到 FRD。

    Note:
        输入端口 `wind_ned` 是空气质量点相对 NED 系的速度（m/s），`dcm` 为
        body 到 NED 的方向余弦矩阵。输出端口 `wind_body` 为 FRD 机体轴下的风速
        （m/s）；系统随后用 `vel_body - wind_body` 得到相对气流速度。
    """

    wind_ned = fr.input(
        "wind_ned", (3,), unit="m/s", description="Wind velocity in NED"
    )
    dcm = fr.input("dcm", (3, 3), description="Body-to-NED direction cosine matrix")
    fr.output(
        "wind_body",
        dcm.T @ wind_ned,
        dim=(3,),
        unit="m/s",
        description="Wind velocity in FRD body axes",
    )
