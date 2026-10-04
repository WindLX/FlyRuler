"""导出 F-16 拓扑、生成源码和向量布局。

在 models/fr_f16 下运行：

    just example-inspect

脚本用 CasADi 目标编译默认 F-16，产物写到仓内的 build/flyruler/，然后打印
拓扑、生成源码与布局文件的路径、缓存命中的状态，以及 x、xdot、xd、u、p、y
各向量的长度。最后逐条列出 x、u、y 的完整路径，便于对照模型的公开接口。

预期结果：出现 artifact/topology/source/layout 四个路径与一段 sizes，
接着是三组 paths；重复运行时会看到 cache: hit。
"""

from pathlib import Path

import fly_ruler_core as fr

from fr_f16 import F16Config, F16System


def main() -> None:
    # 产物固定写到仓内 build/flyruler/，方便用 Graph 打开并复用缓存。
    root = Path(__file__).resolve().parent.parent
    # 用默认配置装配模型；Root 是随后所有公开路径的前缀。
    builder = F16System.build("Root", F16Config.default())
    # 这里只需要布局与产物，选 CasADi 目标即可；拓扑在各目标下一致。
    model = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.01,
            artifact_dir=root / "build" / "flyruler",
        )
    ).compile(builder, target=fr.targets.casadi)
    # 指定了 artifact_dir 后产物必定落盘，因此可以直接引用它。
    assert model.artifact is not None

    # artifact.path 是产物目录，后三行给出目录里三个关键文件。
    print(f"artifact: {model.artifact.path}")
    print(f"topology: {model.artifact.file(fr.ArtifactFile.SYSTEM_IR)}")
    print(f"source:   {model.artifact.file(fr.ArtifactFile.BACKEND_SOURCE)}")
    print(f"layout:   {model.artifact.file(fr.ArtifactFile.LAYOUT)}")
    # cache_hit 说明本次复用了已有构建结果，还是重新编译了一遍。
    print(f"cache:    {'hit' if model.artifact.cache_hit else 'miss'}")
    # 这些长度是各公开向量在扁平数组中的元素个数，可用于自检。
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
