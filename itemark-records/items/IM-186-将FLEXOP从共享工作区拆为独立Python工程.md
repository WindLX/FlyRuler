---
id: IM-186
kind: work
group: workspace
title: 将FLEXOP从共享工作区拆为独立Python工程
status: done
completion_note: FLEXOP已独立依赖fly-ruler==0.1.2，根workspace锁清除FLEXOP，root just保持四个官方模型；独立构建、安装与回归完成。
completion_evidence: models/fr_flexop/pyproject.toml；models/fr_flexop/tests/test_package_contract.py；models/fr_flexop/README.md；uv.lock；build/publish-v012/flexop-dist；build/publish-v012/flexop-install.log。
---

## 目标

将fr_flexop作为独立Python工程，依赖已发行fly-ruler==0.1.2，不加入根uv workspace和根just模型门禁；保留其他并行修改。

## 验收

不再声明workspace source；根锁文件不含fr-flexop；独立wheel元数据依赖0.1.2，构建与隔离安装验证通过；提供独立使用命令。

## 当前下一步

工程独立化完成，尚未提交。PyPI发布0.1.2后可在models/fr_flexop运行just setup生成独立锁与环境；本轮用精确版本的候选wheel进行了真实隔离安装，不写入本地路径替代依赖。

## 进展

根pyproject已由现有修改排除models/fr_flexop，保留该排除并修正TOML行尾；root just没有FLEXOP入口，未添加或改写官方四模型配方。移除FLEXOP的workspace source，基础/JAX/CUDA依赖均固定0.1.2；uv lock --offline清理根锁中的fr-flexop并保留用户GTM依赖变更。修复既有justfile缺失example-disturbances依赖导致的解析失败。2项契约测试通过；独立sdist/wheel构建通过；干净venv安装fr_flexop wheel与本次fly-ruler发行wheel，确认0.1.0/0.1.2版本和导入均来自site-packages。模型源码尚在开发，不以此宣称数值验收。
