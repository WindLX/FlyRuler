import type { DefaultTheme } from "vitepress";
import { manuals } from "./manuals.mts";

// 手册保留原 URL；顶栏归属按手册入口判定，而不是按 /guide/ 一概归入深度指南。
const handbook = { text: "模型与集成总览", link: "/guide/handbooks" };
const handbookGroups = [
  {
    text: "飞行器模型",
    items: [
      { text: "quad · 四旋翼", link: "/guide/components/quad" },
      { text: "GTM · 运输机", link: "/guide/components/gtm" },
      { text: "F-16 · 气动查表模型", link: "/guide/components/f16" },
      { text: "eVTOL · 垂直起降模型", link: "/guide/components/evtol" },
    ],
  },
  {
    text: "外部系统集成",
    items: [
      { text: "proto · 遥测、视景与回放", link: "/guide/components/proto" },
      {
        text: "fly_stick · 接入实体操纵杆",
        link: "/guide/components/fly_stick",
      },
      { text: "ROS 2 · 部署模型节点", link: "/guide/components/ros2" },
    ],
  },
];
const handbookRoutes = [
  handbook,
  ...handbookGroups.flatMap((group) => group.items),
]
  .map((item) => item.link.slice("/guide/".length))
  .join("|");
const handbookMatch = `(?:${handbookRoutes})(?:/|$)`;

export const nav: DefaultTheme.NavItem[] = [
  { text: "快速上手", link: "/start/", activeMatch: "^/start/" },
  {
    text: "深度指南",
    link: "/guide/",
    activeMatch: `^/guide/(?!${handbookMatch})`,
  },
  {
    text: "模型与集成",
    items: [handbook, ...handbookGroups],
    activeMatch: `^/guide/${handbookMatch}`,
  },
  { text: "示例", link: "/examples/", activeMatch: "^/examples/" },
  { text: "API", link: "/api/", activeMatch: "^/api/" },
  { text: "参考", link: "/reference/", activeMatch: "^/reference/" },
  { text: "开发者", link: "/dev/", activeMatch: "^/dev/" },
];

function group(
  text: string,
  pages: [string, string][],
  collapsed?: boolean,
): DefaultTheme.SidebarItem {
  return {
    text,
    collapsed,
    items: pages.map(([text, link]) => ({ text, link })),
  };
}

export const readerSidebars: DefaultTheme.SidebarMulti = {
  "/start/": [
    group("快速上手", [
      ["安装 FlyRuler", "/start/installation"],
      ["跑出第一条响应曲线", "/start/"],
      ["离线阅读文档", "/start/local-docs"],
    ]),
  ],
  "/guide/handbooks": [
    { text: "模型与集成", items: [handbook] },
    ...handbookGroups,
  ],
  "/guide/": [
    group("声明与组合", [
      ["指南导读", "/guide/"],
      ["从方程到信号", "/guide/concepts/modeling"],
      ["组装和连接模型", "/guide/modeling/compose"],
      ["复用标准块", "/guide/modeling/standard-blocks"],
      ["表达式与查表", "/guide/modeling/expressions"],
      ["信号数学与形状", "/guide/modeling/signal-math"],
      ["接入自定义算子", "/guide/modeling/operators"],
      ["工程最佳实践", "/guide/best-practices"],
    ]),
    group(
      "运行与时序",
      [
        ["设置初值与输入", "/guide/runtime/run"],
        ["混合状态的采样时刻", "/guide/concepts/state-timing"],
        ["编排仿真循环", "/guide/runtime/loops"],
        ["封装环境接口", "/guide/runtime/environments"],
      ],
      true,
    ),
    group(
      "记录与观察",
      [
        ["记录与回读", "/guide/runtime/recording"],
        ["查看模型连线", "/guide/observe/graph"],
        ["绘制与比较曲线", "/guide/observe/plot"],
      ],
      true,
    ),
    group(
      "物理与工作点分析",
      [
        ["坐标、载荷与大气", "/guide/analysis/physics"],
        ["分析线性系统", "/guide/analysis/linear-systems"],
        ["求配平点与线性化", "/guide/analysis/trim-linearize"],
      ],
      true,
    ),
    group(
      "编译与交付",
      [
        ["选择数值后端", "/guide/concepts/compilation"],
        ["设置编译选项", "/guide/delivery/compile-options"],
        ["保存与导出产物", "/guide/delivery/artifacts"],
        ["控制编译开销", "/guide/delivery/compile-budget"],
        ["扩展后端", "/guide/delivery/extend"],
      ],
      true,
    ),
    group(
      "排查问题",
      [
        ["声明与编译", "/guide/diagnostics/modeling"],
        ["运行与数值", "/guide/diagnostics/runtime"],
      ],
      true,
    ),
    group(
      "核心与标准库",
      [
        ["core 能力索引", "/guide/components/core"],
        ["std 能力索引", "/guide/components/std"],
      ],
      true,
    ),
  ],
  ...manuals,
  "/examples/": [
    group("选择案例", [["示例总览", "/examples/"]]),
    group("飞行器模型", [
      ["四旋翼：自由落体与触地", "/examples/aircraft/quad"],
      ["GTM：配平与线性化", "/examples/aircraft/gtm"],
      ["F-16：标称轨迹回读", "/examples/aircraft/f16"],
    ]),
    group("仿真与数据", [
      ["比较不同增益的轨迹", "/examples/gain-sweep"],
      ["混合系统的十步响应", "/examples/hybrid-system"],
      ["同步、批量与异步记录", "/examples/record-trajectories"],
      ["从记录画两条曲线", "/examples/plot-record"],
    ]),
    group("更多教学源码", [["按任务查找脚本", "/examples/scripts"]]),
  ],
  "/reference/": [
    group("术语与诊断", [
      ["术语表", "/reference/"],
      ["按现象查错", "/reference/errors/"],
      ["Python 错误码", "/reference/errors/python"],
      ["模型检查诊断", "/reference/errors/model-checks"],
    ]),
  ],
};
