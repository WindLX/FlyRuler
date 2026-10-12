import { extname, join, resolve } from "@std/path";
import type { Context } from "hono";
const mime: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript",
  ".mjs": "application/javascript",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
};
export function createStaticHandler(rootDir: string, dev: boolean) {
  const root = resolve(rootDir);
  const separator = Deno.build.os === "windows" ? "\\" : "/";
  return async (context: Context) => {
    if (context.req.path.startsWith("/api/")) {
      return context.json({ detail: "Not found" }, 404);
    }
    const target = resolve(root, `.${context.req.path}`);
    if (target !== root && !target.startsWith(root + separator)) {
      return context.text("Not found", 404);
    }
    let path = target;
    try {
      const stat = await Deno.stat(target);
      if (!stat.isFile) path = join(root, "index.html");
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) {
        path = join(root, "index.html");
      } else throw error;
    }
    try {
      const actual = await Deno.realPath(path);
      if (actual !== root && !actual.startsWith(root + separator)) {
        return context.text("Not found", 404);
      }
      const headers = new Headers({
        "content-type": mime[extname(path)] ?? "application/octet-stream",
      });
      if (dev) headers.set("cache-control", "no-store");
      return new Response(await Deno.readFile(actual), { headers });
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) {
        return context.text("Studio frontend is not built", 404);
      }
      throw error;
    }
  };
}
