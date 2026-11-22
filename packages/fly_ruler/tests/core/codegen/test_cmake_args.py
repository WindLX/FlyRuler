"""有序configure argv经真实编译生效，缓存与独立恢复不依赖原构建输入。"""

import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest
from fly_ruler_core import OperationContext, artifacts, compiler, runtime, targets

from ..scenarios import make_native_model, native_vectors

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="GCC/Clang compiler guard"
)


@pytest.fixture(scope="module")
def reference():
    """复用同一个准备模型和CasADi参考，不重复声明/准备。"""
    return make_native_model()


@pytest.mark.parametrize("batch", [False, True])
def test_ordered_cache_scripts_flags_and_closed_target(tmp_path, reference, batch):
    """编译宏守卫同时覆盖空格路径、typed -D、-C顺序、复用和脚本内容身份。"""
    inputs = tmp_path / "configure inputs"
    inputs.mkdir()
    guard = inputs / "guard header.h"
    guard.write_text(
        "#if IM293_VALUE != 41\n#error wrong ordered configure flags\n#endif\n"
    )
    flags = f'-DIM293_VALUE=41 -include "{guard}"'
    wrong = flags.replace("VALUE=41", "VALUE=42")
    cache = inputs / "initial cache.cmake"
    cache.write_text(
        f'set(CMAKE_C_FLAGS [=[{flags}]=] CACHE STRING "" FORCE)\n'
        'if(NOT IM293_LIST STREQUAL "one;two")\n'
        '  message(FATAL_ERROR "configure list was split")\nendif()\n'
    )
    context = OperationContext(
        store=tmp_path / "store", parallel_jobs=2, stream_output=False
    )
    # -C FORCE overwrites the earlier wrong value; the final -D reaches C++ as one argv.
    args = (
        "-G",
        "Ninja",
        "-DIM293_LIST:STRING=one;two",
        f"-DCMAKE_C_FLAGS:STRING={wrong}",
        "-C",
        str(cache),
        "-D",
        f"CMAKE_CXX_FLAGS:STRING={flags}",
    )
    build = targets.NativeBuildOptions(cmake_args=args)
    target = (
        targets.NativeBatchTarget(2, build=build)
        if batch
        else targets.NativeTarget(build=build)
    )
    native = runtime.bind(
        compiler.compile(reference.program, target=target, context=context)
    )
    vectors = native_vectors(reference)
    values = tuple(np.tile(v, (2, 1)) for v in vectors) if batch else vectors
    expected = reference.discrete_fn(0.0, *vectors)
    for actual, value in zip(native.discrete_fn(0.0, *values), expected, strict=True):
        np.testing.assert_allclose(
            actual[0] if batch else actual, np.asarray(value).ravel()
        )
    # Operation scheduling/logging do not change target identity.
    hit = compiler.compile(
        reference.program,
        target=target,
        context=OperationContext(
            store=context.store,
            parallel_jobs=1,
            build_verbose=True,
            stream_output=False,
        ),
    )
    assert hit.artifact.cache_hit and hit.artifact.key == native.artifact.key
    # A declared script edit invalidates the content identity even with unchanged math.
    cache.write_text(cache.read_text() + "# second revision\n")
    changed = compiler.compile(reference.program, target=target, context=context)
    assert (
        not changed.artifact.cache_hit and changed.artifact.key != native.artifact.key
    )
    # Last -D now overrides -C FORCE; the compiler itself rejects the wrong value.
    bad_build = targets.NativeBuildOptions(
        cmake_args=(*args, f"-DCMAKE_C_FLAGS={wrong}")
    )
    bad_target = (
        targets.NativeBatchTarget(2, build=bad_build)
        if batch
        else targets.NativeTarget(build=bad_build)
    )
    with pytest.raises(subprocess.CalledProcessError):
        compiler.compile(reference.program, target=bad_target, context=context)
    if not batch:
        saved = artifacts.save(native.target_program, output_dir=tmp_path / "delivery")
        shutil.rmtree(inputs)
        source = """import json,sys,numpy as np
from fly_ruler_core import artifacts,runtime
m=runtime.bind(artifacts.read_target(sys.argv[1]))
x,xd,u,p=[np.asarray(v) for v in json.loads(sys.argv[2])]
r=m.discrete_fn(0.0,x,xd,u,p)
print(json.dumps([np.asarray(v).tolist() for v in r]))
"""
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                source,
                str(saved),
                json.dumps([v.tolist() for v in vectors]),
            ],
            env=os.environ | {"PATH": ""},
            capture_output=True,
            text=True,
            check=True,
        )
        for actual, value in zip(json.loads(result.stdout), expected, strict=True):
            np.testing.assert_allclose(actual, np.asarray(value).ravel())


def test_toolchain_selects_actual_compilers_and_tracks_content(
    tmp_path, monkeypatch, reference
):
    """通过含空格路径的toolchain选择编译器wrapper，不能把默认cc当作实际工具链。"""
    directory = tmp_path / "compiler selection"
    directory.mkdir()
    log = directory / "executed.txt"
    wrappers = []
    for name in ("cc", "c++"):
        compiler_path = shutil.which(name)
        assert compiler_path is not None
        wrapper = directory / ("selected-" + name)
        wrapper.write_text(
            f'#!/bin/sh\necho called >> "{log}"\nexec "{compiler_path}" "$@"\n'
        )
        wrapper.chmod(0o755)
        wrappers.append(wrapper)
    toolchain = directory / "toolchain.cmake"
    toolchain.write_text(
        f'set(CMAKE_C_COMPILER "{wrappers[0]}")\n'
        f'set(CMAKE_CXX_COMPILER "{wrappers[1]}")\n'
    )
    monkeypatch.chdir(tmp_path)
    # Explicit toolchain selection takes precedence over the unused environment default.
    monkeypatch.setenv(
        "CMAKE_TOOLCHAIN_FILE", str(tmp_path / "missing-environment.cmake")
    )
    build = targets.NativeBuildOptions(
        cmake_args=("--toolchain", str(toolchain.relative_to(tmp_path)))
    )
    context = OperationContext(
        store=tmp_path / "store", parallel_jobs=2, stream_output=False
    )
    first = compiler.compile(
        reference.program, target=targets.NativeTarget(build=build), context=context
    )
    assert log.read_text().count("called") > 2
    native = runtime.bind(first)
    values = native_vectors(reference)
    np.testing.assert_allclose(
        native.discrete_fn(0.0, *values).y,
        np.asarray(reference.discrete_fn(0.0, *values).y).ravel(),
    )
    effective = artifacts.open(first.path).describe().target.toolchain["effective"]
    assert effective["CMAKE_C_COMPILER"] == str(wrappers[0])
    assert effective["CMAKE_CXX_COMPILER"] == str(wrappers[1])
    toolchain.write_text(toolchain.read_text() + "# new toolchain revision\n")
    second = compiler.compile(
        reference.program, target=targets.NativeTarget(build=build), context=context
    )
    assert first.artifact.key != second.artifact.key and not second.artifact.cache_hit


def test_unknown_cmake_option_fails_without_target(tmp_path, reference):
    """普通未知选项交由CMake报错，不发布错误的执行目标。"""
    with pytest.raises(subprocess.CalledProcessError):
        compiler.compile(
            reference.program,
            target=targets.NativeTarget(
                build=targets.NativeBuildOptions(cmake_args=("--no-such-im293-option",))
            ),
            context=OperationContext(store=tmp_path),
        )
    assert not list(tmp_path.rglob("manifest.json"))
