import { defineConfig } from "vitepress";

export default defineConfig({
  title: "FlyRuler",
  description: "Flight modeling, simulation, and result inspection workspace",
  lang: "zh-CN",
  themeConfig: {
    nav: [
      { text: "概览", link: "/" },
      { text: "快速开始", link: "/getting-started" },
      { text: "开发", link: "/development" },
      { text: "部署", link: "/deployment" },
    ],
    sidebar: [
      {
        text: "项目文档",
        items: [
          { text: "项目概览", link: "/" },
          { text: "快速开始", link: "/getting-started" },
          { text: "系统架构", link: "/architecture" },
          { text: "fly_ruler_core", link: "/core" },
          { text: "fly_ruler_plot", link: "/plot" },
          { text: "API 概览", link: "/api" },
          { text: "部署指南", link: "/deployment" },
          { text: "开发指南", link: "/development" },
        ],
      },
      {
        text: "fly_ruler_std",
        items: [
          { text: "Standard Library Overview", link: "/std" },
          { text: "Modeling Conventions", link: "/std/conventions" },
        ],
      },
      {
        text: "Block Libraries",
        items: [
          { text: "Actuators", link: "/std/blocks/actuators" },
          { text: "SimpleActuator", link: "/std/blocks/simple-actuator" },
          { text: "Connections", link: "/std/blocks/connections" },
          { text: "Mux", link: "/std/blocks/mux" },
          { text: "Demux", link: "/std/blocks/demux" },
          { text: "Selector", link: "/std/blocks/selector" },
          { text: "Continuous Systems", link: "/std/blocks/continuous-systems" },
          { text: "StateSpace", link: "/std/blocks/state-space" },
          { text: "Discrete Systems", link: "/std/blocks/discrete-systems" },
          { text: "Delay", link: "/std/blocks/delay" },
          { text: "Memory", link: "/std/blocks/memory" },
          { text: "Physics", link: "/std/blocks/physics" },
          { text: "ConstantGravity", link: "/std/blocks/constant-gravity" },
          { text: "WGS84Gravity", link: "/std/blocks/wgs84-gravity" },
          { text: "RigidBody6DOF", link: "/std/blocks/rigid-body-6dof" },
          { text: "Wind", link: "/std/blocks/wind" },
          { text: "WindShear", link: "/std/blocks/wind-shear" },
          { text: "SteadyWind", link: "/std/blocks/steady-wind" },
          { text: "DrydenTurbulence", link: "/std/blocks/dryden-turbulence" },
        ],
      },
      {
        text: "Function Libraries",
        items: [
          { text: "Libraries Overview", link: "/std/libs/overview" },
          { text: "atmosphere", link: "/std/libs/atmosphere" },
          { text: "coordinates", link: "/std/libs/coordinates" },
          { text: "linear", link: "/std/libs/linear" },
          { text: "rotation", link: "/std/libs/rotation" },
          { text: "units", link: "/std/libs/units" },
        ],
      },
    ],
    socialLinks: [],
    search: {
      provider: "local",
    },
  },
});
