# GTM：配平与线性化

给定高度 1000 m、真空速 100 m/s，让全尺寸 GTM 保持平直飞行。先求出与这个目标相容的状态和控制，再在同一个工作点线性化：前者回答“怎样保持飞行”，后者回答“附近的小扰动怎样传播”。

## 求工作点

在 FlyRuler 工作区根目录执行；单独克隆 GTM 时，从模型目录的 `just setup` 开始。示例使用模型自己的 uv 环境和 CasADi。

```bash
git submodule update --init models/fr_gtm
cd models/fr_gtm
just setup
just example-trim
```

`examples/trim_linearize.py` 将航迹倾角、航向目标和滚转角都设为零。求解失败时脚本报告残差并停止，避免在错误的工作点继续线性化。

<<< @/../models/fr_gtm/examples/trim_linearize.py#05-analysis-1

## 先读残差，再读矩阵

默认配置的一次运行给出迎角 **9.096°**、油门 **29.980%**。平动和角加速度残差分别约为 `2.86e-11 m/s²`、`6.01e-13 rad/s²`。判断配平质量要看这两项；飞机仍以指定速度前进，位置不需要保持不变。

脚本把配平解的状态、输入和参数传给线性化器。输出应为 `A (10, 10)`、`B (10, 4)`、`C (17, 10)`、`D (17, 4)`：这里选取了 10 个状态分量、4 个输入分量与 17 个观测分量。改变工作点时残差和油门会变化；改变所选分量才会改变矩阵尺寸。

[配平与线性化指南](/guide/analysis/trim-linearize)解释求解接口；[GTM 模型手册](/guide/components/gtm/05-analysis)列出这架飞机的工作点和变量选择。
