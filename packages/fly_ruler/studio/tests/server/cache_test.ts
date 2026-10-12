import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { clearCache, getCacheDir } from "../../server/cache.ts";
import { join } from "@std/path";

Deno.test("getCacheDir returns a non-empty string ending with fr-studio", () => {
  const dir = getCacheDir();
  assertExists(dir);
  assertStringIncludes(dir, "fr-studio");
});

Deno.test("getCacheDir is idempotent", () => {
  const dir1 = getCacheDir();
  const dir2 = getCacheDir();
  assertEquals(dir1, dir2);
});

Deno.test("clearCache on non-existent dir returns removed=0", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-studio-cache-test-" });
  const nonexistent = join(tmpDir, "does-not-exist");

  const result = await clearCache(nonexistent);
  assertEquals(result.removed, 0);
  assertEquals(result.path, nonexistent);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("clearCache removes all entries in the cache dir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-studio-cache-test-" });

  await Deno.mkdir(join(tmpDir, "workspaces"), { recursive: true });
  await Deno.writeTextFile(join(tmpDir, "workspaces", "test.json"), "{}");
  await Deno.writeTextFile(join(tmpDir, "some-file.txt"), "data");

  const result = await clearCache(tmpDir);
  assertEquals(result.removed, 2);
  assertEquals(result.path, tmpDir);

  // Verify dir is now empty
  const remaining: string[] = [];
  for await (const entry of Deno.readDir(tmpDir)) {
    remaining.push(entry.name);
  }
  assertEquals(remaining.length, 0);

  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("clearCache handles empty cache dir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fr-studio-cache-test-" });

  const result = await clearCache(tmpDir);
  assertEquals(result.removed, 0);
  assertEquals(result.path, tmpDir);

  await Deno.remove(tmpDir, { recursive: true });
});
