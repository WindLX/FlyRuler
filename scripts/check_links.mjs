import { readFile, readdir, stat } from "node:fs/promises";
import {
  basename,
  dirname,
  extname,
  join,
  normalize,
  relative,
  resolve,
} from "node:path";

const docsRoot = resolve(import.meta.dirname, "../docs");
const configPath = join(docsRoot, ".vitepress", "config.mts");
const markdownFiles = [];

async function collectMarkdown(directory) {
  for (const entry of await readdir(directory)) {
    if (entry === ".vitepress" || entry === "public") continue;
    const path = join(directory, entry);
    const info = await stat(path);
    if (info.isDirectory()) {
      await collectMarkdown(path);
    } else if (extname(path) === ".md") {
      markdownFiles.push(path);
    }
  }
}

function isExternal(target) {
  return /^(?:[a-z][a-z+.-]*:|#)/i.test(target) || target.startsWith("//");
}

function stripAnchor(target) {
  return target.split("#", 1)[0].split("?", 1)[0];
}

function candidatePages(target, source) {
  const raw = stripAnchor(target);
  if (!raw || isExternal(raw) || raw.startsWith("/assets/")) return [];
  const base = raw.startsWith("/")
    ? join(docsRoot, raw)
    : resolve(dirname(source), raw);
  const page = normalize(base);
  const paths = [];
  if (extname(page) === ".md") paths.push(page);
  else {
    paths.push(`${page}.md`);
    paths.push(join(page, "index.md"));
  }
  return paths;
}

async function pageExists(paths) {
  for (const path of paths) {
    try {
      if ((await stat(path)).isFile()) return true;
    } catch {
      // Try the next canonical VitePress route candidate.
    }
  }
  return false;
}

function markdownTargets(content) {
  return [
    ...content.matchAll(/(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)/g),
  ].map((match) => match[1]);
}

function sidebarTargets(content) {
  return [...content.matchAll(/\blink:\s*["']([^"']+)["']/g)].map(
    (match) => match[1],
  );
}

await collectMarkdown(docsRoot);
const errors = [];

for (const file of markdownFiles) {
  const content = await readFile(file, "utf8");
  for (const target of markdownTargets(content)) {
    const candidates = candidatePages(target, file);
    if (candidates.length > 0 && !(await pageExists(candidates))) {
      errors.push(`${relative(docsRoot, file)} -> ${target}`);
    }
  }
}

const config = await readFile(configPath, "utf8");
for (const target of sidebarTargets(config)) {
  const candidates = candidatePages(target, join(docsRoot, "index.md"));
  if (candidates.length > 0 && !(await pageExists(candidates))) {
    errors.push(`.vitepress/config.mts -> ${target}`);
  }
}

if (errors.length > 0) {
  console.error("Broken internal documentation routes:");
  for (const error of errors) console.error(`- ${error}`);
  process.exit(1);
}

console.log(
  `Validated ${markdownFiles.length} Markdown pages and sidebar routes.`,
);
