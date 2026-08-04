import { dirname, join, resolve } from "@std/path";

export interface SystemData {
  schema: "fly-ruler.system-ir";
  name: string;
  blocks: Record<string, BlockData>;
  connections: ConnectionData[];
  system_inputs: PortIr[];
  system_outputs: PortIr[];
  resources: Record<string, ResourceMeta>;
  subsystems: SystemData[];
}

export interface BlockData {
  key: string;
  type_id: string;
  config: Record<string, unknown>;
  inputs: Record<string, PortDecl>;
  outputs: Record<string, PortDecl>;
  states: Record<string, PortDecl>;
  discrete_states: Record<string, PortDecl>;
  params: Record<string, PortDecl>;
  output_exprs: Record<string, unknown>;
  dynamics: Record<string, unknown>;
  next_step: Record<string, unknown>;
  constraints: Record<string, unknown>;
  effects: Record<string, unknown>;
  jacobian?: JacobianRequest;
}

export interface JacobianRequest {
  name: string;
  scope_path: string;
  block_path: string;
  result_path: string;
  output_path: string;
  wrt_path: string;
  output_dim: number[];
  wrt_dim: number[];
  output_manifold: "Euclidean" | "SO3";
  wrt_manifold: "Euclidean" | "SO3";
  output_representation?: "Quaternion" | "RotationMatrix" | null;
  wrt_representation?: "Quaternion" | "RotationMatrix" | null;
}

export interface PortDecl {
  name: string;
  path: string;
  dim: number[];
  dtype: "Float" | "Bool";
  kind: "input" | "output" | "state" | "discrete_state" | "param";
  description: string;
  unit: string;
  manifold?: "Euclidean" | "SO3";
  default_value?: unknown;
}

export interface PortIr {
  name: string;
  path: string;
  dim: number[];
  dtype: "Float" | "Bool";
  description: string;
  unit: string;
  signal_kind?: "system_input" | "system_output";
  default_value?: unknown;
  manifold?: "Euclidean" | "SO3";
  expr?: unknown;
}

export interface ResourceMeta {
  path: string;
  name: string;
  kind: string;
  input_dims: number[][];
  output_dim: number[] | null;
  value_shape: number[] | null;
  grid_shape: number[] | null;
  method: string;
}

export interface ConnectionData {
  src: string;
  dst: string;
}

interface SystemManifest {
  schema_version: 2;
  kind: "system";
  key: string;
  metadata: Record<string, unknown>;
  dependencies: Record<string, string>;
  files: {
    system_ir: {
      path: string;
      size: number;
      checksum: string;
    };
  };
}

interface ArtifactManifest {
  schema_version: 2;
  kind: "system" | "plan" | "backend" | "native" | "project";
  key: string;
  metadata: Record<string, unknown>;
  dependencies: Record<string, string>;
  files: Record<string, { path: string; size: number; checksum: string }>;
}

export async function createSystemAccess(artifactPath: string) {
  const resolvedArtifact = resolve(artifactPath);
  const {
    selectedArtifactPath,
    systemManifestPath: manifestPath,
  } = await findSystemManifest(resolvedArtifact);
  const systemPath = dirname(dirname(manifestPath));
  const manifest = JSON.parse(
    await Deno.readTextFile(manifestPath),
  ) as SystemManifest;
  if (manifest.kind !== "system" || manifest.schema_version !== 2) {
    throw new Error(`Unsupported FlyRuler system artifact: ${manifestPath}`);
  }
  const systemIrPath = resolve(
    dirname(manifestPath),
    manifest.files.system_ir.path,
  );
  const content = await Deno.readTextFile(systemIrPath);
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(content),
  );
  const checksum = Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
  if (checksum !== manifest.files.system_ir.checksum) {
    throw new Error(`Artifact checksum mismatch: ${systemIrPath}`);
  }

  return {
    // Report the concrete artifact selected from a broad build directory. This
    // makes automatic "latest" selection visible in the health endpoint and
    // CLI instead of silently hiding which cached compilation was opened.
    artifactPath: selectedArtifactPath,
    systemPath,
    systemIrPath,
    getSystem: () => JSON.parse(content) as SystemData,
    async close() {
      // no-op
    },
  };
}

async function findSystemManifest(path: string): Promise<{
  selectedArtifactPath: string;
  systemManifestPath: string;
}> {
  const stat = await Deno.stat(path);
  let manifestPath: string | undefined;
  let selectedArtifactPath: string;
  if (stat.isFile) {
    manifestPath = path;
    selectedArtifactPath = dirname(path);
  } else {
    try {
      const directManifest = join(path, "manifest.json");
      if ((await Deno.stat(directManifest)).isFile) {
        manifestPath = directManifest;
      }
    } catch (error) {
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
    if (manifestPath === undefined) {
      try {
        const systemManifest = join(path, "system", "manifest.json");
        if ((await Deno.stat(systemManifest)).isFile) {
          manifestPath = systemManifest;
        }
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
      }
    }

    // A build root is not itself an artifact. Walk it iteratively and select
    // the newest valid schema-v2 manifest. We compare manifest mtimes because
    // publication is the final atomic step of every compiler/codegen stage.
    // Old schema caches may coexist under build/flyruler and are deliberately
    // ignored here; explicitly selecting one still produces a version error.
    if (manifestPath === undefined) {
      const directories = [path];
      const candidates: Array<{ path: string; modifiedAt: number }> = [];
      while (directories.length > 0) {
        const directory = directories.pop()!;
        for await (const entry of Deno.readDir(directory)) {
          const entryPath = join(directory, entry.name);
          if (entry.isDirectory) {
            directories.push(entryPath);
          } else if (entry.isFile && entry.name === "manifest.json") {
            const content = JSON.parse(
              await Deno.readTextFile(entryPath),
            ) as Partial<ArtifactManifest>;
            if (
              content.schema_version === 2 && typeof content.kind === "string"
            ) {
              const info = await Deno.stat(entryPath);
              candidates.push({
                path: entryPath,
                modifiedAt: info.mtime?.getTime() ?? 0,
              });
            }
          }
        }
      }
      candidates.sort((left, right) =>
        right.modifiedAt - left.modifiedAt ||
        right.path.localeCompare(left.path)
      );
      manifestPath = candidates[0]?.path;
      if (manifestPath === undefined) {
        throw new Error(
          `No schema-v2 FlyRuler artifact found under: ${path}. ` +
            "Compile the model with the current fly-ruler-core first.",
        );
      }
      selectedArtifactPath = dirname(manifestPath);
    } else {
      selectedArtifactPath = path;
    }
  }

  const entryManifestPath = resolve(manifestPath);
  const pending = [entryManifestPath];
  const visited = new Set<string>();
  while (pending.length > 0) {
    const current = pending.pop()!;
    if (visited.has(current)) continue;
    visited.add(current);
    const manifest = JSON.parse(
      await Deno.readTextFile(current),
    ) as ArtifactManifest;
    if (manifest.schema_version !== 2) {
      throw new Error(
        `Unsupported FlyRuler artifact schema ${manifest.schema_version} at ` +
          `${current}; expected schema 2. Recompile the model with the current ` +
          "fly-ruler-core or select a newer artifact.",
      );
    }
    if (manifest.kind === "system") {
      return {
        selectedArtifactPath,
        systemManifestPath: current,
      };
    }
    for (const dependency of Object.values(manifest.dependencies)) {
      pending.push(resolve(dirname(current), dependency));
    }
  }
  throw new Error(`Artifact has no system dependency: ${path}`);
}
