import type { DefaultTheme } from "vitepress";

export const manuals: DefaultTheme.SidebarMulti = {
  "/guide/components/ros2": [
    {
      text: "ROS 2 · 部署模型节点",
      items: [
        { text: "手册导读", link: "/guide/components/ros2" },
        { text: "从模型生成源码包", link: "/guide/components/ros2/generate" },
        { text: "构建并启动节点", link: "/guide/components/ros2/build" },
        { text: "配置与激活实例", link: "/guide/components/ros2/configure" },
        {
          text: "发送指令、观察与录包",
          link: "/guide/components/ros2/observe",
        },
        {
          text: "交付安装树与运行多实例",
          link: "/guide/components/ros2/deploy",
        },
      ],
    },
  ],
  "/guide/components/proto": [
    {
      text: "连接遥测与回放服务",
      items: [
        {
          text: "概览",
          link: "/guide/components/proto",
        },
        {
          text: "安装与准备",
          link: "/guide/components/proto/01-install",
        },
        {
          text: "五分钟跑通",
          link: "/guide/components/proto/02-quickstart",
        },
        {
          text: "控制台使用",
          link: "/guide/components/proto/03-console",
        },
        {
          text: "用 client 控制飞行",
          link: "/guide/components/proto/04-control",
        },
        {
          text: "遥测与图表",
          link: "/guide/components/proto/05-telemetry",
        },
        {
          text: "会话与回放",
          link: "/guide/components/proto/06-sessions",
        },
        {
          text: "排障",
          link: "/guide/components/proto/07-troubleshooting",
        },
        {
          text: "独立服务端",
          link: "/guide/components/proto/08-standalone-server",
        },
      ],
    },
  ],
  "/guide/components/fly_stick": [
    {
      text: "接入操纵杆",
      items: [
        {
          text: "概览",
          link: "/guide/components/fly_stick",
        },
        {
          text: "安装",
          link: "/guide/components/fly_stick/01-install",
        },
        {
          text: "枚举设备",
          link: "/guide/components/fly_stick/02-enumerate-devices",
        },
        {
          text: "设备描述",
          link: "/guide/components/fly_stick/03-device-description",
        },
        {
          text: "设备池",
          link: "/guide/components/fly_stick/04-device-pool",
        },
        {
          text: "按键模式",
          link: "/guide/components/fly_stick/05-button-modes",
        },
        {
          text: "模型集成",
          link: "/guide/components/fly_stick/06-model-integration",
        },
        {
          text: "排障",
          link: "/guide/components/fly_stick/07-troubleshooting",
        },
      ],
    },
  ],
  "/guide/components/quad": [
    {
      text: "四旋翼模型手册",
      items: [
        {
          text: "概览",
          link: "/guide/components/quad",
        },
        {
          text: "组装与配置",
          link: "/guide/components/quad/01-build",
        },
        {
          text: "初值、输入与参数",
          link: "/guide/components/quad/02-state-input",
        },
        {
          text: "推进与记录",
          link: "/guide/components/quad/03-simulate",
        },
        {
          text: "地面、风与扰动",
          link: "/guide/components/quad/04-scenarios",
        },
        {
          text: "配平、线性化与后端对比",
          link: "/guide/components/quad/05-analysis",
        },
        {
          text: "排障",
          link: "/guide/components/quad/06-troubleshooting",
        },
      ],
    },
  ],
  "/guide/components/gtm": [
    {
      text: "GTM 模型手册",
      items: [
        {
          text: "概览",
          link: "/guide/components/gtm",
        },
        {
          text: "尺度、构型与组装",
          link: "/guide/components/gtm/01-build",
        },
        {
          text: "初值、输入与参数",
          link: "/guide/components/gtm/02-state-input",
        },
        {
          text: "推进与记录",
          link: "/guide/components/gtm/03-simulate",
        },
        {
          text: "地面、风与扰动",
          link: "/guide/components/gtm/04-scenarios",
        },
        {
          text: "配平、线性化与后端对比",
          link: "/guide/components/gtm/05-analysis",
        },
        {
          text: "排障",
          link: "/guide/components/gtm/06-troubleshooting",
        },
      ],
    },
  ],
  "/guide/components/f16": [
    {
      text: "F-16 模型手册",
      items: [
        {
          text: "概览",
          link: "/guide/components/f16",
        },
        {
          text: "组装与编译",
          link: "/guide/components/f16/01-build",
        },
        {
          text: "初值、输入与参数",
          link: "/guide/components/f16/02-state-input",
        },
        {
          text: "推进与记录",
          link: "/guide/components/f16/03-simulate",
        },
        {
          text: "地面、风与扰动",
          link: "/guide/components/f16/04-scenarios",
        },
        {
          text: "配平、线性化与后端对比",
          link: "/guide/components/f16/05-analysis",
        },
        {
          text: "排障",
          link: "/guide/components/f16/06-troubleshooting",
        },
      ],
    },
  ],
  "/guide/components/evtol": [
    {
      text: "eVTOL 骨架手册",
      items: [
        {
          text: "概览",
          link: "/guide/components/evtol",
        },
        {
          text: "组装与编译",
          link: "/guide/components/evtol/01-build",
        },
        {
          text: "初值、输入与参数",
          link: "/guide/components/evtol/02-state-input",
        },
        {
          text: "推进与记录",
          link: "/guide/components/evtol/03-simulate",
        },
        {
          text: "能力边界与扩展",
          link: "/guide/components/evtol/04-boundaries",
        },
      ],
    },
  ],
};
