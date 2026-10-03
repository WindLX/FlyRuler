// 文档壳页引用子模块正本的截图；所有构建入口统一准备同一份资源。
import { copyFileSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(
  new URL("../../packages/fly_ruler_proto/docs/guide/assets/", import.meta.url),
);
for (
  const relative of [
    "guide/components/proto/assets",
    "dev/components/proto/assets",
  ]
) {
  const target = fileURLToPath(new URL(`../${relative}/`, import.meta.url));
  rmSync(target, { recursive: true, force: true });
  mkdirSync(target, { recursive: true });
  for (
    const name of readdirSync(source).filter((name) => name.endsWith(".png"))
  ) {
    copyFileSync(join(source, name), join(target, name));
  }
}
