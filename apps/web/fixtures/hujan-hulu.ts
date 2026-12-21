import type { Network, Slot } from "../domain";

// Synthetic demo inputs. Nothing here is a surveyed location or a solver result.
const segments: Network["segments"] = [
  {
    id: "hulu",
    name: "Hulu Penatih",
    capacity: 25,
    description: "Aliran masuk dari hulu menuju percabangan jaringan.",
  },
  {
    id: "subak",
    name: "Subak Sembung",
    capacity: 8,
    description: "Saluran irigasi untuk kelompok petak Subak.",
  },
  {
    id: "induk",
    name: "Induk Renon",
    capacity: 20,
    description: "Saluran utama menuju retensi dan kawasan hilir.",
  },
  {
    id: "retensi",
    name: "Kolam retensi",
    capacity: null,
    description: "Cabang penampungan sementara dari saluran induk.",
  },
  {
    id: "hilir",
    name: "Gajah Mada",
    capacity: 10,
    description: "Drainase hilir di kawasan perdagangan Gajah Mada dan Pasar Badung.",
  },
];

const gates: Network["gates"] = [
  { id: "T-01", name: "Sembung", segmentId: "subak", actual: 40 },
  { id: "T-02", name: "Renon", segmentId: "induk", actual: 70 },
  { id: "T-03", name: "Retensi", segmentId: "retensi", actual: 30 },
  { id: "T-04", name: "Gajah Mada", segmentId: "hilir", actual: 60 },
];

const parcels: Network["parcels"] = [
  { id: "P-01", name: "Tempek A", segmentId: "subak", phase: "Persemaian" },
  { id: "P-02", name: "Tempek B", segmentId: "subak", phase: "Vegetatif" },
  { id: "P-03", name: "Tempek C", segmentId: "subak", phase: "Panen" },
  { id: "P-04", name: "Tempek D", segmentId: "induk", phase: "Vegetatif" },
  { id: "P-05", name: "Tempek E", segmentId: "induk", phase: "Persemaian" },
  { id: "P-06", name: "Tempek F", segmentId: "induk", phase: "Panen" },
];

const clusters = [
  { name: "Pertokoan Gajah Mada", units: 80, segmentId: "hilir" },
  { name: "Pasar Badung", units: 60, segmentId: "hilir" },
];

// Columns: rainfall upstream / downstream in mm/hour, then capacity percentages
// at Penatih, Sembung, Renon, the retention channel and Gajah Mada respectively.
const series = [
  [0, 0, 38, 40, 43, 25, 42],
  [0, 0, 35, 40, 42, 24, 40],
  [1, 0, 37, 41, 42, 23, 39],
  [0, 0, 36, 40, 41, 24, 38],
  [0, 0, 36, 40, 40, 23, 38],
  [2, 1, 40, 43, 44, 25, 41],
  [4, 1, 46, 48, 48, 27, 46],
  [5, 2, 51, 52, 52, 30, 51],
  [3, 2, 48, 54, 54, 32, 53],
  [2, 1, 46, 53, 52, 33, 51],
  [1, 0, 43, 49, 50, 31, 49],
  [3, 0, 46, 48, 51, 30, 50],
  [6, 2, 51, 50, 55, 32, 58],
  [11, 4, 58, 53, 61, 34, 68],
  [19, 7, 65, 57, 72, 37, 86],
  [29, 10, 72, 61, 82, 40, 110],
  [35, 14, 76, 64, 92, 43, 128],
  [26, 13, 70, 65, 88, 47, 116],
  [14, 9, 62, 62, 78, 50, 97],
  [8, 6, 56, 58, 68, 48, 81],
  [5, 4, 52, 55, 62, 45, 70],
  [3, 2, 48, 50, 57, 42, 61],
  [1, 0, 44, 48, 52, 38, 55],
  [0, 0, 40, 45, 48, 33, 50],
];

const baseline = series.map<Slot>((row, hour) => {
  const [rain, downstreamRain, hulu, subak, induk, retensi, hilir] = row;
  const peak = hour >= 15 && hour <= 17;
  return {
    timestamp: `2026-12-15T${String(hour).padStart(2, "0")}:00:00+08:00`,
    isPastObservation: hour < 14,
    rain,
    downstreamRain,
    loads: { hulu, subak, induk, retensi, hilir },
    openings: { "T-01": 40, "T-02": 70, "T-03": 30, "T-04": 60 },
    parcelStatus: {
      "P-01": "Cukup",
      "P-02": "Cukup",
      "P-03": peak ? "Air berlebih" : "Kering",
      "P-04": "Cukup",
      "P-05": "Cukup",
      "P-06": peak ? "Air berlebih" : "Kering",
    },
  };
});

export const rainNetwork: Network = {
  name: "Tukad Badung — Gajah Mada",
  version: "hujan-hulu-v1",
  updatedAt: "2026-12-15T14:00:00+08:00",
  source: "Simulasi Subakti",
  stale: false,
  segments,
  gates,
  parcels,
  clusters,
  baseline,
};

// Predetermined comparison for the same horizon and forecast as the baseline.
const comparison: Record<number, Slot["loads"]> = {
  15: { hulu: 72, subak: 70, induk: 75, retensi: 65, hilir: 81 },
  16: { hulu: 76, subak: 74, induk: 79, retensi: 73, hilir: 89 },
  17: { hulu: 70, subak: 73, induk: 77, retensi: 71, hilir: 86 },
};

export const proposal = baseline.map<Slot>((slot, hour) => {
  if (!comparison[hour]) return slot;
  return {
    ...slot,
    loads: comparison[hour],
    openings: { "T-01": 50, "T-02": 60, "T-03": 60, "T-04": 20 },
    parcelStatus: { ...slot.parcelStatus, "P-03": "Kering", "P-06": "Kering" },
  };
});
