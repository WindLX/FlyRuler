import { assertEquals } from "./testAssertions";
import { it as test } from "vitest";
import {
  leafName,
  relativePortRef,
  syntheticLeafName,
} from "../../src/modelgraph/utils/path";

test("path helpers derive concise graph labels", () => {
  assertEquals(
    leafName("Root.inner_loop.controller.longitudinal_attitude"),
    "longitudinal_attitude",
  );
  assertEquals(
    syntheticLeafName("Root.inner_loop._expr_effect_energy_height_63"),
    "energy_height_63",
  );
  assertEquals(
    syntheticLeafName("Root.inner_loop._expr_connect_12"),
    "connect_12",
  );
});

test("relativePortRef keeps connection endpoints unambiguous", () => {
  const systemPath = "Root.inner_loop.inner_loop";
  assertEquals(
    relativePortRef("Root.inner_loop.inner_loop::command", systemPath),
    "system::command",
  );
  assertEquals(
    relativePortRef(
      "Root.inner_loop.inner_loop.plant.actuator::position",
      systemPath,
    ),
    "plant.actuator::position",
  );
  assertEquals(
    relativePortRef("External.sensor::value", systemPath),
    "External.sensor::value",
  );
});
