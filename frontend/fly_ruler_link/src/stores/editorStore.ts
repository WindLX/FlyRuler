import { defineStore } from "pinia";
import { ref } from "vue";
import axios from "axios";
import type { Node, Edge } from "@vue-flow/core";
import type {
  BlockMetadata,
  BlockDefinition,
  BlockNodeData,
} from "../types/schema";

const API_BASE = "http://192.168.192.201:8000/api";

export const useEditorStore = defineStore("editor", () => {
  const catalog = ref<BlockMetadata[]>([]);
  const nodes = ref<Node<BlockNodeData>[]>([]);
  const edges = ref<Edge[]>([]);

  // 获取组件库列表
  const fetchCategories = async () => {
    try {
      const res = await axios.get(`${API_BASE}/blocks/categories`);
      return res.data.data as string[];
    } catch (e) {
      console.error("Failed to fetch categories", e);
      return [];
    }
  };

  const fetchCatalog = async () => {
    try {
      const res = await axios.get(`${API_BASE}/blocks/catalog`);
      catalog.value = res.data.data;
    } catch (e) {
      console.error("Failed to fetch catalog", e);
    }
  };

  const fetchConfigSchema = async (typeId: string): Promise<any> => {
    const meta = catalog.value.find((c) => c.type_id === typeId);
    if (meta) {
      return meta.config_schema;
    }
    throw new Error(`Block type_id ${typeId} not found in catalog`);
  };

  // 获取具体的 Block 定义 (计算端口)
  const fetchDefinition = async (
    typeId: string,
    configData: any
  ): Promise<BlockDefinition> => {
    // 检查是否是本地静态定义的（比如 Configless Block 或 System IO）
    const meta = catalog.value.find((c) => c.type_id === typeId);
    if (meta?.is_configless && meta.static_definition) {
      return meta.static_definition;
    }

    // 调用后端计算
    const res = await axios.post(`${API_BASE}/blocks/definition`, {
      type_id: typeId,
      config_data: configData,
    });
    return res.data.data;
  };

  // 校验系统
  const validateSystem = async () => {
    const payload = {
      name: "MySystem",
      blocks: nodes.value.map((n) => ({
        name: n.id,
        type_id: n.data?.type_id,
        config: n.data?.config,
        ui_data: { x: n.position.x, y: n.position.y },
      })),
      connections: edges.value.map((e) => ({
        src_block: e.source,
        src_port: e.sourceHandle,
        tgt_block: e.target,
        tgt_port: e.targetHandle,
      })),
    };

    const res = await axios.post(`${API_BASE}/system/validate`, {
      system: payload,
    });
    alert(res.data.message);
  };

  return {
    catalog,
    nodes,
    edges,
    fetchCategories,
    fetchCatalog,
    fetchConfigSchema,
    fetchDefinition,
    validateSystem,
  };
});
