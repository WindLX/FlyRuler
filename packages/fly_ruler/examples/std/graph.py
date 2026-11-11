"""直接查看编译模型拓扑，不依赖落盘缓存。

运行：``uv run python packages/fly_ruler/examples/std/graph.py``。
可选 ``--serve``，或 ``--save 目录`` / ``--artifact 产物路径``。
默认以后台服务读回真实 HTTP 拓扑并退出；--serve 打开浏览器并阻塞查看，Ctrl+C关闭。
--save 保存后从磁盘查看，--artifact 查看已有产物且不重新编译。
预期：默认打印模型名 GraphExample 和实际服务 URL，不创建模型产物。
"""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen

from fly_ruler_core import api as fr
from fly_ruler_core import artifacts
from fly_ruler_core import compiler as compilation
from fly_ruler_std.runtime import graph


@fr.block
def Plant() -> None:
    """用一阶积分器展示输入、状态与输出端口。"""
    command = fr.input("command", (1,), unit="m/s")
    position = fr.state("position", (1,), unit="m")
    fr.dynamics({position: command})
    fr.output("position_out", position, unit="m")


@fr.system
def Example() -> None:
    """通过系统输入驱动积分器，并导出位置。"""
    command = fr.input("command", (1,), unit="m/s")
    plant = Plant("plant")
    command >> plant.command
    fr.export(position=plant.position_out)


def main() -> None:
    """准备模型拓扑，按需阻塞查看或执行一次后台读取。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    source_options = parser.add_mutually_exclusive_group()
    source_options.add_argument("--save", type=Path, help="保存模型后查看磁盘产物")
    source_options.add_argument(
        "--artifact", type=Path, help="查看已有产物，不重新编译"
    )
    args = parser.parse_args()
    if args.artifact is None:
        # 拓扑只需要模型程序，不生成数值后端或加载运行时。
        program = compilation.prepare(Example.build("GraphExample"))
        source = artifacts.save(program, output_dir=args.save) if args.save else program
    else:
        source = args.artifact
    if args.serve:
        graph.serve(source)
    else:
        # 上下文退出等待HTTP服务关闭，避免脚本遗留后台监听。
        with graph.start(source, open_browser=False) as server:
            with urlopen(server.url + "/api/system", timeout=5) as response:
                data = json.load(response)
            print(data["name"], server.url)


if __name__ == "__main__":
    main()
