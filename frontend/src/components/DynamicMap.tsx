"use client";

import dynamic from "next/dynamic";
import type { MapPoint } from "./MapView";

const MapView = dynamic(() => import("./MapView"), { ssr: false });

export function DynamicMap({
  points,
  boundary,
}: {
  points: MapPoint[];
  boundary?: GeoJSON.GeoJsonObject | null;
}) {
  return <MapView points={points} boundary={boundary} />;
}
