import { memo, useId } from "react";

// Decorative textures for the schematic only. The selectable network is a
// separate layer, so none of these paths represents a surveyed feature.
type TerrainProps = { parcels: boolean; urban: boolean };

const greens = ["#cbdcb9", "#d9e3c4", "#bcd3af", "#d0ddbb", "#dde5c9", "#c3d6b1"];
const stone = ["#d8d4c9", "#dbd7cd", "#d4d1c8", "#e0ded4"];

// Terrace edges meet across a 272 × 176 tile. Each row follows the same
// relief, but the field divisions and the terraces' depth vary independently.
const terraces = (() => {
  const fields = greens.map(() => "");
  const rows = [0, 17, 28, 48, 60, 84, 95, 116, 132, 150, 164, 176];
  const widths = [37, 52, 44, 70, 24, 45];
  const point = (x: number, y: number) => {
    const u = (x * Math.PI) / 136;
    const v = (y * Math.PI) / 88;
    const bend = 17 * Math.cos(u + 0.6 * Math.sin(v)) + 4 * Math.sin(2 * u + v);
    return [Math.round(x + 8 * Math.sin(v)), Math.round(y + bend)];
  };
  const terraceEdge = (start: number, end: number, y: number) => {
    const [mx, my] = point((start + end) / 2, y);
    const a = point(start, y);
    const b = point(end, y);
    return `Q${mx} ${2 * my - (a[1] + b[1]) / 2} ${b}`;
  };

  for (let row = 1; row < rows.length; row++) {
    let x = ((row * 29) % 57) - 28;
    for (let col = 0; col < widths.length; col++) {
      const end = x + widths[(col + row * 2) % widths.length];
      const shade = (row * 7 + col * 5 + row * col * 2) % greens.length;
      const top = rows[row - 1];
      const bottom = rows[row];
      fields[shade] +=
        `M${point(x, top)}${terraceEdge(x, end, top)}L${point(end, bottom)}${terraceEdge(end, x, bottom)}Z`;
      x = end;
    }
  }
  return fields;
})();

// Group footprints by ink rather than rendering an element for every roof.
const town = (() => {
  const footprints = stone.map(() => "");
  const blocks = [0, 39, 97, 145, 212];
  const lanes = [0, 29, 67, 92, 130, 161];
  const widths = [7, 11, 6, 9, 15, 6, 8, 9, 4, 8, 7, 14];
  for (let i = 1; i < blocks.length; i++) {
    for (let j = 1; j < lanes.length; j++) {
      for (let side = 0; side < 2; side++) {
        let x = blocks[i - 1] + 4;
        let n = i * 3 + j * 5 + side * 2;
        while (x < blocks[i] - 7) {
          const w = Math.min(widths[n % widths.length], blocks[i] - x - 3);
          const h = Math.min(5 + ((7 * n) % 10), (lanes[j] - lanes[j - 1]) / 2 - 4);
          const y = side ? lanes[j] - h - 3 : lanes[j - 1] + 3;
          const shape = n % 3 ? `h${w}v${h}h-${w}` : `h${w}v${h - 3}h-3v3h-${w - 3}`;
          footprints[(i + j + n) % stone.length] += `M${x},${y}${shape}Z`;
          x += w + 1 + (n % 3);
          n++;
        }
      }
    }
  }
  return footprints;
})();

const roads = [
  "M-5 210 C106 180 110 212 188 186 S233 168 279 140 Q316 120 345 130 L456 165 C501 183 547 142 600 142 Q697 155 751 129 L819 91 L906 67",
  "M190 -5 C224 46 206 76 239 112 L291 164 Q312 185 285 239 L253 293 L230 364 L248 413 L226 551",
  "M501 -10 L528 60 Q533 84 509 114 L465 165 C428 199 445 235 407 258 L378 281 C356 303 382 353 358 382 L336 403 L298 552",
  "M-10 395 L79 368 Q141 349 163 356 L252 392 Q294 416 336 403 L453 353 Q476 341 506 339 L624 321 L705 298 L794 268 L915 238",
  "M621 551 L600 444 L574 328 L551 252 Q528 190 558 148 L589 85 Q600 51 629 -6",
  "M372 551 L408 469 Q414 451 445 447 L572 433 L709 411 Q755 400 794 411 L908 433",
  "M811 -4 L795 66 L822 115 L803 155 C774 202 842 247 811 290 L760 355 L740 405 L716 553",
  "M-6 79 C54 99 96 88 139 136 L188 186 Q213 203 181 250 L157 283 L161 353 L109 441 L121 551",
].join(" ");

const lanes = [
  "M-5 302 Q66 268 157 283 L253 293 L328 303 Q352 304 378 281 L471 248 L551 252 L605 222 L634 181 L668 148 L676 -3",
  "M98 -10 L123 45 L137 88 L192 117 L239 112 L310 80 L381 77 L449 105 L509 114 L589 85 L675 64 L795 66",
  "M-10 503 L46 488 L109 441 L190 463 L242 449 L318 477 L386 511 L505 486 L654 474 L727 480 L907 518",
  "M220 21 L261 31 L304 18 L350 22 L412 12 L521 41 L623 8 M309 80 L337 129 M149 142 L196 117",
  "M15 207 L34 278 L68 322 L78 369 M43 488 L28 407 L0 373 M353 380 L442 401 L474 450 M238 370 L324 369 L338 404",
  "M105 191 L102 224 L149 242 L184 241 L265 259 M327 303 L308 333 L257 313 M295 209 L373 235 L400 282 L453 353 L491 443 L505 486 L514 546",
  "M453 353 L515 371 L586 382 L658 364 L646 315 L628 263 M616 63 L620 144 M774 0 L766 62 L721 139",
  "M640 258 L726 289 L753 351 L813 369 L901 381 M821 113 L906 134 M801 157 L852 193 L900 189 M851 192 L870 246 L850 319 L764 352",
].join(" ");

const contours = Array.from({ length: 18 }, (_, i) => (
  <path
    key={i}
    transform={`translate(${-7 * i} ${-6 * i})`}
    strokeWidth={i % 5 === 0 ? 1.2 : 0.7}
    d="M-15 185 Q5 169 38 174 T92 146 C108 104 161 153 170 97 S225 60 222 20 Q218 -33 278 -43"
  />
));

export const Terrain = memo(function Terrain({ parcels, urban }: TerrainProps) {
  const uid = useId();
  const ink = (id: string) => `url(#${uid}-${id})`;
  return (
    <g aria-hidden="true" pointerEvents="none">
      <defs>
        <g id={`${uid}-terraces`} stroke="#eef0db" strokeWidth="1.2" strokeLinejoin="round">
          {terraces.map((d, i) => (
            <path key={i} d={d} fill={greens[i]} />
          ))}
        </g>
        <pattern
          id={`${uid}-rice`}
          width="272"
          height="176"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(-18)"
        >
          <rect width="272" height="176" fill="#e5eacf" />
          {[-272, 0, 272].flatMap((x) =>
            [-176, 0, 176].map((y) => (
              <use key={`${x},${y}`} href={`#${uid}-terraces`} x={x} y={y} />
            )),
          )}
        </pattern>
        <pattern
          id={`${uid}-plots`}
          href={`#${uid}-rice`}
          patternTransform="rotate(24) scale(.82 1.06)"
        />
        <pattern
          id={`${uid}-blocks`}
          width="212"
          height="161"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(-11)"
        >
          <rect width="212" height="161" fill="#eae7de" />
          <path
            d="M0 29H212 M0 67H212 M0 92H212 M0 130H212 M39 0V161 M97 0V161 M145 0V161"
            fill="none"
            stroke="#f9f7ef"
            strokeWidth="2.7"
          />
          {town.map((d, i) => (
            <path key={i} d={d} fill={stone[i]} />
          ))}
        </pattern>
        <pattern
          id={`${uid}-streets`}
          href={`#${uid}-blocks`}
          patternTransform="rotate(18) scale(.83 .92)"
        />
        <pattern
          id={`${uid}-houses`}
          href={`#${uid}-blocks`}
          patternTransform="rotate(-39) scale(.72 .87)"
        />
        <g id={`${uid}-trees`} fill="#b2c6a6">
          <circle r="4" />
          <circle cx="6" cy="-3" r="3" />
          <circle cx="16" cy="-2" r="5" />
          <circle cx="4" cy="4" r="3" />
          <circle cx="11" cy="2" r="4" />
          <circle cx="24" cy="-5" r="3" />
          <circle cx="20" cy="3" r="2" />
          <circle cx="30" cy="-2" r="2" />
        </g>
      </defs>

      <rect width="900" height="540" fill="var(--map-land, #e8e9df)" />
      {parcels && (
        <g opacity=".93">
          <path
            fill={ink("rice")}
            d="M0 540V160L136 133 L240 0H900V190L802 229L703 300L644 266L592 332L476 357L333 433L217 540Z"
          />
          <path
            fill={ink("plots")}
            d="M0 301 Q54 271 157 283 L253 293 L287 235 L380 239 L407 258 L378 281 L358 382 L219 540 H0Z M308 0H626L589 85L560 148Q501 142 460 166L338 126L310 80Z M624 0 H900V65L818 93L742 132L669 148L590 141L613 72Z"
          />
          <path
            fill="#c6d6bc"
            d="M0 0H230Q194 38 208 70 Q189 67 163 111Q120 129 108 160 C96 189 46 153 0 200Z"
          />
          <g fill="none" stroke="#99ae90" opacity=".66">
            {contours}
          </g>
          <path
            fill="#c0d2b0"
            d="M0 405L95 368L129 381L88 426L31 459L0 484Z M688 298L621 264L606 207L644 174L686 149L798 127L783 186L811 255Z M773 0H900V43L860 64L829 58L813 25Z"
          />
          <g opacity=".8">
            {[
              [20, 185, -12],
              [35, 176, -26],
              [124, 163, -45],
              [245, 48, 37],
              [169, 309, 64],
              [227, 364, -63],
              [46, 392, -18],
              [361, 341, -74],
              [406, 49, 12],
              [606, 143, 15],
              [453, 291, -24],
              [653, 157, -8],
              [750, 148, -27],
              [763, 252, 5],
              [831, 15, 48],
              [720, 281, -17],
              [577, 286, 23],
              [323, 190, -24],
            ].map(([x, y, angle]) => (
              <use
                key={x}
                href={`#${uid}-trees`}
                transform={`translate(${x} ${y}) rotate(${angle})`}
              />
            ))}
          </g>
        </g>
      )}

      {urban && (
        <g>
          <path
            fill={ink("blocks")}
            d="M297 540L334 402 L412 370 L451 324 L523 316 L551 251 L606 229 L640 295 L712 285 L809 260 L829 233 L900 226 V540Z"
          />
          <path
            fill={ink("streets")}
            d="M742 403 L760 353 L808 295 L823 246 L804 197 L828 144 L900 132 V540 H719Z M101 540 L108 440 L144 391 L186 412 L243 403 L336 402 L411 366 L442 401 L408 470 L371 540Z"
          />
          <path
            fill={ink("houses")}
            d="M900 241L815 268 L862 192 L900 187Z M0 507L44 483L97 446L132 467L117 540 H0Z M305 386L336 344L378 364L331 403Z M120 379L160 352L201 363L174 389Z M218 206L242 165L264 153L289 191L275 222L254 242Z M363 40L391 27L424 44L395 80L365 66Z M478 120L513 83L529 94L521 133L497 151Z M746 83L767 50L790 46L810 94L760 107Z"
          />
          <path
            fill="#d1debf"
            d="M390 424L430 408L441 437L407 448Z M572 395L623 387L629 420L584 428Z M779 391L814 367L846 377L833 404L796 401Z M300 468L310 441L328 448L319 472Z M803 484L823 492L819 509L794 502Z"
          />
        </g>
      )}

      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <g stroke="var(--map-water, #91b8c7)" opacity=".78">
          <path
            strokeWidth="2.1"
            d="M226 0Q225 53 259 60T306 100Q322 115 383 130 M900 107Q799 111 752 161L722 195 M115 315 C142 383 202 377 189 414 S220 480 184 540 M475 270C460 320 397 307 411 345S436 386 414 470Q408 516 441 540"
          />
          <path
            strokeWidth="1.4"
            d="M61 0Q77 52 153 90C214 120 162 157 216 178 M564 0C576 102 677 57 657 131Q649 164 686 205 M340 540C346 497 384 490 379 440S406 334 410 339"
          />
          <path
            strokeWidth="3.4"
            d="M240 335 C243 371 308 343 327 385 S269 413 283 468 S265 527 274 547"
          />
        </g>
        <path d={lanes} stroke="#faf8ef" strokeWidth="2.6" />
        <path d={roads} stroke="#cecdbf" strokeWidth="7" opacity=".8" />
        <path d={roads} stroke="#fffdf6" strokeWidth="5.2" />
      </g>
    </g>
  );
});
