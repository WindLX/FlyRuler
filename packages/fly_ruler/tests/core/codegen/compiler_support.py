"""用实际 CMake 工具链编译测试源码，数值测试不再拼接 GNU 专属命令。"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import casadi as ca


@dataclass(frozen=True)
class CBuild:
    library: Path
    executable: Path | None


def compile_c(
    directory: Path,
    sources: Sequence[Path],
    *,
    name: str,
    consumer: Path | None = None,
    openmp: bool = False,
) -> CBuild:
    """保留 Release 优化；可同时构建链接同一库的 C++ ABI 消费者。"""
    project = directory / (name + "_project")
    build = project / "build"
    project.mkdir()
    include = Path(ca.__file__).parent / "include"
    lines = [
        "cmake_minimum_required(VERSION 3.20)",
        f"project({name} LANGUAGES C CXX)",
        "set(CMAKE_CXX_STANDARD 17)",
        f"add_library({name} SHARED",
        *(f'  "{path.as_posix()}"' for path in sources),
        ")",
        f'target_include_directories({name} PRIVATE "{include.as_posix()}")',
        f"set_target_properties({name} PROPERTIES WINDOWS_EXPORT_ALL_SYMBOLS ON)",
        "if(UNIX)",
        f"  target_link_libraries({name} PUBLIC m)",
        "endif()",
    ]
    if openmp:
        lines.extend(
            [
                "find_package(OpenMP REQUIRED COMPONENTS CXX)",
                f"target_link_libraries({name} PRIVATE OpenMP::OpenMP_CXX)",
            ]
        )
    executable_name = name + "_consumer"
    if consumer is not None:
        lines.extend(
            [
                f'add_executable({executable_name} "{consumer.as_posix()}")',
                (
                    f"target_include_directories({executable_name} PRIVATE "
                    f'"{include.as_posix()}")'
                ),
                f"target_link_libraries({executable_name} PRIVATE {name})",
            ]
        )
    (project / "CMakeLists.txt").write_text("\n".join(lines) + "\n")
    subprocess.run(
        ["cmake", "-S", str(project), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build), "--config", "Release", "--parallel", "2"],
        check=True,
        capture_output=True,
        text=True,
    )
    libraries = [
        path
        for path in build.rglob("*" + name + ".*")
        if path.suffix in (".so", ".dll", ".dylib")
    ]
    assert len(libraries) == 1, libraries
    executable = None
    if consumer is not None:
        executable = next(
            build.rglob(executable_name + (".exe" if os.name == "nt" else ""))
        )
    return CBuild(libraries[0], executable)
