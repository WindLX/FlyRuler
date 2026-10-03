/** 从 TypeScript AST 与 JSDoc 生成脚本契约参考，沿类型引用收录全部依赖。 */
// @deno-types="../node_modules/typescript/lib/typescript.d.ts"
import ts from "typescript";

type Declaration =
  | ts.InterfaceDeclaration
  | ts.TypeAliasDeclaration
  | ts.VariableStatement;
const ROOTS = ["PlotScript", "PlotContext", "PlotView", "DEFAULT_MAX_POINTS"];

function description(node: ts.Node): string {
  return ts.getJSDocCommentsAndTags(node).filter(ts.isJSDoc).map((doc) =>
    typeof doc.comment === "string"
      ? doc.comment
      : doc.comment?.map((part) => part.text).join("") ?? ""
  ).join("\n\n").split(/(`[^`]*`)/g).map((part) =>
    part.startsWith("`")
      ? part
      : part.replaceAll("<", "&lt;").replaceAll(">", "&gt;")
  ).join("");
}
function cell(text: string): string {
  return text.replaceAll("|", "\\|").replaceAll("\n", " ");
}

/** 只导出脚本入口可达的类型；不把前端对话框等内部状态作为脚本 API。 */
export function renderPlotReference(sourceText: string): string {
  const source = ts.createSourceFile(
    "plot-api.ts",
    sourceText,
    ts.ScriptTarget.Latest,
    true,
    ts.ScriptKind.TS,
  );
  const diagnostics = ts.transpileModule(sourceText, {
    reportDiagnostics: true,
    compilerOptions: { target: ts.ScriptTarget.Latest },
  }).diagnostics ?? [];
  const errors = diagnostics.filter((diagnostic) =>
    diagnostic.category === ts.DiagnosticCategory.Error
  );
  if (errors.length) {
    throw new Error(
      errors.map((diagnostic) =>
        ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n")
      ).join("\n"),
    );
  }
  const declarations = new Map<string, Declaration>();
  for (const statement of source.statements) {
    if (
      !ts.canHaveModifiers(statement) ||
      !ts.getModifiers(statement)?.some((modifier) =>
        modifier.kind === ts.SyntaxKind.ExportKeyword
      )
    ) continue;
    if (
      ts.isInterfaceDeclaration(statement) ||
      ts.isTypeAliasDeclaration(statement)
    ) declarations.set(statement.name.text, statement);
    else if (ts.isVariableStatement(statement)) {
      for (const variable of statement.declarationList.declarations) {
        if (!ts.isIdentifier(variable.name)) {
          throw new Error("Exported constant must have an identifier");
        }
        declarations.set(variable.name.text, statement);
      }
    }
  }
  const selected = new Set<string>();
  function visit(name: string): void {
    if (selected.has(name)) return;
    const declaration = declarations.get(name);
    if (!declaration) {
      throw new Error(`Missing script API declaration: ${name}`);
    }
    selected.add(name);
    function dependency(node: ts.Node): void {
      if (
        ts.isTypeReferenceNode(node) || ts.isExpressionWithTypeArguments(node)
      ) {
        const reference = ts.isTypeReferenceNode(node)
          ? node.typeName
          : node.expression;
        if (ts.isIdentifier(reference) && declarations.has(reference.text)) {
          visit(reference.text);
        }
      }
      ts.forEachChild(node, dependency);
    }
    ts.forEachChild(declaration, dependency);
  }
  ROOTS.forEach(visit);
  const printer = ts.createPrinter({ removeComments: true });
  const lines = [
    "# Plot 脚本 API",
    "",
    "> 本页由 `fr-docs gen-api` 从 Plot 共享 TypeScript 声明与 JSDoc 生成，请勿手工编辑；重新生成执行 `just api`。",
    "",
    "脚本通过相邻的 `plot-api.ts` 导入类型，例如 `import type { PlotScript } from './plot-api.ts'`。获取文件及逐步建图见[脚本教程](../../guide/components/plot-scripting.md)，运行时默认值和校验规则见[契约与执行](../../dev/components/plot-script-api.md)。",
    "",
    "字段是否可选以 TypeScript 声明为准；服务端 schema 的默认值不改变 TypeScript 的必填字段。以下包含脚本入口所引用的全部类型，不包含 GUI 内部状态。",
    "",
    "## 公开声明",
    "",
    "| 名称 | 说明 |",
    "| --- | --- |",
    ...[...selected].map((name) =>
      `| [\`${name}\`](#${name.toLowerCase().replaceAll("_", "-")}) | ${
        cell(description(declarations.get(name)!) || "类型声明")
      } |`
    ),
    "",
  ];
  for (const name of selected) {
    const declaration = declarations.get(name)!;
    lines.push(
      `## \`${name}\``,
      "",
      description(declaration) || "类型声明。",
      "",
      "```ts",
      printer.printNode(ts.EmitHint.Unspecified, declaration, source).trim(),
      "```",
      "",
    );
    if (ts.isInterfaceDeclaration(declaration)) {
      lines.push("| 字段 | 类型 | 可选 | 说明 |", "| --- | --- | --- | --- |");
      for (const member of declaration.members) {
        if (ts.isPropertySignature(member)) {
          lines.push(
            `| \`${cell(member.name.getText(source))}\` | \`${
              cell(member.type?.getText(source) ?? "unknown")
            }\` | ${member.questionToken ? "是" : "否"} | ${
              cell(description(member) || "—")
            } |`,
          );
        } else if (ts.isIndexSignatureDeclaration(member)) {
          lines.push(
            `| \`${
              cell(
                member.parameters.map((parameter) => parameter.getText(source))
                  .join(", "),
              )
            }\` | \`${
              cell(member.type?.getText(source) ?? "unknown")
            }\` | 按键 | ${cell(description(member) || "索引签名")} |`,
          );
        } else {throw new Error(
            `Unsupported interface member: ${member.getText(source)}`,
          );}
      }
      lines.push("");
      for (const clause of declaration.heritageClauses ?? []) {
        const parents = new Set<string>();
        const collect = (node: ts.Node): void => {
          if (ts.isIdentifier(node) && selected.has(node.text)) {
            parents.add(node.text);
          }
          ts.forEachChild(node, collect);
        };
        ts.forEachChild(clause, collect);
        lines.push(
          `继承字段见 ${
            [...parents].map((parent) =>
              `[\`${parent}\`](#${parent.toLowerCase().replaceAll("_", "-")})`
            ).join("、")
          }；\`Partial<T>\` 将继承字段全部设为可选。`,
          "",
        );
      }
    }
  }
  return lines.join("\n");
}
if (import.meta.main) {
  if (Deno.args.length !== 1) {
    throw new Error("Usage: generate_plot_api.ts <types/index.ts>");
  }
  console.log(renderPlotReference(await Deno.readTextFile(Deno.args[0])));
}
