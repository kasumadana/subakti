"use client";

import { useEffect, useRef, useState, useImperativeHandle, type Ref } from "react";
import { createPortal } from "react-dom";
import { CornersIn, CornersOut, Crosshair } from "@phosphor-icons/react";
import { Map as City, Marker, LngLatBounds, NavigationControl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { band, type Network, type Slot } from "@/domain";
import { demoChannels, demoLocations } from "@/fixtures/locations";
import type { AtlasHandle } from "./CorridorMap";
import { statusText } from "./network";
import s from "./city.module.css";

interface Props {
  ref?: Ref<AtlasHandle>;
  network: Network;
  slot: Slot;
  selected: string;
  expanded: boolean;
  onSelect: (id: string) => void;
  onExpand: () => void;
  onFallback: () => void;
}

export default function CityMap({
  ref,
  network,
  slot,
  selected,
  onSelect,
  onExpand,
  expanded,
  onFallback,
}: Props) {
  const element = useRef<HTMLDivElement>(null);
  const instance = useRef<City | null>(null);
  const reset = useRef(() => {});
  const [failed, setFailed] = useState(false);
  const [markers, setMarkers] = useState<{ id: string; pin: Marker }[]>([]);
  const [gates, setGates] = useState(() => network.gates.some((g) => g.id === selected));
  const [loaded, setLoaded] = useState(false);
  useImperativeHandle(
    ref,
    () => ({
      locate(id) {
        const gate = network.gates.find((g) => g.id === id);
        setGates(!!gate);
        const point = demoLocations[gate?.segmentId ?? id];
        if (point) instance.current?.easeTo({ center: point, duration: 350 });
      },
    }),
    [network],
  );
  useEffect(() => {
    const container = element.current!;
    const theme = getComputedStyle(container);
    const surfaceColor = theme.getPropertyValue("--surface").trim() || "#fffefa";
    const mutedColor = theme.getPropertyValue("--muted").trim() || "#59666b";
    let city: City;
    try {
      city = new City({
        container,
        center: [115.23, -8.637],
        zoom: 12,
        minZoom: 10,
        maxZoom: 17,
        dragRotate: false,
        cooperativeGestures: true,
        locale: {
          "CooperativeGesturesHandler.MobileHelpText": "Gunakan dua jari untuk menggeser peta",
          "CooperativeGesturesHandler.WindowsHelpText":
            "Tekan Ctrl sambil menggulir untuk memperbesar peta",
          "CooperativeGesturesHandler.MacHelpText":
            "Tekan ⌘ sambil menggulir untuk memperbesar peta",
          "NavigationControl.ZoomIn": "Perbesar wilayah",
          "NavigationControl.ZoomOut": "Perkecil wilayah",
        },
        touchPitch: false,
        attributionControl: false,
        style: {
          version: 8,
          sources: {
            channels: { type: "geojson", data: demoChannels },
            streets: {
              type: "raster",
              tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
              maxzoom: 19,
            },
          },
          layers: [
            {
              id: "roads",
              type: "raster",
              source: "streets",
              paint: { "raster-saturation": -0.62, "raster-contrast": -0.14 },
            },
            {
              id: "outline",
              type: "line",
              source: "channels",
              paint: { "line-color": surfaceColor, "line-width": 8 },
            },
            {
              id: "network",
              type: "line",
              source: "channels",
              paint: {
                "line-width": ["case", ["boolean", ["feature-state", "selected"], false], 6, 4],
                "line-color": ["coalesce", ["feature-state", "color"], mutedColor],
                "line-dasharray": [2, 1],
              },
            },
          ],
        },
      });
    } catch {
      queueMicrotask(() => setFailed(true));
      return;
    }
    instance.current = city;
    city.addControl(new NavigationControl({ showCompass: false }), "top-right");
    const bounds = new LngLatBounds();
    const pins = network.segments.map(({ id }) => {
      const point = demoLocations[id];
      if (!point) return null;
      bounds.extend(point);
      return {
        id,
        pin: new Marker({ element: document.createElement("div") }).setLngLat(point).addTo(city),
      };
    });
    reset.current = () => {
      const padding = { left: 62, right: 70, top: 77, bottom: 86 };
      city.setMinZoom(9);
      city.fitBounds(bounds, { padding, duration: 0 });
      city.setMinZoom(city.getZoom());
    };
    reset.current();
    const observer = new ResizeObserver(() => {
      city.resize();
      reset.current();
    });
    observer.observe(container);
    const timeout = setTimeout(() => setFailed(true), 12000);
    city.on("error", () => setFailed(true));
    city.once("load", () => {
      clearTimeout(timeout);
      setMarkers(pins.filter((item) => item !== null));
      setLoaded(true);
    });
    return () => {
      clearTimeout(timeout);
      observer.disconnect();
      pins.forEach((pin) => pin?.pin.remove());
      city.remove();
      instance.current = null;
    };
  }, [network]);
  const active = network.gates.find((g) => g.id === selected)?.segmentId ?? selected;
  useEffect(() => {
    if (!loaded || !element.current) return;
    const theme = getComputedStyle(element.current);
    for (const {
      id,
      properties: { segmentId },
    } of demoChannels.features) {
      const level = band(slot.loads[segmentId]);
      const color = theme
        .getPropertyValue(level === "unknown" ? "--unknown" : "--map-" + level)
        .trim();
      instance.current?.setFeatureState(
        { source: "channels", id },
        { color, selected: active === segmentId },
      );
    }
  }, [active, slot, loaded]);
  return (
    <section className={s.frame} aria-label="Peta wilayah Denpasar">
      <div ref={element} className={s.map} inert={failed || !loaded} />
      {markers.map(({ pin, id }) => {
        const segment = network.segments.find((item) => item.id === id);
        if (!segment) return null;
        const gate = gates ? network.gates.find((item) => item.segmentId === id) : undefined;
        if (gates && !gate) return null;
        const { name } = segment;
        const value = slot.loads[id];
        return createPortal(
          <button
            type="button"
            data-band={band(value)}
            data-id={id}
            className={s.pin}
            aria-pressed={active === id}
            aria-label={
              gate
                ? "Temuku " + gate.id + ", bukaan " + slot.openings[gate.id] + "%"
                : name + ", " + (value == null ? "" : value + "%, ") + statusText[band(value)]
            }
            onClick={() => onSelect(gate?.id ?? id)}
          >
            {gate ? (
              <>
                {" "}
                {gate.id}
                <b>{slot.openings[gate.id]}%</b>
              </>
            ) : (
              <>
                {name}
                <strong>{value == null ? "—" : value + "%"}</strong>
              </>
            )}
          </button>,
          pin.getElement(),
          id,
        );
      })}
      <div className={s.tools}>
        <button className={s.layer} aria-pressed={gates} onClick={() => setGates(!gates)}>
          Temuku
        </button>
        <button title="Seluruh wilayah" onClick={() => reset.current()}>
          <Crosshair size={16} aria-hidden="true" />
        </button>
        <button title={expanded ? "Tutup layar penuh" : "Layar penuh"} onClick={onExpand}>
          {expanded ? (
            <CornersIn size={16} aria-hidden="true" />
          ) : (
            <CornersOut size={16} aria-hidden="true" />
          )}
        </button>
      </div>
      <div className={s.legend}>
        {gates ? "Bukaan (%) · " : ""}Beban<span data-band="safe">&lt;80%</span>
        <span data-band="watch">80–100%</span>
        <span data-band="limit">&gt;100%</span>
      </div>
      <div className={s.credit}>
        <strong>Jaringan simulasi</strong>
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
          © OpenStreetMap contributors
        </a>
      </div>
      {(!loaded || failed) && (
        <div role="status" className={s.message}>
          {failed
            ? "Peta wilayah tidak dapat dimuat. Cek jaringan atau dukungan WebGL."
            : "Memuat peta Denpasar…"}
          <button onClick={onFallback}>Gunakan skema</button>
        </div>
      )}
    </section>
  );
}
