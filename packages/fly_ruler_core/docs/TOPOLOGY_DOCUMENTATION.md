# Topology 模块文档和单元测试

## 概述

为 `src/core/topology.rs` 模块添加了详尽的文档注释和全面的单元测试覆盖。

## 添加的文档

### 1. 结构体文档

**`Topology` 结构体**：
- 添加了详细的模块级文档，包括：
  - 功能说明：System 拓扑结构管理
  - 核心组成部分：Systems、Blocks、Ports、Connections
  - 端口类型说明：Input、Output、State、DiscreteState、Parameter、SystemProxy
  - 连接规则：5 条核心约束规则
  - 使用示例

### 2. 方法文档

为所有公共方法添加了 Rust 标准的文档注释，包括：

- **初始化方法**
  - `new()` - 创建新拓扑实例
  - `get_root_id()` - 获取根系统 ID

- **系统管理**
  - `add_subsystem()` - 添加子系统
  - `get_child_system()` - 获取子系统

- **块管理**
  - `add_block()` - 添加块
  - `get_child_block()` - 获取子块
  - `iter_blocks()` - 迭代所有块

- **端口管理**
  - `add_input_port_to_block()` - 添加输入端口
  - `add_output_port_to_block()` - 添加输出端口
  - `add_state_port_to_block()` - 添加连续状态端口
  - `add_discrete_state_port_to_block()` - 添加离散状态端口
  - `add_param_port_to_block()` - 添加参数端口
  - `get_block_port()` - 获取块的端口

- **端口暴露**
  - `expose_input_port_to_system()` - 向系统暴露输入端口
  - `expose_output_port_to_system()` - 向系统暴露输出端口
  - `get_system_port()` - 获取系统的端口

- **连接管理**
  - `connect()` - 连接两个端口
  - `get_incoming_connection()` - 获取进入连接

- **代理处理**
  - `resolve_proxy()` - 递归解析代理端口

- **序列化**
  - `to_json()` - 序列化为 JSON

每个方法的文档包含：
- 简明的功能描述
- 参数说明
- 返回值说明
- 可能的错误情况
- 使用示例（适用时）

## 添加的单元测试

### 测试统计

**总计：42 个单元测试**，覆盖以下领域：

### 1. 系统相关测试（6 个）

| 测试名称                                         | 说明                       |
| ------------------------------------------------ | -------------------------- |
| `test_topology_new`                              | 验证拓扑初始化正确         |
| `test_get_root_id`                               | 验证获取根系统 ID          |
| `test_add_subsystem`                             | 验证添加子系统             |
| `test_add_subsystem_with_none_parent`            | 验证使用 None 作为父系统   |
| `test_add_duplicate_subsystem_fails`             | 验证重复名称子系统被拒绝   |
| `test_add_subsystem_to_nonexistent_parent_fails` | 验证非法父系统被拒绝       |
| `test_get_child_system`                          | 验证获取子系统             |
| `test_get_nonexistent_child_system_fails`        | 验证获取不存在的子系统失败 |

### 2. 块相关测试（7 个）

| 测试名称                                     | 说明                   |
| -------------------------------------------- | ---------------------- |
| `test_add_block`                             | 验证添加块             |
| `test_add_block_with_direct_feedthrough`     | 验证直馈特性设置       |
| `test_add_duplicate_block_fails`             | 验证重复名称块被拒绝   |
| `test_add_block_to_nonexistent_system_fails` | 验证无效系统被拒绝     |
| `test_get_child_block`                       | 验证获取子块           |
| `test_get_nonexistent_child_block_fails`     | 验证获取不存在的块失败 |
| `test_iter_blocks`                           | 验证块迭代功能         |

### 3. 端口相关测试（9 个）

| 测试名称                          | 说明                           |
| --------------------------------- | ------------------------------ |
| `test_add_input_port`             | 验证添加输入端口               |
| `test_add_output_port`            | 验证添加输出端口               |
| `test_add_optional_input_port`    | 验证可选输入端口标记           |
| `test_add_parameter_port`         | 验证添加参数端口（含默认值）   |
| `test_add_state_port`             | 验证添加连续状态端口及导数端口 |
| `test_add_discrete_state_port`    | 验证添加离散状态端口及更新端口 |
| `test_add_duplicate_port_fails`   | 验证重复名称端口被拒绝         |
| `test_get_block_port`             | 验证获取块的端口               |
| `test_get_nonexistent_port_fails` | 验证获取不存在端口失败         |

### 4. 端口暴露测试（4 个）

| 测试名称                            | 说明                       |
| ----------------------------------- | -------------------------- |
| `test_expose_input_port_to_system`  | 验证向系统暴露输入端口     |
| `test_expose_output_port_to_system` | 验证向系统暴露输出端口     |
| `test_expose_duplicate_port_fails`  | 验证重复名称暴露端口被拒绝 |
| `test_get_system_port`              | 验证获取系统的暴露端口     |

### 5. 连接相关测试（7 个）

| 测试名称                                          | 说明                       |
| ------------------------------------------------- | -------------------------- |
| `test_connect_ports`                              | 验证正常端口连接           |
| `test_connect_nonexistent_source_port_fails`      | 验证源端口不存在被拒绝     |
| `test_connect_nonexistent_target_port_fails`      | 验证目标端口不存在被拒绝   |
| `test_connect_incompatible_dtype_fails`           | 验证数据类型不匹配被拒绝   |
| `test_connect_two_output_ports_fails`             | 验证连接两个输出端口被拒绝 |
| `test_connect_two_input_ports_fails`              | 验证连接两个输入端口被拒绝 |
| `test_get_incoming_connection`                    | 验证获取进入连接           |
| `test_get_incoming_connection_without_connection` | 验证无连接返回 None        |

### 6. 代理相关测试（2 个）

| 测试名称                                          | 说明                 |
| ------------------------------------------------- | -------------------- |
| `test_resolve_proxy_returns_physical_port`        | 验证代理端口递归解析 |
| `test_resolve_proxy_physical_port_returns_itself` | 验证物理端口直接返回 |

### 7. 序列化测试（1 个）

| 测试名称       | 说明                 |
| -------------- | -------------------- |
| `test_to_json` | 验证拓扑 JSON 序列化 |

### 8. 集成测试（3 个）

| 测试名称                              | 说明                       |
| ------------------------------------- | -------------------------- |
| `test_create_complex_topology`        | 验证创建复杂分层拓扑和连接 |
| `test_multiple_connections_to_output` | 验证一个输出连接多个输入   |
| `test_hierarchical_systems`           | 验证多级系统嵌套结构       |

## 测试覆盖范围

### 覆盖的功能
- ✅ 系统创建和管理
- ✅ 块的添加和查询
- ✅ 各种端口类型的创建
- ✅ 端口的暴露和代理
- ✅ 端口连接（正常和错误情况）
- ✅ 错误处理（重复名称、无效引用、类型不匹配等）
- ✅ 层级结构的支持
- ✅ 多对一连接关系
- ✅ JSON 序列化

### 覆盖的错误场景
- ✅ 重复的系统/块/端口名称
- ✅ 无效的系统/块/端口引用
- ✅ 数据类型不匹配
- ✅ 无效的端口连接方式
- ✅ 非法的代理关系

## 测试运行结果

```
running 42 tests
test result: ok. 42 passed; 0 failed; 0 ignored; 0 measured
```

所有测试均通过✓

## 使用说明

### 运行所有 topology 测试

```bash
cargo test --lib core::topology
```

### 运行特定的测试

```bash
cargo test --lib core::topology::tests::test_add_subsystem
```

### 运行测试并显示输出

```bash
cargo test --lib core::topology -- --nocapture
```

## 文档查看

使用 Rust 文档注释生成的文档可以通过以下命令查看：

```bash
cargo doc --open
```

## 主要改进

1. **代码文档化**：为所有公共 API 添加了详细的文档注释
2. **全面测试覆盖**：42 个测试覆盖了核心功能和错误场景
3. **示例代码**：在文档中提供了实际的使用示例
4. **集成测试**：包含了验证复杂场景的集成测试
5. **错误处理验证**：充分测试了错误路径和边界情况

## 文档标准符合

- ✅ 遵循 Rust 官方文档注释规范
- ✅ 包含 `# Examples` 部分
- ✅ 包含 `# Errors` 部分（适用时）
- ✅ 包含 `# 参数` 和 `# 返回值` 说明
- ✅ 整体结构清晰易读
