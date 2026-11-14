"""规范native configure输入并由CMake识别实际工具链，供身份与执行共用。"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from fly_ruler_core.targets import NativeBuildOptions

# 这些是加载扩展及交付文件所必需的控制项；普通configure选项不设白名单。
_OWNED_VARIABLES = frozenset(
    {
        "CMAKE_BUILD_TYPE",
        "CMAKE_HOME_DIRECTORY",
        "CMAKE_SOURCE_DIR",
        "CMAKE_BINARY_DIR",
        "CMAKE_CACHEFILE_DIR",
        "PROJECT_SOURCE_DIR",
        "PROJECT_BINARY_DIR",
        "Python_EXECUTABLE",
        "Python3_EXECUTABLE",
        "PYTHON_EXECUTABLE",
    }
)
_ENVIRONMENT_INPUTS = (
    "PATH",
    "CC",
    "CXX",
    "CFLAGS",
    "CXXFLAGS",
    "CPPFLAGS",
    "LDFLAGS",
    "CMAKE_GENERATOR",
    "CMAKE_GENERATOR_PLATFORM",
    "CMAKE_GENERATOR_TOOLSET",
    "CMAKE_GENERATOR_INSTANCE",
    "CMAKE_TOOLCHAIN_FILE",
    "CMAKE_C_COMPILER_LAUNCHER",
    "CMAKE_CXX_COMPILER_LAUNCHER",
    "CMAKE_PREFIX_PATH",
    "INCLUDE",
    "LIB",
    "LIBPATH",
    "SDKROOT",
)
_FACTS = (
    "CMAKE_C_COMPILER",
    "CMAKE_C_COMPILER_ID",
    "CMAKE_C_COMPILER_VERSION",
    "CMAKE_CXX_COMPILER",
    "CMAKE_CXX_COMPILER_ID",
    "CMAKE_CXX_COMPILER_VERSION",
    "CMAKE_GENERATOR",
    "CMAKE_GENERATOR_PLATFORM",
    "CMAKE_GENERATOR_TOOLSET",
    "CMAKE_GENERATOR_INSTANCE",
    "CMAKE_TOOLCHAIN_FILE",
    "CMAKE_BUILD_TYPE",
    "CMAKE_C_FLAGS",
    "CMAKE_CXX_FLAGS",
)


@dataclass(frozen=True)
class _NativeConfiguration:
    """一次操作固定的argv、进程环境与实际工具链事实，不恢复为目标请求。"""

    cmake: str
    args: tuple[str, ...]
    owned_args: tuple[str, ...]
    cwd: Path
    environment: dict[str, str]
    metadata: dict[str, object]
    effective: dict[str, str]

    def command(self, source: Path, build: Path) -> list[str]:
        """用同一输入配置探测工程或真实工程，库自有值在用户脚本之后注入。"""
        return [
            self.cmake,
            "-S",
            str(source),
            "-B",
            str(build),
            *self.args,
            *self.owned_args,
        ]


def _owned_variable(name: str) -> bool:
    """识别不能经用户argv覆盖的解释器、目录和构建类型。"""
    return (
        name in _OWNED_VARIABLES
        or re.fullmatch(
            r"CMAKE_(?:LIBRARY|RUNTIME|ARCHIVE)_OUTPUT_DIRECTORY(?:_.*)?", name
        )
        is not None
    )


def _configure_arguments(
    user: tuple[str, ...], environment: dict[str, str]
) -> tuple[tuple[str, ...], tuple[Path, ...]]:
    """解析configure语法、显式路径及Windows默认平台，保持用户顺序。"""
    args: list[str] = []
    scripts: list[Path] = []
    selectors: dict[str, str] = {}
    explicit_toolchain = False
    index = 0
    while index < len(user):
        token = user[index]
        if (
            token in {"--", "-N", "-h", "-?", "-help", "-version", "-usage"}
            or token.startswith(
                (
                    "--help",
                    "--version",
                    "--build",
                    "--install=",
                    "--open",
                    "--workflow",
                    "--find-package",
                    "--system-information",
                    "--preset",
                    "--list-presets",
                    "--project-file",
                )
            )
            or token == "--install"
            or token.startswith(("-S", "-B", "-H", "-P", "-E"))
        ):
            raise ValueError(
                f"CMake option {token!r} is not a native configure argument"
            )
        short = token[:2]
        if short in {"-D", "-C", "-G", "-A", "-T", "-U"}:
            separated = len(token) == 2
            if separated:
                index += 1
                if index == len(user) or not user[index]:
                    raise ValueError(f"CMake option {token} requires a value")
                value = user[index]
            else:
                value = token[2:]
            if short == "-D":
                declaration, equals, content = value.partition("=")
                name, _, _ = declaration.partition(":")
                if not equals or not name:
                    raise ValueError(f"CMake -D requires NAME[:TYPE]=VALUE: {value!r}")
                if _owned_variable(name):
                    raise ValueError(f"CMake variable {name!r} is managed by FlyRuler")
                if name == "CMAKE_TOOLCHAIN_FILE":
                    explicit_toolchain = True
                    path = Path(content).expanduser().resolve()
                    scripts.append(path)
                    value = f"{declaration}={path}"
                elif name in {"CMAKE_C_COMPILER", "CMAKE_CXX_COMPILER"}:
                    # 裸命令名由CMake解析；显式路径从调用方cwd解析。
                    if "/" in content or "\\" in content:
                        value = f"{declaration}={Path(content).expanduser().resolve()}"
                elif name in {
                    "CMAKE_GENERATOR",
                    "CMAKE_GENERATOR_PLATFORM",
                    "CMAKE_GENERATOR_TOOLSET",
                }:
                    selectors[name] = content
            elif short == "-C":
                path = Path(value).expanduser().resolve()
                scripts.append(path)
                value = str(path)
            elif short == "-U":
                owned_outputs = (
                    f"CMAKE_{kind}_OUTPUT_DIRECTORY{suffix}"
                    for kind in ("LIBRARY", "RUNTIME", "ARCHIVE")
                    for suffix in (
                        "",
                        "_DEBUG",
                        "_RELEASE",
                        "_RELWITHDEBINFO",
                        "_MINSIZEREL",
                    )
                )
                if any(
                    fnmatch.fnmatchcase(name, value)
                    for name in (*_OWNED_VARIABLES, *owned_outputs)
                ):
                    raise ValueError(
                        f"CMake -U {value!r} removes FlyRuler-owned variables"
                    )
            else:
                selectors[
                    {
                        "-G": "CMAKE_GENERATOR",
                        "-A": "CMAKE_GENERATOR_PLATFORM",
                        "-T": "CMAKE_GENERATOR_TOOLSET",
                    }[short]
                ] = value
            args.extend((short, value) if separated else (short + value,))
        elif token.startswith("--toolchain"):
            explicit_toolchain = True
            if token == "--toolchain":
                index += 1
                if index == len(user) or not user[index]:
                    raise ValueError("CMake --toolchain requires a path")
                path = Path(user[index]).expanduser().resolve()
                args.extend((token, str(path)))
            elif token.startswith("--toolchain="):
                path = Path(token.partition("=")[2]).expanduser().resolve()
                args.append(f"--toolchain={path}")
            else:
                raise ValueError(f"Invalid CMake toolchain option: {token}")
            scripts.append(path)
        elif not token.startswith("-"):
            raise ValueError(
                f"CMake source/build directory is managed by FlyRuler: {token!r}"
            )
        else:
            args.append(token)
            # Long options accepting a separate value; unrecognised --option=value is
            # 其余带等号的长选项原样交给CMake，不复制完整参数白名单。
            if token in {
                "--graphviz",
                "--install-prefix",
                "--log-level",
                "--trace-source",
                "--trace-redirect",
                "--trace-format",
                "--profiling-format",
                "--profiling-output",
                "--debug-find-pkg",
                "--debug-find-var",
                "--debugger-pipe",
                "--debugger-dap-log",
            }:
                index += 1
                if index == len(user):
                    raise ValueError(f"CMake option {token} requires a value")
                args.append(user[index])
        index += 1
    # CMake的嵌套try_compile也读取环境；显式参数优先时移除未使用的环境默认值。
    if explicit_toolchain:
        environment.pop("CMAKE_TOOLCHAIN_FILE", None)
    elif "CMAKE_TOOLCHAIN_FILE" in environment:
        path = Path(environment["CMAKE_TOOLCHAIN_FILE"]).expanduser().resolve()
        environment["CMAKE_TOOLCHAIN_FILE"] = str(path)
    generator = selectors.get("CMAKE_GENERATOR", environment.get("CMAKE_GENERATOR"))
    if (
        platform.system() == "Windows"
        and (generator is None or generator.startswith("Visual Studio"))
        and not selectors.get(
            "CMAKE_GENERATOR_PLATFORM", environment.get("CMAKE_GENERATOR_PLATFORM")
        )
        and struct.calcsize("P") * 8 == 64
    ):
        args.extend(("-A", "x64"))
    return tuple(args), tuple(scripts)


def _resolve_native_configuration(
    options: NativeBuildOptions, build_type: str
) -> _NativeConfiguration:
    """一次解析路径与有序参数，并运行CMake探测真实编译器选择。

    -C和toolchain可执行代码，由调用者信任；探测不解释脚本语法。
    相对显式脚本/编译器路径从调用方cwd解析，普通选项保留原有顺序。
    """
    cwd = Path.cwd().resolve()
    environment = dict(os.environ)
    cmake = shutil.which("cmake")
    if cmake is None:
        raise RuntimeError(
            "cmake is required to build native targets but was not found on PATH"
        )
    cmake = str(Path(cmake).resolve())
    args, scripts = _configure_arguments(options.cmake_args, environment)
    owned = (
        f"-DCMAKE_BUILD_TYPE={build_type}",
        f"-DPython_EXECUTABLE={sys.executable}",
    )
    # 执行前读取显式脚本，文件缺失是输入错误而不是缓存命中。
    file_inputs = [
        {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in scripts
    ]
    configuration = _NativeConfiguration(cmake, args, owned, cwd, environment, {}, {})
    version = subprocess.run(
        [cmake, "--version"],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    ).stdout.splitlines()[0]
    with TemporaryDirectory(prefix="fr-toolchain-") as temporary:
        source = Path(temporary) / "src"
        build = Path(temporary) / "build"
        source.mkdir()
        # CMake, not Python, evaluates -D/-C/toolchains and chooses the compiler.
        (source / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.20)\n"
            "project(flyruler_toolchain LANGUAGES CXX C)\n"
            + "".join(
                f'file(WRITE "${{CMAKE_BINARY_DIR}}/{name}.txt" "${{{name}}}")\n'
                for name in _FACTS
            )
        )
        result = subprocess.run(
            configuration.command(source, build),
            cwd=cwd,
            env=environment,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            error = subprocess.CalledProcessError(
                result.returncode, result.args, result.stdout, result.stderr
            )
            error.add_note(
                "FlyRuler toolchain configure failed:\n"
                f"{result.stdout}\n{result.stderr}"
            )
            raise error
        facts = {name: (build / f"{name}.txt").read_text() for name in _FACTS}
    actual_toolchain = facts["CMAKE_TOOLCHAIN_FILE"]
    if actual_toolchain and actual_toolchain not in {
        item["path"] for item in file_inputs
    }:
        path = Path(actual_toolchain).resolve()
        file_inputs.append(
            {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        )
    configuration.effective.update(facts)
    configuration.metadata.update(
        requested_args=list(options.cmake_args),
        configure_args=list(args),
        owned_args=list(owned),
        working_directory=str(cwd),
        cmake=cmake,
        cmake_version=version,
        effective=configuration.effective,
        files=file_inputs,
        environment={
            name: environment[name]
            for name in _ENVIRONMENT_INPUTS
            if name in environment
        },
    )
    return configuration


def _native_build_facts(build: Path) -> dict[str, str]:
    """读取configure完成的关键执行事实，不把源码/临时构建路径当作内容身份。"""
    values: dict[str, str] = {}
    for line in (build / "CMakeCache.txt").read_text().splitlines():
        declaration, separator, value = line.partition("=")
        name, kind, _ = declaration.partition(":")
        if (
            separator
            and kind
            and (
                name in _FACTS
                or name == "Python_EXECUTABLE"
                or re.fullmatch(r"CMAKE_C(?:XX)?_FLAGS(?:_.*)?", name)
            )
        ):
            values[name] = value
    # toolchain可以set普通变量而非CACHE；编译器事实以CMake实际生成的描述为准。
    for language in ("C", "CXX"):
        files = list(build.glob(f"CMakeFiles/*/CMake{language}Compiler.cmake"))
        if len(files) != 1:
            raise RuntimeError(
                f"Expected one generated CMake {language} compiler description"
            )
        content = files[0].read_text()
        for suffix in ("COMPILER", "COMPILER_ID", "COMPILER_VERSION"):
            name = f"CMAKE_{language}_{suffix}"
            match = re.search(
                rf'^set\({name} "((?:\\.|[^"\\])*)"\)', content, re.MULTILINE
            )
            if match is None:
                raise RuntimeError(f"CMake compiler description is missing {name}")
            values[name] = match[1].replace(r"\"", '"').replace(r"\\", "\\")
    return values


def _verify_native_configuration(
    configuration: _NativeConfiguration, cache: dict[str, str]
) -> None:
    """拒绝探测和真实工程选择不同工具链，避免把错误构建发布到缓存身份下。"""
    effective = configuration.effective
    for name in (
        "CMAKE_C_COMPILER",
        "CMAKE_CXX_COMPILER",
        "CMAKE_GENERATOR",
        "CMAKE_GENERATOR_PLATFORM",
        "CMAKE_GENERATOR_TOOLSET",
        "CMAKE_TOOLCHAIN_FILE",
    ):
        if cache.get(name, "") != effective[name]:
            raise ValueError(
                f"CMake {name} changed between toolchain probe and native project"
            )
    if cache.get("Python_EXECUTABLE") != sys.executable:
        raise ValueError("CMake Python_EXECUTABLE differs from the loading interpreter")
