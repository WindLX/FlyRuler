import { assertEquals } from "./testAssertions";
import { it as test } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import {
  COLLAPSED_SECTIONS_STORAGE_KEY,
  DEFAULT_LEFT_PANEL_WIDTH,
  DEFAULT_RIGHT_PANEL_WIDTH,
  PANEL_SECTION_IDS,
  useUiStore,
} from "../../src/modelgraph/stores/uiStore";

test("uiStore clamps and restores persisted panel widths", () => {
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

test("uiStore remembers collapsed overview sections across reloads", () => {
  localStorage.removeItem(COLLAPSED_SECTIONS_STORAGE_KEY);

  setActivePinia(createPinia());
  const initial = useUiStore();
  assertEquals(initial.hasCollapsedSections, false);
  for (const id of PANEL_SECTION_IDS) {
    assertEquals(initial.isSectionCollapsed(id), false);
  }

  initial.toggleSection("connections");
  assertEquals(initial.isSectionCollapsed("connections"), true);
  assertEquals(initial.hasCollapsedSections, true);

  initial.collapseAllSections();
  for (const id of PANEL_SECTION_IDS) {
    assertEquals(initial.isSectionCollapsed(id), true);
  }

  initial.expandAllSections();
  assertEquals(initial.hasCollapsedSections, false);

  initial.setSectionCollapsed("blocks", true);
  initial.setSectionCollapsed("exposedInputs", false);
  assertEquals(initial.isSectionCollapsed("blocks"), true);

  // 折叠状态必须同步落到 localStorage，重建 pinia 后直接读回。
  setActivePinia(createPinia());
  const restored = useUiStore();
  assertEquals(restored.isSectionCollapsed("blocks"), true);
  assertEquals(restored.isSectionCollapsed("exposedInputs"), false);
  assertEquals(restored.isSectionCollapsed("connections"), false);
  assertEquals(restored.hasCollapsedSections, true);

  localStorage.removeItem(COLLAPSED_SECTIONS_STORAGE_KEY);
});
