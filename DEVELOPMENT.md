# FlyRuler Core - 开发指南

这是一个基于 **Rust** + **Python (PyO3/Maturin)** 的混合项目。本文档描述了开发工作流和配置说明。

## 快速开始

### 1. 初始化环境

```bash
just setup
```

这将创建虚拟环境并安装所有开发依赖。

### 2. 开发构建

```bash
just develop
```

这将编译 Rust 代码并将其安装到 Python 虚拟环境中的扩展模块。

### 3. 运行测试

```bash
# 运行所有测试（Rust + Python）
just test

# 仅运行 Rust 测试
just test-rs

# 仅运行 Python 测试
just test-py
```

### 4. 代码检查和格式化

```bash
# 检查代码质量（lint、格式、类型检查）
just check

# 自动格式化代码
just fmt

# 自动修复可修复的问题
just fix
```

## Justfile 任务详解

### 初始化和设置

| 命令               | 说明                     |
| ------------------ | ------------------------ |
| `just setup`       | 初始化虚拟环境并安装依赖 |
| `just update-deps` | 更新所有依赖             |

### 编译和安装

| 命令           | 说明                               |
| -------------- | ---------------------------------- |
| `just develop` | 开发模式构建（编译并安装扩展模块） |
| `just build`   | 仅编译 Rust 库                     |
| `just rebuild` | 完整重新编译                       |

### 测试

| 命令                       | 说明                 |
| -------------------------- | -------------------- |
| `just test`                | 运行所有测试         |
| `just test-rs`             | 运行 Rust 单元测试   |
| `just test-py`             | 运行 Python 单元测试 |
| `just test-integration`    | 运行集成测试         |
| `just test-rs-single TEST` | 运行特定 Rust 测试   |
| `just test-py-single TEST` | 运行特定 Python 测试 |
| `just test-coverage`       | 生成测试覆盖率报告   |

### 代码质量

| 命令                | 说明                                 |
| ------------------- | ------------------------------------ |
| `just check`        | 运行所有代码检查（lint、格式、类型） |
| `just check-rust`   | 仅检查 Rust 代码                     |
| `just check-python` | 仅检查 Python 代码                   |
| `just fmt`          | 格式化代码                           |
| `just fix`          | 自动修复问题                         |

### 文档

| 命令            | 说明                     |
| --------------- | ------------------------ |
| `just doc`      | 生成 Rust 文档           |
| `just doc-open` | 生成并在浏览器中打开文档 |

### 打包和发布

| 命令                | 说明                         |
| ------------------- | ---------------------------- |
| `just wheel`        | 构建 wheel 包                |
| `just wheel-all`    | 为多个 Python 版本构建 wheel |
| `just publish-test` | 发布到 TestPyPI              |
| `just publish`      | 发布到 PyPI                  |

### 清理

| 命令             | 说明                     |
| ---------------- | ------------------------ |
| `just clean`     | 清理构建产物和缓存       |
| `just clean-all` | 完整清理（包括虚拟环境） |

### 工具和实用命令

| 命令              | 说明                               |
| ----------------- | ---------------------------------- |
| `just info`       | 显示项目信息                       |
| `just repl`       | 进入 Python REPL                   |
| `just dev`        | 开发工作流（格式化 + 测试 + 检查） |
| `just pre-commit` | 预提交检查                         |

## Cargo 配置说明

### `.cargo/config.toml` 配置文件

#### 编译器优化

- **jobs**: 并行构建数量，默认为 8
- **incremental**: 启用增量编译以加快开发循环

#### Profile 配置

| Profile              | 用途          | 优化级别        |
| -------------------- | ------------- | --------------- |
| `dev`                | 开发调试      | 0（无优化）     |
| `test`               | 单元测试      | 1（轻量优化）   |
| `release`            | 生产发布      | 3（最大优化）   |
| `release-with-debug` | 发布+调试符号 | 3（含调试信息） |
| `release-optimized`  | 极致优化      | 3（LTO=fat）    |

#### 源配置

默认使用清华大学镜像加速 Rust crates 下载（面向中国用户）。可修改 `[source.tsinghua]` 部分更改为其他镜像：

- **阿里镜像**: `https://mirrors.aliyun.com/rust-crates/`
- **官方镜像**: `https://github.com/rust-lang/crates.io-index`

#### 命令别名

在 `.cargo/config.toml` 中定义了常用别名：

```bash
cargo ck      # cargo check --all-features
cargo cl      # cargo clippy --all-features -- -D warnings
cargo t       # cargo test --lib
cargo ti      # cargo test --lib --all-features
cargo tr      # cargo test --release
```

## 开发工作流建议

### 日常开发

```bash
# 1. 修改代码后，快速编译和测试
just dev

# 或者分步：
just fmt          # 格式化代码
just test-rs      # 运行 Rust 测试
just test-py      # 运行 Python 测试
just check        # 代码检查
```

### 提交前检查

```bash
# 运行完整的预提交检查
just pre-commit
```

### 发布新版本

```bash
# 1. 更新版本号（在 Cargo.toml 和 pyproject.toml）
# 2. 运行完整检查
just pre-commit

# 3. 构建 wheel 包
just wheel

# 4. 发布到 TestPyPI 进行测试
just publish-test

# 5. 发布到 PyPI
just publish
```

## 环境变量

### Rust 构建

```bash
# 启用详细日志
RUST_LOG=debug just develop

# 并行构建数量
CARGO_BUILD_JOBS=4 just build

# 使用特定工具链
RUSTUP_TOOLCHAIN=stable just test
```

### Python 构建

```bash
# 启用 maturin 详细日志
MATURIN_DEBUG=1 just develop

# 指定 Python 版本
PYTHON_SYS_EXECUTABLE=/usr/bin/python3.12 just develop
```

## 常见问题

### 编译速度太慢

1. 确保启用了增量编译：`.cargo/config.toml` 中 `incremental = true`
2. 使用 thin LTO 而不是 fat LTO：`lto = "thin"`
3. 增加并行数：修改 `jobs = 8` 为更大的值
4. 使用本地 crates 镜像（已配置清华镜像）

### 运行测试失败

```bash
# 清理构建产物
just clean

# 重新构建并测试
just rebuild
just test
```

### Python 导入错误

```bash
# 确保开发构建已正确安装
just develop

# 进入 Python REPL 测试
just repl
>>> import fly_ruler_core
```

### 网络问题（Rust 依赖下载慢）

- 已配置清华镜像，如需更换，编辑 `.cargo/config.toml` 中的 `[source]` 部分
- 也可设置环境变量：`export CARGO_NET_GIT_FETCH_WITH_CLI=true`

## 项目结构

```
.
├── src/                  # Rust 源代码
│   ├── lib.rs          # 库入口
│   ├── core.rs         # 核心模块
│   ├── error.rs        # 错误类型
│   ├── types.rs        # 类型定义
│   └── core/           # 核心子模块
├── python/             # Python 代码
│   └── fly_ruler_core/ # Python 包
├── tests/              # 测试
│   ├── rust/           # Rust 集成测试
│   └── python/         # Python 单元测试
├── Cargo.toml          # Rust 项目配置
├── pyproject.toml      # Python 项目配置
├── justfile            # Just 任务定义
├── .cargo/
│   └── config.toml     # Cargo 构建配置
└── README.md           # 项目说明
```

## 贡献指南

在提交 PR 前，请确保：

1. 通过所有测试：`just test`
2. 通过代码检查：`just check`
3. 代码已格式化：`just fmt`
4. 添加了相应的测试用例
5. 更新了相关文档

## 许可证

[请根据实际情况添加许可证信息]

## 联系方式

如有问题或建议，请提交 Issue 或 PR。
