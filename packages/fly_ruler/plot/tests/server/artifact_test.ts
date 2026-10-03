/**
 * 产物解析与列→端口匹配的回归测试。
 *
 * 覆盖：三态（`exact`/`inferred`/`unlinked`）、checksum 失败降级、两种目录布局
 * （`programs/<backend>/<key>` 与 `backends/<backend>/<key>`）、IR 端口容器的映射与数组两种形态、
 * `--artifact` 覆盖优先级，以及仓库里真实 release 产物
 * （`results/docs-sample`、`results/std_workflow`、`build/reports/release-readiness`）的端到端匹配。
 */
import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { dirname, join } from "@std/path";
import {
  collectArtifactPorts,
  resolveArtifact,
  resolveArtifactRoot,
} from "../../server/artifact.ts";
import type { ArtifactPort } from "../../server/schema.ts";

/** 测试用产物键（对应程序 manifest 的 `key`）。 */
const PROGRAM_KEY = "a".repeat(64);
/** 测试用系统键。 */
const SYSTEM_KEY = "b".repeat(64);
/** 测试用计划键。 */
const PLAN_KEY = "c".repeat(64);

/** IR 中 block 端口容器的两种真实形态。 */
type PortShape = "map" | "array";

/**
 * 把端口列表按指定形态包装：真实 IR 用「名字 → 端口」映射，历史/测试夹具也用数组。
 *
 * @param ports 端口记录数组。
 * @param shape 目标形态。
 * @returns 供写入 IR 的容器值。
 */
function wrapPorts(
  ports: Array<Record<string, unknown>>,
  shape: PortShape,
): unknown {
  if (shape === "array") {
    return ports;
  }
  return Object.fromEntries(ports.map((port) => [String(port.name), port]));
}

/**
 * 写出一个最小的 system IR：含系统输入输出、一个 block 的五类端口与一个效果输出。
 *
 * @param path 目标 `system_ir.json` 路径。
 * @param shape block 端口容器的形态。
 * @returns 写出的 JSON 文本，便于测试里计算 size 与 checksum。
 */
async function writeSystemIr(path: string, shape: PortShape): Promise<string> {
  const port = (name: string, kind: string) => ({
    name,
    path: `Root.plant::${name}`,
    kind,
  });
  const ir = {
    system_inputs: [{
      name: "u",
      path: "Root::u",
      signal_kind: "system_input",
    }],
    system_outputs: [
      {
        name: "position",
        path: "Root::position",
        signal_kind: "system_output",
      },
      // 第二个系统输出让 `y` 类别出现多个同级候选，用于验证无法唯一确定时不给端口。
      {
        name: "sample_sum",
        path: "Root::sample_sum",
        signal_kind: "system_output",
      },
    ],
    blocks: {
      "Root.plant": {
        key: "plant",
        inputs: wrapPorts([port("u", "input")], shape),
        outputs: [
          { name: "position", path: "Root.plant::position" },
          { name: "sample_sum", path: "Root.plant::sample_sum" },
        ],
        states: wrapPorts([port("x", "state")], shape),
        discrete_states: wrapPorts([port("xd", "dstate")], shape),
        params: wrapPorts([port("gain", "param")], shape),
        effect_output_paths: { energy: "Root.plant::energy" },
      },
    },
  };
  const text = JSON.stringify(ir, null, 2);
  await Deno.writeTextFile(path, text);
  return text;
}

/**
 * 计算一段文本的 SHA-256 十六进制摘要。
 *
 * @param text 待摘要文本。
 * @returns 小写十六进制摘要。
 */
async function sha256Hex(text: string): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(text),
  );
  return Array.from(
    new Uint8Array(digest),
    (byte) => byte.toString(16).padStart(2, "0"),
  ).join("");
}

/**
 * 构造一棵完整的最小产物树，用于验证目录布局、端口形态与校验和降级。
 *
 * @param root 产物根目录。
 * @param layout 程序 manifest 的布局：core store 的 `programs` 或 schema 2 的 `backends`。
 * @param checksum 校验和策略：`ok` 写真实摘要，`bad` 写错误摘要，`none` 省略校验和。
 * @param shape block 端口容器形态。
 * @returns 程序 manifest 的绝对路径。
 */
async function writeArtifactTree(
  root: string,
  layout: "programs" | "backends",
  checksum: "ok" | "bad" | "none",
  shape: PortShape = "map",
): Promise<string> {
  const systemDir = join(root, "Root", SYSTEM_KEY, "system");
  await Deno.mkdir(systemDir, { recursive: true });
  const irPath = join(systemDir, "system_ir.json");
  const irText = await writeSystemIr(irPath, shape);

  const systemIrEntry: Record<string, unknown> = {
    path: "system_ir.json",
    size: new TextEncoder().encode(irText).byteLength,
  };
  if (checksum === "ok") {
    systemIrEntry.checksum = await sha256Hex(irText);
  } else if (checksum === "bad") {
    systemIrEntry.checksum = "0".repeat(64);
  }
  await Deno.writeTextFile(
    join(systemDir, "manifest.json"),
    JSON.stringify(
      {
        schema_version: 2,
        kind: "system",
        key: SYSTEM_KEY,
        metadata: {},
        dependencies: {},
        files: { system_ir: systemIrEntry },
      },
      null,
      2,
    ),
  );

  const planDir = join(root, "Root", SYSTEM_KEY, "plans", PLAN_KEY);
  await Deno.mkdir(planDir, { recursive: true });
  await Deno.writeTextFile(
    join(planDir, "manifest.json"),
    JSON.stringify(
      {
        schema_version: 2,
        kind: "plan",
        key: PLAN_KEY,
        metadata: {},
        dependencies: { system: "../../system/manifest.json" },
        files: {},
      },
      null,
      2,
    ),
  );

  const programDir = join(
    root,
    "Root",
    SYSTEM_KEY,
    layout,
    "numpy",
    PROGRAM_KEY,
  );
  await Deno.mkdir(programDir, { recursive: true });
  const programPath = join(programDir, "manifest.json");
  await Deno.writeTextFile(
    programPath,
    JSON.stringify(
      {
        schema_version: layout === "programs" ? 3 : 2,
        kind: layout === "programs" ? "program" : "backend",
        key: PROGRAM_KEY,
        metadata: { backend: "numpy" },
        dependencies: { plan: `../../../plans/${PLAN_KEY}/manifest.json` },
        files: {},
      },
      null,
      2,
    ),
  );
  return programPath;
}

/**
 * 按端口路径取出端口，便于逐条断言。
 *
 * @param ports 端口列表。
 * @param path 端口 `path`。
 * @returns 命中的端口；不存在时断言失败。
 */
function portAt(ports: ArtifactPort[], path: string): ArtifactPort {
  const found = ports.find((port) => port.path === path);
  assertExists(found, `missing port ${path}`);
  return found;
}

Deno.test("resolveArtifactRoot finds the artifacts directory beside a nested source", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
  try {
    const dataDir = join(temp, "results");
    const recordingDir = join(dataDir, "plant", "numpy", "recording");
    const siblingArtifacts = join(dataDir, "plant", "numpy", "artifacts");
    await Deno.mkdir(recordingDir, { recursive: true });
    await Deno.mkdir(siblingArtifacts, { recursive: true });

    // 数据源与产物并列时，即使数据目录下没有顶层 artifacts 也应命中。
    assertEquals(
      await resolveArtifactRoot({
        dataDir,
        sourceId: "plant/numpy/recording/hybrid.parquet",
      }),
      siblingArtifacts,
    );
    // 没有 sourceId 时不猜同级目录，仍回落到数据目录推导。
    assertEquals(
      await resolveArtifactRoot({
        dataDir,
        sourceId: "plant/numpy/recording/hybrid.parquet",
        artifactRoot: siblingArtifacts,
      }),
      siblingArtifacts,
    );
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("resolveArtifactRoot prefers override over --artifact over dataDir", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
  try {
    const overrideDir = join(temp, "override");
    const cliDir = join(temp, "cli");
    const dataArtifacts = join(temp, "data", "artifacts");
    await Deno.mkdir(overrideDir, { recursive: true });
    await Deno.mkdir(cliDir, { recursive: true });
    await Deno.mkdir(dataArtifacts, { recursive: true });
    const dataDir = join(temp, "data");

    assertEquals(
      await resolveArtifactRoot({
        dataDir,
        override: overrideDir,
        artifactRoot: cliDir,
      }),
      overrideDir,
    );
    assertEquals(
      await resolveArtifactRoot({ dataDir, artifactRoot: cliDir }),
      cliDir,
    );
    assertEquals(await resolveArtifactRoot({ dataDir }), dataArtifacts);

    // CLI/override 指向不存在的目录时按序回落到数据目录推导。
    assertEquals(
      await resolveArtifactRoot({
        dataDir,
        artifactRoot: join(temp, "missing"),
      }),
      dataArtifacts,
    );
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("artifact links both programs and backends layouts end to end", async () => {
  for (const layout of ["programs", "backends"] as const) {
    for (const shape of ["map", "array"] as const) {
      const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
      try {
        const programPath = await writeArtifactTree(temp, layout, "ok", shape);
        const lookup = {
          dataDir: join(temp, "data"),
          artifactRoot: temp,
          artifactKey: PROGRAM_KEY,
          backend: "numpy",
        };

        const resolution = await resolveArtifact(lookup);
        assertEquals(resolution.status, "exact");
        assertEquals(resolution.root, temp);
        assertEquals(resolution.manifestPath, programPath);
        assertEquals(resolution.backendKey, PROGRAM_KEY);
        assertEquals(resolution.systemKey, SYSTEM_KEY);
        assertStringIncludes(resolution.systemIrPath ?? "", "system_ir.json");
        assertEquals(resolution.warnings, []);

        const { ports, columns } = await collectArtifactPorts({
          ...lookup,
          columns: ["batch", "x:x", "xd:xd", "y:position", "u:u", "p:gain"],
          executionOrder: ["Root.plant"],
        });

        // kind 保留 IR/core 字面量，dstate 不被改写。
        assertEquals(portAt(ports, "Root.plant::x").kind, "state");
        assertEquals(portAt(ports, "Root.plant::xd").kind, "dstate");
        assertEquals(portAt(ports, "Root.plant::gain").kind, "param");
        assertEquals(portAt(ports, "Root::position").kind, "system_output");
        assertEquals(portAt(ports, "Root.plant::energy").kind, "effect");

        assertEquals(columns["x:x"]?.portPath, "Root.plant::x");
        assertEquals(columns["x:x"]?.component, "Root.plant");
        assertEquals(columns["x:x"]?.confidence, "exact");
        assertEquals(columns["xd:xd"]?.portPath, "Root.plant::xd");
        assertEquals(columns["y:position"]?.portPath, "Root::position");
        assertEquals(columns["y:position"]?.component, "Root");
        assertEquals(columns["u:u"]?.portPath, "Root::u");
        assertEquals(columns["p:gain"]?.portPath, "Root.plant::gain");
        // 系统列不进匹配表。
        assertEquals(columns["batch"], undefined);
      } finally {
        await Deno.remove(temp, { recursive: true });
      }
    }
  }
});

Deno.test("checksum mismatch downgrades to inferred with a warning", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
  try {
    await writeArtifactTree(temp, "backends", "bad");
    const resolution = await resolveArtifact({
      dataDir: join(temp, "data"),
      artifactRoot: temp,
      artifactKey: PROGRAM_KEY,
    });

    // 校验和不匹配只降级、不抛错，端口仍尽力解析。
    assertEquals(resolution.status, "inferred");
    assertEquals(resolution.backendKey, PROGRAM_KEY);
    assertEquals(
      resolution.warnings.some((warning) =>
        warning.includes("checksum mismatch")
      ),
      true,
    );

    const { ports } = await collectArtifactPorts({
      dataDir: join(temp, "data"),
      artifactRoot: temp,
      artifactKey: PROGRAM_KEY,
      columns: ["y:position"],
    });
    assertExists(ports.find((port) => port.path === "Root::position"));
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("missing root and missing key both resolve to unlinked", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
  try {
    const empty = join(temp, "empty-data");
    await Deno.mkdir(empty, { recursive: true });
    const noRoot = await resolveArtifact({ dataDir: empty });
    assertEquals(noRoot.status, "unlinked");
    assertEquals(
      noRoot.warnings.some((warning) => warning.includes("No artifact root")),
      true,
    );

    await writeArtifactTree(temp, "backends", "ok");
    const noKey = await resolveArtifact({
      dataDir: empty,
      artifactRoot: temp,
      artifactKey: "d".repeat(64),
    });
    assertEquals(noKey.status, "unlinked");
    // 未命中的解析字段整体省略，而不是写成 null。
    assertEquals("root" in noKey, true);
    assertEquals("manifestPath" in noKey, false);
    assertEquals("systemKey" in noKey, false);
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("category fallback yields inferred only when the port is unique", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-artifact-" });
  try {
    await writeArtifactTree(temp, "backends", "ok");
    const { columns } = await collectArtifactPorts({
      dataDir: join(temp, "data"),
      artifactRoot: temp,
      artifactKey: PROGRAM_KEY,
      columns: ["x:not_recorded", "y:not_recorded", "y:position"],
    });

    // `x` 类别只有一个候选端口：名字对不上也能按类别推断。
    assertEquals(columns["x:not_recorded"]?.portPath, "Root.plant::x");
    assertEquals(columns["x:not_recorded"]?.confidence, "inferred");

    // `y` 类别有多个候选（系统输出 + block 输出），无法唯一确定 → 不写入。
    assertEquals(columns["y:not_recorded"], undefined);

    // 同级同名时按 kind 优先级取系统输出。
    assertEquals(columns["y:position"]?.portPath, "Root::position");
    assertEquals(columns["y:position"]?.confidence, "exact");
  } finally {
    await Deno.remove(temp, { recursive: true });
  }
});

/** 仓库根目录：从当前文件向上找到含 `results/docs-sample` 的目录。 */
function findRepoRoot(): string | null {
  let current = import.meta.dirname;
  while (current) {
    try {
      Deno.statSync(join(current, "results", "docs-sample"));
      return current;
    } catch {
      const parent = dirname(current);
      if (parent === current) return null;
      current = parent;
    }
  }
  return null;
}

/**
 * 真实 release 用例的期望：记录元数据里的列应命中哪些端口路径。
 */
type ReleaseCase = {
  /** 用例名。 */
  name: string;
  /** 记录元数据 JSON 路径（相对仓库根）。 */
  metadataPath: string;
  /** 产物根目录（相对仓库根）。 */
  artifactRoot: string;
  /** 期望匹配：列名 → 端口路径。 */
  expected: Record<string, string>;
  /** 期望不产生匹配的列（类别消歧失败或系统列）。 */
  unmatched: string[];
};

/** 仓库中已存在的真实 release 产物用例。 */
const RELEASE_CASES: ReleaseCase[] = [
  {
    name: "results/docs-sample backends layout",
    metadataPath:
      "results/docs-sample/numpy/recording/hybrid_recording_metadata.json",
    artifactRoot: "results/docs-sample/numpy/artifacts",
    expected: {
      "x:x": "Root.plant::x",
      "xd:xd": "Root.plant::xd",
      "y:position": "Root::position",
      "y:sample_sum": "Root::sample_sum",
      "u:u": "Root::u",
    },
    unmatched: ["batch", "step", "time"],
  },
  {
    name: "results/std_workflow programs layout",
    metadataPath: "results/std_workflow/recording/std_workflow_metadata.json",
    artifactRoot: "results/std_workflow/artifacts",
    expected: {
      "x:x[0]": "Root.plant::x",
      "x:x[1]": "Root.plant::x",
      "y:density": "Root::density",
      "y:y": "Root::y",
      "u:altitude": "Root::altitude",
      "u:u": "Root::u",
    },
    unmatched: ["batch", "step", "time"],
  },
  {
    name: "build/reports release-readiness programs layout",
    metadataPath:
      "build/reports/release-readiness/mainline/numpy/recording/hybrid_recording_metadata.json",
    artifactRoot: "build/reports/release-readiness/mainline/numpy/artifacts",
    expected: {
      "x:x": "Root.plant::x",
      "xd:xd": "Root.plant::xd",
      "y:position": "Root::position",
      "y:sample_sum": "Root::sample_sum",
      "u:u": "Root::u",
      "p:gain": "Root.plant::gain",
    },
    unmatched: ["batch", "step", "time"],
  },
  {
    name: "build/reports release-readiness std-workflow layout",
    metadataPath:
      "build/reports/release-readiness/std-workflow/recording/std_workflow_metadata.json",
    artifactRoot: "build/reports/release-readiness/std-workflow/artifacts",
    expected: {
      "x:x[0]": "Root.plant::x",
      "x:x[1]": "Root.plant::x",
      "y:density": "Root::density",
      "y:y": "Root::y",
      "u:altitude": "Root::altitude",
    },
    unmatched: ["batch", "step", "time"],
  },
];

/**
 * 读取记录元数据里与产物关联有关的字段。
 *
 * @param path 元数据 JSON 路径。
 * @returns 后端名、产物键、执行顺序、列名与记录所在目录。
 */
async function readRecordingMetadata(path: string): Promise<{
  backend: string | null;
  artifactKey: string | null;
  executionOrder: string[];
  columns: string[];
  dataDir: string;
}> {
  const raw = JSON.parse(await Deno.readTextFile(path)) as {
    columns?: unknown;
    compiled_model?: {
      backend?: unknown;
      artifact_key?: unknown;
      execution_order?: unknown;
    };
  };
  const compiled = raw.compiled_model ?? {};
  return {
    backend: typeof compiled.backend === "string" ? compiled.backend : null,
    artifactKey: typeof compiled.artifact_key === "string"
      ? compiled.artifact_key
      : null,
    executionOrder: Array.isArray(compiled.execution_order)
      ? compiled.execution_order.filter((item): item is string =>
        typeof item === "string"
      )
      : [],
    columns: Array.isArray(raw.columns)
      ? raw.columns.filter((item): item is string => typeof item === "string")
      : [],
    dataDir: dirname(path),
  };
}

for (const testCase of RELEASE_CASES) {
  const repoRoot = findRepoRoot();
  const metadataPath = repoRoot ? join(repoRoot, testCase.metadataPath) : null;
  const artifactRoot = repoRoot ? join(repoRoot, testCase.artifactRoot) : null;
  let available = false;
  if (metadataPath && artifactRoot) {
    try {
      available = Deno.statSync(metadataPath).isFile &&
        Deno.statSync(artifactRoot).isDirectory;
    } catch {
      available = false;
    }
  }

  Deno.test({
    name: `real release artifact: ${testCase.name}`,
    ignore: !available,
    fn: async () => {
      const metadata = await readRecordingMetadata(metadataPath!);
      const lookup = {
        dataDir: metadata.dataDir,
        artifactRoot: artifactRoot!,
        artifactKey: metadata.artifactKey,
        backend: metadata.backend,
        executionOrder: metadata.executionOrder,
      };

      const resolution = await resolveArtifact(lookup);
      assertEquals(resolution.status, "exact");
      assertExists(resolution.manifestPath);
      assertExists(resolution.systemIrPath);
      assertEquals(resolution.warnings, []);

      const { columns } = await collectArtifactPorts({
        ...lookup,
        columns: metadata.columns,
      });
      for (const [column, portPath] of Object.entries(testCase.expected)) {
        assertEquals(
          columns[column]?.portPath,
          portPath,
          `${testCase.name}: ${column}`,
        );
      }
      for (const column of testCase.unmatched) {
        assertEquals(columns[column], undefined, `${testCase.name}: ${column}`);
      }
    },
  });
}
