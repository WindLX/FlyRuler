import type { DefaultTheme } from "vitepress";

export const developer: DefaultTheme.SidebarItem[] = [
  {
    text: "开发者手册",
    items: [
      { text: "架构与分层", link: "/dev/" },
      { text: "维护文档站", link: "/dev/publishing" },
      {
        text: "Python 数据对象规范",
        link: "/dev/python-data-models",
      },
      {
        text: "Python 模块与注释规范",
        link: "/dev/python-module-conventions",
      },
    ],
  },
  {
    text: "组件",
    collapsed: false,
    items: [
      {
        text: "core",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/core",
          },
          {
            text: "架构与分层",
            link: "/dev/components/core/01-architecture",
          },
          {
            text: "系统架构与阶段契约",
            link: "/dev/components/core/19-system-architecture",
          },
          {
            text: "声明与 IR",
            link: "/dev/components/core/02-declaration-ir",
            collapsed: false,
            items: [
              {
                text: "上下文与实例构建",
                link: "/dev/components/core/07-declaration-build",
              },
            ],
          },
          {
            text: "编译与计划",
            link: "/dev/components/core/03-compile-plan",
            collapsed: false,
            items: [
              {
                text: "检查、布局与执行计划",
                link: "/dev/components/core/08-plan-pipeline",
              },
            ],
          },
          {
            text: "后端与代码生成",
            link: "/dev/components/core/04-backends-codegen",
            collapsed: false,
            items: [
              {
                text: "lowering 与生成链",
                link: "/dev/components/core/09-backend-lowering",
              },
              {
                text: "固定步长积分",
                link: "/dev/components/core/18-integrator",
              },
            ],
          },
          {
            text: "运行时与产物",
            link: "/dev/components/core/05-runtime-artifacts",
            collapsed: false,
            items: [
              {
                text: "变量视图与运行 ABI",
                link: "/dev/components/core/10-runtime-abi",
              },
              {
                text: "产物与缓存生命周期",
                link: "/dev/components/core/11-artifact-lifecycle",
              },
              {
                text: "产物类型契约",
                link: "/dev/components/core/20-artifact-contracts",
              },
            ],
          },
          {
            text: "扩展 core",
            link: "/dev/components/core/06-extending",
            collapsed: false,
            items: [
              {
                text: "诊断与开发验证",
                link: "/dev/components/core/12-diagnostics-verification",
              },
              {
                text: "插值性能基准",
                link: "/dev/components/core/13-interpolation-benchmarks",
              },
              {
                text: "用户算子的 IR 与后端绑定",
                link: "/dev/components/core/14-operators",
              },
              {
                text: "编译资源治理",
                link: "/dev/components/core/15-compilation-resources",
              },
            ],
          },
        ],
      },
      {
        text: "std",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/std",
          },
          {
            text: "架构与分层",
            link: "/dev/components/std/01-architecture",
          },
          {
            text: "块实现",
            link: "/dev/components/std/02-blocks",
            collapsed: false,
            items: [
              {
                text: "配置与声明生命周期",
                link: "/dev/components/std/09-block-lifecycle",
              },
              {
                text: "物理与数值约定",
                link: "/dev/components/std/10-physics-conventions",
              },
            ],
          },
          {
            text: "运行时工具",
            link: "/dev/components/std/03-runtime",
            collapsed: false,
            items: [
              {
                text: "环境包装",
                link: "/dev/components/std/06-runtime-env",
              },
              {
                text: "循环与任务",
                link: "/dev/components/std/07-runtime-loop",
              },
              {
                text: "记录器与 Parquet 布局",
                link: "/dev/components/std/08-runtime-record",
              },
            ],
          },
          {
            text: "库与求解器",
            link: "/dev/components/std/04-libs-solvers",
            collapsed: false,
            items: [
              {
                text: "配平与线性化流程",
                link: "/dev/components/std/11-working-point-solvers",
              },
            ],
          },
          {
            text: "扩展 std",
            link: "/dev/components/std/05-extending",
          },
        ],
      },
      {
        text: "ROS 2",
        items: [
          {
            text: "开发入口",
            link: "/dev/components/ros2",
          },
          {
            text: "架构与源码分层",
            link: "/dev/components/ros2/01-architecture",
          },
          {
            text: "实时准入与验证",
            link: "/dev/components/ros2/02-realtime-and-verification",
          },
          {
            text: "fr_quad HITL 台架",
            link: "/dev/components/ros2-hitl",
          },
        ],
      },
      {
        text: "graph",
        link: "/dev/components/graph",
      },
      {
        text: "plot",
        collapsed: false,
        items: [
          {
            text: "架构与接口",
            link: "/dev/components/plot",
          },
        ],
      },
      {
        text: "proto",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/proto",
          },
          {
            text: "架构总览",
            link: "/dev/components/proto/01-architecture",
          },
          {
            text: "Python 绑定",
            link: "/dev/components/proto/02-python-binding",
          },
          {
            text: "控制台前端",
            link: "/dev/components/proto/03-console-frontend",
          },
          {
            text: "MSFS 绑定",
            link: "/dev/components/proto/04-msfs-binding",
          },
          {
            text: "扩展与验证",
            link: "/dev/components/proto/05-extending",
          },
          {
            text: "高级专题",
            collapsed: false,
            items: [
              {
                text: "wire schema 与兼容规则",
                link: "/dev/components/proto/advanced/wire-schema",
              },
              {
                text: "UDP 会话与可靠性",
                link: "/dev/components/proto/advanced/udp-session",
              },
              {
                text: "存储与回放",
                link: "/dev/components/proto/advanced/storage-playback",
              },
              {
                text: "管理服务与路由",
                link: "/dev/components/proto/advanced/management-api",
              },
              {
                text: "内核分层与并发",
                link: "/dev/components/proto/advanced/kernel-concurrency",
              },
            ],
          },
          {
            text: "接口参考",
            link: "/dev/components/proto/api",
          },
        ],
      },
      {
        text: "fly_stick",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/fly_stick",
          },
          {
            text: "架构与分层",
            link: "/dev/components/fly_stick/01-architecture",
          },
          {
            text: "实现细节",
            link: "/dev/components/fly_stick/02-implementation",
          },
          {
            text: "描述契约",
            link: "/dev/components/fly_stick/03-device-description-contract",
          },
          {
            text: "扩展点",
            link: "/dev/components/fly_stick/04-extending",
          },
          {
            text: "接口参考",
            link: "/dev/components/fly_stick/api",
          },
        ],
      },
      {
        text: "docs",
        link: "/dev/components/docs",
      },
    ],
  },
  {
    text: "模型",
    collapsed: false,
    items: [
      {
        text: "quad",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/quad",
          },
          {
            text: "装配与语义边界",
            link: "/dev/components/quad/01-architecture",
          },
          {
            text: "块方程与参数化",
            link: "/dev/components/quad/02-blocks-config",
          },
          {
            text: "验证与扩展",
            link: "/dev/components/quad/03-verification",
          },
        ],
      },
      {
        text: "gtm",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/gtm",
          },
          {
            text: "装配与语义边界",
            link: "/dev/components/gtm/01-architecture",
          },
          {
            text: "块方程与气动数据",
            link: "/dev/components/gtm/02-aero-data",
          },
          {
            text: "验证与扩展",
            link: "/dev/components/gtm/03-verification",
          },
        ],
      },
      {
        text: "f16",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/f16",
          },
          {
            text: "装配与语义边界",
            link: "/dev/components/f16/01-architecture",
          },
          {
            text: "气动数据与块方程",
            link: "/dev/components/f16/02-aero-data",
          },
          {
            text: "验证与扩展",
            link: "/dev/components/f16/03-verification",
          },
        ],
      },
      {
        text: "evtol",
        collapsed: false,
        items: [
          {
            text: "概览",
            link: "/dev/components/evtol",
          },
          {
            text: "装配与语义边界",
            link: "/dev/components/evtol/01-architecture",
          },
          {
            text: "块方程与配置",
            link: "/dev/components/evtol/02-blocks-config",
          },
          {
            text: "验证与扩展",
            link: "/dev/components/evtol/03-verification",
          },
        ],
      },
    ],
  },
];
