import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from system_map import *  # helpers, styles, colors, day_timeline
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, PageBreak
from reportlab.graphics.shapes import Drawing, Rect, String

def foot(canv, doc):
    canv.saveState(); canv.setFont("Helvetica", 8); canv.setFillColor(MUTED)
    canv.drawString(0.6*inch, 0.4*inch, "ROI Systems department map  |  Phase 1: expired-listing pilot  |  December 4, 2026")
    canv.drawRightString(W-0.6*inch, 0.4*inch, f"Page {doc.page}"); canv.restoreState()

def dept_web():
    dw, dh = 9.8*inch, 400
    d = Drawing(dw, dh)
    lx = 96
    def lane(y, name): label(d, 0, y, name, 9.5, INK, bold=True)
    # inputs
    y = dh-52; lane(y+20, "Inputs")
    iw = (dw-lx-16)/3
    box(d, lx, y, iw, 48, "Approved sources", ["CSV now; FUB via ctx.crm; MLS later"], fill=NIGHT, stroke=NIGHT)
    box(d, lx+iw+8, y, iw, 48, "Brokerage workspace", ["organization_id on every row"], fill=NIGHT, stroke=NIGHT)
    box(d, lx+2*(iw+8), y, iw, 48, "Policy", ["Every number from config"], fill=NIGHT, stroke=NIGHT)
    # departments
    y2 = y-80; lane(y2+30, "Departments")
    deps = [("Cold Prospecting","Phase 1",GOOD),("Reactivation","Phase 2",ACCENT),("Onboarding","Phase 2",ACCENT),
            ("Buyer Matching","Phase 3",MUTED),("Transaction","Phase 3",MUTED),("Accountability","Phase 3",MUTED)]
    bw = (dw-lx-5*8)/6
    for i,(n,p,c) in enumerate(deps):
        x = lx+i*(bw+8)
        box(d, x, y2, bw, 56, n, [p], fill=GOOD_BG if i==0 else colors.white, stroke=c if i==0 else RULE, tcolor=INK, size=9.5)
    arrow(d, dw/2, y, dw/2, y2+58)
    # shared agents
    y3 = y2-118; lane(y3+70, "Shared agents")
    ag = [("Orchestrator","Maestro"),("Atlas","Atlas"),("Nova","Nova"),("Pipeline Hunter","Census+Outreach"),
          ("Pulse","Pulse"),("Scout","Scout"),("Echo","Sofia drafts"),("Closer","Booker")]
    bw2 = (dw-lx-3*8)/4
    for i,(n,c) in enumerate(ag):
        x = lx+(i%4)*(bw2+8); yy = y3+44 if i<4 else y3-6
        box(d, x, yy, bw2, 44, n, ["in code: "+c], size=9.5)
    arrow(d, dw/2, y2, dw/2, y3+90)
    # gate
    y4 = y3-84; lane(y4+24, "The gate")
    gw = (dw-lx-2*40)/3
    gx = [lx, lx+gw+40, lx+2*(gw+40)]
    box(d, gx[0], y4, gw, 52, "Guardian", ["Allow / hold / deny + reason codes"], fill=ACCENT_BG, stroke=ACCENT, tcolor=ACCENT)
    box(d, gx[1], y4, gw, 52, "Dispatcher (Courier)", ["Rechecks, sends the approved action"], fill=ACCENT_BG, stroke=ACCENT, tcolor=ACCENT)
    box(d, gx[2], y4, gw, 52, "Insight / Pace Setter", ["Outcomes with denominators"], fill=WARN_BG, stroke=WARN, tcolor=WARN)
    arrow(d, gx[0]+gw, y4+26, gx[1]-2, y4+26); arrow(d, gx[1]+gw, y4+26, gx[2]-2, y4+26)
    arrow(d, dw/2, y3-6, gx[0]+gw/2, y4+54)
    # people
    y5 = y4-66; lane(y5+20, "People")
    box(d, lx, y5, 330, 46, "Reviewers and agents", ["Approve exact drafts, take handoffs"], fill=NIGHT, stroke=NIGHT)
    box(d, lx+342, y5, dw-lx-342, 46, "Broker", ["Signs off before any live channel; shadow until then"], fill=NIGHT, stroke=NIGHT)
    arrow(d, gx[1]+gw/2, y4, gx[1]+gw/2, y5+48)
    return d

def state_flow():
    dw, dh = 9.8*inch, 150
    d = Drawing(dw, dh)
    main = ["imported","verification","review","approved","due","dispatched","replied","handed_off"]
    bw = (dw-7*14)/8; y = dh-52
    for i,s in enumerate(main):
        x = i*(bw+14)
        d.add(Rect(x, y, bw, 30, rx=5, ry=5, fillColor=GOOD_BG if i>=5 else ACCENT_BG, strokeColor=GOOD if i>=5 else ACCENT))
        label(d, x+bw/2, y+11, s, 9, INK, "middle", True)
        if i: arrow(d, x-14, y+15, x-1, y+15)
    side = ["held","rejected","suppressed","failed","outcome_unknown"]
    sx = 0; label(d, 0, 66, "Side states, each with a reason code:", 8.6, MUTED)
    for s in side:
        w = 104
        d.add(Rect(sx, 22, w, 28, rx=5, ry=5, fillColor=WARN_BG, strokeColor=WARN))
        label(d, sx+w/2, 32, s, 9, WARN, "middle", True); sx += w+10
    label(d, 0, 6, "A provider timeout becomes outcome_unknown and is reconciled before any retry.", 8.6, MUTED)
    return d


small = ParagraphStyle("sm8", fontName="Helvetica", fontSize=8, leading=9.6, textColor=INK)
smallb = ParagraphStyle("sm8b", fontName="Helvetica-Bold", fontSize=8, leading=9.6, textColor=INK)
def c8(t, b=False): return Paragraph(t, smallb if b else small)

ROSTER = [
 ("HQ","Roy (setup)","Onboards a team, writes its policy and roster","Code exists, merge with app onboarding","Partly built"),
 ("HQ","Vault","Encrypted keys per team, access log","Code exists, move to Supabase","Partly built"),
 ("Executive","Maestro","Takes events, assigns work, runs timers","Many workers at once","Built"),
 ("Control","Guardian","Allow, hold or block every outside action","Consent, hours, caps, opt-outs, bookings","Built"),
 ("Control","Courier","Sends approved actions, logs to the CRM","Twilio + CRM; receipts table next","Built"),
 ("Front desk","Roy (assistant)","Each person's assistant, 42 actions","Writes must go through Guardian","In the app"),
 ("Data","Atlas","CRM sync, identity, dedupe","FUB through the CRM connector","Built"),
 ("Data","Nova","Intent, criteria, HOT / WARM / NURTURE","","Built"),
 ("Data","Census","Maps the CRM's data and researches the CRM itself; writes every agent's route","New this week","Built"),
 ("Sales","Sofia","Client texts on the NEPQ brain, outreach","Recorded only until broker sign-off","Built"),
 ("Sales","Scout","Listing matches, CMA comps","Needs an approved MLS feed","Partly built"),
 ("Sales","Pulse","Long-term nurture timing","","Built"),
 ("Sales","Booker","Appointments and showings","Books through the CRM by Census's route","Built"),
 ("Sales","Baton","HOT lead to an agent, rotation","First to go live","Built"),
 ("Prospecting","Ranger","Area scans, skip trace, seller lists","In the Nova prospecting app","Partly built"),
 ("Prospecting","Dialer","Power-dial queue, NEPQ call scripts","In ROI Prospect","Partly built"),
 ("Transactions","Anchor","Deals, milestones, deadlines","Needs deadline timers","In the app"),
 ("Transactions","Quill","TREC contract drafts, a person reviews","Later, with Roy voice","In the app"),
 ("Coaching","Compass","Roleplay practice, NEPQ scoring","","In the app"),
 ("Social","Prism","Weekly content plan","","Plan only"),
 ("Social","Lens","Instagram desk","Official API only","Plan only"),
 ("Social","Loop","TikTok desk","Official API only","Plan only"),
 ("Social","Commons","Facebook desk","Official API only","Plan only"),
 ("Social","Studio","YouTube desk","Official API only","Plan only"),
 ("Social","Radar","Finds leads nobody answered in any inbox","","Plan only"),
 ("Social","Critic","Fair-housing and quality review of posts and ads","Port from marketing repo","Partly built"),
 ("Ads","Apex","Campaign plan and budget","Needs platform approvals","New"),
 ("Ads","Forge","Ad creative, EN and ES variants","","New"),
 ("Ads","Beacon","Meta ad desk (HOUSING category)","","New"),
 ("Ads","Signal","Google ad desk, Local Services","","New"),
 ("Ads","Tempo","TikTok ad desk","","New"),
 ("Ads","Ledger","Spend pacing, cost per closing","","New"),
 ("Analytics","Insight","Reports, leaderboard, Pace Setter","7:00 report, 6:00 summary","Built"),
]
STATUS_COLOR = {"Built": GOOD, "Partly built": WARN, "In the app": ACCENT, "Plan only": MUTED, "New": MUTED}

def roster_table():
    rows = [[c8("Department",True), c8("Agent",True), c8("Job",True), c8("Status",True), c8("Note",True)]]
    for d, a, j, note, st in ROSTER:
        rows.append([c8(d), c8(a,True), c8(j), Paragraph(f'<font color="{STATUS_COLOR[st].hexval()}"><b>{st}</b></font>', small), c8(note)])
    t = Table(rows, colWidths=[1.0*inch, 0.8*inch, 3.75*inch, 0.95*inch, 3.3*inch], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),NIGHT),("LINEBELOW",(0,0),(-1,-1),0.3,RULE),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),1.6),("BOTTOMPADDING",(0,0),(-1,-1),1.6),
        ("LEFTPADDING",(0,0),(-1,-1),4)]))
    return t

BOTTLENECKS = [
 ("1","People approving drafts","Most FUB leads have no recorded consent, so Sofia drafts for agents; shadow mode waits on people.","Approve templates once, approve in batches in the Command Center, add a consent box to every lead form now."),
 ("2","Twilio texting registration","Each team needs A2P 10DLC; approval takes weeks and sets how fast a team can text.","Start Lightbourn's now; make it step one of onboarding."),
 ("3","CRM API limits","FUB allows 250 requests per 10 seconds per key (125 without a system key); Atlas polls for replies.","Register ROI as a FUB system for webhooks and the higher limit; FUB client now waits out 429s; Census scans overnight."),
 ("4","AI calls","Slowest and costliest step; a busy team can hit its daily cap.","HOT leads in their own lane, nightly scoring in batch, cheaper model for scoring."),
 ("5","One scheduler for every team","Census, Atlas, Maestro, outreach and Insight run back to back.","Split the schedule by team; add a worker when the oldest job waits over 60 seconds."),
 ("6","Database connections","Each worker holds Supabase connections.","Use Supabase's connection pooler before about 10 workers."),
 ("7","Data access you don't control","MLS feed, Google Calendar, PropStream rights, Meta / Google / TikTok ad approvals.","Apply for all of them now; Census shows each one as a gap until it's in."),
 ("8","Build bandwidth","12 of 33 agents are plans or brand new (Social and Ads).","Internal first, then client texts, then anything that spends money."),
]

def bottleneck_table():
    rows = [[c8("#",True), c8("Bottleneck",True), c8("Why it chokes",True), c8("Fix",True)]]
    for n, a, b, c in BOTTLENECKS:
        rows.append([c8(n,True), c8(a,True), c8(b), c8(c)])
    t = Table(rows, colWidths=[0.25*inch, 1.6*inch, 3.7*inch, 4.25*inch])
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),NIGHT),("LINEBELOW",(0,0),(-1,-1),0.3,RULE),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),2.5),("BOTTOMPADDING",(0,0),(-1,-1),2.5),
        ("LEFTPADDING",(0,0),(-1,-1),4)]))
    return t

ROUTES = [
 ("Book an appointment","In FUB, with the agent invited","Lands on the agent's synced Google or Outlook calendar. The client isn't invited, so FUB sends no reminder texts."),
 ("Check availability","Agent confirms","FUB's API sees only appointments made in FUB, not synced Google events. Booker suggests two times; the agent confirms. Connect Google Calendar to skip this."),
 ("Send a text","Twilio","FUB's API can log a text but can't send one. Every text is logged back to FUB."),
 ("Notes, tasks, assignments","FUB","Needs a Broker or Admin key. An Agent-level key sends these to people."),
 ("Hear about new leads","Polling, until webhooks","Webhooks need ROI registered as a FUB system; that also doubles the rate limit."),
 ("Listings and comps","Off until an approved feed","A licensed MLS feed for the brokerage (RESO Web API, IDX or VOW), token in the Vault. Never an agent's MLS login."),
]

def routes_table():
    rows = [[c8("Job",True), c8("Route on FUB today",True), c8("Why",True)]]
    for a, b, c in ROUTES:
        rows.append([c8(a,True), c8(b), c8(c)])
    t = Table(rows, colWidths=[1.55*inch, 1.75*inch, 6.5*inch])
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),ACCENT_BG),("LINEBELOW",(0,0),(-1,-1),0.3,RULE),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),2.5),("BOTTOMPADDING",(0,0),(-1,-1),2.5),
        ("LEFTPADDING",(0,0),(-1,-1),4)]))
    return t


def build(path):
    doc = BaseDocTemplate(path, pagesize=landscape(letter), leftMargin=0.6*inch, rightMargin=0.6*inch,
                          topMargin=0.55*inch, bottomMargin=0.65*inch, title="ROI Systems Department Map", author="ROI")
    fr = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(frames=[fr], onPage=foot)])
    s = []
    deps = [[cell("Department",True),cell("Inputs and work",True),cell("Output",True),cell("Human owner",True),cell("Phase",True)],
      [cell("Cold Prospecting",True),cell("Approved seller feeds or CSVs; verify listing status, match the CRM, pick a playbook, prepare reviewed outreach"),cell("Verified opportunity or inbound reply"),cell("Prospecting lead owns the queue"),cell("1")],
      [cell("Database Reactivation",True),cell("Authorized FUB history, dated tasks, intent, renewed interest; Pipeline Hunter finds gaps, Echo drafts"),cell("Dated next step or reopened conversation"),cell("Assigned agent"),cell("2")],
      [cell("Brokerage Onboarding",True),cell("Signed agreement, admin, approved CRM connection, roster, stages, ponds, policies"),cell("First read-only pipeline report; broker launch decision"),cell("Sales rep sees setup status and blockers"),cell("2")],
      [cell("Buyer Matching & Appointments",True),cell("Verified criteria, licensed MLS access, Ruuster events, calendar; Scout matches, Closer proposes slots"),cell("Reviewed shortlist or appointment proposal"),cell("Agent verifies access, takes over"),cell("3")],
      [cell("Transaction Support",True),cell("Verified offers, under-contract records, coordinator handoffs, last real contact"),cell("Dated next step or escalation (12 to 48 hour standard)"),cell("Agent or coordinator"),cell("3")],
      [cell("Team Accountability",True),cell("Activity, calendar evidence, appointment outcomes, verified closings"),cell("Pace Setter scorecards and coaching"),cell("Managers own lead routing"),cell("3")]]
    s += [Paragraph("ROI Systems: one platform, six departments", ss["title"]),
          Paragraph("Each brokerage gets an isolated workspace. Each department has an owner, a workflow, approved sources and "
                    "measurable handoffs. They all share one set of agents and one gate.", ss["sub"]),
          table(deps, [1.75*inch, 3.6*inch, 2.0*inch, 1.75*inch, 0.6*inch]),
          Spacer(1,10),
          Paragraph("First milestone: one complete trace from an imported expired listing to a reviewed follow-up and a documented "
                    "handoff, on synthetic data, at Lightbourn.", ss["body"]), PageBreak()]
    s += [Paragraph("The department web map", ss["h1"]),
          Paragraph("Departments decide what to work. Shared agents do the work. Guardian and the Dispatcher are the only way out. "
                    "Grey names show what each brief agent is called in today's code.", ss["lead"]),
          Fig(dept_web()), PageBreak()]
    s += [Paragraph("The roster: 33 agents in 12 departments", ss["h1"]),
          Paragraph("17 are built or exist as code, 4 live inside the app, 12 are plans or brand new (Social and Ads). "
                    "Census joined Data this week, so the roster is 33. Roy is one persona with two jobs: he sets a team up, then works as each agent's assistant. Most agents run one per team; Roy's assistant runs one per person.",
                    ss["lead"]),
          roster_table(), PageBreak()]
    s += [Paragraph("Where it will bottleneck, in the order you'll hit them", ss["h1"]),
          bottleneck_table(), Spacer(1, 10),
          Paragraph("Census, the CRM researcher: how agents find their way on each CRM", ss["h2"]),
          Paragraph("Before any agent works, Census learns the CRM: what its API can do (researched once per CRM), what this "
                    "team's key may do (one read per feature, never a write), and what the team connected at onboarding. "
                    "It writes a route for every job. Agents follow the route, so a BoldTrail or Lofty team gets the same agents.",
                    ss["body"]), Spacer(1, 4),
          routes_table(), PageBreak()]
    plays = [[cell("Playbook",True),cell("Decision",True),cell("Pilot scope",True)],
      [cell("Expired",True),cell("Confirm it expired, check for a relist or active representation, check channel eligibility. Offer a pricing or marketing review."),cell("Full synthetic workflow")],
      [cell("Withdrawn",True),cell("Can be temporary. Hold until status and representation are verified."),cell("Config stub")],
      [cell("Canceled",True),cell("Confirm cancellation; verify representation or relist before advancing."),cell("Config stub")],
      [cell("Estate-related",True),cell("Human specialist reviews ownership, authority, timing, sensitivity. Sensitive details stay out of drafts."),cell("Human review only")]]
    s += [Paragraph("Phase 1: the expired-listing pilot", ss["h1"]),
          Paragraph("Approved CSV in, deduped on team + source + source record id. Repeated status observations are ignored. "
                    "A review opens only when due, and the Dispatcher rechecks right before any approved action.", ss["lead"]),
          Fig(state_flow()), Spacer(1,4),
          Table([[table(plays,[1.1*inch,3.3*inch,1.1*inch]),
                  Paragraph("<b>Timing fields, stored separately</b><br/>received_at, status_occurred_at, status_verified_at, "
                            "review_due_at, eligible_after. Delay and timezone per playbook, in config. The 48-hour delay is a test "
                            "setting, never permission to contact.<br/><br/><b>A row is held for</b> missing or stale evidence, "
                            "suppression, unresolved representation, unknown channel permission, recent human contact, or unknown "
                            "timezone. Contact windows use the contact's own timezone.", ss["body"])]],
                colWidths=[5.6*inch,3.8*inch], style=[("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("LEFTPADDING",(1,0),(1,0),14)]),
          PageBreak()]
    names = [[cell("In the brief",True),cell("In the code today",True),cell("Note",True)],
      [cell("Orchestrator"),cell("Maestro + worker pool"),cell("Per-contact locks already stop competing jobs")],
      [cell("Dispatcher"),cell("Courier"),cell("Needs receipts table and reconcile-before-retry")],
      [cell("Pipeline Hunter"),cell("Census + Outreach"),cell("Ranking never grants permission")],
      [cell("(CRM research)"),cell("Census"),cell("Writes each agent's route per CRM")],
      [cell("Echo"),cell("Sofia's drafting"),cell("Echo is also your separate product; pick one name")],
      [cell("Closer"),cell("Booker"),cell("Agent confirms showing access and booking")],
      [cell("Pace Setter"),cell("Insight"),cell("Track booked, held, closed separately")]]
    checks = [[cell("Phase 1 acceptance check",True),cell("Today",True)],
      [cell("1. Reimporting the same CSV gives one opportunity, one action"),cell("Shown in demo; code next")],
      [cell("2. A verified expired record is reviewable only when due"),cell("Shown in demo; code next")],
      [cell("3. Relist, opt-out or takeover after approval stops dispatch"),cell("Shown in demo; opt-out built")],
      [cell("4. Withdrawn, canceled, estate take their own paths"),cell("Shown in demo; code next")],
      [cell("5. Editing invalidates approval; two workers can't send one action"),cell("Demo; worker locks built")],
      [cell("6. One brokerage can't see another's records"),cell("Built (RLS + org filter)")],
      [cell("7. Uncertain provider response reconciled before retry"),cell("Shown in demo; code next")],
      [cell("8. Demo contacts no one, writes nothing to FUB, books nothing"),cell("Built (shadow mode)")]]
    s += [Paragraph("Names, acceptance checks and rollout", ss["h1"]),
          Paragraph("The brief and the code use different names for some agents. This keeps one name for each.", ss["lead"]),
          Table([[table(names,[1.15*inch,1.5*inch,2.0*inch]), table(checks,[3.25*inch,1.55*inch])]],
                colWidths=[4.75*inch,4.85*inch], style=[("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0)]),
          Spacer(1,8), Paragraph("Rollout", ss["h2"]),
          Paragraph("<b>Phase 1:</b> expired pilot on synthetic data at Lightbourn, then authorized read-only data in shadow. "
                    "<b>Phase 2:</b> FUB reactivation, seller playbooks, onboarding checklist; a second brokerage gets its own read-only report. "
                    "<b>Phase 3:</b> Scout, Ruuster, appointments, Transaction Support, Pace Setter. "
                    "<b>Phase 4:</b> limited live channels after brokerage approval. Measure counts with denominators; unknown is not zero.", ss["body"]),
          PageBreak()]
    s += [Paragraph("A day on the server (Mountain Time)", ss["h1"]),
          Paragraph("It runs around the clock and never needs starting. Leads are scored the moment they arrive; anything that "
                    "reaches a client waits for the 8 a.m. to 8 p.m. window.", ss["lead"]),
          Fig(day_timeline())]
    doc.build(s)

if __name__ == "__main__":
    build(sys.argv[1])
