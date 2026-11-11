"""导出 fr_quad 可恢复产物与向量布局。

主题：编译一次 CasADi 目标，保存完整产物并通过 reader 打印模型描述，
再给出各向量空间的大小与完整路径清单，便于对照文档检查模型接口。

运行：

    cd models/fr_quad && just example-inspect

预期结果：打印 artifact、description 与六个尺寸，随后按 x、u、y
分别列出完整路径。

说明：本示例生成并检查产物，不推进仿真；标称布局为 n_x=17、n_xdot=16、n_u=26、n_p=20、
n_y=103，其中 xdot 比 x 少一维是因为四元数按 SO3 切空间求导。
"""

from pathlib import Path

from fly_ruler_core import (
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)

from fr_quad import QuadSystem, load_config


def main() -> None:
    """编译 CasADi 目标并打印产物路径、向量尺寸与路径清单。"""
    # builder 只描述系统连接关系，编译阶段才把它降为后端代码与布局。
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root / "config.toml")
    builder = QuadSystem.build("Root", cfg)
    # #region 05-analysis-1
    # Store 是显式可复用缓存；保存目录是可独立恢复的交付产物。
    context = OperationContext(store=root / "build" / "store")
    program = compiler.prepare(
        builder, settings=ModelSettings(integrator="rk4", dt=0.01), context=context
    )
    target = compiler.compile(program, target=targets.casadi, context=context)
    saved = artifacts.save(target, output_dir=root / "build" / "model", overwrite=True)
    model = runtime.bind(target)
    print(f"artifact: {saved}")
    print(f"description: {artifacts.open(saved).describe()}")
    print(
        f"sizes: x={model.n_x}, xdot={model.n_xdot}, "
        f"xd={model.n_xd}, u={model.n_u}, p={model.n_p}, y={model.n_y}"
    )
    # keys 给出每个向量空间的顶层完整路径；状态、输入与输出的地址都以此为准。
    for space, paths in (("x", model.x.keys), ("u", model.u.keys), ("y", model.y.keys)):
        print(f"\n{space} paths:")
        for path in paths:
            print(f"  {path}")


# #endregion 05-analysis-1


if __name__ == "__main__":
    main()
