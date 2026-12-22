"use client";

import { useEffect } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup, GeoJSON, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

export type MapPoint = {
  id: string;
  name: string;
  city: string;
  lat: number;
  lng: number;
  industry?: string;
  is_synthetic?: boolean;
  data_origin?: string;
};

function mainBoundary(boundary: GeoJSON.GeoJsonObject): GeoJSON.GeoJsonObject {
  const feature = boundary as GeoJSON.Feature;
  const geometry = ((feature as GeoJSON.Feature).geometry || boundary) as GeoJSON.MultiPolygon | GeoJSON.Polygon | GeoJSON.Geometry;
  if (!geometry || geometry.type !== "MultiPolygon") return boundary;
  let best = geometry.coordinates[0];
  let bestArea = -1;
  for (const polygon of geometry.coordinates) {
    const ring = polygon[0] || [];
    const lngs = ring.map((pt) => pt[0]);
    const lats = ring.map((pt) => pt[1]);
    const area = (Math.max(...lngs) - Math.min(...lngs)) * (Math.max(...lats) - Math.min(...lats));
    if (area > bestArea) {
      bestArea = area;
      best = polygon;
    }
  }
  return { type: "Polygon", coordinates: best } as GeoJSON.Polygon;
}

function FitToData({
  points,
  boundary,
}: {
  points: MapPoint[];
  boundary?: GeoJSON.GeoJsonObject | null;
}) {
  const map = useMap();
  useEffect(() => {
    const bounds = L.latLngBounds([]);
    // Prefer the visible points so elongated city exclaves do not zoom the urban core out.
    if (points.length) {
      const lats = points.map((p) => p.lat).sort((a, b) => a - b);
      const lngs = points.map((p) => p.lng).sort((a, b) => a - b);
      const pick = (values: number[], pct: number) => values[Math.min(values.length - 1, Math.max(0, Math.round((values.length - 1) * pct)))];
      // Use the central mass of points so a few far-edge locations do not keep a large city zoomed out.
      bounds.extend([pick(lats, 0.08), pick(lngs, 0.08)]);
      bounds.extend([pick(lats, 0.92), pick(lngs, 0.92)]);
    } else if (boundary) {
      const layer = L.geoJSON(mainBoundary(boundary));
      const layerBounds = layer.getBounds();
      if (layerBounds.isValid()) bounds.extend(layerBounds);
    }
    if (bounds.isValid()) {
      map.invalidateSize();
      map.fitBounds(bounds.pad(0.08), { maxZoom: 13, animate: false });
      const timer = window.setTimeout(() => {
        map.invalidateSize();
        map.fitBounds(bounds.pad(0.08), { maxZoom: 13, animate: false });
      }, 150);
      return () => window.clearTimeout(timer);
    }
  }, [map, points, boundary]);
  return null;
}

export default function MapView({
  points,
  boundary,
}: {
  points: MapPoint[];
  boundary?: GeoJSON.GeoJsonObject | null;
}) {
  const center: [number, number] = points[0] ? [points[0].lat, points[0].lng] : [37.33, -121.89];
  const radius = points.length > 150 ? 4 : 7;
  return (
    <div className="h-[520px] overflow-hidden rounded-[14px] border border-[var(--border)]">
      <MapContainer center={center} zoom={10} scrollWheelZoom className="h-full w-full">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitToData points={points} boundary={boundary} />
        {boundary ? (
          <GeoJSON
            key={JSON.stringify(boundary).slice(0, 80)}
            data={boundary}
            style={{ color: "#059669", weight: 2, fillOpacity: 0.06 }}
          />
        ) : null}
        {points.map((p) => {
          const real = p.data_origin === "real_public";
          return (
            <CircleMarker
              key={p.id}
              center={[p.lat, p.lng]}
              radius={radius}
              pathOptions={{ color: real ? "#059669" : "#6366f1" }}
            >
              <Popup>
                <strong>{p.name}</strong>
                <div>{p.city}</div>
                {p.is_synthetic ? <div>Synthetic demonstration business</div> : null}
                {p.data_origin === "real_public" ? <div>Real public Overture location</div> : null}
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
