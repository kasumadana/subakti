// Approximate anchors for the demo, never surveyed structures or flood boundaries.
export const demoLocations: Record<string, [number, number]> = {
  hulu: [115.25, -8.605],
  subak: [115.217, -8.614],
  induk: [115.236, -8.664],
  retensi: [115.257, -8.648],
  hilir: [115.212, -8.655],
};

// Conceptual links only. IDs match the synthetic fixture, not physical watercourses.
const fork = [115.232, -8.625];
const junction = [115.232, -8.642];
const links: Record<string, number[][]> = {
  hulu: [demoLocations.hulu, fork],
  subak: [fork, demoLocations.subak],
  induk: [fork, junction, demoLocations.induk],
  retensi: [junction, demoLocations.retensi],
  hilir: [junction, demoLocations.hilir],
};

export const demoChannels = {
  type: "FeatureCollection" as const,
  features: Object.entries(links).map(([segmentId, coordinates], id) => ({
    type: "Feature" as const,
    id,
    properties: { segmentId, simulated: true },
    geometry: { type: "LineString" as const, coordinates },
  })),
};
