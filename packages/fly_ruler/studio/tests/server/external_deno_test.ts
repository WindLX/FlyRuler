import { assertEquals } from "@std/assert";
import { join, toFileUrl } from "@std/path";

Deno.test("missing external Deno rejects script run while view resolution remains available", async () => {
  const temp = await Deno.makeTempDir();
  const fixture = join(import.meta.dirname!, "test-data", "test_data.parquet");
  const scriptUrl =
    toFileUrl(join(import.meta.dirname!, "../../server/app.ts")).href;
  const viewUrl = toFileUrl(join(import.meta.dirname!, "fixtures.ts")).href;
  const runtime = join(temp, "runtime.ts");
  await Deno.writeTextFile(
    runtime,
    `import { createStudioApplication } from ${JSON.stringify(scriptUrl)};
import { sampleView } from ${JSON.stringify(viewUrl)};
const root = await Deno.makeTempDir();
const data = ${JSON.stringify(fixture)};
const script = root + "/plot.ts";
await Deno.copyFile(data, root + "/data.parquet");
await Deno.writeTextFile(script, "export default () => ({})");
const { app, close } = await createStudioApplication({ rootDir: root, host: "127.0.0.1", port: 0, cacheDir: root + "/cache", initialPaths: [root] });
try {
  const catalog = await (await app.fetch(new Request("http://local/api/resources"))).json();
  const sourceId = catalog.resources.find((resource: { kind: string }) => resource.kind === "data").id;
  const scriptId = catalog.resources.find((resource: { kind: string }) => resource.kind === "script").id;
  const run = await app.fetch(new Request("http://local/api/script/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ scriptId }) }));
  if (run.status !== 400 || !(await run.text()).includes("External Deno is required")) throw new Error("missing Deno did not produce the expected request error");
  const view = await app.fetch(new Request("http://local/api/view/resolve", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(sampleView(sourceId)) }));
  if (view.status !== 200) throw new Error("view resolution depended on the external Deno executable");
  const single = root + "/single";
  await Deno.mkdir(single);
  await Deno.writeTextFile(single + "/main.ts", 'import "./helper.ts"; export default () => ({})');
  await Deno.writeTextFile(single + "/helper.ts", "export const helper = 1");
  const add = await app.fetch(new Request("http://local/api/resources", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ paths: [single + "/main.ts"] }) }));
  if (add.status !== 400 || !(await add.text()).includes("External Deno is required")) throw new Error("single-file registration did not report the missing Deno runtime");
} finally {
  await close();
  await Deno.remove(root, { recursive: true });
}
`,
  );
  try {
    const result = await new Deno.Command(Deno.execPath(), {
      args: [
        "run",
        "--allow-all",
        "--no-lock",
        "--config",
        join(import.meta.dirname!, "../../deno.jsonc"),
        runtime,
      ],
      env: { ...Deno.env.toObject(), PATH: "" },
      stdout: "piped",
      stderr: "piped",
    }).output();
    assertEquals(
      result.code,
      0,
      new TextDecoder().decode(result.stderr) ||
        new TextDecoder().decode(result.stdout),
    );
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});
