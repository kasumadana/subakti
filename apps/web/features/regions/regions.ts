export type Point = [number, number];
export type Branch = { channel: string; gate: string; guard: string; parcels: string[] };
export type Draft = {
  branches: Branch[];
  name: string;
  district: string;
  point: Point;
  coordinator: string;
  gate: string;
  guard: string;
};
export const districts = [
  "Badung",
  "Bangli",
  "Buleleng",
  "Gianyar",
  "Jembrana",
  "Karangasem",
  "Klungkung",
  "Tabanan",
  "Kota Denpasar",
];
export const coordinators = ["Koordinator contoh A", "Koordinator contoh B"];
export const guards = [
  "Penjaga contoh A",
  "Penjaga contoh B",
  "Penjaga contoh C",
  "Penjaga contoh D",
];

// Viewport bounds only. Official boundaries and watercourses need independent verification.
export const extent: [Point, Point] = [
  [114.38, -8.9],
  [115.8, -8.0],
];
export function inView([lng, lat]: Point) {
  return (
    Number.isFinite(lng) &&
    Number.isFinite(lat) &&
    lng >= extent[0][0] &&
    lng <= extent[1][0] &&
    lat >= extent[0][1] &&
    lat <= extent[1][1]
  );
}
export function validateDraft(draft: Draft, others: Draft[]) {
  if (!draft.name.trim() || !draft.gate.trim()) return "Isi nama jaringan dan pintu pertama.";
  const name = draft.name.trim().toLowerCase();
  if (name === "tukad badung" || others.some((d) => d.name.trim().toLowerCase() === name))
    return "Nama jaringan ini sudah digunakan.";
  if (!districts.includes(draft.district)) return "Pilih kabupaten atau kota.";
  if (!inView(draft.point))
    return "Tentukan titik di sekitar Bali melalui peta atau isi koordinat.";
  if (!coordinators.includes(draft.coordinator) || !guards.includes(draft.guard))
    return "Pilih koordinator jaringan dan penjaga pintu.";
  if (
    draft.branches
      .slice(1)
      .some((b) => b.gate.toLowerCase() === draft.gate.toLowerCase() || b.guard === draft.guard)
  )
    return "Nama pintu atau penjaga sudah digunakan di saluran lain.";
  return "";
}
