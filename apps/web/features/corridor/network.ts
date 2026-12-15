// Drawing coordinates in the 900 × 540 illustration. These aren't GPS positions.
export const channels: Record<
  string,
  {
    path: string;
    point: [number, number];
    arrow: [number, number, number];
    gate?: [number, number];
  }
> = {
  hulu: {
    path: "M347 -10 C339 30 376 32 369 63 S348 98 383 130",
    point: [369, 63],
    arrow: [361, 88, 107],
  },
  subak: {
    path: "M383 130 C340 175 298 117 244 167 S218 218 173 222 S153 286 115 315 Q98 331 63 335",
    point: [136, 281],
    arrow: [189, 220, 169],
    gate: [285, 147],
  },
  induk: {
    path: "M383 130 C398 148 425 148 424 179 C423 227 457 219 475 270",
    point: [434, 212],
    arrow: [456, 237, 43],
    gate: [421, 164],
  },
  retensi: {
    path: "M475 270 C503 285 524 250 568 252 S622 203 692 226",
    point: [712, 221],
    arrow: [628, 228, -21],
    gate: [560, 252],
  },
  hilir: {
    path: "M475 270 C490 299 465 320 488 342 S529 350 530 384 C531 429 602 398 601 454 S626 475 637 550",
    point: [563, 417],
    arrow: [605, 476, 52],
    gate: [479, 310],
  },
};

export const water =
  "M680 216 Q679 199 700 194 Q719 184 727 197 Q740 206 766 199 Q801 191 790 216 L772 245 Q763 258 742 250 Q734 245 704 249 Q680 250 680 232Z";

export const statusText = {
  limit: "Melebihi kapasitas",
  watch: "Mendekati batas",
  safe: "Di bawah batas",
  unknown: "Belum tersedia",
};
