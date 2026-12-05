from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, KeepTogether)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from reportlab.graphics import renderPDF

W, H = landscape(letter)
INK = colors.HexColor("#1f2933"); MUTED = colors.HexColor("#5f6b76"); RULE = colors.HexColor("#d5dbe1")
ACCENT = colors.HexColor("#1d6fb8"); ACCENT_BG = colors.HexColor("#e7f0f9"); GOOD = colors.HexColor("#2e7d4f")
GOOD_BG = colors.HexColor("#e6f3ec"); WARN = colors.HexColor("#a15c07"); WARN_BG = colors.HexColor("#fbf1e3")
NIGHT = colors.HexColor("#eef0f3")

ss = {
    "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=INK, spaceAfter=4),
    "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=12, leading=16, textColor=MUTED, spaceAfter=10),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INK, spaceAfter=4),
    "lead": ParagraphStyle("l", fontName="Helvetica", fontSize=11, leading=15, textColor=INK, spaceAfter=8),
    "body": ParagraphStyle("b", fontName="Helvetica", fontSize=10, leading=13.5, textColor=INK),
    "small": ParagraphStyle("sm", fontName="Helvetica", fontSize=8.5, leading=11, textColor=MUTED),
    "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=9, leading=11.5, textColor=INK),
    "cellb": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=9, leading=11.5, textColor=INK),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=INK, spaceBefore=6, spaceAfter=3),
}


class Fig:
    """Wrap a Drawing as a flowable."""
    def __init__(self, d): self.d = d
    def wrap(self, aw, ah): return self.d.width, self.d.height
    def drawOn(self, canv, x, y, _sW=0): renderPDF.draw(self.d, canv, x, y)
    def split(self, aw, ah): return []
    def getKeepWithNext(self): return False
    def getSpaceBefore(self): return 0
    def getSpaceAfter(self): return 6
    def identity(self, maxLen=None): return "Fig"
    def isIndexing(self): return 0
    _postponed = None
    def minWidth(self): return self.d.width
    def wrapOn(self, canv, aw, ah): return self.wrap(aw, ah)
    def setKeepWithNext(self, v): pass


def box(d, x, y, w, h, title, lines=(), fill=colors.white, stroke=RULE, tcolor=INK, size=10.5):
    d.add(Rect(x, y, w, h, rx=6, ry=6, fillColor=fill, strokeColor=stroke, strokeWidth=1.1))
    d.add(String(x + 9, y + h - 16, title, fontName="Helvetica-Bold", fontSize=size, fillColor=tcolor))
    for i, ln in enumerate(lines):
        d.add(String(x + 9, y + h - 31 - i * 12, ln, fontName="Helvetica", fontSize=8.6, fillColor=MUTED))


def arrow(d, x1, y1, x2, y2, color=MUTED):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=1.2))
    import math
    a = math.atan2(y2 - y1, x2 - x1); L = 6
    p1 = (x2 - L * math.cos(a - 0.45), y2 - L * math.sin(a - 0.45))
    p2 = (x2 - L * math.cos(a + 0.45), y2 - L * math.sin(a + 0.45))
    d.add(Polygon([x2, y2, p1[0], p1[1], p2[0], p2[1]], fillColor=color, strokeColor=color))


def label(d, x, y, text, size=8.3, color=MUTED, anchor="start", bold=False):
    d.add(String(x, y, text, fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size, fillColor=color, textAnchor=anchor))


# ---------------------------------------------------------------- page 1: the day
def day_timeline():
    dw, dh = 9.6 * inch, 3.05 * inch
    d = Drawing(dw, dh)
    left, right = 132, dw - 14
    hx = lambda h: left + (right - left) * h / 24
    top = dh - 26
    for h in range(0, 25, 2):
        x = hx(h)
        d.add(Line(x, 16, x, top + 4, strokeColor=RULE, strokeWidth=0.5))
        lab = "12a" if h in (0, 24) else ("12p" if h == 12 else (f"{h}a" if h < 12 else f"{h-12}p"))
        label(d, x, top + 10, lab, 8, MUTED, "middle")
    rows = [
        ("Always on", [(0, 24, NIGHT, INK, "Workers, CRM watcher, new leads scored and routed the moment they arrive")]),
        ("Agent alerts (Baton)", [(8, 21, ACCENT_BG, ACCENT, "8a-9p; critical pages any time")]),
        ("Texts to clients (Sofia)", [(8, 20, GOOD_BG, GOOD, "First texts, follow-ups, outreach: 8a-8p")]),
        ("Answering clients", [(8, 21, GOOD_BG, GOOD, "Replies to people who wrote in: 8a-9p")]),
        ("Outreach batches", [(8, 20, GOOD_BG, GOOD, "Every 30 min until the daily budget is used")]),
        ("Reports", [(7, 7.6, WARN_BG, WARN, ""), (18, 18.6, WARN_BG, WARN, "")]),
    ]
    rh = 33
    for i, (name, bars) in enumerate(rows):
        y = top - 12 - (i + 1) * rh + 8
        label(d, 4, y + 9, name, 8.8, INK, bold=True)
        for a, b, fill, stroke, txt in bars:
            d.add(Rect(hx(a), y, hx(b) - hx(a), 22, rx=4, ry=4, fillColor=fill, strokeColor=stroke, strokeWidth=0.8))
            if txt:
                label(d, hx(a) + 6, y + 8, txt, 8.2, stroke)
    y = top - 12 - 6 * rh + 8
    label(d, hx(7.75), y + 8, "7:00 morning report", 8.2, WARN)
    label(d, hx(18.75), y + 8, "6:00 outreach summary", 8.2, WARN)
    return d


# ---------------------------------------------------------------- page 2: system map
def system_map():
    dw, dh = 9.6 * inch, 436
    d = Drawing(dw, dh)
    # row 1: CRM + Census
    box(d, 0, dh - 70, 168, 62, "Team's CRM", ["FUB today; BoldTrail, Lofty next", "ROI Assistant user + API key"])
    box(d, 214, dh - 70, 214, 62, "Census (runs first, weekly)", ["Maps lists, ponds, stages, pipelines", "Labels, ranks opportunities"],
        fill=ACCENT_BG, stroke=ACCENT, tcolor=ACCENT)
    box(d, 474, dh - 70, 214, 62, "CRM map", ["Shared by every agent", "Proposes campaigns for approval"])
    arrow(d, 168, dh - 39, 212, dh - 39); arrow(d, 428, dh - 39, 472, dh - 39)
    # row 2: intake
    y2 = dh - 150
    box(d, 0, y2, 168, 66, "New leads and replies", ["Web forms, portals, IG/FB", "Replies read from the CRM"])
    box(d, 214, y2, 214, 66, "Atlas + Nova", ["Clean record, consent, dedupe", "HOT / WARM / NURTURE, Spanish"])
    arrow(d, 168, y2 + 33, 212, y2 + 33)
    arrow(d, 84, dh - 70, 84, y2 + 68)
    # row 3: the doers
    y3 = dh - 244
    bw, gap = 128, 14
    doers = [("Baton", ["HOT lead to an agent", "in minutes, escalates"]),
             ("Sofia", ["Connect, Convert, Close", "NEPQ brain, EN/ES"]),
             ("Outreach", ["Approved campaigns", "Agent check-ins"]),
             ("Booker", ["2 real time slots", "Calendar"]),
             ("Pulse", ["Long-term nurture", "value-first only"])]
    xs = []
    for i, (t, ls) in enumerate(doers):
        x = i * (bw + gap)
        xs.append(x + bw / 2)
        box(d, x, y3, bw, 62, t, ls)
    arrow(d, 321, y2, 321, y3 + 64)
    arrow(d, 581, dh - 70, xs[2] + 20, y3 + 64, ACCENT)
    label(d, 600, y3 + 84, "campaigns + labels", 8, ACCENT)
    # row 4: control
    y4 = dh - 334
    box(d, 40, y4, 214, 62, "Guardian", ["Consent, hours, caps, opt-outs,", "disclosure, kill switch"], fill=ACCENT_BG,
        stroke=ACCENT, tcolor=ACCENT)
    box(d, 300, y4, 214, 62, "Courier", ["Sends only what Guardian allowed", "Logs every text on the CRM"])
    for x in xs:
        arrow(d, x, y3, 147, y4 + 64, RULE)
    arrow(d, 254, y4 + 31, 298, y4 + 31)
    label(d, 260, y4 + 37, "allowed", 8, MUTED)
    # row 5: outside + insight
    box(d, 300, y4 - 80, 214, 54, "Out to the world", ["Twilio texts to clients and agents", "Notes, tasks, assignments in CRM"])
    arrow(d, 407, y4, 407, y4 - 24)
    box(d, 40, y4 - 80, 214, 54, "Insight", ["7:00 morning report, 6:00 summary", "Every action audited"], fill=WARN_BG,
        stroke=WARN, tcolor=WARN)
    arrow(d, 147, y4, 147, y4 - 24, WARN)
    box(d, dw - 165, y4, 165, 62, "People", ["Approve campaigns and drafts", "Kill switch from a phone"], fill=NIGHT)
    return d


def cell(t, b=False): return Paragraph(t, ss["cellb" if b else "cell"])


def table(rows, widths, head_bg=NIGHT):
    t = Table(rows, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), head_bg), ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
          ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
          ("LEFTPADDING", (0, 0), (-1, -1), 5)]
    t.setStyle(TableStyle(st))
    return t


def status(text):
    color = {"Built": GOOD, "Built, needs setup": ACCENT, "Partly built": WARN, "Later": MUTED}[text]
    return Paragraph(f'<font color="{color.hexval()}"><b>{text}</b></font>', ss["cell"])


def footer(canv, doc):
    canv.saveState()
    canv.setFont("Helvetica", 8); canv.setFillColor(MUTED)
    canv.drawString(0.6 * inch, 0.4 * inch, "ROI Workforce v1.0 system map  |  The Lightbourn Group pilot  |  December 4, 2026")
    canv.drawRightString(W - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
    canv.restoreState()


def build(path):
    doc = BaseDocTemplate(path, pagesize=landscape(letter), leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                          topMargin=0.55 * inch, bottomMargin=0.65 * inch, title="ROI Workforce v1.0 System Map",
                          author="ROI")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f", leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=footer)])
    s = []
    # page 1
    s += [Paragraph("ROI Workforce v1.0: how it runs, hands-free", ss["title"]),
          Paragraph("One always-on server runs the whole team's AI workforce. Nobody starts it each morning: it never stops, "
                    "and the clock decides what each agent is allowed to do.", ss["sub"]),
          Paragraph("A day on the server (Mountain Time)", ss["h1"]),
          Paragraph("Leads are read and scored the moment they arrive, day or night. Anything that reaches a client waits "
                    "for the 8 a.m. to 8 p.m. window, so a 2 a.m. lead gets an agent and a text first thing in the morning.",
                    ss["lead"]),
          Fig(day_timeline()), Spacer(1, 6),
          Paragraph("Weekly: Census re-maps the CRM every 7 days and carries approved campaigns forward. "
                    "Overnight: nothing is sent; work queues for 8 a.m. If the server restarts, unfinished jobs go back "
                    "in the queue automatically.", ss["small"]),
          PageBreak()]
    # page 2
    s += [Paragraph("The system map", ss["h1"]),
          Paragraph("Census maps the CRM first, so every agent works from the same picture. Every outside action, "
                    "a text or a CRM change, goes through Guardian, then Courier. Nothing skips that path.", ss["lead"]),
          Fig(system_map()), PageBreak()]
    # page 3
    roster = [[cell("Agent", True), cell("Job", True), cell("Status", True), cell("What it needs to go live", True)],
              [cell("Census", True), cell("Maps lists, ponds, stages and pipelines; ranks opportunities; proposes campaigns"), status("Built, needs setup"), cell("FUB API key from the ROI Assistant user")],
              [cell("Atlas", True), cell("Clean records, consent, dedupe; watches FUB for claims, calls and replies"), status("Built, needs setup"), cell("FUB API key; crm_user_id for each agent in the roster")],
              [cell("Nova", True), cell("Lead temperature, criteria, Spanish detection, handoff triggers"), status("Built"), cell("Nothing")],
              [cell("Baton", True), cell("Gets every HOT lead to an agent in minutes; rotation, escalation, incidents"), status("Built, needs setup"), cell("Twilio number; each agent's cell number")],
              [cell("Sofia", True), cell("Client texts: Connect, Convert, Close on the NEPQ brain; English and Spanish"), status("Built, needs setup"), cell("Broker sign-off; 10DLC registration")],
              [cell("Outreach", True), cell("Works approved lists; agent check-ins on quiet leads; daily summary"), status("Built, needs setup"), cell("Census map; approve campaigns; ROI Outreach List in FUB")],
              [cell("Booker", True), cell("Offers two real appointment times"), status("Partly built"), cell("Google Calendar connection")],
              [cell("Pulse", True), cell("Long-term nurture with a value-first reason"), status("Built"), cell("Listing feed for real matches")],
              [cell("Guardian / Courier", True), cell("Approve or block every action; send and log what is allowed"), status("Built"), cell("Nothing")],
              [cell("Insight", True), cell("7:00 morning report, outreach summary, audit of every decision"), status("Built"), cell("Who gets the report (set: Isaiah)")],
              [cell("Voice, Ads, Social, Contracts", True), cell("Jarvis voice, ad desks, social desks, TREC form drafting"), status("Later"), cell("Phase 2+, once teams are paying")]]
    s += [Paragraph("The v1.0 roster", ss["h1"]),
          Paragraph("Ten agents make up v1.0. Most are built and tested; what's left is setup on Lightbourn's accounts.",
                    ss["lead"]),
          table(roster, [1.55 * inch, 3.95 * inch, 1.35 * inch, 2.95 * inch]), PageBreak()]
    # page 4
    once = [[cell("One-time setup", True), cell("Who", True)],
            [cell("Add an \"ROI Assistant\" user in FUB and create its API key"), cell("Team admin")],
            [cell("Twilio account, A2P 10DLC brand and campaign registration, one number for alerts and one for clients"), cell("Isaiah")],
            [cell("Agents' cell numbers and FUB user ids in the roster"), cell("Isaiah")],
            [cell("Broker signs the AI disclosure and texting consent doc; broker name entered"), cell("Broker")],
            [cell("Deploy the worker on Railway (or the Coolify server) with the Supabase database"), cell("Isaiah, with Claude")],
            [cell("Run Census, read the map, approve the first campaigns"), cell("Isaiah")]]
    ongoing = [[cell("What stays with a person", True), cell("How often", True)],
               [cell("Read the 7:00 morning report"), cell("Daily, one text")],
               [cell("Approve drafts held for review; send drafts for leads without consent"), cell("Daily, a few minutes")],
               [cell("Approve new campaigns Census proposes"), cell("Weekly, when the map refreshes")],
               [cell("Take HOT leads when Baton offers them"), cell("As they come")],
               [cell("Kill switch if anything looks wrong"), cell("Rarely; works from a phone")]]
    s += [Paragraph("What is automatic, and what stays with a person", ss["h1"]),
          Paragraph("After the one-time setup, the daily work is reading one text and approving what the system can't decide "
                    "on its own. Everything else runs from the server's clock.", ss["lead"]),
          Table([[table(once, [3.55 * inch, 1.05 * inch]), table(ongoing, [3.0 * inch, 1.45 * inch])]],
                colWidths=[4.75 * inch, 4.6 * inch], style=[("VALIGN", (0, 0), (-1, -1), "TOP"),
                                                            ("LEFTPADDING", (0, 0), (-1, -1), 0)]),
          Spacer(1, 10),
          Paragraph("Running cost (v1.0, from the cost model)", ss["h2"]),
          Paragraph("Shadow pilot about $84 a month; live with one team about $199; ten teams about $142 per team. "
                    "Voice, ads and property data are left out until teams are paying for them.", ss["body"]),
          Paragraph("Stays locked until a person says so", ss["h2"]),
          Paragraph("Client texting stays in shadow mode (recorded, not sent) until the broker signs off and the mode is changed "
                    "in writing by Isaiah or Isacc. Automated texts need recorded consent; leads without it get drafts for agents.",
                    ss["body"])]
    doc.build(s)


if __name__ == "__main__":
    import sys
    build(sys.argv[1])
