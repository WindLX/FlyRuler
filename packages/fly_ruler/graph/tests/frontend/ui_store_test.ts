import { assertEquals } from "@std/assert";
import { createPinia, setActivePinia } from "pinia";
import {
  DEFAULT_LEFT_PANEL_WIDTH,
  DEFAULT_RIGHT_PANEL_WIDTH,
  useUiStore,
} from "../../src/stores/uiStore.ts";

Deno.test("uiStore clamps and restores persisted panel widths", () => {
  localStorage.setItem("fr-graph-theme", "light");
  localStorage.removeItem("fr-graph-left-panel-width");
  localStorage.removeItem("fr-graph-right-panel-width");

  setActivePinia(createPinia());
  const initial = useUiStore();
  assertEquals(initial.leftPanelWidth, DEFAULT_LEFT_PANEL_WIDTH);
  assertEquals(initial.rightPanelWidth, DEFAULT_RIGHT_PANEL_WIDTH);

  initial.setLeftPanelWidth(100);
  initial.setRightPanelWidth(900);
  assertEquals(initial.leftPanelWidth, 240);
  assertEquals(initial.rightPanelWidth, 520);

  setActivePinia(createPinia());
  const restored = useUiStore();
  assertEquals(restored.leftPanelWidth, 240);
  assertEquals(restored.rightPanelWidth, 520);

  localStorage.removeItem("fr-graph-left-panel-width");
  localStorage.removeItem("fr-graph-right-panel-width");
  localStorage.removeItem("fr-graph-theme");
});
