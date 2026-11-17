---
id: IM-280
kind: work
group: core
title: 规范effects ABI布局并修复同身份目标缓存与native错配
status: done
completion_note: 已修复effects规范布局与同身份异布局目标复用。Rust全局按公开路径排序，目标身份记录实际effects布局，读取/绑定拒绝缺失或不一致身份；历史模型可再生成。上游、历史产物、native、下游CLI记录与native/JAX验收通过。
completion_evidence: Rust232及确定性红绿回归通过；ABI/历史恢复/native回归10项与真实C++导出2项通过；runtime_bundles7、program_pipeline16、runtime_contracts7、跨后端35、NumPy104、离散采样23、integrator68、声明输入43通过；下游native原红回归1通过，内/外环CLI各2拍全部17/23路径重算通过（最大差3.725290298461914e-9），native/JAX同图50拍对照1通过。core/Rust静态与docs check/drift通过；证据results/im280-fix/。
---

## 目标

修复公开 `prepare → compile → runtime.bind` 链路的静默数值错配：相同声明可产生同 `plan_key`、不同 `effects` 槽位，而目标身份不区分该差异。共享 CasADi 目标缓存和同进程 native 扩展复用都会把 A 的函数与 B 的描述配在一起。推荐在 Rust 物化阶段建立规范 effects ABI，并保证目标缓存命中后的程序描述、已生成函数和 native 模块身份属于同一份布局。

优先级建议 P1：无异常且维度相同，却按具名路径返回错误的物理诊断值。下游 GTM 的 native 记录与依赖诊断的初始化因此不能验收。

## 已确认的因果链

1. `packages/fly_ruler/rust/src/ir/system.rs:28–30,184` 的 blocks、subsystems、effects 均为 `HashMap`。`packages/fly_ruler/rust/src/compiler/materialize.rs:421–434` 直接遍历这些 map，把条目依次交给 `EffectLayout::add`；`packages/fly_ruler/rust/src/compiler/layout.rs:121–128` 把插入顺序固化为 start/size 和 ordered_paths。随机遍历顺序因此泄漏为公开扁平 ABI，而不是单纯 JSON 字段显示顺序。普通 VectorLayout 在同文件 `from_topology` 已先排序，effects 没有对应规范化。
2. `packages/fly_ruler/python/fly_ruler_core/artifacts/store.py:449–484` 的 `plan_key` 来自规范化 SystemIR、计划 schema 与编译器扩展身份，不包含本次实际分配的 effects 布局。IM-247 消除无序 CBOR 字节导致身份漂移时，隐含要求了“同一声明确定同一 ABI”；本处并未满足该要求。`packages/fly_ruler/python/fly_ruler_core/artifacts/publication.py:145,306–315` 又由此生成相同 target key。
3. **CasADi 缓存分支已实测，不需要 native：**`publish_target` 命中 A 的已保存函数图后，`packages/fly_ruler/python/fly_ruler_core/compiler/__init__.py:169–177` 仍返回 `TargetProgram(program=B, artifact=A, ...)`。`runtime.bind` 遂按 B 的变量视图切分 A 的输出。`CompilationReport` 明确记录 `program/cache_hit`。
4. **native 无磁盘共享缓存也会触发：**新鲜临时目录分别生成 A、B，但相同 target key 导出同一模块名；`packages/fly_ruler/python/fly_ruler_core/runtime/native.py:85–97` 从 `sys.modules` 复用 A 的扩展，同时 B 实例使用 B 的 ModelDescription。创建独立 runtime workspace 不会修正其列含义。
5. 排除项：同一已准备程序分别编译 CasADi/native，具名求值正确；本次最小例除 effects 外，x/xdot/xd/u/p/y 布局相同；A 保存为 ModelProgram 后再 `read_program`，原 effects 布局保持。问题起点是独立编译的布局不确定性，不是 Recorder/Loader 解析列名，也不是计划反序列化丢弃 ordered_paths。

上述路径均相对 FlyRuler 仓库根目录。行号以分析时 HEAD `aef018c3d71504098d59830021319f37ed12a5f3` 为准；当时 IM-279 的 API 私有模块整理仍在工作区进行，未改这些定位处。环境与工作区状态见 `results/effects_layout_identity_20261112/environment.json`。

## 实测结果与影响

本次轻量复现第一次重新 prepare 即出现不同布局，两个程序及目标的身份相同。独立手算期望 `Root::root=103`、`Root.a::first=11`；A 正常、无共享缓存新生成的 B 正常、命中 A 缓存的 B 分别读成 32、31。完整具名向量、路径/切片、对照条件与 cache_hit 事件见 `results/effects_layout_identity_20261112/confirmed-current/result.json`；断言失败见相邻 `confirmed-current.log`。

native 当前源码回归也失败：`Root.first::first` 应为 11，实际 12，绝对差 1；见 `native-repro.log` 和 `native_regression.py`。这两条独立证据把 shared target cache 与 sys.modules 两条错误复用路径分别覆盖。

下游实际失败不是小数误差：同一保存状态、输入、参数与时刻重算，内环 EAS 应为 120.00006304696026 m/s，记录对应列是 -2.3130036428526437e-7；外环选中请求应为 `[.01,.02,-.01,1]`，记录约 `[1.00e-7,3.23e-9,0,0]`。测量 y 同状态重算差仅约 1e-17/1e-16。原 Parquet 和逐路径复算保存在相邻项目 `../GTM/gtm_fep/results/flyruler_api_20261112/{failed_cli,failed-recording-comparison.json}`。下游事项是该项目的 IM-131，不与本仓同号记录混淆。

## 最小复现

环境为 fly-ruler 0.2.0 editable、Python 3.12、CasADi；下例与 GTM、GPU、Recorder 均无依赖。使用已安装当前源码的解释器，从本仓根目录运行，输出目录必须新建：

```sh
python results/effects_layout_identity_20261112/repro.py results/effects_layout_identity_20261112/my-new-run
```

当前源码在末尾 `cached_second_target == expected` 断言失败；A 和 fresh B 的独立手算对照已先通过。脚本只为找到一对异布局做最多 8 次轻量 prepare，第一次已找到；没有反例时会明确输出未执行缓存错配比较，不把未触发当作完整验证。为避免本地忽略目录丢失，独立脚本全文如下：

```python
"""重复准备与共享 CasADi 目标缓存的具名 ABI 一致性复现。"""
from pathlib import Path
import json
import sys
import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, artifacts, compiler, runtime, targets
from fly_ruler_core import api as fr

@fr.block
def Sensor() -> None:
    u = fr.input('u', (1,))
    x = fr.state('x', (1,))
    fr.dynamics({x: u})
    fr.output('value', x + u)
    fr.effects(first=x + 10, second=fr.math.concatenate([x + 20, x + 30]))

@fr.system
def Probe() -> None:
    u = fr.input('u', (1,))
    a, b = Sensor('a'), Sensor('b')
    u >> a.u
    a.value >> b.u
    fr.export(y=b.value)
    fr.effects(root=u + 100)

def layout(program, space='effects'):
    return [(i.path, i.start, i.size, i.dim) for i in program.description.spaces[space].infos]

def evaluate(target):
    model = runtime.bind(target)
    result = model.continuous_fn(0, model.x.build({'Root.a::x': [1.], 'Root.b::x': [2.]}), model.xd.build(), model.u.build({'Root::u': [3.]}), model.p.default())
    return {path: np.asarray(value).ravel().tolist() for path, value in model.effects.read(result.effects, by='path').items()}

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
settings = ModelSettings(dt=.01, integrator='rk4')
a = compiler.prepare(Probe.build('EffectsLayoutIssue'), settings=settings)
for attempt in range(1, 9):
    b = compiler.prepare(Probe.build('EffectsLayoutIssue'), settings=settings)
    if layout(a) != layout(b):
        break
else:
    print('本次8次准备未出现异布局；未执行缓存错配比较')
    raise SystemExit(0)
restored = artifacts.read_program(artifacts.save(a, output_dir=out/'saved-program'))
context = OperationContext(store=out/'target-cache')
ta = compiler.compile(a, target=targets.casadi, context=context)
tb = compiler.compile(b, target=targets.casadi, context=context)
fresh_b = compiler.compile(b, target=targets.casadi)
expected = {'Root::root': [103.], 'Root.a::first': [11.], 'Root.a::second': [21., 31.], 'Root.b::first': [12.], 'Root.b::second': [22., 32.]}
report = {
    'attempts_for_different_layout': attempt,
    'same_plan_key': a.plan_key == b.plan_key,
    'same_target_key': ta.description.key == tb.description.key,
    'layouts': {'a': layout(a), 'b': layout(b), 'restored_a': layout(restored)},
    'other_spaces_equal': {name: layout(a, name) == layout(b, name) for name in ('x','xdot','xd','u','p','y')},
    'saved_program_layout_preserved': layout(a) == layout(restored),
    'second_compile_events': [(e.stage, e.status) for e in tb.compilation_report.events],
    'expected': expected,
    'first_target': evaluate(ta),
    'cached_second_target': evaluate(tb),
    'fresh_second_target': evaluate(fresh_b),
}
(out/'result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
assert report['first_target'] == expected
assert report['fresh_second_target'] == expected
assert report['cached_second_target'] == expected, '共享缓存返回A函数图，却用B布局解释'
```

native 最小回归快照在 `results/effects_layout_identity_20261112/native_regression.py`，可用当前包环境的 pytest 显式运行。下游原命令为 `python -m pytest -q -m integration tests/test_native_target_layout_regression.py`，实际失败已保留；没有 xfail、跳过或放宽断言。

## 推荐修复范围

- 优先在 `build_effect_layout` 收集全部公开 `(path, shape)` 后按完整公开 path 建立规范顺序，覆盖根 effects、表达式提升的 public path 和递归子系统。让计划、描述、各后端 lowering、导出和记录共用同一份槽位，不能只排序 Python 的 infos 或输出列名。
- 修正缓存命中时的对象一致性：返回的程序描述必须与命中产物中实际保存的函数和布局相配；不能因为数学声明 key 一样就把任意新描述套到旧目标上。这也处理旧保存程序仍带有不同布局的真实输入情况。
- 保留合法的同一目标共享代码和独立 workspace；不要把删除 sys.modules、随机模块名、固定随机种子或下游缓存模型作为修复。
- 通过现有编译器/产物版本与身份机制处理已经污染的目标缓存或不一致旧产物，保证不会继续静默复用；无需全库清缓存，不恢复对无序原始 CBOR 字节直接作为语义身份的旧做法。

## 验收

- Rust 层直接验证 effects 的规范公开 path/start/size/shape 顺序，包括递归子系统与公开路径提升；重复编译及新进程准备相同声明均一致，不能只靠随机两次碰巧同序的回归。
- 共享 target store 的 A/B 两次 CasADi 编译，第二次真实 cache_hit 后全部具名结果等于独立手算期望；新建 store 与 cache_hit 结果一致。
- 同进程两次独立 prepare/compile/bind native，全部具名 effects 正确；同一保存目标多次 bind 继续拥有独立 workspace 且数值一致。
- 原 ModelProgram/TargetProgram 保存、恢复与搬迁后，执行函数、描述与实际槽位一致；新生成身份不会误用旧污染产物，不一致旧输入须按既定策略安全处理。
- 数学、默认值、资源和目标选项变化仍能区分身份，保持 IM-247 与 IM-266 的既有语义，不借修复引入新的旧 API 兼容层。
- 下游重复 native 准备红回归、内外环 CLI 具名记录检查及 native/JAX 具名对照通过后，才解除 GTM IM-131 的 native 验收阻断；原冻结终端和 97 s 首拍/k=64 基准不重生。

## 范围与认领

原调查与最小复现来自GTM下游迁移会话，本会话完成上游实现与定向消费验收。修复覆盖Rust物化、目标身份、artifact恢复及runtime绑定，不修改Recorder列含义、研究模型或冻结终端。背景事项[[IM-247]]、[[IM-266]]的语义继续保留；API整理[[IM-279]]与引用/职责梳理[[IM-282]]各自独立追踪。GTM IM-131由下游负责人消费本轮证据，不替其关闭其他迁移事项。

## 当前下一步

上游修复及所列定向下游验收已完成；下游负责人可据本轮证据更新GTM IM-131的native阻断状态。含effects的旧执行目标需要再生成，长期运行的旧Python进程需要重启。

## 进展

- 2026-11-12：当前源码再次复现 native 具名 12≠11；新发现纯 CasADi 共享 target cache 同样错配，已用正确 A、正确 fresh B 和错误 cache-hit B 三方对照确认。确定 Rust 无序物化、语义身份缺少确定 ABI 前提、缓存返回对象与 native 模块复用共同组成因果链。未实施修复。
2026-11-12 API整理会话复核：当前 collect_effect_layout 仍直接遍历 blocks/effects/subsystems 的 HashMap，EffectLayout::add 按遍历顺序分配槽位；确认问题属于公开 ABI 与数值正确性，不是显示排序。核对 confirmed-current/result.json：same_plan_key 和 same_target_key 均为 true，fresh B 的具名值正确，cache-hit B 的 Root::root 实际为11而应为103，Root.a::first为12而应为11。正文32/31示例与当前JSON排列不同，数值举例以具体留存证据为准，不影响错配结论。本轮未重跑复现或实施修复；建议优先于effects元数据功能处理。
2026-11-12 本会话认领上游修复：先建立确定性的Rust布局回归与公开缓存行为回归，再处理实际effects布局进入目标身份、旧目标校验和native复用。原GTM冻结终端及97s/k=64基准不重生。
Rust确定性红回归已先失败，再通过：全局收集完整公开effect路径排序后分配槽位，覆盖system提升与递归子系统。Rust全套232通过，fmt/clippy通过，已重建本地release扩展。
目标元数据/身份加入实际effects_layout(path/start/size/dim)，真实0.2.0同plan_key异布局的两份ModelProgram夹具重新生成NumPy/CasADi/native时目标key不同且具名值正确。read_target及runtime.bind拒绝缺身份或错配的effects目标，无effects旧目标仍可绑定；旧模型可读并再生成。永久回归test_effects_layout.py共10通过。
原最小脚本修复后8次prepare均无异布局，其差异比较分支不再触发；永久回归另行明确验证规范布局、真实cache_hit与历史异布局再生成，不把原脚本跳过当完整验收。
下游tests/test_native_target_layout_regression.py原native红回归1通过；内/外环CLI各运行2拍Debug native，全部17/23个具名effects路径按保存的同拍状态、输入和参数由独立CasADi模型重算通过，最大绝对差均3.725290298461914e-9，y也通过。证据results/im280-fix/named-record-verification.json及inner-loop/outer-loop目录；没有重生冻结终端或97s/k=64基准。native/JAX同图对照正在执行。
GTM现有test_native_and_jax_graphs_agree_on_the_same_trajectory在显式CPU/x64环境通过：同图50拍状态、y和全部具名effects对照成功，1 passed、20 deselected。内/外环CLI通过项目既有gtm-fep入口运行，未修改下游源码、依赖或冻结基准。
补齐同因的工程导出路径：实际effects布局进入统一模型元数据，覆盖ModelProgram交付、目标与source-project身份；复用已有CasADi图的projects.export也核对布局身份。新增两项真实导出验收通过，其中历史同身份异布局模型共享缓存导出两个C++工程并实际执行continuous/effects，逐路径手算一致。ABI回归现共12项（原10项加2项导出），另NumPy codegen104、离散采样23通过。
