import { assertEquals } from "@std/assert";
import { join } from "@std/path";
import { createResourceRegistry } from "../../server/resource_registry.ts";

Deno.test("queries keep using the committed registry snapshot while refresh builds its next snapshot", async () => {
  const temp = await Deno.makeTempDir();
  const dataDir = join(temp, "data");
  await Deno.mkdir(dataDir);
  await Deno.copyFile(
    join(import.meta.dirname!, "test-data", "test_data.parquet"),
    join(dataDir, "flight.parquet"),
  );
  const registry = await createResourceRegistry(temp);
  try {
    const catalog = await registry.addRoots([dataDir]);
    const source = catalog.resources.find((resource) =>
      resource.kind === "data"
    );
    if (!source) throw new Error("Fixture Parquet resource was not registered");

    const refreshing = registry.refresh();
    assertEquals(registry.resources.has(source.id), true);
    const [summaries, structure] = await Promise.all([
      registry.data.listFiles(),
      registry.data.getStructure(source.id),
      refreshing,
    ]).then(([files, schema]) => [files, schema] as const);
    assertEquals(summaries.some((item) => item.id === source.id), true);
    assertEquals(structure.columns.length > 0, true);
    assertEquals(registry.resources.has(source.id), true);
  } finally {
    await registry.close();
    await Deno.remove(temp, { recursive: true });
  }
});
