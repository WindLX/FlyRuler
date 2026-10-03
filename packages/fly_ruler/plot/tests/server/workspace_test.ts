import {
  assertEquals,
  assertExists,
  assertNotEquals,
  assertRejects,
} from "@std/assert";
import { join } from "@std/path";
import {
  createWorkspaceStore,
  slugifyTemplateName,
} from "../../server/workspace.ts";
import { sampleView } from "./fixtures.ts";

Deno.test("new PlotView roundtrip and legacy file preservation", async () => {
  const temp = await Deno.makeTempDir();
  const store = await createWorkspaceStore(temp, join(temp, "data"));
  const oldPath = store.workspacePath.replace(".view-v1.json", ".json");
  try {
    assertEquals(await store.load(), { view: null, warnings: [] });
    await Deno.mkdir(join(oldPath, ".."), { recursive: true });
    await Deno.writeTextFile(oldPath, '{"charts":[]}');
    const old = await store.load();
    assertEquals(old.view, null);
    assertEquals(old.warnings.length, 1);
    await store.save(sampleView());
    const loaded = await store.load();
    assertEquals(loaded.view?.runs, sampleView().runs);
    assertEquals(
      loaded.view?.charts[0].viewState,
      sampleView().charts[0].viewState,
    );
    assertEquals(await Deno.readTextFile(oldPath), '{"charts":[]}');
    assertNotEquals(
      store.workspacePath,
      (await createWorkspaceStore(temp, join(temp, "other"))).workspacePath,
    );
    await assertRejects(() => store.save({ version: 0 }));
  } finally {
    await Deno.remove(oldPath);
    await Deno.remove(store.workspacePath);
    await Deno.remove(temp, { recursive: true });
  }
});

/**
 * 复算数据目录的 SHA-1 前 12 位，用于拼出模板文件名。
 *
 * @param dataDir 数据目录。
 * @returns 12 位十六进制前缀。
 */
async function dataDirPrefix(dataDir: string): Promise<string> {
  const hash = await crypto.subtle.digest(
    "SHA-1",
    new TextEncoder().encode(dataDir),
  );
  return Array.from(
    new Uint8Array(hash),
    (byte) => byte.toString(16).padStart(2, "0"),
  ).join("").slice(0, 12);
}

Deno.test("slugifyTemplateName keeps CJK and normalises the rest", () => {
  assertEquals(slugifyTemplateName("Position 对比"), "position-对比");
  assertEquals(slugifyTemplateName("A//B::C"), "a-b-c");
  assertEquals(slugifyTemplateName("  状态 -- 曲线  "), "状态-曲线");
  assertEquals(slugifyTemplateName("---"), "template");
  assertEquals(slugifyTemplateName(""), "template");
  // 非 [a-z0-9] 与 CJK 的字母一律转 `-`，不做音译。
  assertEquals(slugifyTemplateName("Ünïcode"), "n-code");
});

Deno.test("template roundtrip: slug, conflict suffix, savedAt order and delete", async () => {
  const temp = await Deno.makeTempDir();
  const dataDir = join(temp, "data");
  await Deno.mkdir(dataDir, { recursive: true });
  const store = await createWorkspaceStore(temp, dataDir);
  const prefix = await dataDirPrefix(dataDir);
  const templateFile = (slug: string) =>
    join(store.templateDir, `${prefix}.template-${slug}.view-v1.json`);

  try {
    assertEquals(await store.listTemplates(), []);
    // 模板落在数据目录下，而不是进程级缓存目录。
    assertEquals(store.templateDir, join(dataDir, "workspaces"));

    const first = await store.saveTemplate("Position 对比", sampleView());
    assertEquals(first.slug, "position-对比");
    assertEquals(first.chartCount, sampleView().charts.length);
    // 文件名严格遵循 `<sha1 前 12 位>.template-<slug>.view-v1.json`。
    assertEquals((await Deno.stat(templateFile(first.slug))).isFile, true);

    // 同名冲突依次追加 -2 / -3 尾缀。
    const second = await store.saveTemplate("Position 对比", sampleView());
    assertEquals(second.slug, "position-对比-2");
    const third = await store.saveTemplate("Position 对比", sampleView());
    assertEquals(third.slug, "position-对比-3");

    // 模板只存视图：`artifactRoots` 属于数据源绑定，不落盘。
    const raw = JSON.parse(await Deno.readTextFile(templateFile(first.slug)));
    assertEquals(raw.version, 1);
    assertEquals(raw.name, "Position 对比");
    assertEquals("artifactRoots" in raw.view, false);
    assertEquals("artifactRoots" in first, false);

    // 列表按 savedAt 倒序，而不是按 slug 字典序。
    await Deno.utime(templateFile(first.slug), new Date(1000), new Date(1000));
    await Deno.utime(templateFile(second.slug), new Date(3000), new Date(3000));
    await Deno.utime(templateFile(third.slug), new Date(2000), new Date(2000));
    assertEquals(
      (await store.listTemplates()).map((item) => item.slug),
      ["position-对比-2", "position-对比-3", "position-对比"],
    );

    const record = await store.loadTemplate(first.slug);
    assertEquals(record?.name, "Position 对比");
    assertEquals(record?.chartCount, sampleView().charts.length);
    assertExists(record?.view);

    assertEquals((await store.removeTemplate(first.slug)).removed, true);
    assertEquals((await store.removeTemplate(first.slug)).removed, false);
    assertEquals(await store.loadTemplate(first.slug), null);
    // 非法 slug 必须被拒绝，不能穿越目录。
    await assertRejects(() => store.loadTemplate("../escape"), Error);
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});
