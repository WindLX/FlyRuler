// 本文件职责：锁定两条容易被改回去的约定——(1) 画布四类节点共用同一套高亮样式；
// (2) 连接检视的两端与块/子系统的端口列表复用同一张端口卡片。
import { assert, assertEquals } from "./testAssertions";
import { readFileSync } from "node:fs";
import { it as test } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import {
  NODE_HIGHLIGHT_PRIMARY,
  NODE_HIGHLIGHT_RELATED,
  nodeHighlightClass,
} from "../../src/modelgraph/utils/nodeHighlight";
import { useSystemStore } from "../../src/modelgraph/stores/systemStore";
import type {
  BlockData,
  PortDecl,
  PortIr,
  SystemData,
} from "../../src/modelgraph/types/index";

const SOURCE_ROOT = new URL("../../src/modelgraph/", import.meta.url);
/** 共享 UI 层的源码根，用于断言卡片排版确实来自共享层。 */
const SHARED_ROOT = new URL("../../../ui/src/", import.meta.url);

function readSource(relative: string): string {
  return readFileSync(new URL(relative, SOURCE_ROOT), "utf8");
}

function readSharedSource(relative: string): string {
  return readFileSync(new URL(relative, SHARED_ROOT), "utf8");
}

function portDecl(
  path: string,
  name: string,
  kind: PortDecl["kind"],
): PortDecl {
  return {
    name,
    path,
    dim: [1],
    dtype: "Float",
    kind,
    description: `${name} description`,
    unit: "m/s",
  };
}

function portIr(path: string, name: string): PortIr {
  return {
    name,
    path,
    dim: [1],
    dtype: "Float",
    description: `${name} description`,
    unit: "m/s",
  };
}

function block(path: string, inputs: string[], outputs: string[]): BlockData {
  return {
    key: path,
    type_id: "test",
    config: {},
    inputs: Object.fromEntries(
      inputs.map((name) => [name, portDecl(`${path}::${name}`, name, "input")]),
    ),
    outputs: Object.fromEntries(
      outputs.map((
        name,
      ) => [name, portDecl(`${path}::${name}`, name, "output")]),
    ),
    states: {},
    discrete_states: {},
    params: {},
    output_exprs: {},
    dynamics: {},
    next_step: {},
    constraints: {},
    effects: {},
  };
}

/** 一个最小系统：暴露输入 `Root::u` 进块，块输出 `Root::y` 出系统。 */
function sampleSystem(): SystemData {
  return {
    schema: "fly-ruler.system-ir",
    name: "Root",
    blocks: { "Root.plant": block("Root.plant", ["u"], ["y"]) },
    connections: [
      { src: "Root::u", dst: "Root.plant::u" },
      { src: "Root.plant::y", dst: "Root::y" },
    ],
    system_inputs: [portIr("Root::u", "u")],
    system_outputs: [portIr("Root::y", "y")],
    subsystems: [],
    resources: {},
  };
}

test("nodeHighlightClass exposes one primary/related pair for all nodes", () => {
  assertEquals(nodeHighlightClass(true), NODE_HIGHLIGHT_PRIMARY);
  assertEquals(nodeHighlightClass(false, true), NODE_HIGHLIGHT_RELATED);
  // 同时命中时以主高亮为准，避免两类描边互相覆盖。
  assertEquals(nodeHighlightClass(true, true), NODE_HIGHLIGHT_PRIMARY);
  assertEquals(nodeHighlightClass(false, false), "");
  assertEquals(nodeHighlightClass(), "");
  assert(NODE_HIGHLIGHT_PRIMARY.includes("border-(--accent)"));
  assert(NODE_HIGHLIGHT_RELATED.includes("border-(--accent-muted)"));
});

test("every canvas node component delegates to the shared highlight helper", () => {
  const components = [
    "components/graph/BlockNode.vue",
    "components/graph/SubsystemNode.vue",
    "components/graph/ExpressionNode.vue",
    "components/graph/ExposedPortNode.vue",
  ];
  for (const component of components) {
    const source = readSource(component);
    assert(
      source.includes("nodeHighlightClass("),
      `${component} 应通过 nodeHighlightClass 取高亮类名`,
    );
    assert(
      !source.includes("ring-(--accent-soft)"),
      `${component} 不应再各写一份 ring-(--accent-soft) 高亮`,
    );
  }
});

test("exposed port node keeps direction styling out of the highlight chain", () => {
  const source = readSource("components/graph/ExposedPortNode.vue");
  // 高亮态与方向配色必须互斥，否则两条 border-color 工具类会互相稀释。
  assert(source.includes("stateClass"));
  assert(!source.includes("border-(--success)/30 text-(--success)"));
});

test("inspector renders connection endpoints with the shared port card", () => {
  const inspector = readSource("components/panels/InspectorPanel.vue");
  assert(inspector.includes("import PortCard from '../base/PortCard.vue'"));
  const usages = inspector.match(/<PortCard/g) ?? [];
  assert(
    usages.length >= 4,
    `端口卡片应被块分组与连接端点共用，实际 <PortCard 出现 ${usages.length} 次`,
  );
  assert(!inspector.includes("{{ row.port }} · {{ row.ref }}"));

  // 卡片排版已抽到共享 UI 层：Graph 侧只把 IR 端口字段映射给共享卡片。
  const card = readSource("components/base/PortCard.vue");
  assert(card.includes("MetaCard"), "PortCard 应复用共享 UI 层的 MetaCard");
  assert(card.includes("from '@ui'"), "PortCard 应从 '@ui' 取共享卡片");

  const sharedCard = readSharedSource("components/MetaCard.vue");
  for (
    const className of [
      "border-(--border-color)",
      "bg-(--card-bg)",
      "px-2",
      "py-1",
      "text-[11px]",
      "font-mono text-[10px]",
    ]
  ) {
    assert(
      sharedCard.includes(className),
      `共享卡片应保留样式 ${className}`,
    );
  }
});

test("endpointPortData resolves both ends of a connection to port declarations", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  store.system = sampleSystem();

  assertEquals(store.endpointPortData, { source: null, target: null });

  // 暴露输入 -> 块输入：源端解析成系统级输入，目标端解析成块输入。
  store.selectEdge("e_0");
  assertEquals(store.endpointPortData.source?.kind, "input");
  assertEquals(store.endpointPortData.source?.name, "u");
  assertEquals(store.endpointPortData.source?.unit, "m/s");
  assertEquals(store.endpointPortData.source?.description, "u description");
  assertEquals(store.endpointPortData.target?.kind, "input");
  assertEquals(store.endpointPortData.target?.name, "u");
  assertEquals(store.endpointPortData.target?.description, "u description");

  // 块输出 -> 暴露输出：两端分别解析成块输出与系统级输出。
  store.selectEdge("e_1");
  assertEquals(store.endpointPortData.source?.kind, "output");
  assertEquals(store.endpointPortData.source?.name, "y");
  assertEquals(store.endpointPortData.target?.kind, "output");
  assertEquals(store.endpointPortData.target?.name, "y");

  store.selectEdge(null);
  assertEquals(store.endpointPortData, { source: null, target: null });
});

test("endpointPortData resolves subsystem endpoints through exported ports", () => {
  setActivePinia(createPinia());
  const store = useSystemStore();
  const subsystem: SystemData = {
    schema: "fly-ruler.system-ir",
    name: "inner",
    blocks: {},
    connections: [],
    system_inputs: [portIr("Root.inner::command", "command")],
    system_outputs: [portIr("Root.inner::response", "response")],
    subsystems: [],
    resources: {},
  };
  store.system = {
    schema: "fly-ruler.system-ir",
    name: "Root",
    blocks: {},
    connections: [
      { src: "Root::command", dst: "Root.inner::command" },
      { src: "Root.inner::response", dst: "Root::response" },
    ],
    system_inputs: [portIr("Root::command", "command")],
    system_outputs: [portIr("Root::response", "response")],
    subsystems: [subsystem],
    resources: {},
  };

  // 子系统导出输入：取该子系统的 system_inputs。
  store.selectEdge("e_0");
  assertEquals(store.endpointPortData.source?.kind, "input");
  assertEquals(store.endpointPortData.source?.name, "command");
  assertEquals(store.endpointPortData.target?.kind, "input");
  assertEquals(store.endpointPortData.target?.name, "command");
  assertEquals(store.endpointPortData.target?.unit, "m/s");

  // 子系统导出输出：取该子系统的 system_outputs。
  store.selectEdge("e_1");
  assertEquals(store.endpointPortData.source?.kind, "output");
  assertEquals(store.endpointPortData.source?.name, "response");
  assertEquals(
    store.endpointPortData.source?.description,
    "response description",
  );
  assertEquals(store.endpointPortData.target?.kind, "output");
  assertEquals(store.endpointPortData.target?.name, "response");
});
