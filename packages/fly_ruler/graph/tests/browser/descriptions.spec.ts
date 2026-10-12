import { expect, type Page, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { SystemData } from "../../src/types/index";

const detailedDescription = [
  "## 模型说明",
  "",
  "这是包含 **粗体**、*强调*、`Root.plant::u` 与 [KaTeX 文档](https://katex.org/docs/options) 的说明。",
  "保留单行换行，并包含行内数学：" +
  String.raw`$\mathbf{F}=m\mathbf{a}$ 与 \(\alpha+\beta\)。`,
  "",
  ...Array.from(
    { length: 6 },
    () =>
      "这一长段解释输入、坐标系与模型假设。".repeat(18) + "长标识符：" +
      "flight_controller_parameter_".repeat(15),
  ),
  "",
  "- 输入为归一化控制量。",
  "- 输出使用国际单位制。",
  "  1. 先计算气动力。",
  "  2. 再计算力矩。",
  "",
  "> **假设**：忽略结构变形，保持刚体动力学。",
  "",
  "$$",
  String
    .raw`\begin{aligned}\dot{\mathbf{x}}&=\mathbf{A}\mathbf{x}+\mathbf{B}\mathbf{u}\\\mathbf{y}&=\mathbf{C}\mathbf{x}+\mathbf{D}\mathbf{u}\end{aligned}`,
  "$$",
  "",
  String
    .raw`\[\mathbf{R}=\begin{bmatrix}1&0&0\\0&\cos\phi&-\sin\phi\\0&\sin\phi&\cos\phi\end{bmatrix}\]`,
  "",
  "$$" +
  String
    .raw`\sum_{i=1}^{20}\frac{\partial f_i}{\partial x_i}=\alpha+\beta+\gamma+\delta+\epsilon+\zeta+\eta+\theta+\iota+\kappa+\lambda+\mu+\nu+\xi+\pi+\rho+\sigma+\tau+\upsilon+\phi+\chi+\psi+\omega` +
  "$$",
  "",
  "长行内公式：$" +
  String
    .raw`\alpha+\beta+\gamma+\delta+\epsilon+\zeta+\eta+\theta+\iota+\kappa+\lambda+\mu+\nu+\xi+\pi+\rho+\sigma+\tau+\upsilon+\phi+\chi+\psi+\omega` +
  "$。",
  "",
  "| 变量 | 输入 | 输出 | 坐标系 | 单位 | 约束 | 来源 |",
  "| --- | --- | --- | --- | --- | --- | --- |",
  "| thrust_command | control_input | propeller_force | body_FRD | newton | positive | actuator_model |",
  "",
  "```python",
  'value = "$x$ <b>literal</b>"  # ' + "long_code_identifier_".repeat(25),
  "```",
  "",
  "```math",
  String.raw`\int_0^T u(t)\,dt`,
  "```",
  "",
  "<b>原生 HTML 保持文字</b> [无效链接](javascript:alert%281%29)",
  "",
  "公式输入错误：" + String.raw`$\frac{1}{$`,
  "",
  "**说明结束**。",
].join("\n");

function describedSystem(): SystemData {
  const system: SystemData = JSON.parse(
    readFileSync(
      new URL("../../test_data/test_system.json", import.meta.url),
      "utf8",
    ),
  );
  system.description = detailedDescription;
  const plant = system.blocks["Root.plant"]!;
  plant.description = detailedDescription;
  for (const group of [plant.inputs, plant.outputs, plant.states]) {
    for (const port of Object.values(group)) {
      port.description = detailedDescription;
    }
  }
  for (const port of [...system.system_inputs, ...system.system_outputs]) {
    port.description = detailedDescription;
  }
  const child = structuredClone(system);
  child.name = "inner";
  child.blocks = { "Root.inner.plant": structuredClone(plant) };
  for (
    const group of [
      child.blocks["Root.inner.plant"]!.inputs,
      child.blocks["Root.inner.plant"]!.outputs,
      child.blocks["Root.inner.plant"]!.states,
    ]
  ) {
    for (const port of Object.values(group)) {
      port.path = port.path.replace("Root.plant", "Root.inner.plant");
    }
  }
  child.system_inputs[0]!.path = "Root.inner::command";
  child.system_outputs[0]!.path = "Root.inner::response";
  child.connections = [
    { src: "Root.inner::command", dst: "Root.inner.plant::u" },
    { src: "Root.inner.plant::y", dst: "Root.inner::response" },
  ];
  system.subsystems = [child];
  system.connections.push({ src: "Root::command", dst: "Root.inner::command" });
  return system;
}

async function openFixture(page: Page, system = describedSystem()) {
  await page.route("**/api/system", (route) => route.fulfill({ json: system }));
  await page.goto("/");
  await page.locator('.vue-flow__node[data-id="Root.plant"]').waitFor();
}

for (const theme of ["light", "dark"]) {
  test(`complex long Markdown and KaTeX fit narrow panels in ${theme} theme`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.addInitScript((theme) => {
      localStorage.setItem("fr-graph-theme", theme);
      localStorage.setItem("fr-graph-left-panel-width", "220");
      localStorage.setItem("fr-graph-right-panel-width", "240");
    }, theme);
    await openFixture(page);
    const overview = page.locator(
      "#system-overview-panel .description-markdown",
    ).first();
    await expect(overview.locator("h2")).toHaveText("模型说明");
    await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
    const description = page.locator("#inspector-panel .description-markdown")
      .first();
    await expect(description.getByRole("button", { name: "展开说明" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(
      await description.locator(".description-content").evaluate((node) =>
        node.clientHeight
      ),
    ).toBeLessThanOrEqual(144);
    await description.getByRole("button", { name: "展开说明" }).click();
    await expect(description.getByRole("button", { name: "收起说明" }))
      .toHaveAttribute("aria-expanded", "true");
    await expect(description.locator(".katex")).toHaveCount(7);
    await expect(description.locator(".katex-error")).toHaveCount(1);
    await expect(description.locator("pre code")).toContainText(
      "$x$ <b>literal</b>",
    );
    await expect(description.locator("pre .katex")).toHaveCount(0);
    await expect(description.locator("b,script")).toHaveCount(0);
    await expect(description.locator('a[href^="javascript:"]')).toHaveCount(0);
    await expect(
      description.locator('a[href="https://katex.org/docs/options"]'),
    ).toHaveAttribute("rel", "noopener noreferrer");
    const overflow = await page.locator("#inspector-panel").evaluate(
      (panel) => ({ client: panel.clientWidth, scroll: panel.scrollWidth }),
    );
    expect(overflow.scroll).toBeLessThanOrEqual(overflow.client + 1);
    const overviewOverflow = await page.locator("#system-overview-panel")
      .evaluate((panel) => ({
        client: panel.clientWidth,
        scroll: panel.scrollWidth,
      }));
    expect(overviewOverflow.scroll).toBeLessThanOrEqual(
      overviewOverflow.client + 1,
    );
    expect(
      await description.locator(".description-table").evaluate((node) =>
        node.scrollWidth > node.clientWidth
      ),
    ).toBe(true);
    expect(
      await description.locator("pre").evaluate((node) =>
        node.scrollWidth > node.clientWidth
      ),
    ).toBe(true);
    expect(
      await description.locator(".katex-display").evaluateAll((nodes) =>
        nodes.some((node) => node.scrollWidth > node.clientWidth)
      ),
    ).toBe(true);
    await description.getByText("说明结束", { exact: true })
      .scrollIntoViewIfNeeded();
    await expect(description.getByText("说明结束", { exact: true }))
      .toBeVisible();
    expect(await description.locator(".katex-mathml math").count())
      .toBeGreaterThan(5);
    expect(await page.evaluate(() => document.fonts.check("12px KaTeX_Main")))
      .toBe(true);
    await expect(
      page.locator(
        "#inspector-panel .meta-card-description .description-markdown",
      ).first().locator("h2"),
    ).toHaveText("模型说明");
    await description.locator(".katex-display").first()
      .scrollIntoViewIfNeeded();
    await test.info().attach(`markdown-${theme}`, {
      body: await page.screenshot({
        path: test.info().outputPath("rendering.png"),
      }),
      contentType: "image/png",
    });
    expect(errors).toEqual([]);
  });
}

test("all descriptions share rendering across ports, connections, and nested systems", async ({ page }) => {
  await openFixture(page);
  const inspector = page.locator("#inspector-panel");
  await page.locator('.vue-flow__node[data-id="__in_command"]').click();
  await expect(inspector.locator(".description-markdown h2")).toHaveText(
    "模型说明",
  );
  await page.locator('.vue-flow__node[data-id="__out_response"]').click();
  await expect(inspector.locator(".description-markdown .katex-display"))
    .toHaveCount(4);
  await page.locator(".vue-flow__edge").first().click();
  await expect(
    inspector.locator(".meta-card-description .description-markdown h2"),
  ).toHaveCount(2);
  await page.locator('.vue-flow__node[data-id="Root.inner"]').click();
  await expect(inspector.locator(".description-markdown h2").first())
    .toHaveText("模型说明");
  await page.locator('.vue-flow__node[data-id="Root.inner"]').dblclick();
  await page.locator('.vue-flow__node[data-id="Root.inner.plant"]').waitFor();
  await expect(page.locator("#system-overview-panel .description-markdown h2"))
    .toHaveText("模型说明");
  await page.locator('.vue-flow__node[data-id="Root.inner.plant"]').click();
  await expect(inspector.locator(".description-markdown .katex").first())
    .toBeAttached();
});

test("missing and empty descriptions keep legacy artifacts usable", async ({ page }) => {
  const system = describedSystem();
  delete system.description;
  system.blocks["Root.plant"]!.description = "";
  system.blocks["Root.plant"]!.inputs.u!.description = "";
  await openFixture(page, system);
  await expect(page.locator("#system-overview-panel .description-markdown"))
    .toHaveCount(0);
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
  await expect(page.locator("#inspector-panel > .description-markdown"))
    .toHaveCount(0);
  await expect(
    page.locator("#inspector-panel .meta-card").first().locator(
      ".description-markdown",
    ),
  ).toHaveCount(0);
});

test("system inputs and outputs follow branch heights without uniform vertical spacing", async ({ page }) => {
  const fixture = describedSystem();
  const base = fixture.blocks["Root.plant"]!;
  fixture.description = "分支布局核验";
  fixture.subsystems = [];
  fixture.blocks = {};
  fixture.connections = [];
  fixture.system_inputs = [];
  fixture.system_outputs = [];
  for (const [index, name] of ["short", "tall", "medium"].entries()) {
    const block = structuredClone(base);
    block.key = name;
    block.states = Object.fromEntries(
      Array.from(
        { length: [0, 12, 3][index]! },
        (
          _,
          i,
        ) => [`x${i}`, {
          ...base.states.x!,
          name: `x${i}`,
          path: `Root.${name}::x${i}`,
        }],
      ),
    );
    block.inputs.u!.path = `Root.${name}::u`;
    block.outputs.y!.path = `Root.${name}::y`;
    fixture.blocks[`Root.${name}`] = block;
    fixture.system_inputs.push({
      ...describedSystem().system_inputs[0]!,
      name: `in_${name}`,
      path: `Root::in_${name}`,
      description: "",
    });
    fixture.system_outputs.push({
      ...describedSystem().system_outputs[0]!,
      name: `out_${name}`,
      path: `Root::out_${name}`,
      description: "",
    });
    fixture.connections.push({
      src: `Root::in_${name}`,
      dst: `Root.${name}::u`,
    }, { src: `Root.${name}::y`, dst: `Root::out_${name}` });
  }
  await page.route(
    "**/api/system",
    (route) => route.fulfill({ json: fixture }),
  );
  await page.goto("/");
  await page.locator('.vue-flow__node[data-id="Root.tall"]').waitFor();
  await expect(async () => {
    for (const name of ["short", "tall", "medium"]) {
      const input = await page.locator(
        `.vue-flow__node[data-id="__in_in_${name}"] .vue-flow__handle`,
      ).boundingBox();
      const target = await page.locator(
        `.vue-flow__node[data-id="Root.${name}"] .vue-flow__handle[data-handleid="u"]`,
      ).boundingBox();
      const output = await page.locator(
        `.vue-flow__node[data-id="__out_out_${name}"] .vue-flow__handle`,
      ).boundingBox();
      const source = await page.locator(
        `.vue-flow__node[data-id="Root.${name}"] .vue-flow__handle[data-handleid="y"]`,
      ).boundingBox();
      expect(input).not.toBeNull();
      expect(target).not.toBeNull();
      expect(output).not.toBeNull();
      expect(source).not.toBeNull();
      expect(
        Math.abs(input!.y + input!.height / 2 - target!.y - target!.height / 2),
      ).toBeLessThan(15);
      expect(
        Math.abs(
          output!.y + output!.height / 2 - source!.y - source!.height / 2,
        ),
      ).toBeLessThan(15);
    }
  }).toPass();
  const positions = await page.locator(".vue-flow__node-exposedInput")
    .evaluateAll((nodes) =>
      nodes.map((node) => node.getBoundingClientRect().y).sort((a, b) => a - b)
    );
  expect(
    Math.abs((positions[1]! - positions[0]!) - (positions[2]! - positions[1]!)),
  ).toBeGreaterThan(20);
  await test.info().attach("natural-io-layout", {
    body: await page.screenshot({
      path: test.info().outputPath("rendering.png"),
    }),
    contentType: "image/png",
  });
});

test("long descriptions fold by default, expand independently, and reset on selection", async ({ page }) => {
  await openFixture(page);
  const overview = page.locator("#system-overview-panel .description-markdown")
    .first();
  await expect(overview.getByRole("button", { name: "展开说明" }))
    .toHaveAttribute("aria-expanded", "false");
  expect(
    await overview.locator(".description-content").evaluate((node) =>
      node.clientHeight
    ),
  ).toBeLessThanOrEqual(144);
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
  const description = page.locator("#inspector-panel .description-markdown")
    .first();
  const input = page.locator(
    "#inspector-panel .meta-card-description .description-markdown",
  ).first();
  await description.getByRole("button", { name: "展开说明" }).click();
  await expect(description.getByRole("button", { name: "收起说明" }))
    .toHaveAttribute("aria-expanded", "true");
  expect(
    await description.locator(".description-content").evaluate((node) =>
      node.clientHeight
    ),
  ).toBeGreaterThan(144);
  await expect(input.getByRole("button", { name: "展开说明" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  const collapse = description.getByRole("button", { name: "收起说明" });
  await collapse.focus();
  await page.keyboard.press("Enter");
  await expect(description.getByRole("button", { name: "展开说明" }))
    .toHaveAttribute("aria-expanded", "false");
  await description.getByRole("button", { name: "展开说明" }).click();
  await page.locator('.vue-flow__node[data-id="Root.inner"]').click();
  await expect(
    page.locator("#inspector-panel .description-markdown").first().getByRole(
      "button",
      { name: "展开说明" },
    ),
  ).toHaveAttribute("aria-expanded", "false");
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
  await expect(description.getByRole("button", { name: "展开说明" }))
    .toHaveAttribute("aria-expanded", "false");
  await test.info().attach("collapsed-descriptions", {
    body: await page.screenshot({
      path: test.info().outputPath("collapsed.png"),
    }),
    contentType: "image/png",
  });
});

test("short descriptions have no toggle and English descriptions use English controls", async ({ page }) => {
  await page.addInitScript(() =>
    localStorage.setItem("fr-graph-locale", "en-US")
  );
  const system = describedSystem();
  system.description = "Short **description** with $x^2$.";
  await openFixture(page, system);
  const overview = page.locator("#system-overview-panel .description-markdown")
    .first();
  await expect(overview.getByRole("button")).toHaveCount(0);
  await expect(overview.locator("strong")).toHaveText("description");
  await expect(overview.locator(".katex")).toHaveCount(1);
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
  const description = page.locator("#inspector-panel .description-markdown")
    .first();
  await expect(description.getByRole("button", { name: "Expand description" }))
    .toHaveAttribute("aria-expanded", "false");
  await description.getByRole("button", { name: "Expand description" }).click();
  await expect(
    description.getByRole("button", { name: "Collapse description" }),
  ).toHaveAttribute("aria-expanded", "true");
});

test("description overflow is remeasured when sidebar width changes", async ({ page }) => {
  const system = describedSystem();
  system.blocks["Root.plant"]!.description = "坐标系与输入输出说明。".repeat(
    16,
  );
  await page.addInitScript(() =>
    localStorage.setItem("fr-graph-right-panel-width", "220")
  );
  await openFixture(page, system);
  await page.locator('.vue-flow__node[data-id="Root.plant"]').click();
  const description = page.locator("#inspector-panel .description-markdown")
    .first();
  await expect(description.getByRole("button", { name: "展开说明" }))
    .toHaveCount(1);
  await page.locator("#inspector-panel").evaluate((panel) => {
    panel.style.width = "520px";
  });
  await expect(description.getByRole("button")).toHaveCount(0);
  await page.locator("#inspector-panel").evaluate((panel) => {
    panel.style.width = "220px";
  });
  await expect(description.getByRole("button", { name: "展开说明" }))
    .toHaveAttribute("aria-expanded", "false");
});
