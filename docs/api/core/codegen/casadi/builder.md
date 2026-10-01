# fly_ruler_core.codegen.casadi.builder

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

配置并构建生成的 native Python 扩展。

artifact 加锁、缓存策略、manifest 与失败保留刻意留在 `fly_ruler_core.artifact_store`；本模块只负责 CMake 进程边界，并返回构建出的共享库。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`native_toolchain_info`](#native_toolchain_info) | 函数 | 本页     |
| [`build_native_module`](#build_native_module)     | 函数 | 本页     |

## 定义

<a id="native_toolchain_info"></a>

### `native_toolchain_info`

```python
def native_toolchain_info() -> dict[str, str]
```

描述 native artifact 使用的 CMake 与 C++ 工具链。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, str]</code> | 含 <code>"cmake"</code> 与 <code>"cxx"</code> 两项的映射。每项是工具链可执行文件的绝对 |
| <code>dict[str, str]</code> | 路径加首行版本信息；未找到对应工具时取值为 <code>"missing"</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/builder.py:22`

<a id="build_native_module"></a>

### `build_native_module`

```python
def build_native_module(source_dir: Path, build_dir: Path, config: NativeCodegenSpec, *, configure_log: Path | None = None, build_log: Path | None = None, reporter: _CompilationReporter | None = None) -> Path
```

配置并构建 native 扩展模块。

支持 Linux、macOS 与 Windows（MSVC / MinGW）。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source_dir</code> | <code>Path</code> | <code>—</code> | 含 <code>CMakeLists.txt</code> 与生成源码的目录。 |
| <code>build_dir</code> | <code>Path</code> | <code>—</code> | CMake 构建目录，不存在时创建。 |
| <code>config</code> | <code>NativeCodegenSpec</code> | <code>—</code> | native 构建配置，提供构建类型、详细程度与颜色选项。 |
| <code>configure_log</code> | <code>Path \| None</code> | <code>None</code> | configure 阶段的日志路径，默认 <code>None</code> 表示写入 <code>source_dir/configure.log</code>。 |
| <code>build_log</code> | <code>Path \| None</code> | <code>None</code> | build 阶段的日志路径，默认 <code>None</code> 表示写入 <code>source_dir/build.log</code>。 |
| <code>reporter</code> | <code>_CompilationReporter \| None</code> | <code>None</code> | 编译报告器，默认 <code>None</code> 表示按 <code>config</code> 新建一个。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Path</code> | 编译出的共享库路径（<code>.so</code> / <code>.pyd</code> / <code>.dll</code>）。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | PATH 上找不到 cmake，或构建结束后找不到扩展模块。 |
| <code>subprocess.CalledProcessError</code> | CMake 的 configure 或 build 阶段返回非零。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/builder.py:51`
