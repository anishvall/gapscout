"""Lightweight polygon helpers so ingest does not require GDAL/PostGIS."""

from __future__ import annotations

from typing import Any, Iterable


def _rings(geometry: dict[str, Any]) -> list[list[list[float]]]:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return coords
    if gtype == "MultiPolygon":
        rings: list[list[list[float]]] = []
        for poly in coords:
            rings.extend(poly)
        return rings
    return []


def _point_in_ring(lng: float, lat: float, ring: Iterable[list[float]]) -> bool:
    pts = list(ring)
    inside = False
    j = len(pts) - 1
    for i, point in enumerate(pts):
        xi, yi = point[0], point[1]
        xj, yj = pts[j][0], pts[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (
            lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-16) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_geometry(lng: float, lat: float, geometry: dict[str, Any] | None) -> bool:
    if not geometry:
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    polygons = [coords] if gtype == "Polygon" else coords if gtype == "MultiPolygon" else []
    for poly in polygons:
        if not poly:
            continue
        if _point_in_ring(lng, lat, poly[0]) and not any(_point_in_ring(lng, lat, hole) for hole in poly[1:]):
            return True
    return False


def round_geometry(geometry: dict[str, Any], ndigits: int = 5) -> dict[str, Any]:
    def _round_coords(node: Any) -> Any:
        if isinstance(node, (list, tuple)) and node and isinstance(node[0], (int, float)):
            return [round(float(node[0]), ndigits), round(float(node[1]), ndigits)]
        if isinstance(node, (list, tuple)):
            return [_round_coords(child) for child in node]
        return node

    return {"type": geometry.get("type"), "coordinates": _round_coords(geometry.get("coordinates"))}


def feature_bbox(geometry: dict[str, Any]) -> tuple[float, float, float, float] | None:
    xs: list[float] = []
    ys: list[float] = []

    def _walk(node: Any) -> None:
        if isinstance(node, (list, tuple)) and node and isinstance(node[0], (int, float)):
            xs.append(float(node[0]))
            ys.append(float(node[1]))
            return
        if isinstance(node, (list, tuple)):
            for child in node:
                _walk(child)

    _walk(geometry.get("coordinates"))
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)
