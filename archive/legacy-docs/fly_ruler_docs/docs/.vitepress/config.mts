import { defineConfig } from "vitepress";
import texmath from "markdown-it-texmath";
import katex from "katex";

export default defineConfig({
  title: "FlyRuler",
  description: "飞行器动力学建模、仿真与数据检查工具链文档",
  lang: "zh-CN",
  markdown: {
    config: (md) => {
      md.use(texmath, { engine: katex });
    },
  },
  head: [
    [
      "link",
      {
        rel: "stylesheet",
        href: "/katex.min.css",
      },
    ],
  ],
  themeConfig: {
    logo: "/fly_ruler.svg",
    nav: [
      { text: "用户手册", link: "/guide/" },
      { text: "开发者手册", link: "/dev/" },
      { text: "API 参考", link: "/api/" },
    ],
    sidebar: {
      "/guide/": [
        {
          text: "用户手册",
          items: [
            { text: "概览", link: "/guide/" },
            { text: "快速开始", link: "/guide/quickstart" },
            { text: "环境搭建", link: "/guide/installation" },
            { text: "端到端工作流", link: "/guide/workflow" },
            { text: "系统搭建", link: "/guide/system-building" },
            { text: "可微建模", link: "/guide/differentiable-modeling" },
            { text: "System Jacobian", link: "/guide/system-jacobian" },
            { text: "飞机模型实践", link: "/guide/aircraft-modeling" },
          ],
        },
        {
          text: "Block 参考",
          collapsed: false,
          items: [
            { text: "Block 总览", link: "/guide/blocks/" },
            {
              text: "Physics",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/blocks/physics/" },
                {
                  text: "RigidBody 6DOF",
                  link: "/guide/blocks/physics/rigid-body-6dof",
                },
                {
                  text: "ConstantGravity",
                  link: "/guide/blocks/physics/constant-gravity",
                },
                {
                  text: "WGS84Gravity",
                  link: "/guide/blocks/physics/wgs84-gravity",
                },
                {
                  text: "GroundContact",
                  link: "/guide/blocks/physics/ground-contact",
                },
              ],
            },
            {
              text: "Wind",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/blocks/wind/" },
                { text: "SteadyWind", link: "/guide/blocks/wind/steady-wind" },
                { text: "WindShear", link: "/guide/blocks/wind/wind-shear" },
                {
                  text: "DrydenTurbulence",
                  link: "/guide/blocks/wind/dryden-turbulence",
                },
              ],
            },
            {
              text: "Continuous Systems",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/blocks/continuous-systems/" },
                {
                  text: "StateSpace",
                  link: "/guide/blocks/continuous-systems/state-space",
                },
                {
                  text: "TransferFunction",
                  link: "/guide/blocks/continuous-systems/transfer-function",
                },
                {
                  text: "Integrator",
                  link: "/guide/blocks/continuous-systems/integrator",
                },
                {
                  text: "Derivative",
                  link: "/guide/blocks/continuous-systems/derivative",
                },
                {
                  text: "ZeroPole",
                  link: "/guide/blocks/continuous-systems/zero-pole",
                },
              ],
            },
            {
              text: "Actuators",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/blocks/actuators/" },
                {
                  text: "SimpleActuator",
                  link: "/guide/blocks/actuators/simple-actuator",
                },
              ],
            },
            {
              text: "Discrete Systems",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/blocks/discrete-systems/" },
                { text: "Delay", link: "/guide/blocks/discrete-systems/delay" },
                {
                  text: "Memory",
                  link: "/guide/blocks/discrete-systems/memory",
                },
              ],
            },
          ],
        },
        {
          text: "函数库",
          collapsed: false,
          items: [
            { text: "库总览", link: "/guide/libs/" },
            { text: "atmosphere", link: "/guide/libs/atmosphere" },
            { text: "coordinates", link: "/guide/libs/coordinates" },
            { text: "rotation", link: "/guide/libs/rotation" },
            {
              text: "linear_system",
              collapsed: true,
              items: [
                { text: "概览", link: "/guide/libs/linear_system/" },
                {
                  text: "canonical",
                  link: "/guide/libs/linear_system/canonical",
                },
                {
                  text: "analysis",
                  link: "/guide/libs/linear_system/analysis",
                },
                { text: "design", link: "/guide/libs/linear_system/design" },
                {
                  text: "transform",
                  link: "/guide/libs/linear_system/transform",
                },
              ],
            },
            { text: "units", link: "/guide/libs/units" },
          ],
        },
        {
          text: "运行时工具",
          collapsed: true,
          items: [
            { text: "概览", link: "/guide/runtime" },
            { text: "Recorder", link: "/guide/runtime/recorder" },
            { text: "Simulation Loop", link: "/guide/runtime/loop" },
            { text: "TrimSolver", link: "/guide/runtime/trim-solver" },
            {
              text: "LinearizationSolver",
              link: "/guide/runtime/linearization-solver",
            },
          ],
        },
        {
          text: "模型库",
          collapsed: false,
          items: [
            { text: "概览", link: "/guide/models/" },
            { text: "fr_quad", link: "/guide/models/fr-quad" },
            { text: "fr_gtm", link: "/guide/models/fr-gtm" },
            { text: "fr_f16", link: "/guide/models/fr-f16" },
            { text: "fr_evtol（实验性）", link: "/guide/models/fr-evtol" },
          ],
        },
        {
          text: "RL 环境",
          items: [
            { text: "训练与恢复指南", link: "/guide/env" },
            { text: "环境与 Rollout API", link: "/api/env-api" },
            { text: "算法与网络 API", link: "/api/rl-algorithms-api" },
            { text: "训练基础设施 API", link: "/api/rl-training-api" },
          ],
        },
        {
          text: "参考",
          items: [
            { text: "建模约定", link: "/guide/conventions" },
            { text: "Plot 工具", link: "/guide/plot" },
            { text: "Graph 工具", link: "/guide/graph" },
            { text: "Stick 工具", link: "/guide/stick" },
            { text: "PX4 SDK", link: "/guide/px4" },
          ],
        },
      ],
      "/dev/": [
        {
          text: "开发者手册",
          items: [
            { text: "概览", link: "/dev/" },
            { text: "AI Coding", link: "/dev/ai-coding" },
            { text: "事实与术语库", link: "/dev/itemark" },
            { text: "系统架构", link: "/dev/architecture" },
            { text: "部署指南", link: "/dev/deployment" },
          ],
        },
        {
          text: "内核 (fly_ruler_core)",
          collapsed: false,
          items: [
            { text: "内核概览", link: "/dev/core/" },
            { text: "拓扑模型", link: "/dev/core/model" },
            { text: "分析管线", link: "/dev/core/analysis" },
            { text: "Python 绑定 (FFI)", link: "/dev/core/ffi" },
            { text: "编译器", link: "/dev/core/compiler" },
            { text: "Codegen 架构", link: "/dev/core/codegen" },
            { text: "编译产物与缓存", link: "/dev/core/artifacts" },
            { text: "JAX Runtime", link: "/dev/core/jax-runtime" },
          ],
        },
        {
          text: "标准库 (fly_ruler_std)",
          collapsed: false,
          items: [
            { text: "标准库架构", link: "/dev/std/" },
            { text: "后端抽象", link: "/dev/std/backend" },
            { text: "Block 开发", link: "/dev/std/block-dev" },
            { text: "积分器与流形约束", link: "/dev/std/integrator" },
            { text: "Block 声明与发现", link: "/dev/std/registry" },
          ],
        },
        {
          text: "Plot 工具",
          items: [{ text: "Plot 开发", link: "/dev/plot-dev" }],
        },
        {
          text: "Graph 工具",
          items: [{ text: "Graph 开发", link: "/dev/graph-dev" }],
        },
        {
          text: "Stick 工具",
          items: [{ text: "fly_stick", link: "/dev/stick" }],
        },
        {
          text: "协议运行时",
          items: [{ text: "fly_ruler_proto", link: "/dev/proto" }],
        },
        {
          text: "PX4 SDK",
          items: [{ text: "fly_ruler_px4", link: "/dev/px4" }],
        },
      ],
      "/api/": [
        {
          text: "API 参考",
          items: [
            { text: "概览", link: "/api/" },
            { text: "Core Python API", link: "/api/core-api" },
            { text: "Std Python API", link: "/api/std-api" },
            { text: "RL 环境与 Rollout API", link: "/api/env-api" },
            { text: "RL 算法与网络 API", link: "/api/rl-algorithms-api" },
            { text: "RL 训练基础设施 API", link: "/api/rl-training-api" },
            { text: "Plot HTTP API", link: "/api/plot-api" },
            { text: "Graph HTTP API", link: "/api/graph-api" },
            { text: "Stick Python API", link: "/api/stick-api" },
            { text: "Proto Runtime API", link: "/api/proto-api" },
            { text: "PX4 Python API", link: "/api/px4-api" },
          ],
        },
      ],
    },
    socialLinks: [],
    search: {
      provider: "local",
    },
  },
});
