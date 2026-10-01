# 安装与开发环境

发行名为 `fly-ruler`，导入仍为 `fly_ruler_core` 和 `fly_ruler_std`。Linux wheel 将同时提供 `fr-graph` 与 `fr-plot`。本阶段验收源码工作区；PyPI 上传和其他平台另办。

## 从源码运行样板

需要 Linux x86_64、Python 3.12+、uv、Rust 工具链和 just。Graph/Plot 的源码构建还需要 pnpm、Node 和 Deno；最终 wheel 将携带二进制工具。

在主仓根目录执行：

```bash
just setup-jax
just test-docs-sample
```

`setup-jax` 建立根 `.venv`，安装统一包的必需依赖和 CPU JAX。CasADi 与 pybind11 已纳入普通依赖；JAX、RL、四模型和硬件 SDK 由显式入口选择。解析使用主仓唯一的 `uv.lock`。

运行教学程序并保留结果：

```bash
uv run --extra jax python docs/examples/hybrid_recording.py --output results/docs-sample
```

程序在首次使用 JAX 前配置 CPU、x64 和关闭预分配。宿主进程如果已初始化 JAX，不能假设事后修改配置可以改变已初始化的设备。

## 可选能力

```bash
uv sync --extra models --extra jax
uv sync --extra rl
```

这是不同任务的环境选择；uv sync 会按选择同步当前环境。需要同时保留模型与 RL 时，明确传入两项 extras。CUDA 12/13 使用统一包的对应 setup recipe，在有相应驱动的环境单独配置，不进入 CPU 样板验收。

默认共享环境无需初始化 proto、PX4、fly_stick、viz。硬件联调使用模型的显式联调 recipe，按需加载本地 SDK；SDK 继续拥有独立环境和 Cargo 项目。

## 构建 Graph 与 Plot

```bash
just build-tools
```

入口先构建前端，再从新建 staging 编译；旧 `bin/` 和解压缓存不会进入产物。输出在 `packages/fly_ruler/build/wheel-data/scripts/`，供 Maturin 收进 wheel。使用方法见[首个完整任务](first-task.md#用-graph-和-plot-检查产物)。

最终 wheel 的隔离 pip/uv 安装验收属于后续发行事项，不把尚未完成的验收写成安装承诺。
