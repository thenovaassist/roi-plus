"""The branded CMA PDF. Branding is the agent's own (app Settings > Branding): name, brokerage, colors,
license, contact. Client-facing text follows the writing rules: plain, no hype, no em dashes, no advice."""
from __future__ import annotations

import io
import re
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK, MUTED, RULE = colors.HexColor("#1f2933"), colors.HexColor("#5f6b76"), colors.HexColor("#d5dbe1")
DISCLAIMER = ("This comparative market analysis is an estimate of market value based on recent sales and current "
              "listings from the MLS. It is not an appraisal and should not be used in place of one.")


def _color(v, default="#1d3557"):
    v = (v or "").strip()
    return colors.HexColor(v if re.fullmatch(r"#[0-9a-fA-F]{6}", v) and v.lower() not in ("#ffffff",) else default)


def _money(v):
    return "" if v is None else f"${float(v):,.0f}"


def _esc(s):
    return (str(s or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(d: dict, requester: dict) -> bytes:
    b = requester.get("branding") or {}
    brand = _color(b.get("brand_color_primary"))
    name = b.get("brand_name") or requester.get("name") or ""
    st = {
        "brand": ParagraphStyle("b", fontName="Helvetica-Bold", fontSize=11, textColor=colors.white, leading=14),
        "brand2": ParagraphStyle("b2", fontName="Helvetica", fontSize=8.5, textColor=colors.white, leading=11),
        "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=20, textColor=INK, leading=24, spaceAfter=2),
        "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=10.5, textColor=MUTED, leading=14, spaceAfter=10),
        "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12, textColor=brand, leading=15, spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("bd", fontName="Helvetica", fontSize=9.5, textColor=INK, leading=13),
        "big": ParagraphStyle("bg", fontName="Helvetica-Bold", fontSize=22, textColor=brand, leading=26),
        "small": ParagraphStyle("sm", fontName="Helvetica", fontSize=7.5, textColor=MUTED, leading=10),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=8.5, textColor=INK, leading=10.5),
        "cellb": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=8.5, textColor=INK, leading=10.5),
    }
    contact = " · ".join(x for x in (requester.get("phone"), requester.get("email"), b.get("website")) if x)
    lic = f"License {b['license_number']}" if b.get("license_number") else ""
    header = Table([[Paragraph(_esc(name), st["brand"]),
                     Paragraph(_esc(" · ".join(x for x in (b.get("brokerage"), lic) if x)), st["brand2"])],
                    [Paragraph(_esc(b.get("tagline") or ""), st["brand2"]), Paragraph(_esc(contact), st["brand2"])]],
                   colWidths=[3.4 * inch, 3.6 * inch])
    header.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), brand), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                                ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    asof = datetime.fromisoformat(d["as_of"].replace("Z", "+00:00")).strftime("%B %-d, %Y")
    s = d["subject"]
    facts = ", ".join(x for x in (f"{s['beds']:g} bed" if s.get("beds") else "", f"{s['baths']:g} bath" if s.get("baths") else "",
                                  f"{s['sqft']:,.0f} sq ft" if s.get("sqft") else "",
                                  f"built {s['year_built']}" if s.get("year_built") else "") if x)
    story = [header, Spacer(1, 14), Paragraph("Comparative Market Analysis", st["title"]),
             Paragraph(f"{_esc(d['address'])}<br/>{_esc(facts)} · Prepared {asof}", st["sub"])]

    v, a = d.get("value"), d["absorption"]
    tiles = [[Paragraph("Suggested price range", st["small"]), Paragraph("Price per sq ft", st["small"]),
              Paragraph("Sale to list", st["small"]), Paragraph("Months of inventory", st["small"])],
             [Paragraph(f"{_money(v['low'])} to {_money(v['high'])}" if v else "Not enough sales", st["cellb"]),
              Paragraph(f"${v['price_per_sqft']}" if v else "", st["cellb"]),
              Paragraph(f"{d['sale_to_list_pct']:g}%" if d.get("sale_to_list_pct") else "", st["cellb"]),
              Paragraph(f"{a['months_of_inventory']:g} ({a['market']})" if a.get("months_of_inventory") is not None else "No recent sales", st["cellb"])]]
    t = Table(tiles, colWidths=[2.2 * inch, 1.4 * inch, 1.4 * inch, 2.0 * inch])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, RULE), ("INNERGRID", (0, 0), (-1, -1), 0.4, RULE),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [t]
    if v:
        story += [Spacer(1, 8), Paragraph(f"Estimated value {_money(v['mid'])}", st["big"])]

    def grid(rows, head, widths):
        tb = Table([[Paragraph(h, st["cellb"]) for h in head]] + [[Paragraph(_esc(c), st["cell"]) for c in r] for r in rows],
                   colWidths=widths, repeatRows=1)
        tb.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, brand), ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
                                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return tb

    story += [Paragraph(f"Recent sales within {d['radius_miles']:g} mile{'' if d['radius_miles'] == 1 else 's'} "
                        f"(last {d['sold_within_days']} days)", st["h"])]
    if d["comps"]:
        story += [grid([[c.get("address"), str(c.get("close_date") or ""), _money(c.get("close_price")),
                         f"{c['beds']:g}/{c['baths']:g}" if c.get("beds") is not None and c.get("baths") is not None else "",
                         f"{c['sqft']:,.0f}" if c.get("sqft") else "",
                         f"${c['close_price'] / c['sqft']:,.0f}" if c.get("close_price") and c.get("sqft") else "",
                         str(c.get("days_on_market") if c.get("days_on_market") is not None else ""), f"{c['distance_miles']:g} mi"]
                        for c in d["comps"]],
                       ["Address", "Sold", "Price", "Bd/Ba", "Sq ft", "$/sq ft", "Days", "Away"],
                       [2.0 * inch, 0.9 * inch, 0.85 * inch, 0.55 * inch, 0.6 * inch, 0.65 * inch, 0.45 * inch, 0.55 * inch])]
    else:
        story += [Paragraph("No similar homes sold in this area in that time.", st["body"])]

    story += [Paragraph("Market pace (absorption)", st["h"]),
              Paragraph(f"Over the last {a['months']} months, {a['sold']} similar homes sold nearby, about "
                        f"{a['sold_per_month']:g} a month. {a['active']} are for sale now and {a['pending']} are under contract. "
                        + (f"At this pace, today's supply would sell in {a['months_of_inventory']:g} months"
                           + (f" ({a['absorption_rate_pct']}% of active listings selling each month)." if a.get("absorption_rate_pct") is not None else ".")
                           if a.get("months_of_inventory") is not None else "There aren't enough recent sales to measure the pace."),
                        st["body"])]
    if d["competition"]:
        story += [Paragraph("What buyers can choose from today", st["h"]),
                  grid([[c.get("address"), _money(c.get("price")),
                         f"{c['beds']:g}/{c['baths']:g}" if c.get("beds") is not None and c.get("baths") is not None else "",
                         f"{c['sqft']:,.0f}" if c.get("sqft") else "",
                         str(c.get("days_on_market") if c.get("days_on_market") is not None else ""), f"{c['distance_miles']:g} mi"]
                        for c in d["competition"]],
                       ["Address", "List price", "Bd/Ba", "Sq ft", "Days", "Away"],
                       [2.6 * inch, 1.0 * inch, 0.7 * inch, 0.8 * inch, 0.6 * inch, 0.6 * inch])]
    story += [Spacer(1, 14), Paragraph(DISCLAIMER + f" Source: {d['source']}, data as of {asof}.", st["small"])]

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.5 * inch,
                      bottomMargin=0.6 * inch, title=f"CMA {d['address']}", author=name).build(story)
    return buf.getvalue()
