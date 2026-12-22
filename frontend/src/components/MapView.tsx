"use client";

import { useEffect } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";

export type MapPoint = {
  id: string;
  name: string;
  city: string;
  lat: number;
  lng: number;
  industry?: string;
  is_synthetic?: boolean;
};

export default function MapView({ points }: { points: MapPoint[] }) {
  useEffect(() => {
    // Leaflet CSS is imported above; this effect keeps the map client-only.
  }, []);
  const center: [number, number] = points[0] ? [points[0].lat, points[0].lng] : [37.33, -121.89];
  return (
    <div className="h-[420px] overflow-hidden rounded-[14px] border border-[var(--border)]">
      <MapContainer center={center} zoom={10} scrollWheelZoom className="h-full w-full">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {points.map((p) => (
          <CircleMarker key={p.id} center={[p.lat, p.lng]} radius={7} pathOptions={{ color: "#6366f1" }}>
            <Popup>
              <strong>{p.name}</strong>
              <div>{p.city}</div>
              {p.is_synthetic ? <div>Synthetic demonstration business</div> : null}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
