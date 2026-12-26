"use client";
import { useEffect, useRef, useState } from "react";
import { Map as MapLibre, Marker } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { demoLocations } from "@/fixtures/locations";
import s from "./city.module.css";

export default function BaliOverview() {
  const container = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const node = container.current!;
    let map: MapLibre;
    try {
      map = new MapLibre({
        container: node,
        interactive: false,
        attributionControl: false,
        bounds: [
          [114.4, -8.87],
          [115.76, -8.03],
        ],
        fitBoundsOptions: { padding: 10 },
        style: {
          version: 8,
          sources: {
            osm: {
              type: "raster",
              tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
            },
          },
          layers: [
            { type: "raster", source: "osm", id: "bali", paint: { "raster-saturation": -0.56 } },
          ],
        },
      });
    } catch {
      queueMicrotask(() => setFailed(true));
      return;
    }
    map.on("error", () => setFailed(true));
    const marker = new Marker({ color: "#215c68", scale: 0.85 })
      .setLngLat(demoLocations.hilir)
      .addTo(map);
    return () => {
      marker.remove();
      map.remove();
    };
  }, []);
  return (
    <figure className={s.overview}>
      <div ref={container} aria-hidden="true" hidden={failed} />
      {failed ? (
        <figcaption>Peta Bali tidak tersedia. Pilih jaringan di bawah.</figcaption>
      ) : (
        <figcaption>
          Denpasar · titik simulasi{" "}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
            © OpenStreetMap contributors
          </a>
        </figcaption>
      )}
    </figure>
  );
}
