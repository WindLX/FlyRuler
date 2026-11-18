"""查看布局并默认打开 Graph；--no-graph 供自动化，--output 保留模型。

运行 `just example-inspect`；Ctrl+C 关闭后才清理临时产物。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
from fly_ruler_std.runtime import graph

from fr_quad import QuadRotorConfig, QuadSystem


def run(output: Path, *, show_graph: bool, port: int, open_browser: bool) -> None:
    """准备并保存模型，通过路径查看 Graph，不绑定运行实例。"""
    # #region 05-analysis-1
    program = fr.compiler.prepare(
        QuadSystem.build("Root", QuadRotorConfig()),
        settings=fr.ModelSettings(dt=0.01, integrator="rk4"),
    )
    saved = fr.artifacts.save(program, output_dir=output / "model")
    print(f"model: {program.name}\nsettings: {program.settings}\nartifact: {saved}")
    for name, space in program.layout.spaces.items():
        print(f"{name}: {space.total_size}")
        for info in space.infos:
            print(f"  {info.path} {info.dim} {info.unit}")
    # #endregion 05-analysis-1
    if show_graph:
        with graph.start(saved, port=port, open_browser=open_browser) as server:
            print(f"Graph: {server.url}", flush=True)
            server.wait()


def main() -> None:
    """显式输出目录不覆盖；Graph服务的生命周期包含在临时目录之内。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--no-graph", action="store_true")
    parser.add_argument("--port", type=int, default=18001)
    parser.add_argument("--no-open-browser", action="store_true")
    args = parser.parse_args()
    if args.output is not None:
        run(
            args.output,
            show_graph=not args.no_graph,
            port=args.port,
            open_browser=not args.no_open_browser,
        )
    else:
        with TemporaryDirectory(prefix="aircraft-inspect-") as directory:
            run(
                Path(directory),
                show_graph=not args.no_graph,
                port=args.port,
                open_browser=not args.no_open_browser,
            )


if __name__ == "__main__":
    main()
