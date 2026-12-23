"""Fetch live public geographic datasets and write a verified local snapshot.

Census Data API queries now require a free API key. This fetcher therefore uses
the Census Bureau's keyless bulk files on www2.census.gov, plus TIGERweb GeoJSON
and Overture Maps public GeoParquet. No paid APIs are called.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from app.config import DATA_DIR
from app.geo import CITIES, INDUSTRIES
from app.geo_live.geometry import feature_bbox, point_in_geometry, round_geometry
from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, SOURCE_LICENSES, attribution_footer
from app.geo_live.mapping import (
    INDUSTRY_NAICS,
    MARKETS,
    NAICS_NOTES,
    map_overture_industry,
    place_geoid,
)
from app.geo_live.metrics import (
    age_share,
    area_sq_km_from_aland,
    area_sq_mi_from_aland,
    business_density,
    businesses_per_10k,
    parse_acs_number,
    population_density,
    population_growth_pct,
)

USER_AGENT = "GapScout-live-geo/0.2 (research; public-data ingest)"
SNAPSHOT_DIR = DATA_DIR / "live_geo"

ACS_LATEST_YEAR = 2024
ACS_PRIOR_YEAR = 2023
CBP_YEAR = 2023
GAZETTEER_YEAR = 2025
OVERTURE_RELEASE_FALLBACK = "2026-12-16.0"

BAY_BBOX = (-122.20, 36.85, -121.70, 37.50)  # xmin, ymin, xmax, ymax


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _http_get(url: str, timeout: int = 180) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_json(url: str, timeout: int = 120) -> Any:
    return json.loads(_http_get(url, timeout=timeout).decode("utf-8"))


def discover_overture_release() -> str:
    try:
        catalog = _http_json("https://stac.overturemaps.org/catalog.json", timeout=30)
        latest = catalog.get("latest")
        if latest:
            return str(latest)
    except Exception:
        pass
    return OVERTURE_RELEASE_FALLBACK


def _acs_url(year: int, table: str) -> str:
    return (
        f"https://www2.census.gov/programs-surveys/acs/summary_file/{year}/"
        f"table-based-SF/data/5YRData/acsdt5y{year}-{table}.dat"
    )


def _load_acs_rows(year: int, table: str, geo_ids: set[str]) -> dict[str, dict[str, str]]:
    raw = _http_get(_acs_url(year, table), timeout=300).decode("utf-8")
    reader = csv.DictReader(io.StringIO(raw), delimiter="|")
    out: dict[str, dict[str, str]] = {}
    for row in reader:
        geo_id = row.get("GEO_ID")
        if geo_id in geo_ids:
            out[geo_id] = row
            if len(out) == len(geo_ids):
                break
    return out


def _age_brackets(row: dict[str, str] | None) -> dict[str, float | None]:
    if not row:
        return {"under_18": None, "age_18_34": None, "age_35_64": None, "age_65_plus": None, "total": None}

    def col(n: int) -> float | None:
        return parse_acs_number(row.get(f"B01001_E{n:03d}"))

    total = col(1)
    under_18 = sum(x or 0 for x in [col(i) for i in (3, 4, 5, 6, 27, 28, 29, 30)])
    age_18_34 = sum(x or 0 for x in [col(i) for i in (7, 8, 9, 10, 11, 12, 31, 32, 33, 34, 35, 36)])
    age_35_64 = sum(x or 0 for x in [col(i) for i in (13, 14, 15, 16, 17, 18, 19, 37, 38, 39, 40, 41, 42, 43)])
    age_65_plus = sum(x or 0 for x in [col(i) for i in (20, 21, 22, 23, 24, 25, 44, 45, 46, 47, 48, 49)])
    return {
        "under_18": under_18,
        "age_18_34": age_18_34,
        "age_35_64": age_35_64,
        "age_65_plus": age_65_plus,
        "total": total,
    }


def fetch_acs() -> dict[str, Any]:
    geo_ids = {meta["acs_geo_id"] for meta in MARKETS.values()}
    latest = {
        "pop": _load_acs_rows(ACS_LATEST_YEAR, "b01003", geo_ids),
        "income": _load_acs_rows(ACS_LATEST_YEAR, "b19013", geo_ids),
        "median_age": _load_acs_rows(ACS_LATEST_YEAR, "b01002", geo_ids),
        "age": _load_acs_rows(ACS_LATEST_YEAR, "b01001", geo_ids),
    }
    prior = {"pop": _load_acs_rows(ACS_PRIOR_YEAR, "b01003", geo_ids)}
    cities: dict[str, Any] = {}
    for city, meta in MARKETS.items():
        gid = meta["acs_geo_id"]
        pop = parse_acs_number((latest["pop"].get(gid) or {}).get("B01003_E001"))
        pop_prior = parse_acs_number((prior["pop"].get(gid) or {}).get("B01003_E001"))
        income = parse_acs_number((latest["income"].get(gid) or {}).get("B19013_E001"))
        median_age = parse_acs_number((latest["median_age"].get(gid) or {}).get("B01002_E001"))
        brackets = _age_brackets(latest["age"].get(gid))
        cities[city] = {
            "population": pop,
            "population_moe": parse_acs_number((latest["pop"].get(gid) or {}).get("B01003_M001")),
            "population_prior": pop_prior,
            "population_growth_pct": population_growth_pct(pop, pop_prior),
            "median_household_income": income,
            "median_household_income_moe": parse_acs_number((latest["income"].get(gid) or {}).get("B19013_M001")),
            "median_household_income_topcoded": bool(income is not None and income >= 250001),
            "median_age": median_age,
            "age_distribution": {
                "under_18": brackets["under_18"],
                "age_18_34": brackets["age_18_34"],
                "age_35_64": brackets["age_35_64"],
                "age_65_plus": brackets["age_65_plus"],
                "under_18_pct": age_share(brackets["under_18"], brackets["total"] or pop),
                "age_18_34_pct": age_share(brackets["age_18_34"], brackets["total"] or pop),
                "age_35_64_pct": age_share(brackets["age_35_64"], brackets["total"] or pop),
                "age_65_plus_pct": age_share(brackets["age_65_plus"], brackets["total"] or pop),
            },
            "acs_geo_id": gid,
        }
    return {
        "latest_vintage": f"{ACS_LATEST_YEAR - 4}-{ACS_LATEST_YEAR} ACS 5-year",
        "prior_vintage": f"{ACS_PRIOR_YEAR - 4}-{ACS_PRIOR_YEAR} ACS 5-year",
        "latest_year": ACS_LATEST_YEAR,
        "prior_year": ACS_PRIOR_YEAR,
        "cities": cities,
        "source_urls": [
            _acs_url(ACS_LATEST_YEAR, "b01003"),
            _acs_url(ACS_LATEST_YEAR, "b19013"),
            _acs_url(ACS_LATEST_YEAR, "b01002"),
            _acs_url(ACS_LATEST_YEAR, "b01001"),
            _acs_url(ACS_PRIOR_YEAR, "b01003"),
        ],
    }


def fetch_gazetteer() -> dict[str, Any]:
    url = (
        f"https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
        f"{GAZETTEER_YEAR}_Gazetteer/{GAZETTEER_YEAR}_Gaz_place_national.zip"
    )
    zf = zipfile.ZipFile(io.BytesIO(_http_get(url)))
    name = zf.namelist()[0]
    text = zf.read(name).decode("latin1")
    reader = csv.DictReader(io.StringIO(text), delimiter="|")
    wanted = {place_geoid(city): city for city in MARKETS}
    out: dict[str, Any] = {}
    for row in reader:
        geoid = (row.get("GEOID") or "").strip()
        city = wanted.get(geoid)
        if not city:
            continue
        aland = parse_acs_number(row.get("ALAND"))
        out[city] = {
            "geoid": geoid,
            "name": (row.get("NAME") or "").strip(),
            "aland_sq_m": aland,
            "awater_sq_m": parse_acs_number(row.get("AWATER")),
            "area_sq_mi": parse_acs_number(row.get("ALAND_SQMI")) or area_sq_mi_from_aland(aland),
            "area_sq_km": area_sq_km_from_aland(aland),
            "intpt_lat": parse_acs_number(row.get("INTPTLAT")),
            "intpt_lng": parse_acs_number(row.get("INTPTLONG")),
        }
    return {"year": GAZETTEER_YEAR, "source_url": url, "cities": out}


def _tiger_place_geojson(geoid: str) -> dict[str, Any]:
    url = (
        "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/"
        "Places_CouSub_ConCity_SubMCD/MapServer/4/query"
        f"?where=GEOID%3D%27{geoid}%27&outFields=GEOID,NAME,STATE,PLACE,AREALAND,AREAWATER,INTPTLAT,INTPTLON"
        "&returnGeometry=true&outSR=4326&f=geojson"
    )
    payload = _http_json(url)
    features = payload.get("features") or []
    if not features:
        raise RuntimeError(f"TIGERweb returned no incorporated-place geometry for {geoid}")
    return features[0]


def _tiger_zcta_geojson(zcta: str) -> dict[str, Any] | None:
    url = (
        "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/"
        "PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query"
        f"?where=ZCTA5%3D%27{zcta}%27&outFields=ZCTA5,GEOID,AREALAND,AREAWATER,INTPTLAT,INTPTLON,POP100"
        "&returnGeometry=true&outSR=4326&f=geojson"
    )
    payload = _http_json(url)
    features = payload.get("features") or []
    return features[0] if features else None


def fetch_boundaries() -> dict[str, Any]:
    city_features = []
    zip_features = []
    for city, meta in MARKETS.items():
        geoid = place_geoid(city)
        feat = _tiger_place_geojson(geoid)
        geom = round_geometry(feat["geometry"])
        props = feat.get("properties") or {}
        city_features.append(
            {
                "type": "Feature",
                "properties": {
                    "city": city,
                    "geoid": geoid,
                    "name": props.get("NAME"),
                    "aland_sq_m": parse_acs_number(props.get("AREALAND")),
                    "data_origin": DATA_ORIGIN_REAL_PUBLIC,
                    "source": "census_tiger",
                },
                "geometry": geom,
            }
        )
        for zcta in CITIES[city]["zips"]:
            zfeat = _tiger_zcta_geojson(zcta)
            if not zfeat:
                continue
            zprops = zfeat.get("properties") or {}
            zip_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "zip_code": zcta,
                        "city": city,
                        "aland_sq_m": parse_acs_number(zprops.get("AREALAND")),
                        "population_2020": parse_acs_number(zprops.get("POP100")),
                        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
                        "source": "census_tiger",
                    },
                    "geometry": round_geometry(zfeat["geometry"]),
                }
            )
    return {
        "cities": {"type": "FeatureCollection", "features": city_features},
        "zips": {"type": "FeatureCollection", "features": zip_features},
        "source_urls": [
            "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Places_CouSub_ConCity_SubMCD/MapServer/4",
            "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1",
        ],
    }


def _cbp_naics_key(code: str) -> str:
    return code.replace("-", "").replace("/", "")


def fetch_cbp_zbp() -> dict[str, Any]:
    cbp_url = f"https://www2.census.gov/programs-surveys/cbp/datasets/{CBP_YEAR}/cbp{str(CBP_YEAR)[2:]}co.zip"
    zbp_url = f"https://www2.census.gov/programs-surveys/cbp/datasets/{CBP_YEAR}/zbp{str(CBP_YEAR)[2:]}detail.zip"
    wanted_counties = {(meta["state_fips"], meta["county_fips"]) for meta in MARKETS.values()}
    wanted_zips = {z for city in CITIES.values() for z in city["zips"]}
    wanted_naics = {code for codes in INDUSTRY_NAICS.values() for code in codes}
    wanted_naics.add("722515")

    county_counts: dict[tuple[str, str, str], int] = {}
    zf = zipfile.ZipFile(io.BytesIO(_http_get(cbp_url)))
    with zf.open(zf.namelist()[0]) as fh:
        reader = csv.DictReader(io.TextIOWrapper(fh, encoding="latin1"))
        for row in reader:
            key = (row["fipstate"], row["fipscty"])
            if key not in wanted_counties:
                continue
            naics = _cbp_naics_key(row["naics"])
            if naics in wanted_naics or naics == "":
                try:
                    county_counts[(key[0], key[1], naics or "total")] = int(row["est"])
                except (TypeError, ValueError):
                    continue

    zip_counts: dict[tuple[str, str], int] = {}
    zip_totals: dict[str, int] = {}
    zf = zipfile.ZipFile(io.BytesIO(_http_get(zbp_url, timeout=300)))
    with zf.open(zf.namelist()[0]) as fh:
        reader = csv.DictReader(io.TextIOWrapper(fh, encoding="latin1"))
        for row in reader:
            zip_code = row["zip"]
            if zip_code not in wanted_zips:
                continue
            naics_raw = row["naics"]
            if naics_raw == "------":
                try:
                    zip_totals[zip_code] = int(row["est"])
                except (TypeError, ValueError):
                    pass
                continue
            naics = _cbp_naics_key(naics_raw)
            if naics in wanted_naics:
                try:
                    zip_counts[(zip_code, naics)] = int(row["est"])
                except (TypeError, ValueError):
                    continue

    return {
        "year": CBP_YEAR,
        "county_counts": {f"{a}-{b}-{c}": v for (a, b, c), v in county_counts.items()},
        "zip_counts": {f"{z}-{n}": v for (z, n), v in zip_counts.items()},
        "zip_totals": zip_totals,
        "source_urls": [cbp_url, zbp_url],
        "notes": [
            "CBP/ZBP count employer establishments only.",
            "2023 is the latest CBP/ZBP vintage available as of 2026-12-22.",
            "Catalog ZIP lists are incomplete for some cities; Overture city polygons are the city-level supply count.",
        ],
    }


def fetch_overture(boundaries: dict[str, Any], release: str | None = None) -> dict[str, Any]:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("duckdb is required for live Overture refresh. pip install duckdb") from exc

    release = release or discover_overture_release()
    xmin, ymin, xmax, ymax = BAY_BBOX
    city_geoms = {
        feat["properties"]["city"]: feat["geometry"] for feat in boundaries["cities"]["features"]
    }
    city_bboxes = {city: feature_bbox(geom) for city, geom in city_geoms.items()}

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute("SET s3_region='us-west-2';")
    parquet = f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*"
    query = f"""
        SELECT
            id,
            names.primary AS name,
            basic_category,
            taxonomy.primary AS taxonomy_primary,
            CAST(taxonomy.hierarchy AS JSON) AS hierarchy,
            confidence,
            operating_status,
            addresses[1].locality AS locality,
            addresses[1].postcode AS postcode,
            addresses[1].freeform AS street,
            bbox.xmin AS lng,
            bbox.ymin AS lat
        FROM read_parquet('{parquet}', hive_partitioning=true)
        WHERE bbox.xmin BETWEEN {xmin} AND {xmax}
          AND bbox.ymin BETWEEN {ymin} AND {ymax}
          AND confidence >= 0.5
          AND (operating_status IS NULL OR operating_status = 'open')
    """
    rows = con.execute(query).fetchall()
    cols = [d[0] for d in con.description]
    competitors: list[dict[str, Any]] = []
    unmapped = 0
    scanned = 0
    for raw in rows:
        rec = dict(zip(cols, raw))
        scanned += 1
        lat = rec.get("lat")
        lng = rec.get("lng")
        if lat is None or lng is None:
            continue
        hierarchy = rec.get("hierarchy")
        if isinstance(hierarchy, str):
            try:
                hierarchy = json.loads(hierarchy)
            except json.JSONDecodeError:
                hierarchy = []
        industry = map_overture_industry(
            basic_category=rec.get("basic_category"),
            taxonomy_primary=rec.get("taxonomy_primary"),
            hierarchy=hierarchy or [],
        )
        if not industry:
            unmapped += 1
            continue
        city = None
        for candidate, geom in city_geoms.items():
            bb = city_bboxes.get(candidate)
            if bb and not (bb[0] <= lng <= bb[2] and bb[1] <= lat <= bb[3]):
                continue
            if point_in_geometry(float(lng), float(lat), geom):
                city = candidate
                break
        if not city:
            continue
        zip_code = None
        postcode = rec.get("postcode")
        if postcode:
            digits = "".join(ch for ch in str(postcode) if ch.isdigit())
            zip_code = digits[:5] if len(digits) >= 5 else None
        competitors.append(
            {
                "overture_id": rec.get("id"),
                "name": rec.get("name") or "Unnamed place",
                "industry": industry,
                "city": city,
                "zip_code": zip_code,
                "address": rec.get("street"),
                "lat": round(float(lat), 6),
                "lng": round(float(lng), 6),
                "basic_category": rec.get("basic_category"),
                "taxonomy_primary": rec.get("taxonomy_primary"),
                "source_basic_category": rec.get("basic_category"),
                "source_taxonomy_primary": rec.get("taxonomy_primary"),
                "source_categories": [v for v in [rec.get("basic_category"), rec.get("taxonomy_primary"), *(hierarchy or [])] if v],
                "hierarchy": hierarchy or [],
                "confidence": None if rec.get("confidence") is None else round(float(rec["confidence"]), 4),
                "operating_status": rec.get("operating_status"),
                "data_origin": DATA_ORIGIN_REAL_PUBLIC,
                "source": "overture_places",
                "is_synthetic": False,
            }
        )
    return {
        "release": release,
        "scanned_in_bbox": scanned,
        "unmapped_in_bbox": unmapped,
        "competitors": competitors,
        "source_url": f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/",
        "azure_url": f"https://overturemapswestus2.blob.core.windows.net/release/{release}/theme=places/type=place/",
    }


def _sum_zip_industry(zbp: dict[str, Any], city: str, industry: str) -> int:
    total = 0
    found = False
    for zcta in CITIES[city]["zips"]:
        for naics in INDUSTRY_NAICS[industry]:
            key = f"{zcta}-{naics}"
            if key in zbp["zip_counts"]:
                total += int(zbp["zip_counts"][key])
                found = True
    return total if found else 0


def build_snapshot() -> dict[str, Any]:
    retrieved_at = utcnow_iso()
    acs = fetch_acs()
    gazetteer = fetch_gazetteer()
    boundaries = fetch_boundaries()
    cbp = fetch_cbp_zbp()
    overture = fetch_overture(boundaries)

    competitors = overture["competitors"]
    markets = []
    industry_stats = []
    for city, meta in MARKETS.items():
        demo = acs["cities"][city]
        gaz = gazetteer["cities"].get(city) or {}
        area_sq_mi = gaz.get("area_sq_mi")
        city_places = [c for c in competitors if c["city"] == city]
        county_key_prefix = f"{meta['state_fips']}-{meta['county_fips']}"
        market = {
            "city": city,
            "state": "CA",
            "county": meta["county_name"],
            "place_geoid": place_geoid(city),
            "acs_geo_id": meta["acs_geo_id"],
            "data_origin": DATA_ORIGIN_REAL_PUBLIC,
            "population": demo["population"],
            "population_moe": demo["population_moe"],
            "population_prior": demo["population_prior"],
            "population_growth_pct": demo["population_growth_pct"],
            "population_growth_vintages": {
                "latest": acs["latest_vintage"],
                "prior": acs["prior_vintage"],
                "note": "ACS 5-year vintages overlap by four years; this is a vintage comparison, not independent annual growth.",
            },
            "median_household_income": demo["median_household_income"],
            "median_household_income_moe": demo["median_household_income_moe"],
            "median_household_income_topcoded": demo["median_household_income_topcoded"],
            "median_age": demo["median_age"],
            "age_distribution": demo["age_distribution"],
            "area_sq_mi": None if area_sq_mi is None else round(float(area_sq_mi), 3),
            "area_sq_km": None if gaz.get("area_sq_km") is None else round(float(gaz["area_sq_km"]), 3),
            "centroid": {
                "lat": gaz.get("intpt_lat") or CITIES[city]["lat"],
                "lng": gaz.get("intpt_lng") or CITIES[city]["lng"],
            },
            "population_density_per_sq_mi": population_density(demo["population"], area_sq_mi),
            "overture_business_count": len(city_places),
            "business_density_per_sq_mi": business_density(len(city_places), area_sq_mi),
            "businesses_per_10k_residents": businesses_per_10k(len(city_places), demo["population"]),
            "county_employer_establishments": cbp["county_counts"].get(f"{county_key_prefix}-total"),
            "zbp_catalog_zip_establishments": sum(cbp["zip_totals"].get(z, 0) for z in CITIES[city]["zips"]),
            "zbp_catalog_zips": CITIES[city]["zips"],
        }
        markets.append(market)
        for slug in INDUSTRIES:
            overture_n = sum(1 for c in city_places if c["industry"] == slug)
            zbp_n = _sum_zip_industry(cbp, city, slug)
            county_n = 0
            county_found = False
            for naics in INDUSTRY_NAICS[slug]:
                key = f"{county_key_prefix}-{naics}"
                if key in cbp["county_counts"]:
                    county_n += int(cbp["county_counts"][key])
                    county_found = True
            industry_stats.append(
                {
                    "city": city,
                    "industry": slug,
                    "industry_label": INDUSTRIES[slug]["label"],
                    "data_origin": DATA_ORIGIN_REAL_PUBLIC,
                    "overture_count": overture_n,
                    "zbp_catalog_zip_count": zbp_n,
                    "cbp_county_count": county_n if county_found else None,
                    "naics_codes": INDUSTRY_NAICS[slug],
                    "naics_note": NAICS_NOTES.get(slug),
                    "businesses_per_10k_residents": businesses_per_10k(overture_n, demo["population"]),
                    "business_density_per_sq_mi": business_density(overture_n, area_sq_mi),
                }
            )

    sources = []
    for source_id, meta in SOURCE_LICENSES.items():
        vintage = {
            "census_acs": f"{acs['prior_vintage']} and {acs['latest_vintage']}",
            "census_cbp": f"CBP {cbp['year']}",
            "census_zbp": f"ZBP {cbp['year']}",
            "census_tiger": f"TIGERweb current incorporated places; Gazetteer {gazetteer['year']}",
            "overture_places": f"Overture release {overture['release']}",
        }[source_id]
        sources.append(
            {
                "source_id": source_id,
                "source_name": meta["source_name"],
                "dataset_vintage": vintage,
                "license": meta["license"],
                "license_url": meta["license_url"],
                "attribution_text": meta["attribution_text"],
                "commercial_use": meta["commercial_use"],
                "retrieved_at": retrieved_at,
                "data_origin": DATA_ORIGIN_REAL_PUBLIC,
            }
        )

    manifest = {
        "snapshot_id": f"live-geo-{retrieved_at}",
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "retrieved_at": retrieved_at,
        "coverage": "8-city SF Bay Area / Santa Cruz test market; schema is nationwide-ready",
        "cities": list(MARKETS.keys()),
        "record_counts": {
            "markets": len(markets),
            "industry_stats": len(industry_stats),
            "competitors": len(competitors),
            "city_boundaries": len(boundaries["cities"]["features"]),
            "zip_boundaries": len(boundaries["zips"]["features"]),
            "overture_scanned_in_bbox": overture["scanned_in_bbox"],
        },
        "sources": sources,
        "attribution_footer": attribution_footer(),
        "fetch_commands": [
            "cd backend && PYTHONPATH=. python scripts/fetch_live_geo.py",
            "ACS bulk: " + ", ".join(acs["source_urls"]),
            "Gazetteer: " + gazetteer["source_url"],
            "CBP/ZBP: " + ", ".join(cbp["source_urls"]),
            "Overture: " + overture["source_url"],
        ],
        "limitations": [
            "ACS 5-year estimates are survey estimates with margins of error, not exact counts.",
            "Population growth compares overlapping ACS 5-year vintages and is not a single-year growth rate.",
            "CBP/ZBP exclude nonemployer businesses and lag the current calendar year.",
            "Catalog ZIP lists do not cover every ZIP in each city; city Overture counts use TIGER place polygons.",
            "Overture Places can contain duplicates and miscategorized records; confidence >= 0.5 and open/unknown status were required.",
            "NAICS 722515 combines coffee and snack/dessert establishments.",
            "ACS median household income is top-coded at $250,001; Saratoga is at that ceiling in the 2020-2024 vintage.",
            "These records are real public geographic and supply data. They are not consumer reviews.",
        ],
        "separation_rule": (
            "real_public geographic intelligence is stored and served separately from synthetic_demo reviews. "
            "GapScout never treats Overture places as reviewed businesses."
        ),
    }
    from app.geo_live.enrich import enrich_snapshot

    return enrich_snapshot(
        {
            "manifest": manifest,
            "markets": markets,
            "industry_stats": industry_stats,
            "competitors": competitors,
            "boundaries": boundaries["cities"],
            "zip_boundaries": boundaries["zips"],
        }
    )


def write_snapshot(snapshot: dict[str, Any], dest: Path | None = None) -> Path:
    dest = dest or SNAPSHOT_DIR
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "manifest.json").write_text(json.dumps(snapshot["manifest"], indent=2) + "\n", encoding="utf-8")
    (dest / "markets.json").write_text(json.dumps(snapshot["markets"], indent=2) + "\n", encoding="utf-8")
    (dest / "industry_stats.json").write_text(json.dumps(snapshot["industry_stats"], indent=2) + "\n", encoding="utf-8")
    (dest / "boundaries.geojson").write_text(json.dumps(snapshot["boundaries"]) + "\n", encoding="utf-8")
    (dest / "zip_boundaries.geojson").write_text(json.dumps(snapshot["zip_boundaries"]) + "\n", encoding="utf-8")
    with gzip.open(dest / "competitors.jsonl.gz", "wt", encoding="utf-8") as fh:
        for row in snapshot["competitors"]:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return dest


def fetch_and_write(dest: Path | None = None) -> dict[str, Any]:
    snapshot = build_snapshot()
    write_snapshot(snapshot, dest)
    return snapshot["manifest"]
