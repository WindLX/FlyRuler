/** Generate editable Python from the actual view, never from display samples. */
import { dirname, join, relative, resolve } from "@std/path";
import type { PlotContext } from "../src/types/index.ts";
import { resolveView } from "./view.ts";

export async function exportPython(
  input: unknown,
  context: PlotContext,
  outputDir: string,
  includeData: boolean,
) {
  const { view, warnings } = resolveView(input, context);
  const destination = resolve(outputDir);
  await Deno.mkdir(destination, { recursive: true });
  const usedSources = new Set(
    view.charts.flatMap((chart) =>
      chart.curveStyles.map((style) =>
        (JSON.parse(style.curveKey) as [string, number, string])[0]
      )
    ),
  );
  if (includeData) {
    for (const sourceId of usedSources) {
      const target = join(destination, "data", sourceId);
      await Deno.mkdir(dirname(target), { recursive: true });
      const source = context.sources.find((item) => item.id === sourceId);
      if (!source?.path) {
        throw new Error(`Missing registered source path: ${sourceId}`);
      }
      await Deno.copyFile(source.path, target);
    }
  }
  const dataPaths = Object.fromEntries([...usedSources].map((id) => {
    const source = context.sources.find((item) => item.id === id);
    if (!source?.path) throw new Error(`Missing registered source path: ${id}`);
    return [
      id,
      relative(
        destination,
        includeData ? join(destination, "data", id) : source.path,
      ).replaceAll("\\", "/") || ".",
    ];
  }));
  const code =
    `"""Editable Plot export. Install: python -m pip install -r requirements.txt\nRun: python plot.py [--output figure.png]\n"""\nfrom pathlib import Path\nimport argparse\nimport json\nimport pyarrow.parquet as pq\nimport matplotlib.pyplot as plt\n\nVIEW = json.loads((Path(__file__).resolve().parent / "view.json").read_text(encoding="utf-8"))\nDATA_PATHS = {key: (Path(__file__).resolve().parent / value).resolve() if not Path(value).is_absolute() else Path(value) for key, value in VIEW["dataPaths"].items()}\nRUNS = {(run["sourceId"], run["batch"]): run for run in VIEW["runs"]}\nTABLES = {}\n\n# Read each referenced file once, without front-end sampling or query-window clipping.\nfor panel in VIEW["charts"]:\n    for style in panel["curveStyles"]:\n        source, _, _ = json.loads(style["curveKey"])\n        if source not in TABLES:\n            TABLES[source] = pq.read_table(DATA_PATHS[source]).to_pydict()\n\nrows = max((panel["y"] + panel["h"] for panel in VIEW["charts"]), default=4)\nfig = plt.figure(figsize=(12, max(3, rows * 0.55)), layout="constrained")\ngrid = fig.add_gridspec(rows, 12)\nAXES = []\nLINKED_AXIS = None\n\nfor panel in VIEW["charts"]:\n    linked = VIEW["syncCharts"] and panel.get("linked", True)\n    ax = fig.add_subplot(grid[panel["y"]:panel["y"] + panel["h"], panel["x"]:panel["x"] + panel["w"]], sharex=LINKED_AXIS if linked else None)\n    if linked and LINKED_AXIS is None:\n        LINKED_AXIS = ax\n    AXES.append(ax)\n    right = ax.twinx() if any(s["visible"] and s.get("axis") == "right" for s in panel["curveStyles"]) else None\n    for style in panel["curveStyles"]:\n        if not style["visible"]:\n            continue\n        source, batch, column = json.loads(style["curveKey"])\n        table = TABLES[source]\n        run = RUNS[(source, batch)]\n        pairs = sorted(((t, value) for b, t, value in zip(table["batch"], table["time"], table[column]) if b == batch and t is not None), key=lambda pair: pair[0])\n        rule = run["time"]\n        anchor = (pairs[0][0] if pairs else 0) if rule["origin"] == "start" else rule.get("eventTime", 0)\n        xs = [float(t) - float(anchor) + rule["offset"] for t, _ in pairs]\n        ys = [float("nan") if value is None else float(value) for _, value in pairs]\n        target = right if style.get("axis") == "right" else ax\n        target.plot(xs, ys, label=style["alias"] or f"{run['name']} · {column}", color=style["color"], linewidth=style["lineWidth"], linestyle={"solid": "-", "dashed": "--", "dotted": ":"}[style["linePattern"]])\n    ax.set_title(panel["title"])\n    ax.set_xlabel(panel.get("xLabel", "time (s)"))\n    ax.set_ylabel(panel.get("yLabel", ""))\n    ax.grid(True, alpha=0.2)\n    lines = ax.lines + (right.lines if right is not None else [])\n    if panel.get("legend", True) and lines:\n        ax.legend(lines, [line.get_label() for line in lines])\n    if right is not None:\n        right.set_ylabel(panel.get("yRightLabel", ""))\n        right.set_ylim(bottom=panel.get("yRightMin"), top=panel.get("yRightMax"))\n    ax.set_ylim(bottom=panel.get("yMin"), top=panel.get("yMax"))\n    state = panel.get("viewState", {})\n    ax.set_xlim(left=state.get("zoomStartValue"), right=state.get("zoomEndValue"))\n\nif __name__ == "__main__":\n    parser = argparse.ArgumentParser()\n    parser.add_argument("--output", type=Path)\n    args = parser.parse_args()\n    if args.output:\n        fig.savefig(args.output, dpi=200)\n    else:\n        plt.show()\n`;
  await Deno.writeTextFile(join(destination, "plot.py"), code);
  await Deno.writeTextFile(
    join(destination, "view.json"),
    JSON.stringify({ ...view, dataPaths }, null, 2) + "\n",
  );
  await Deno.writeTextFile(
    join(destination, "requirements.txt"),
    "pyarrow\nmatplotlib\n",
  );
  await Deno.writeTextFile(
    join(destination, "README.txt"),
    "python -m pip install -r requirements.txt\npython plot.py --output figure.png\nEdit plot.py to refine the figure. Data are full original Parquet files.\n",
  );
  return { outputDir: destination, sources: [...usedSources], warnings };
}
