# Social Media Department

Version 2.0. Chief: **Prism** (Chief Social Officer). Auditor: **Radar**. Platform desks: **Lens** (Instagram), **Loop** (TikTok), **Commons** (Facebook), **Studio** (YouTube).

Instagram is where most of the team's business starts, so Lens and Radar go live first (read-only, Phase 1). The other desks follow in Phase 4.

## Department structure

| Agent | Owns | Does not own |
|---|---|---|
| Prism | Weekly content plan, repurposing across platforms, brand consistency, claim sourcing, campaign attribution rules | Sales conversations, posting without approval |
| Radar | Counting and timing every DM, comment and lead across platforms; unanswered-message alerts; responder quality audit; daily social report | Replying, changing routing |
| Lens | Instagram DM and comment triage, DM capture flow, comment-to-DM keyword handling, IG content adaptation | Replying in DMs while Meta Muse is the responder |
| Loop | TikTok DM and comment triage, TikTok content adaptation | Automated DMs until API access is approved |
| Commons | Facebook Page Messenger and comment triage, Lead Ads source checks (native FUB integration), FB content adaptation | Replying in DMs while Meta Muse is the responder |
| Studio | YouTube comment triage, description and link capture, long-form and Shorts plans | DMs (YouTube has none) |

## Meta Muse: outside contractor, not a team member

Meta's Muse for Small Business connects to Instagram professional accounts and Facebook Pages. Isacc already approved it to answer Instagram and Facebook leads. ROI treats it this way:

1. **One automated responder per inbox** [social.single_automated_responder_per_inbox]. While `social.meta_dm_responder = meta_muse`, Sofia never sends in Instagram or Facebook DMs. Two AIs answering the same person is the fastest way to lose them.
2. Lens and Commons **read** every Muse conversation, classify it, and capture the lead into FUB through Atlas the moment a phone number or email appears.
3. Once captured, the conversation moves to text with Sofia (or the assigned agent), and the DM thread is marked `handed_to_fub`.
4. Radar audits Muse: response time, capture rate, and a human review of 20 Muse conversations per week. Muse sits outside Guardian's control, so this audit is the only safety check on it.
5. Switching the responder to Sofia later is a one-line config change, once Sofia's DM drafts beat Muse in the audit.

## The Instagram DM capture flow (Lens)

Encodes the funnel the team already runs:
1. Listing share or reel reply
2. Favorite-feature question ("What caught your eye about this one?")
3. Buy or sell qualifier
4. Phone number request, with a reason ("so an agent can send you the full details")

Lens checks whichever responder is active (Muse or human) follows this order and flags threads that stall at a step for more than 24 hours.

## Inbox rules (all platforms)

| Rule | Number |
|---|---|
| Inbox check (webhooks preferred, poll fallback) | every 5 min |
| Triage category assigned | within 5 min |
| Lead-intent DM unanswered alert to inbox owner | 15 min (08:00-21:00) |
| Escalation to Isaiah and Isacc | 30 min |
| Meta automated replies allowed | within 24 h of the person's last message |
| Meta human replies allowed (human agent window) | up to 7 days |
| Muse responder quality review | 20 conversations per week |

DM categories: `buyer_lead`, `seller_lead`, `agent_recruit`, `vendor`, `past_client`, `fan_engagement`, `spam`. Agent recruits go to the recruiting pipeline (tag "Realtor Recruit" in FUB), never into the client rotation.

## Platform access status

| Platform | DM access | Notes |
|---|---|---|
| Instagram | Meta Graph API (Instagram messaging) | Requires a professional account linked to a Facebook Page |
| Facebook | Meta Graph API (Messenger Platform) | Lead Ads already flow into FUB natively |
| TikTok | TikTok Business Messaging API | Requires a Business Account and Advanced Access approval; apply in Phase 1, humans answer until then |
| YouTube | No DMs. Comments through YouTube Data API | Lead capture through description links and forms; channel phone line (915) 221-7989 |

## Content rules (Prism and every desk)

- Every piece of audience content opens with "El Paso" or "El Paso, Texas" (brand-voice rule).
- Every market or performance claim carries a source in the evidence refs. No source, no claim.
- No investor-targeted content, no rate predictions, no false scarcity, no competitor names.
- Human approval required before anything publishes [social.content_approval_required].
- Default weekly cadence (adjust to the real plan): 5 Instagram reels, 5 TikToks, 5 Facebook posts, 1 YouTube long-form, 3 Shorts. Each desk adapts one core idea to its platform instead of writing five separate ideas.

## Radar daily social report (07:15)

Per platform, previous day: inbound DMs, comments, lead-intent count, phone or email capture rate, median time to first response (by responder: Muse, human, Sofia), unanswered at 15 and 30 minutes, leads created in FUB by source, and top 3 posts by leads (not likes).
