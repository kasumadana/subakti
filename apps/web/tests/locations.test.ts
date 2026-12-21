import { expect, it } from "vitest";
import { demoChannels, demoLocations } from "@/fixtures/locations";
import { rainNetwork } from "@/fixtures/hujan-hulu";

it("matches simulated channel GeoJSON to network IDs and geographic markers", () => {
  const ids = rainNetwork.segments.map((s) => s.id).sort();
  expect(demoChannels.features.map((f) => f.properties.segmentId).sort()).toEqual(ids);
  expect(new Set(demoChannels.features.map((f) => f.id)).size).toBe(ids.length);
  for (const { properties, geometry } of demoChannels.features) {
    expect(properties.simulated).toBe(true);
    expect(geometry.type).toBe("LineString");
    expect(geometry.coordinates.length).toBeGreaterThanOrEqual(2);
    expect(geometry.coordinates).toContainEqual(demoLocations[properties.segmentId]);
    for (const [lng, lat] of geometry.coordinates) {
      expect(lng).toBeGreaterThan(115);
      expect(lng).toBeLessThan(116);
      expect(lat).toBeGreaterThan(-9);
      expect(lat).toBeLessThan(-8);
    }
  }
  for (const gate of rainNetwork.gates) expect(ids).toContain(gate.segmentId);
});
