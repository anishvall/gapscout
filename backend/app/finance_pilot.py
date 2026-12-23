"""Standalone public aggregate analysis. Never feeds the opportunity scorer."""
import argparse
import json
import subprocess
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

from app.geo import CITIES

API = "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/"
SJ = sorted(set(CITIES["San Jose"]["zips"] + ["95123", "95118", "95120", "95124"]))
COUNTY = sorted(set(SJ).union(*(m["zips"] for m in CITIES.values() if m["county"] == "Santa Clara")))
AREAS = {"San Jose ZIP sample": SJ, "Santa Clara County ZIP sample": COUNTY, "California": []}
PRODUCTS = ("Checking or savings account", "Credit card", "Mortgage", "Vehicle loan or lease", "Student loan",
            "Payday loan, title loan, personal loan, or advance loan")


def query(start, end, zips, product=None):
    params = dict(state="CA", date_received_min=start, date_received_max=end, size=1, zip_code=zips)
    if product:
        params["product"] = product
    return API + "?" + urlencode(params, doseq=True)


def summarize(data):
    meta = data["_meta"]
    total = data["hits"]["total"]
    if (meta["license"] != "CC0" or meta.get("has_data_issue") or data.get("timed_out")
            or data["_shards"]["failed"] or total["relation"] != "eq"):
        raise ValueError("Check source license, completeness and API health")
    out = {"count": total["value"], "updated": meta["last_updated"]}
    for key in ("product", "issue", "company"):
        buckets = data["aggregations"][key][key]["buckets"]
        # No individual complaint text, IDs, or low-frequency company disclosures.
        out[key] = {b["key"]: b["doc_count"] for b in buckets if b["doc_count"] >= 5}
    return out


def fetch(url):
    response = subprocess.check_output(["curl", "-fsSL", "--max-time", "90", "--retry", "2", url])
    return summarize(json.loads(response))


def focus(report):
    """Persist only selected products. Company and issue buckets are separate marginals."""
    for area in report["areas"].values():
        area.pop("issue", None)
        area.pop("company", None)
        area["all_product_count"] = area.pop("count")
        area.pop("product", None)
        area["selected_count"] = sum(row["count"] for row in area["details"].values())
    return report


def collect(end, path):
    start = end.replace(year=end.year-2, day=28 if end.month == 2 and end.day == 29 else end.day) + timedelta(days=1)
    report = dict(start=str(start), end=str(end), license="CC0", ranking_eligible=False, areas={})
    for name, zips in AREAS.items():
        url = query(start, end, zips)
        area = fetch(url)
        area.update(url=url, zips=zips, details={})
        report["areas"][name] = area
        for product in PRODUCTS:
            if product not in area["product"]:
                continue
            time.sleep(.3)
            url = query(start, end, zips, product)
            row = fetch(url)
            if row["count"] != area["product"][product]:
                raise ValueError(f"Product count mismatch: {name} {product} {row['count']} vs {area['product'][product]}")
            if row["updated"] != area["updated"]:
                raise ValueError("Source changed during retrieval")
            area["details"][product] = dict(count=row["count"], url=url,
                                             issue=dict(list(row["issue"].items())[:4]),
                                             company=dict(list(row["company"].items())[:4]))
            print(name, product, row["count"], flush=True)
    path.write_text(json.dumps(focus(report), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    collect(args.end, args.output)
