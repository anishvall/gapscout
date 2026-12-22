from __future__ import annotations

import json
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from fpdf import FPDF

from app.models import Analysis


def _banner(analysis: Analysis) -> str:
    synthetic = bool((analysis.results or {}).get("is_synthetic"))
    if synthetic:
        return "SYNTHETIC DEMONSTRATION DATA — not real consumer reviews or verified market outcomes."
    return "Imported authorized dataset. Findings are statistical summaries, not guarantees."


def report_json(analysis: Analysis) -> dict[str, Any]:
    return {
        "report_type": "gapscout_market_research",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analysis_id": analysis.id,
        "name": analysis.name,
        "disclaimer": _banner(analysis),
        "is_synthetic": bool((analysis.results or {}).get("is_synthetic")),
        "market": (analysis.results or {}).get("market"),
        "sample_size": analysis.record_count,
        "confidence": (analysis.results or {}).get("confidence"),
        "limitations": analysis.limitations,
        "opportunities": (analysis.results or {}).get("opportunities"),
        "complaints": (analysis.results or {}).get("complaints"),
        "requests": (analysis.results or {}).get("requests"),
        "competitors": (analysis.results or {}).get("competitors"),
        "findings": (analysis.results or {}).get("findings"),
        "estimates_note": "Startup costs and owner earnings are labeled ESTIMATES.",
        "review_data_origin": (analysis.results or {}).get("review_data_origin"),
        "geographic_intelligence": (analysis.results or {}).get("geographic_intelligence"),
        "geographic_disclaimer": (
            "Geographic metrics, when present, are real public Census and Overture data. "
            "They are not consumer reviews and are not blended into the synthetic or imported review sample."
        ),
    }


def report_markdown(analysis: Analysis) -> str:
    data = report_json(analysis)
    lines = [
        f"# GapScout Market Research Report",
        "",
        f"**{data['disclaimer']}**",
        "",
        f"- Analysis: {analysis.name}",
        f"- Sample size: {analysis.record_count}",
        f"- Confidence: {(data.get('confidence') or {}).get('score')}",
        f"- Market: {json.dumps(data.get('market'))}",
        "",
        "## Limitations",
    ]
    for item in data.get("limitations") or []:
        lines.append(f"- {item}")
    lines += ["", "## Ranked opportunities"]
    for opp in data.get("opportunities") or []:
        lines.append(
            f"- **{opp.get('industry_label')}**: score {opp.get('opportunity_score')} "
            f"(confidence {opp.get('confidence_score')}, n={opp.get('sample_size')})"
        )
        est = opp.get("estimates") or {}
        lines.append(
            f"  - ESTIMATE startup ${est.get('startup_cost_low')}–${est.get('startup_cost_high')}; "
            f"owner earnings ${est.get('owner_earnings_low')}–${est.get('owner_earnings_high')}"
        )
    lines += ["", "## Top complaints"]
    for c in (data.get("complaints") or [])[:8]:
        lines.append(f"- {c.get('label')}: {c.get('count')} mentions")
    lines += ["", "## Explicit customer requests"]
    for r in (data.get("requests") or [])[:8]:
        lines.append(f"- {r.get('kind')}: {r.get('count')} mentions")
    geo = data.get("geographic_intelligence") or {}
    lines += ["", "## Geographic intelligence (real public data)"]
    lines.append(data.get("geographic_disclaimer") or "")
    if geo.get("available"):
        market = geo.get("market") or {}
        scope = geo.get("geographic_scope") or {}
        method = geo.get("population_methodology") or {}
        quality = geo.get("data_quality") or {}
        lines.append(f"- City: {market.get('city')}")
        lines.append(
            f"- Geographic scope: {scope.get('scope_type')} · origin={scope.get('origin')} · "
            f"radius={scope.get('radius_miles')} · boundary={scope.get('boundary_id')} · "
            f"denominator={scope.get('denominator_scope')} · exact={scope.get('exact')}"
        )
        lines.append(f"- Population: {market.get('population')} ({method.get('methodology')}; exact={method.get('exact')})")
        if method.get("uncertainty_note"):
            lines.append(f"- Population note: {method.get('uncertainty_note')}")
        lines.append(f"- Median household income: {market.get('median_household_income')}")
        lines.append(f"- Population density / sq mi: {market.get('population_density_per_sq_mi')}")
        lines.append(f"- Broad mapped providers: {market.get('broad_mapped_provider_count')}")
        lines.append(f"- Qualified direct competitors: {market.get('direct_competitor_count')}")
        lines.append(f"- Relationship breakdown: {market.get('relationship_breakdown')}")
        lines.append(f"- Businesses per 10,000 residents: {market.get('businesses_per_10k_residents')}")
        lines.append(
            f"- Data quality: duplicates={quality.get('duplicate_candidate_count')} · "
            f"unknown status={quality.get('unknown_operating_status_count')} · "
            f"missing coordinates={quality.get('missing_coordinates_count')} · "
            f"confidence={quality.get('classification_confidence_distribution')}"
        )
        for note in geo.get("attribution_footer") or []:
            lines.append(f"- {note}")
    else:
        lines.append(f"- Unavailable: {geo.get('reason') or 'geographic snapshot not attached'}")
    lines += ["", "## Evidence", "Every major finding links to supporting review IDs in the JSON export."]
    return "\n".join(lines) + "\n"


def report_html(analysis: Analysis) -> str:
    data = report_json(analysis)
    synthetic = data["is_synthetic"]
    banner_bg = "#7c2d12" if synthetic else "#0f172a"
    opps = "".join(
        f"<tr><td>{o.get('industry_label')}</td><td>{o.get('opportunity_score')}</td>"
        f"<td>{o.get('confidence_score')}</td><td>{o.get('sample_size')}</td>"
        f"<td>{o.get('competitor_count')}</td></tr>"
        for o in (data.get("opportunities") or [])
    )
    complaints = "".join(
        f"<li>{c.get('label')} — {c.get('count')} mentions "
        f"(evidence IDs: {', '.join((c.get('review_ids') or [])[:5])})</li>"
        for c in (data.get("complaints") or [])[:10]
    )
    limitations = "".join(f"<li>{x}</li>" for x in (data.get("limitations") or []))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>GapScout Report — {analysis.name}</title>
  <style>
    body {{ font-family: Georgia, serif; margin: 40px; color: #111; }}
    .banner {{ background: {banner_bg}; color: white; padding: 12px 16px; font-family: sans-serif; }}
    h1,h2 {{ font-family: sans-serif; }}
    table {{ border-collapse: collapse; width: 100%; margin: 16px 0; }}
    th, td {{ border: 1px solid #ccc; padding: 8px; text-align: left; }}
    .muted {{ color: #555; font-size: 14px; }}
    @media print {{ .banner {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }} }}
  </style>
</head>
<body>
  <div class="banner">{data['disclaimer']}</div>
  <h1>GapScout Market Research Report</h1>
  <p class="muted">Generated {data['generated_at']} · Analysis {analysis.id}</p>
  <p><strong>{analysis.name}</strong></p>
  <p>Sample size: {analysis.record_count} · Confidence: {(data.get('confidence') or {}).get('score')}</p>
  <h2>Limitations</h2>
  <ul>{limitations}</ul>
  <h2>Ranked opportunities</h2>
  <table>
    <thead><tr><th>Industry</th><th>Score</th><th>Confidence</th><th>Sample</th><th>Competitors</th></tr></thead>
    <tbody>{opps}</tbody>
  </table>
  <h2>Categorized complaints</h2>
  <ul>{complaints}</ul>
  <h2>Geographic intelligence (real public data)</h2>
  <p>{data.get("geographic_disclaimer") or ""}</p>
  <p class="muted">Startup costs and earnings in the JSON export are labeled ESTIMATES. Print this page to produce a PDF.</p>
</body>
</html>
"""


def _pdf_safe(text: str) -> str:
    return (
        str(text)
        .replace("—", "-")
        .replace("–", "-")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
    )


def report_pdf(analysis: Analysis) -> bytes:
    data = report_json(analysis)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw

    def write(text: str, h: float = 6) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(width, h, _pdf_safe(text))

    pdf.set_font("Helvetica", "B", 14)
    write("GapScout Market Research Report", 8)
    pdf.set_font("Helvetica", "", 10)
    write(data["disclaimer"])
    pdf.ln(2)
    write(f"Analysis: {analysis.name}")
    write(f"Sample size: {analysis.record_count}")
    write(f"Confidence: {(data.get('confidence') or {}).get('score')}")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    write("Limitations", 8)
    pdf.set_font("Helvetica", "", 10)
    for item in data.get("limitations") or []:
        write(f"- {item}", 5)
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    write("Ranked opportunities", 8)
    pdf.set_font("Helvetica", "", 10)
    for opp in data.get("opportunities") or []:
        write(
            f"{opp.get('industry_label')}: score {opp.get('opportunity_score')} "
            f"(confidence {opp.get('confidence_score')}, n={opp.get('sample_size')})",
            5,
        )
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    write("Geographic intelligence (real public data)", 8)
    pdf.set_font("Helvetica", "", 10)
    write(data.get("geographic_disclaimer") or "")
    geo = data.get("geographic_intelligence") or {}
    if geo.get("available"):
        market = geo.get("market") or {}
        scope = geo.get("geographic_scope") or {}
        write(
            f"{market.get('city')}: scope {scope.get('scope_type')}, population {market.get('population')}, "
            f"density {market.get('population_density_per_sq_mi')}/sq mi, "
            f"broad providers {market.get('broad_mapped_provider_count')}, "
            f"direct competitors {market.get('direct_competitor_count')}",
            5,
        )
    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 9)
    write("ESTIMATE figures appear in the JSON/Markdown exports. This PDF is a summary.", 5)
    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
