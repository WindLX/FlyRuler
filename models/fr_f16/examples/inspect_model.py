"""导出 F-16 拓扑、生成源码和向量布局。

在 models/fr_f16 下运行：

    just example-inspect

脚本用 CasADi 目标编译默认 F-16，以 build/store/ 作为显式编译缓存，
并把可独立恢复的完整产物保存到 build/model/。随后打印产物路径、reader 描述，
以及 x、xdot、xd、u、p、y 各向量的长度，最后列出 x、u、y 的完整路径。

预期结果：出现 artifact、description 与 sizes，接着是三组 paths。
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

from fr_f16 import F16Config, F16System


def main() -> None:
    # 缓存与交付产物使用各自独立的目录。
    root = Path(__file__).resolve().parent.parent
    # 用默认配置装配模型；Root 是随后所有公开路径的前缀。
    builder = F16System.build("Root", F16Config.default())
    # 这里只需要布局与产物，选 CasADi 目标即可；拓扑在各目标下一致。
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
    # 连续状态、输入与输出各自带一组完整路径，路径与向量位置一一对应。
    for space, paths in (("x", model.x.keys), ("u", model.u.keys), ("y", model.y.keys)):
        print(f"\n{space} paths:")
        for path in paths:
            print(f"  {path}")


if __name__ == "__main__":
    main()
