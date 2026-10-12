import type { PlotView } from "../../src/types/index.ts";
export function sampleView(sourceId = "test_data.parquet"): PlotView {
  return {
    version: 1,
    runs: [{
      sourceId,
      batch: 0,
      name: "Run A",
      color: "#38BDF8",
      time: { origin: "event", eventTime: 0.2, offset: 1 },
    }],
    missing: "warn",
    maxPoints: 5,
    syncCharts: true,
    charts: [{
      id: "p1",
      title: "Position",
      x: 0,
      y: 0,
      w: 12,
      h: 4,
      linked: true,
      xLabel: "Elapsed (s)",
      yLabel: "Position",
      legend: true,
      yMin: -2,
      yMax: 2,
      viewState: { zoomStartValue: 0.8, zoomEndValue: 1.8 },
      curveStyles: [{
        curveKey: JSON.stringify([sourceId, 0, "y:position"]),
        alias: "Original",
        color: "#38BDF8",
        lineWidth: 2,
        linePattern: "dashed",
        visible: true,
      }],
    }],
  };
}
