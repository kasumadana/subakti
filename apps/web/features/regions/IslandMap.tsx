"use client";
import { useEffect, useRef, useState } from "react";
import { Map as Atlas, Marker, NavigationControl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Crosshair } from "@phosphor-icons/react";
import { demoLocations } from "@/fixtures/locations";
import { extent, type Point, inView } from "./regions";
import s from "./regions.module.css";

type Props = {
  locationId: string;
  locationName: string;
  editing: boolean;
  point: Point | null;
  pick: (p: Point) => void;
  onPilot: () => void;
};
export default function IslandMap({
  editing,
  point,
  pick,
  onPilot,
  locationId,
  locationName,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const instance = useRef<Atlas | null>(null);
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const reviewing = !editing && point !== null;
  function reset() {
    instance.current?.fitBounds(extent, { padding: 18, duration: 0 });
  }
  useEffect(() => {
    const node = container.current!;
    let map: Atlas;
    try {
      map = new Atlas({
        container: node,
        attributionControl: false,
        dragRotate: false,
        touchPitch: false,
        cooperativeGestures: true,
        locale: {
          "NavigationControl.ZoomIn": "Perbesar",
          "NavigationControl.ZoomOut": "Perkecil",
          "CooperativeGesturesHandler.MobileHelpText": "Gunakan dua jari untuk menggeser peta",
          "CooperativeGesturesHandler.WindowsHelpText":
            "Tekan Ctrl sambil menggulir untuk memperbesar peta",
          "CooperativeGesturesHandler.MacHelpText":
            "Tekan ⌘ sambil menggulir untuk memperbesar peta",
        },
        bounds: extent,
        fitBoundsOptions: { padding: 18 },
        minZoom: 6,
        maxZoom: 16,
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
            {
              id: "bali",
              source: "osm",
              type: "raster",
              paint: { "raster-saturation": -0.38, "raster-contrast": -0.08 },
            },
          ],
        },
      });
    } catch {
      queueMicrotask(() => setFailed(true));
      return;
    }
    instance.current = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    const timer = setTimeout(() => setFailed(true), 12000);
    map.once("load", () => {
      clearTimeout(timer);
      setReady(true);
    });
    map.on("error", () => setFailed(true));
    const observer = new ResizeObserver(() => {
      map.resize();
      reset();
    });
    observer.observe(node);
    return () => {
      clearTimeout(timer);
      observer.disconnect();
      map.remove();
      instance.current = null;
    };
  }, []);
  useEffect(() => {
    const map = instance.current;
    if (!map || !ready) return;
    if (editing) {
      const choose = (event: { lngLat: { lng: number; lat: number } }) =>
        pick([Number(event.lngLat.lng.toFixed(5)), Number(event.lngLat.lat.toFixed(5))]);
      map.on("click", choose);
      map.getCanvas().style.cursor = "crosshair";
      return () => {
        map.off("click", choose);
        map.getCanvas().style.cursor = "";
      };
    }
    if (reviewing) return;
    if (map.getZoom() > 10) map.easeTo({ center: demoLocations[locationId] });
    else reset();
    const button = document.createElement("button");
    button.className = s.marker;
    button.textContent = locationName;
    button.onclick = () => {
      map.easeTo({ center: demoLocations[locationId], zoom: 11 });
      onPilot();
    };
    const pilot = new Marker({ element: button, anchor: "bottom" })
      .setLngLat(demoLocations[locationId])
      .addTo(map);
    return () => {
      pilot.remove();
    };
  }, [editing, reviewing, ready, pick, onPilot, locationId, locationName]);
  useEffect(() => {
    const map = instance.current;
    if (!map || !ready || !point || !inView(point)) return;
    const marker = new Marker({ color: "#855000" }).setLngLat(point).addTo(map);
    if (reviewing) map.easeTo({ center: point, zoom: 11 });
    else if (!map.getBounds().contains(point)) map.easeTo({ center: point });
    return () => {
      marker.remove();
    };
  }, [point, ready, reviewing]);
  return (
    <section aria-label="Peta Bali" className={s.map}>
      <div className={s.canvas} ref={container} inert={failed} />
      {failed ? (
        <p role="status" className={s.failure}>
          Peta tidak tersedia.{" "}
          {editing
            ? "Isi koordinat pada formulir."
            : reviewing
              ? "Lihat koordinat di rincian draf."
              : "Pilih Tukad Badung dari daftar jaringan."}
        </p>
      ) : (
        <>
          <button className={s.reset} onClick={reset} title="Tampilkan seluruh Bali">
            <Crosshair size={16} aria-hidden="true" />
          </button>
          <div className={s.credit}>
            <span>
              {editing
                ? "Pilih titik acuan pada peta"
                : reviewing
                  ? "Titik acuan draf"
                  : "Titik simulasi"}
            </span>
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
              © OpenStreetMap contributors
            </a>
          </div>
        </>
      )}
    </section>
  );
}
