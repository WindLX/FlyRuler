"""显式绘图对象、曲线快照与可复用呈现配置。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fly_ruler_std.runtime.record import Loader, Recorder

_PALETTE = ("#2563eb", "#e87924", "#059669", "#a855f7", "#dc4268", "#0891b2")


class CurveStyle(BaseModel):
    """曲线显示属性；独立于数据和面板归属。"""

    model_config = ConfigDict(extra="forbid", frozen=True)
    """Pydantic配置：拒绝未知字段并禁止属性重绑定。"""
    label: str = ""
    """显示标签，不用作曲线身份。"""
    color: str = "#2563eb"
    """实际显示颜色。"""
    width: float = Field(default=2, gt=0, le=20)
    """线宽，单位为像素。"""
    line: Literal["solid", "dashed", "dotted"] = "solid"
    """折线样式：solid、dashed或dotted。"""
    marker: bool = False
    """是否显示样本标记。"""
    step: Literal["start", "middle", "end"] | None = None
    """阶梯位置；None使用普通折线。"""
    visible: bool = True
    """曲线是否可见。"""
    axis: Literal["left", "right"] = "left"
    """曲线使用左侧或右侧纵轴。"""


class PanelConfig(BaseModel):
    """面板布局、坐标轴及包含曲线的有序标识。"""

    model_config = ConfigDict(extra="forbid", frozen=True)
    """Pydantic配置：拒绝未知字段并禁止属性重绑定。"""
    id: str = Field(min_length=1)
    """视图内唯一面板标识。"""
    curves: list[str] = Field(default_factory=list)
    """按稳定曲线标识索引的样式，或面板内有序曲线标识。"""
    title: str = ""
    """面板标题。"""
    x_label: str = ""
    """横轴名称及单位。"""
    y_label: str = ""
    """左纵轴名称及单位。"""
    right_label: str = ""
    """右纵轴名称及单位。"""
    x_link: str | None = None
    """横轴联动组，None表示独立。"""
    legend: bool = True
    """是否显示图例。"""
    height: int = Field(default=340, ge=220, le=1200)
    """面板高度，单位为像素。"""
    x_min: float | None = Field(default=None, allow_inf_nan=False)
    """可选横轴下界；对数刻度时必须大于零。"""
    x_max: float | None = Field(default=None, allow_inf_nan=False)
    """可选横轴上界；对数刻度时必须大于零。"""
    y_min: float | None = Field(default=None, allow_inf_nan=False)
    """可选左纵轴下界。"""
    y_max: float | None = Field(default=None, allow_inf_nan=False)
    """可选左纵轴上界。"""
    right_min: float | None = Field(default=None, allow_inf_nan=False)
    """可选右纵轴下界。"""
    right_max: float | None = Field(default=None, allow_inf_nan=False)
    """可选右纵轴上界。"""
    x_scale: Literal["linear", "log"] = "linear"
    """横轴线性或对数刻度。"""
    y_scale: Literal["linear", "log"] = "linear"
    """左纵轴线性或对数刻度。"""

    @model_validator(mode="after")
    def _validate_ranges(self) -> PanelConfig:
        """显式范围必须严格递增。"""
        for low, high in (
            (self.x_min, self.x_max),
            (self.y_min, self.y_max),
            (self.right_min, self.right_max),
        ):
            if low is not None and high is not None and low >= high:
                raise ValueError("Axis minimum must be below maximum")
        if self.x_scale == "log" and any(
            limit is not None and limit <= 0 for limit in (self.x_min, self.x_max)
        ):
            raise ValueError("Logarithmic x-axis limits must be positive")
        return self


class Presentation(BaseModel):
    """不含数据的最终呈现；可导出为Python对象后应用到新的数组。"""

    model_config = ConfigDict(extra="forbid", frozen=True)
    """Pydantic配置：拒绝未知字段并禁止属性重绑定。"""
    panels: list[PanelConfig] = Field(default_factory=list)
    """按显示顺序排列的面板配置。"""
    curves: dict[str, CurveStyle] = Field(default_factory=dict)
    """按稳定曲线标识索引的样式，或面板内有序曲线标识。"""
    columns: int = Field(default=2, ge=1, le=4)
    """网格列数，范围为1至4。"""

    @model_validator(mode="after")
    def _validate_identities(self) -> Presentation:
        """面板和曲线归属必须唯一。"""
        ids = [panel.id for panel in self.panels]
        assigned = [key for panel in self.panels for key in panel.curves]
        if len(ids) != len(set(ids)) or len(assigned) != len(set(assigned)):
            raise ValueError("Duplicate panel id or curve assignment")
        return self

    def python(self) -> str:
        """导出可读Python构造代码，不包含数据或分析脚本。

        Returns:
            可保存并导入的Python源码，定义presentation变量。
        """
        panels = ",\n        ".join(
            f"plot.PanelConfig(**{panel.model_dump()!r})" for panel in self.panels
        )
        curves = ",\n        ".join(
            f"{key!r}: plot.CurveStyle(**{style.model_dump()!r})"
            for key, style in self.curves.items()
        )
        return (
            "from fly_ruler_std.runtime import plot\n\n"
            "presentation = plot.Presentation(\n"
            f"    columns={self.columns!r},\n    panels=[\n        {panels}\n    ],\n"
            f"    curves={{\n        {curves}\n    }},\n)\n"
        )


@dataclass(frozen=True)
class CurveData:
    """只读float64数组；调用者后续修改输入不影响已登记数据。"""

    x: NDArray[np.float64]
    y: NDArray[np.float64]


class View:
    """使用具名面板构建绘图；没有隐式当前图或坐标轴。

    Args:
        columns: 网格列数，1至4。
    """

    def __init__(self, *, columns: int = 2) -> None:
        """设置网格列数并初始化空视图。

        Args:
            columns: 网格列数，1至4。
        """
        self._presentation = Presentation(columns=columns)
        self._data: dict[str, CurveData] = {}
        self._colors: dict[str, str] = {}

    def panel(
        self,
        id: str,
        *,
        title: str = "",
        x_label: str = "",
        y_label: str = "",
        x_link: str | None = None,
    ) -> Panel:
        """新增具名面板；重复标识报错。

        Args:
            id: 唯一面板标识。
            title: 显示标题。
            x_label: 横轴名称及单位。
            y_label: 左纵轴名称及单位。
            x_link: 可选横轴联动组，同组须使用相同单位。

        Returns:
            可登记曲线的面板句柄。

        Raises:
            ValueError: 面板标识重复或配置无效。
        """
        if any(panel.id == id for panel in self._presentation.panels):
            raise ValueError(f"Duplicate panel: {id}")
        config = PanelConfig(
            id=id, title=title, x_label=x_label, y_label=y_label, x_link=x_link
        )
        self._presentation = Presentation(
            columns=self._presentation.columns,
            panels=[*self._presentation.panels, config],
            curves=self._presentation.curves,
        )
        return Panel(self, id)

    @property
    def presentation(self) -> Presentation:
        """返回独立呈现副本，修改副本不改变View。"""
        return self._presentation.model_copy(deep=True)

    def apply(self, presentation: Presentation) -> None:
        """原子应用呈现；缺失曲线失败，新曲线保持原位置与样式。

        Args:
            presentation: 不含数据的目标呈现配置。

        Raises:
            ValueError: 引用曲线缺失或面板/曲线归属重复；原视图不变。
        """
        candidate = Presentation.model_validate(presentation.model_dump())
        assigned = {key for panel in candidate.panels for key in panel.curves}
        referenced = assigned | set(candidate.curves)
        missing = referenced - self._data.keys()
        if missing:
            raise ValueError(f"Missing curves: {sorted(missing)}")
        panels = list(candidate.panels)
        mentioned = referenced
        for old in self._presentation.panels:
            remaining = [key for key in old.curves if key not in assigned]
            if not remaining:
                continue
            match = next(
                (i for i, panel in enumerate(panels) if panel.id == old.id), None
            )
            if match is None:
                panels.append(old.model_copy(update={"curves": remaining}))
            else:
                panels[match] = panels[match].model_copy(
                    update={"curves": [*panels[match].curves, *remaining]}
                )
        styles = {**self._presentation.curves, **candidate.curves}
        # Every supplied curve keeps one owner, including unmentioned new curves.
        if mentioned - styles.keys():
            raise ValueError("Missing curve style")
        self._presentation = Presentation(
            columns=candidate.columns, panels=panels, curves=styles
        )

    def snapshot(self) -> tuple[Presentation, dict[str, CurveData]]:
        """返回独立呈现和只读数组映射，用于固定服务快照。

        Returns:
            独立呈现及按稳定标识索引的只读曲线数组。
        """
        return self.presentation, dict(self._data)


class Panel:
    """View内的具名面板句柄，通过View.panel创建。

    Args:
        view: 所属视图。
        id: 视图内唯一面板标识。
    """

    def __init__(self, view: View, id: str) -> None:
        """绑定所属View与面板标识；通常通过View.panel创建。

        Args:
            view: 所属视图。
            id: 面板唯一标识。
        """
        self._view = view
        self.id = id
        """视图内唯一的面板标识。"""

    def line(
        self,
        id: str,
        *,
        x: ArrayLike,
        y: ArrayLike,
        label: str = "",
        color_group: str | None = None,
        color: str | None = None,
        width: float = 2,
        line: Literal["solid", "dashed", "dotted"] = "solid",
        marker: bool = False,
        step: Literal["start", "middle", "end"] | None = None,
    ) -> None:
        """登记等长一维XY快照，不排序、不插值；NaN/Inf表示断点。

        Args:
            id: 全View唯一的稳定曲线标识。
            x: 横轴一维数值数组或序列。
            y: 等长纵轴数值数组或序列。
            label: 图例与列表显示标签，默认使用id。
            color_group: 可选默认同色分组，不强制后续联动改色。
            color: 显式颜色，覆盖分组默认值。
            width: 线宽，单位为像素。
            line: 实线、虚线或点线。
            marker: 是否显示样本标记。
            step: 阶梯连接位置，None表示普通折线。

        Raises:
            ValueError: 所属面板已移除、空或重复标识、数组维度/长度不匹配、样式无效。
        """
        if not any(panel.id == self.id for panel in self._view._presentation.panels):
            raise ValueError(f"Unknown panel: {self.id}")
        if not id or id in self._view._data:
            raise ValueError(f"Empty or duplicate curve id: {id}")
        xx = np.array(x, dtype=np.float64, copy=True)
        yy = np.array(y, dtype=np.float64, copy=True)
        if xx.ndim != 1 or yy.ndim != 1 or xx.shape != yy.shape:
            raise ValueError("x/y must be equal-length one-dimensional arrays")
        xx.flags.writeable = False
        yy.flags.writeable = False
        key = color_group if color_group is not None else id
        palette_color = self._view._colors.get(
            key, _PALETTE[len(self._view._colors) % len(_PALETTE)]
        )
        style = CurveStyle(
            label=label or id,
            color=color or palette_color,
            width=width,
            line=line,
            marker=marker,
            step=step,
        )
        old = self._view._presentation
        panels = [
            panel.model_copy(update={"curves": [*panel.curves, id]})
            if panel.id == self.id
            else panel
            for panel in old.panels
        ]
        presentation = Presentation(
            columns=old.columns, panels=panels, curves={**old.curves, id: style}
        )
        self._view._colors[key] = palette_color
        self._view._data[id] = CurveData(xx, yy)
        self._view._presentation = presentation

    def record_line(
        self,
        id: str,
        *,
        source: Loader | Recorder,
        y: str,
        batch: int | None = None,
        x: str = "time",
        label: str = "",
        color_group: str | None = None,
    ) -> None:
        """按完整记录列画线；多batch必须显式选择，内存Recorder无需落盘。

        Args:
            id: 全View唯一曲线标识。
            source: Loader或内存Recorder。
            y: 完整纵轴列名，向量分量显式选择。
            batch: 轨迹编号；仅单batch记录可省略。
            x: 完整横轴列名，默认time。
            label: 显示标签。
            color_group: 默认同色分组。

        Raises:
            ValueError: batch缺失、不存在或曲线输入无效。
            polars.exceptions.ColumnNotFoundError: 指定记录列不存在。
        """
        frame = source.get_dataframe()
        batches: Sequence[int] = frame["batch"].unique().to_list()
        if batch is None:
            if len(batches) != 1:
                raise ValueError("Specify batch for multi-batch or empty records")
            batch = batches[0]
        if batch not in batches:
            raise ValueError(f"Unknown batch: {batch}")
        frame = source.get_dataframe(batch)
        self.line(
            id,
            x=frame[x].to_numpy(),
            y=frame[y].to_numpy(),
            label=label,
            color_group=color_group,
        )
