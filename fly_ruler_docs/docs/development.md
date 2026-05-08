# 开发指南

本页描述仓库级开发建议，而不是单个包的低层细节。

## 开发顺序建议

### 修改内核

```bash
cd packages/fly_ruler_core
just test
just check
```

### 修改标准库

```bash
cd packages/fly_ruler_std
just test
just check
```

### 修改 plot 工具

```bash
cd toolkit/fly_ruler_plot
pnpm build
pnpm dev -- --data-dir ../../results_batch
```

## 文档维护要求

- 先更新项目 README
- 再更新 `fly_ruler_docs`
- 架构变化同步更新 `ARCHITECTURE.md`
- 仓库事实变化同步更新 `CLAUDE.md`

## 提交流程建议

1. 修改代码
2. 运行对应测试
3. 更新文档
4. 检查示例和启动命令是否仍然成立

## 文档风格要求

- 使用当前真实状态
- 使用明确的目录和命令
- 不保留模板占位语句
- 区分“当前能力”和“未来规划”
