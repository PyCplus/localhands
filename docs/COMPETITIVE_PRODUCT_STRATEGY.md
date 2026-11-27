# LocalHands — Competitive Product Expansion Strategy

Historical reference. For current priorities and acceptance criteria, use the [LocalHands product roadmap](LOCALHANDS_PRODUCT_ROADMAP.md).

**Winter Sparkathon 2026 | Strategy, 270-idea evaluation, baseline volunteer-management parity, architecture and launch plan**  
**Prepared November 18, 2026**  
**Source basis:** `PLATFORM_OVERVIEW.md` dated November 18, 2026; external sources cited at end.  
**Status key:** **Existing (per overview)** = described as implemented locally, not necessarily live on the internet; **Improve** = an extension of existing capabilities; **New** = proposed functionality; **Deferred** = not suitable for the current sprint; **Requires pilot** = needs a real organization and appropriate safeguards.

> **One-sentence positioning:** LocalHands is a **community action operating system**: see a local need, form the right team, obtain missing resources, rescue plans when someone drops out, and verify the actual outcome—in a single workflow.

> **Core product lesson:** A new social feed cannot out-Facebook Facebook. Another volunteer directory cannot outscale Idealist. LocalHands can instead be the **execution layer** that Facebook, Discord, WhatsApp, schools, and nonprofits link to when they want a real-world project to happen.

---

## 1. Executive decision

**Recommendation:** Do not chase feature count, but do not neglect basic organizer tools either. Verify and finish the high-value competitor-parity bundle in §3A and §17 while shipping one connected showcase called **Mission Control** plus a genuinely useful starting wedge for high-school service clubs and resource-constrained community organizations. The strongest differentiated demo is a **single community campaign with multiple dependencies**: volunteers with skills, goods in specific quantities, a driver, equipment, and a deadline. The product reveals what is missing, suggests valid feasible assignments, recruits replacements when plans change, and records what was actually delivered. This can be supplemented by **Crew Mode** (helping friends volunteer together) and **Service Passport** (exportable host-verified hours for schools/clubs). These are complementary; the campaign engine is the competitive core.

### What already exists and must not be rebuilt

Based strictly on the supplied overview, LocalHands already has locally implemented discovery and filtering, profiles/messages/friends, community events/goals, micro help requests, community ideas and priority conversion, volunteer matching, OR-Tools CP-SAT feasible allocation, task dependencies, Shift Rescue, Skill Missions, donation transport, pantry requests, kit assembly, campaigns, equipment lending, verified contribution and badge records, and a resource map with a corresponding list. It also has an **account-free isolated sandbox** and a persistent API/database with reported local tests. **Do not describe this as an already deployed production service:** deployment, migration, workers and expansion migrations remain unverified work.

**No-rebuild rule:** Every new proposal must either (a) combine two or more existing mechanisms into a completed journey, (b) solve an urgent unserved user pain, (c) unblock production readiness, or (d) materially strengthen safety/distribution. Ideas that merely rename existing features receive no credit.

### The product is two-sided (actually three-sided)

- **Volunteers** must find something worthwhile quickly, know what to expect, feel safe, get time verified, and meet other people naturally.
- **Organizers** need predictable turnout, resources and skills, minimal administration, and a defensible completion record.
- **Community beneficiaries and receiving organizations** need fulfilled and respectful help, not inflated pledge totals or public exposure of private needs.

Winning needs one traceable story connecting all three. A dozen dashboards without an actual completed action fail the central value proposition.

## 2. Ground-truth competition constraints

Official CSC Winter Sparkathon public pages list **Learning, Design, Creativity, Functionality and Impact** as judging criteria. The theme is meaningful human connection/support; a 1–2 minute video is encouraged, not mandatory. Teams may have up to four high-school students aged 13–18; AI is permitted but must be disclosed and understood. **Major pre-existing code/design/assets must be disclosed**, and substantial development of the submitted work is supposed to occur during the competition period, October 29–November 29, 2026. The project must be publicly viewable or open source for Innovation Award eligibility, and the award requires opt-in. Verify eligibility and submission details before submitting.

**Deadline conflict on official pages:** the main page says **Nov 30 at 12:00 a.m. PST**, while detailed rules say submissions before **12:00 p.m. Pacific on Nov 30**. Do not gamble on which is binding: submit by **November 29 local evening / before the earlier Nov 30 12:00 a.m. Pacific posting**. This is a risk-management choice, not a claim about the legal deadline.

**Evidence that matters more than breadth:** a working URL, successful new-user signup, a live organizer flow, isolated sandbox, clearly labeled sample records, 2–3 real partner interviews, and ideally one small **consented, safe** pilot. Do not imply that a fictional scenario or seed data is real impact.

**What judges should see in two minutes:** a visible need → a mission readiness gap → solver-backed plan → new commitment/last-minute cancellation → replacement accepted → verified real output. The humans remain in control; no automatically assigned volunteers or automatic real-world meetups.

## 3. Competitive landscape: stop competing on table stakes

| Alternative | Strong existing value proposition | What LocalHands should **not** claim as unique | Opportunity to distinguish |
|---|---|---|---|
| Facebook Groups / Nextdoor / Discord / WhatsApp | Existing audience, familiarity, conversation, invitations | Neighborhood discovery, messaging, events, groups | Structured commitments, scarce-resource accounting, verified handoffs, dynamic gap resolution; be a tool they link to |
| Idealist + VolunteerMatch | Large-scale discovery, virtual/local listings and filters | Volunteer search, matching, discovery | Turn a posting into an end-to-end multi-resource operation; find and resolve blocking dependencies |
| POINT | Volunteer signup, shifts, communication, check-in, hours, nonprofit admin | Shift management, reminders, check-in, mobile access | Cooperative cross-organization missions that coordinate **people + supplies + assets + deliveries** with visible need gaps |
| Golden | Recruitment, scheduling, background checks/waivers, notifications, hours and impact | Automation, substitutes, volunteer operations, QR check-in | Simpler grassroots interface and cross-resource coordination for very small projects |
| GivePulse | Verified impact, service transcripts, institutional groups, scheduling | Hour verification, school certificates, impact records | Bring youth service reporting directly into collective community mission completion |
| Catchafire | Skilled volunteer projects and nonprofits | Skill-based volunteering | Blend small skill tasks with local physical workflows, dependencies and real-world outcome verification |
| Be My Eyes / GoodSAM | Specialized trusted help/response networks | 'Instant volunteer help' universally | **Not** replace specialized health, disability or emergency systems; safely hand off or link to partners |

**Market observation, not unsupported uniqueness claim:** No review here establishes that no other system can replicate any single feature. The differentiation is the proposed *integrated end-to-end experience and low-friction local deployment*, whose value must be validated with users.

Research reinforces the focus: UK government research on digital volunteering found that organizations frequently juggle systems due to fragmentation and highlighted worries that automation can weaken volunteer relationships; Montana Nonprofit Association's field comparison emphasized that marketplace results often depend on host follow-through. Therefore, keep humans in the loop, minimize tool switching, and prioritize follow-through over feed engagement.

## 3A. Competitor feature parity: cover the basics before adding more niches

**Product rule: differentiate on coordination, but never lose users because ordinary volunteer administration is missing.** Public product documentation for [POINT](https://pointapp.org/), [Golden](https://goldenvolunteer.com/platform/), [GivePulse](https://learn.givepulse.com/volunteer-management), [Better Impact](https://www.betterimpact.com/features) and [VolunteerHub](https://volunteerhub.com/platform) confirms that volunteer-hour logging, attendance/check-in, shift scheduling, organizer rosters, group communications and reporting are normal expectations, not defensible novelty. Some also offer kiosks, QR check-in, self-reported hours, waitlists, qualifications, customizable applications, forms/waivers and volunteer histories. This is **public feature documentation, not a hands-on benchmark**.

**Important baseline:** The supplied LocalHands overview *already* describes host-verified participation and volunteer time, accepted supplies, organizer approvals, targeted announcements, event reminders, user profiles, skills/availability, contributions and relevant permissions. It **does not confirm** whether self-entered timesheets, kiosk/QR attendance, bulk hour approval, recurring time slots, waitlists, calendar downloads, custom questionnaires, volunteer CSV exports, organization-level permissions or detailed analytics are implemented. Check the actual repository before touching any of these: **unclear is not synonymous with absent**.

### Competitive parity priority board

Legend: **E** = existing capability explicitly reported in the overview; **E→** = build on existing capability; **?** = unverified in the overview; **N** = a distinct proposed addition. **P0** = minimum for useful pilot; **P1** = next practical utility layer; **P2** = after product is stable. Relative size **XS** = a small UI/export change, **S** = a few screens/endpoints on existing primitives, **M** = state model + permissions + tests; these are *not calendar promises* and depend on the real codebase.

| Capability users expect | LocalHands evidence / gap | Priority / size | Minimal implementation, without inventing a second workflow |
|---|---|---|---|
| **Verified volunteer hours** | **E**: hosts confirm volunteer time | P0 / XS validation | Expose current verified minutes in a clear `My Hours` table; keep existing verified record canonical |
| **Self-report off-platform service** | **?** | P0 / S | `Add Hours` form → pending claim → organization verifies, declines or requests correction; never score unverified claims |
| **Host quick-add/adjust hours** | **E→**: confirmation exists; edits unclear | P0 / S | Admin input for actual duration with reason on adjustment; preserve immutable audit history |
| **Bulk attendance and hour confirmation** | **?** | P0 / S | Roster with `Present`, `No-show`, `Excused`, select rows, approve checked hours in one action |
| **Simple check-in / check-out** | **?** | P1 / S–M | Authenticated event QR or organizer kiosk + fallback roster; check-in alone is not verified hours |
| **Volunteer transcript / CSV / print** | **E→**: contribution history exists | P0 / XS–S | `My Hours` export with host, event, role, date, minutes, verification state; printable page |
| **Organizer hours and attendance CSV** | **?** | P0 / XS–S | Export filtered current roster and only authorized data; summary by date/event/role |
| **Event/shift-specific rosters** | **E→**: hosting and approvals | P0 / XS–S | Search, role/status filters, contact instructions, signup state and attendance status in one table |
| **Explicit shifts with capacities** | **E→**: dated events and roles exist; multi-slot unclear | P1 / M | Role + start/end + capacity + cutoff; prevent oversubscription transactionally |
| **Recurring weekly/monthly shifts** | **?** | P1 / M | Generate a bounded horizon of occurrences from a template, with per-occurrence cancellation |
| **Waitlist for full shifts** | **?** | P1 / S–M | FIFO waitlist, eligible offer with expiry, release to next applicant; no auto-commit |
| **Volunteer calendar and `.ics`** | **?** | P0 / XS | `My Schedule`, upcoming registrations, add-to-calendar download with stable UID/time zone |
| **Cancel or withdraw without contacting host** | **E→**: declines/withdrawals and rescue exist | P0 / XS | Clear cancel CTA and policy; tell host and open replacement suggestions where eligible |
| **Shift reminders and preparation** | **E**: reminders/announcements | P0 / XS validation | Verify correct local time, approval status, opt-in, delivery/retry and restricted venue information |
| **Saved/followed organizations** | **?** | P1 / S | Follow verified organizations, show upcoming opportunities and send bounded opt-in updates |
| **Organizer volunteer directory / CRM lite** | **E→**: user profiles and participants exist | P1 / S | Org-scoped people view: past participation, declared skills, approval stage, notes and contact preferences |
| **Bulk messaging / segmented outreach** | **E**: hosts target roles/groups | P0 / XS validation | Add recipient preview, delivery status, quiet hours and safe retries; don't recreate messaging |
| **Reusable event/shift templates** | **E→**: role/task templates exist | P1 / S | Duplicate event or save configuration without copying private participant data |
| **Custom application questions** | **?** | P1 / S–M | Small schema for text/checkbox/select questions attached to a role; restrict response visibility |
| **Basic document/waiver acknowledgment** | **?** | P2 / M + legal review | Record which approved document version was shown/acknowledged; **do not** pretend that checkbox equals legal sufficiency |
| **Org admin and coordinator permissions** | **?** | P0 / M security gate | Owner/coordinator/check-in-helper role scopes; least privilege across events and volunteer records |
| **Event and volunteer reporting** | **?** | P0 / S | 4 starter cards: signed up, confirmed, actually attended, verified hours; CSV by event/date |
| **Post-event feedback and thank you** | **?** | P1 / XS–S | One short feedback prompt plus automatic opt-in thank-you after verification |
| **Private host notes and flags** | **?** | P2 / M safety gate | Organization-limited notes with retention/access rules; do not create searchable sensitive profiles |
| **Volunteer group / school-club view** | **E→**: friends exist; org/group scoping unclear | P1 / S–M | Invite code or managed group, roster and group-only aggregate hours; guardian/supervisor rules for youth |
| **Opportunity share links and embeds** | **E→**: can share opportunities with friends | P0 / XS | Public URL, copy link, small embed card/QR; exact action requires authenticated acceptance |
| **Responsive empty states and help center** | **?** | P0 / XS | Clean `No hours yet`, `No upcoming shifts`, `No volunteers yet`, `How verification works` copy |
| **CSV import of prior hours/volunteers** | **?** | P2 / M | Dry-run preview, org authorization, deduplication, provenance `imported_unverified` until validated |

**Minimum parity bundle for Sparkathon:** deliver or verify **(1)** `My Hours + print/CSV`, **(2)** pending self-logged hours + host approval **if existing verification can be extended cleanly**, **(3)** a fast host roster + bulk attendance confirmation, **(4)** `My Schedule` + `.ics`, **(5)** one event report/export and **(6)** proper cancellation and reminder handling. QR attendance and recurring shifts are excellent demos, but **not at the expense of deploying the real site, securing its data, or presenting Mission Control**. See §17 for the concrete delivery recipe, data contracts and acceptance tests.

## 4. The unfair advantage to build: a local dependency graph

A mission is not simply an event listing. It is a **goal supported by a typed graph of requirements**:

- **Goal:** 'Pack and deliver 40 school-supply kits before Saturday.'
- **Requirements:** 40 bags, 40 notebook sets, 40 pencil sets, two assembly volunteers, one coordinator, a driver, and optionally a borrowed vehicle/projector/table.
- **Constraints:** deadline; role eligibility; school/age supervision requirements; item quantity/quality; overlapping volunteer commitments; organization verification; pickup/drop-off windows; travel suitability; and consent.
- **Edges:** goods received before assembly; assembly before pickup; driver accepts before handoff; receiving organization confirms before claim of completed delivery.
- **Live states:** unknown, requested, promised, reserved, accepted, scheduled, in progress, completed, canceled, disputed.
- **Output:** shortfall report, critical path, optional feasible suggestions, assignment invitation, fallback plan, and audited completion record.

This graph uses primitives LocalHands already has (task DAG, matching, pantry quantities, transport handoffs, equipment windows). The genuinely valuable addition is a **unified campaign read model / readiness dashboard** linking these existing systems, not a second solver rewrite.

### Mission Control dashboard: proposed design

**Header:** Mission objective, host identity and review state, place at appropriate granularity, remaining time, and `3 blockers` / `2 at risk` rather than a vague percent-complete badge.

**Three high-signal panels:**

1. **Needs now:** `12 / 40 notebooks accepted`, `1 / 2 helpers committed`, `driver: unfilled`, `projector: reserved`, with exact item freshness and provenance.
2. **Next best action:** `Ask a driver`, `accept pledged notebooks`, `send shift-replacement invitations`, `split task into two 30-minute microtasks`; every action opens the existing workflow.
3. **Proof of impact:** time verified, materials received, people who actually attended, kits completed, handoffs and outcomes, each with verifiers and timestamps.

**Readiness calculation:** show two dimensions, not one deceptive score: (a) **coverage** = weighted coverage of requirements; (b) **confidence** = confirmed/accepted evidence and timing feasibility. A progress bar must never count unaccepted pledges as delivered inventory. Include a plain-language explanation of why a mission is blocked.

### The network effect you actually want

Each completed mission can generate: (1) more trusted host needs; (2) verified volunteers with role/skill histories; (3) reusable equipment availability; (4) relationships between people who successfully worked together; (5) better local logistics; and (6) proof for schools and donors. These improve future matching, independent of pure social-feed scale. **Verification and repeat utility**, not post impressions, should be the moat.

---

## 5. Selecting ideas: explicit screening process

This document enumerates **270 individually stated candidate additions/experiments** in §13. Every candidate is a *proposal*, not claimed implementation. The inventory marks each idea with one initial disposition:

- **NOW** — high-impact, buildable as an extension before Sparkathon, or essential for launch.
- **NEXT** — strong post-submission pilot candidate; worth detailed discovery or small tests.
- **LATER** — interesting but dependent on verified demand, partnerships or mature infrastructure.
- **CUT** — weak differentiation or disproportionate complexity, legal, safety, operations or trust cost for an early-stage project. A cut is not an assertion that the concept can never work.

### Decision framework

Score *shortlisted* concepts, not every rough brainstorm, on 1–5 ordinal scales:

1. **Pain / urgency (30%)**: Would a real user choose LocalHands over an existing group chat to accomplish this?
2. **Differentiation and compounding advantage (25%)**: Does it reuse the mission graph and become better with verified local participation?
3. **Demonstrability / clarity (15%)**: Can a stranger understand and complete the value in under two minutes?
4. **Build leverage (15%)**: Can it reuse existing LocalHands components safely rather than requiring major infrastructure?
5. **Adoption / distribution (10%)**: Does it provide an easy invite/share/organization onboarding path?
6. **Operational and safety fit (5%)**: Is it appropriate for a small team hosting real people?

The scores in §6 are **strategic estimates, not measured user research or benchmark performance**. 'NOW' also requires a hard delivery gate: no new feature displaces authentication, database security, migration, email processing, moderation, or real end-to-end tests.

### Stop doing these things

- Competing with Instagram or Facebook for generic posting, likes or daily screen time.
- Rewarding unverified offers, unverifiable 'people helped', unsafe public location sharing, or gamed hours.
- Shipping fully automatic volunteer assignments without explicit host approval and volunteer acceptance.
- Shipping an AI chat assistant as a headline capability when the real workflow is unreliable.
- Expanding simultaneously into crisis response, sensitive individual care, money transfers, health, housing, child-matching or background-check claims.
- Launching iOS, Android and Windows native apps before a stable responsive web product and pilot cohort.
- Aggregating resource-directory data by scraping without permission or implying a listing is current without host confirmation.

## 6. Ranked shortlist: the 18 strongest bets

Scores are weighted judgment calls out of 100 using the framework above, rounded for prioritization. They are **not experimentally validated**; ties or close gaps should be decided by actual host interviews and engineering effort.

| Rank | Feature bundle | Status | Score /100 | User whose problem it solves | Why it wins / delivery cut |
|---:|---|---|---:|---|---|
| 1 | **Cross-resource Mission Control + blockers** | Improve | 94 | Organizer and beneficiary | Makes already-built workflows a single, demonstrable system; start as read-only projection + deep links |
| 2 | **Live need freshness + exact shortages on map** | Improve | 92 | Donor / volunteer | Answer 'what is needed today near me?' without stale offers; one-tap entry to action |
| 3 | **Mission readiness and deadline risk** | New on existing task graph | 90 | Organizer | Display why an apparently staffed event may still fail; simple deterministic algorithm first |
| 4 | **Crew Mode: invite friends and join as a group** | New | 89 | Teen volunteer, club leader | More useful social connection than a general feed; limited capacity, explicit consent |
| 5 | **Service Passport: verified hours and export** | Improve | 88 | High-schooler, counselor | Repeated reason to return; transparent host verified records and CSV/PDF later |
| 6 | **First-mission builder from an objective/template** | Improve | 87 | Small nonprofit | Moves from 'wish to help' to actionable roles/items/dependencies in minutes |
| 7 | **Gap-aware matching and capacity routing** | Improve | 87 | Multiple hosts | Extend solver to prioritize blocked outcomes, not just number of roles filled |
| 8 | **Shift Rescue shown within the readiness workflow** | Improve | 86 | Host | Dramatic real-time demo; existing functionality becomes visible, compelling and actionable |
| 9 | **Three-step host onboarding / public links** | New | 85 | Organizer | Acquisition path from existing Facebook/Discord networks, not replacement of those networks |
| 10 | **Trusted outcome cards / evidence chain** | Improve | 84 | All parties | Proves a completed deed, avoids inflating supply pledges and donated hours |
| 11 | **Volunteer microtask queue with clear deliverable** | Improve | 83 | Busy volunteer | 'I have 20 minutes' becomes useful, verifiable action; reuse Skill Missions |
| 12 | **Transport shortage + matching chain** | Improve | 83 | Food pantry / donor | Solve a real bottleneck; coordinate existing donation transport with urgency |
| 13 | **Recurring crews / adopt-a-project** | New | 81 | Neighborhood group | Retention through relationships and repeated obligations, not points alone |
| 14 | **Host follow-through SLA / stale listing nudges** | New | 80 | Volunteer | Solves the 'I applied and heard nothing' problem |
| 15 | **Qualification-aware skill missions** | Improve | 79 | Nonprofits | Good long-term differentiator if skills and safeguards genuinely matter |
| 16 | **Partner coalition: co-host one shared outcome** | New | 78 | Schools + charities | Strong compounding network feature but adds permissions complexity |
| 17 | **No-show prevention + confirmation windows** | New | 77 | Host | Useful reliability improvement; treat as complement to Shift Rescue |
| 18 | **Accessibility / multilingual invitation and browse flow** | New | 75 | Community member | Broadens true utility; prioritize core usability first, translation reviewed before publish |

**Critical path before Sparkathon:** #1, #2, #3, #4, #5 (narrow scope), #8, #9, #10, and production gates. #6/#7/#11/#12 get deeper polish if the integrated path is stable. Do not build 18 bundles in 11 days.

### Feature combinations beat isolated features

| Package | Components | Demonstrated outcome | Best use |
|---|---|---|---|
| **Mission Control** | Need graph + shortage map + task assignment + shift rescue + accepted-receipt audit | '40 kits delivered, despite missing driver' | Primary judge demo |
| **Crew Mode** | Invite friends + group join + schedule overlap + host confirmation + group service export | 'Three classmates serve together without four separate applications' | Engagement and school distribution |
| **Trusted Service Passport** | Verified minutes + host identity + role + date + dispute status + export | 'Student can prove service rather than screenshot a badge' | User retention |
| **20-minute Help** | Nearby filter + Skill Missions + clear acceptance criteria + impact proof | 'A skill-appropriate task can be completed from home in 20 minutes' | Low-friction discovery |
| **Neighborhood Repair Crew** | Community idea → project → material/permission checklist → volunteer signups → result photos | 'Residents transform suggestion into completed cleanup' | Long-term local retention |

---

## 7. Detailed product specifications for the top experiences

### A. Mission Control — highest priority

**User job:** 'I am trying to complete a specific community outcome by a date. Tell me what is missing, whether our plan will succeed, and how to fix it.'

**V1 experience (doable as a thin unification layer):**

1. The organizer chooses **Create mission** using a template (pantry delivery, supply kits, tutoring workshop, cleanup) or existing goal.
2. Form asks for a desired **measurable output** and deadline, then attaches already-existing event roles, goods requests, equipment loans, transport tasks, and dependencies.
3. A unified `mission_requirements` view reads from canonical existing tables; never duplicate inventory or confirmations.
4. Requirements display with source-specific states: `needed 20`, `offered 10`, `accepted 5`, `remaining 15`; `2 teacher slots`, `1 committed`, `1 pending`; `driver not found`.
5. Rule engine computes **blockers** and **next actions**, with deep links to the relevant original workflow; no generative AI needed.
6. Host optionally runs existing solver to propose assignments; invitations are explicitly approved by the host and accepted by volunteers.
7. Outcome closes only when the relevant required work has real acceptance/verification evidence; host can mark **partial success** or **abandoned**, with a reason.

**Hard acceptance criteria:** item requests count receipts not promises; equipment cannot be double-booked; an active invitation never equals a commitment; no broken role permissions; deadlines shown in the host's zone; overdue missions become visibly stale; tasks cannot bypass prerequisites; canceled volunteer is removed from available capacity before new proposals; real/sandbox IDs and totals never intermix.

**North-star metric:** percent of missions reaching a host-verified target outcome within the specified timeframe, with sufficient evidence. **Secondary:** median organizer time to fill a blocking requirement.

**Judge moment:** cancel the only driver in the sandbox; readiness turns red; matching proposes eligible replacement; host sends invitation; replacement accepts; readiness recovers. A simulated handoff only changes 'delivered' after recipient confirmation.

### B. Resource map 2.0 — action map, not pin map

**User job:** 'I have a box of food / an hour of time / access to a car; what is needed right now within my practical range?'

**Interface:** map and identical accessible list; two independent toggles **Giving / Volunteering**, optional **Transport / Equipment / Tasks** tabs. Marker tooltip should show `Need: 18 of 30 hygiene kits missing`, `Updated 2h ago`, `Accepting until Fri`, `Organization reviewed`, and an actual action. Detail page lists item types, acceptable alternatives, quantity remaining, pickup/drop-off instructions only at the correct permission level, volunteer requirements, and proof/status.

**Freshness:** store `last_confirmed_at`, `expires_at`, `visibility_scope`, `source`, `approval_status`. Organizer nudges at 3/7/14 days (tune by workflow), and stale items move to a separate 'needs reconfirmation' state rather than remaining urgent on the map. No automatically generated fake needs. Map marker location is a deliberate organization-approved place; never a private recipient address.

**Ranking:** order by feasibility (near enough; skill-eligible; good time fit), actual remaining shortage, deadline urgency, host responsiveness, and freshness. Urgency can never override basic safety/permission restrictions. Expose a plain explanation for recommendations.

**Novel value:** 'I can help right now' → ranked contributions based on user's available **time**, **skills**, **goods**, or **travel capacity**. This is a small set of structured forms and constraints, not an open-ended AI chat.

### C. Crew Mode — create relationships by doing something together

**User job:** 'I want to volunteer with my friends rather than attend an unfamiliar event alone.'

**V1:** shareable event invite link; form a crew of 2–5 opted-in people; show a group's common availability at coarse time blocks; host sees a group application but retains per-person eligibility and independent accept/decline; each individual gets their own verified hours; friends can choose whether to connect afterward.

**Avoid:** auto-adding friends, making co-attendance or minors' locations public, exposing who's available at home, or treating crew leader assent as consent from every participant. Make an 'I am attending with a school/club group' field that an adult/organization host can manage. For minors, do not enable direct 1:1 adult-minor messaging or unsupervised help requests by default.

**Retention loop:** after successful service, offer `Volunteer together again` on similar recurring events, not infinite notifications or content scrolling.

### D. Service Passport — proof not gamification

**V1:** one row for each approved contribution with date, role, host, verified minutes, reviewer identity/role (not unnecessary contact information), status (pending, verified, disputed, corrected), and a unique receipt/reference. Offer a printable HTML transcript and CSV initially; PDFs can follow. Schools can review a signed/shareable **expiring** verification link with minimal personal data only when the volunteer elects to share.

**Trust principles:** hosts can correct hours with history, volunteers can dispute inaccurate claims, hours cannot count twice across project and role records, and self-reported work is clearly separate from verified work. Do not imply third-party organizations or schools formally accept the record without agreement. Leaderboards should remain optional and subordinate to truthful outcomes.

### E. First mission in five minutes — organizer activation

**Prompt:** 'What outcome do you need?' Templates ask only what is needed to start: outcome, date or flexible goal, role count, supplies, venue visibility, eligibility restrictions, and who can verify completion. Default sensible examples; let host save as draft. Public posting is impossible until required fields and privacy checks pass. Build structured template decomposition first. Optional LLM suggestions can be added behind a flag, labeled suggestions, requiring human edits, and never claiming to have booked anything.

**Follow-through:** host SLA nudges for pending applicant messages, auto-expire filled needs, reopen withdrawn slots, and one-click share link to Facebook, Discord, school email, or printed QR code. These external channels are **acquisition surfaces**, not competitors to fight.

### F. Reliability engine — visible rescue for cancellations

**Existing:** Shift Rescue supports an opted-in short-notice pool, deadlines, quiet hours, rate/contact limits, host approval, and volunteer acceptance. **Improve:** put its state inside Mission Control and show exactly which mission output is jeopardized. Add gentle check-ins at T−72h/T−24h for crucial commitments (time windows configurable), with `confirmed`, `might be late`, or `withdrawn`. Only genuine withdrawals open new slots. Never auto-invite the same volunteers repeatedly or reveal sensitive declined reasons.

**Risk metric:** `critical coverage` per project requirement, `buffer` (number of mutually eligible opted-in backup people), and `time to deadline`. This is a deterministic heuristic, **not a statistically calibrated failure prediction**. Communicate as `at risk because sole driver withdrew`, not `92% chance of failure`.

### G. Transportation coordination — strong specialist niche

**Existing:** donation pledge → organization/driver approval → pickup → drop-off → recipient receipt. **Improve:** show transportation as an unresolved blocker on giving needs, let a driver opt in to time windows/capacity/vehicle type, propose eligible deliveries and simple multi-pickup bundles. Assignment must be approved by the participants; private addresses are disclosed only to an accepted/authorized participant for a specific trip; confirm goods and condition at handoff.

**Initial algorithm:** bipartite matching of donations-to-drivers with hard capacity, time, distance and authorization constraints. Later, for multiple pickups, add vehicle routing with time windows, a travel-time provider, and explicit permission. **Do not claim optimized real-world route times** from straight-line distance. Do not support paid rides, transporting children, medical equipment requiring protocols, perishable food without partner requirements, or dangerous deliveries in v1.

### H. Skills-based microtasks — qualified results, not vanity matching

**Existing:** deliverable, remote/in-person, private submission, revision, host verification, skill requirements, and capacity-aware proposals. **Improve:** task templates for spreadsheet cleanup, poster translation, event flyer design, onboarding instructions, simple website accessibility audit, data entry, 15-minute tutoring prep, and communications. Show time estimate, acceptance criteria, license/ownership terms, deadlines and review contact. A self-declared skill is not a verified credential; include optional evidence and organization approval where stakes justify it. No verification claim unless verified.

**Solver concept:** maximize task completion value under prerequisites, hour budgets, volunteer availability, skill requirements, location/remote constraints and fairness/fatigue caps. Present explanations; host approves; volunteer accepts. Avoid matching volunteers to sensitive records unless partner permissions, data handling and supervision are established.

## 8. Pilot wedges: choose where supply and demand are obtainable

**Wedge 1: high-school clubs / service-hours users — fastest growth loop.** Recruit one student club plus one trusted organization. A club lead creates a campaign, invites classmates, tracks group participation, and downloads a host-verified service record. The natural invitation graph is a distribution channel. The differentiation is not 'social media for students'; it is 'complete a real service project together and document it'. Confirm whether the receiving school accepts external verification before marketing it as official.

**Wedge 2: pantries and small nonprofits — strongest mission-graph showcase.** Recruit a reviewed local pantry that can maintain its actual shortages, accept goods and receipts, and coordinate one delivery or packing event. Make the organization owner accountable for updates. A pantry with five refreshed needs is better than a map with fifty stale scraped pins.

**Wedge 3: libraries / schools / community workshops — best safe group setting.** Skills, volunteers, equipment and public venues connect naturally; use staff oversight and public locations. Workshop readiness (teacher, room, projector, supplies, participants) vividly demonstrates the dependency engine.

**Wedge 4: resident small-help requests — valuable but safety-intensive.** Keep lower priority for live pilot; avoid unsupervised in-home service, direct vulnerable-person matching, unknown adult/minor pairings, private house-map pins, and implied background-screening guarantees. Start with public, organization-moderated projects instead.

**Why one local market:** A geo marketplace fails if needs and volunteers are geographically scattered. Launch in one bounded community with **a few real hosts and enough highly relevant opportunities**; do not optimize for broad global coverage. Expand by replicating the playbook into another neighborhood only after one locality repeatedly completes missions.

### Launch strategy with actual human relationships

1. Ask three organizers what they currently manage in spreadsheets/WhatsApp, what failed last month and what they would actually delegate to LocalHands.
2. Ask six potential volunteers about their last unsuccessful application, what blocks them from attending and whether they want to volunteer with friends.
3. Offer to **manually onboard** the first two organizations, using only their approved public descriptions and needs; do not silently scrape their websites.
4. Pilot one small public-place event with an identified responsible adult/organization and appropriate consent. Prefer low-risk activities such as supervised kit packing.
5. Run the real flow from a fresh account: find → apply → accepted → reminders → attendance verification → clear outcome; interview both sides.
6. Get permission before publicizing partner identities, photos or participant testimonials.

### Unit economics of effort

**Volunteer acquisition:** organic invitation link from a host or friend; no paid social marketing required for pilot. **Host activation:** should take under ten minutes of live assistance to publish a first useful need after moderation; target, not actual metric. **Repeat usage:** one organization should be able to run recurring drives without re-entering everything. **Support load:** founder/team must be able to review reports and correct mistaken contributions with audit history.

---

## 9. Proposed architecture (compatible with the described existing stack)

The overview reports a persistent API/database, optional Supabase PostgreSQL and Supabase Auth adapters, OR-Tools CP-SAT backend, and Resend email verification in controlled tests. The following is a **design proposal** and must be adapted after inspecting actual schema/code; table names are illustrative, not claims about existing code.

### Canonical model; do not make a second source of truth

```text
organizations ─ membership/verification ─ organization_members
      │
      └── missions ── requirement_links ── canonical existing objects
               │        ├── event_role + slot / invitation / commitment
               │        ├── supply_request + pledge + accepted_receipt
               │        ├── transport_job + driver + handoff + recipient_receipt
               │        ├── equipment_loan + reservation + return
               │        └── skill_mission + private submission + host approval
               ├── task_dependencies (existing graph or normalized edges)
               ├── mission_updates
               └── outcomes / evidence / review_history
volunteer_accounts ─ service_records ─ evidence_source
                   └ crew_memberships / crew_invites
```

**Database approach:** one canonical row per mission requirement, referencing its source object type and ID, or stable views over already-existing domain tables. An event is not 'completed' merely because its invitation was sent. Add an event log/transactional outbox for actions affecting inventory, signups and verification; keep derived readiness cached but recomputable. Never store a private home address in a map-visible record.

**Illustrative SQL migrations** (must be reviewed to match existing schema):

```sql
create table missions (
  id uuid primary key,
  organization_id uuid not null,
  title text not null,
  target_metric text,
  target_quantity numeric,
  due_at timestamptz,
  status text not null check (status in ('draft','active','at_risk','closed','cancelled')),
  created_at timestamptz not null default now()
);
create table mission_requirements (
  id uuid primary key,
  mission_id uuid not null references missions(id),
  kind text not null check (kind in ('role','goods','transport','equipment','task')),
  source_id uuid not null,
  required_quantity numeric not null check (required_quantity >= 0),
  is_critical boolean not null default true,
  unique(mission_id,kind,source_id)
);
create table contribution_evidence (
  id uuid primary key,
  mission_id uuid not null references missions(id),
  source_kind text not null,
  source_id uuid not null,
  reviewed_by uuid,
  reviewed_at timestamptz,
  status text not null check (status in ('pending','verified','rejected','disputed')),
  unique(source_kind,source_id)
);
```

**Critical caveat:** application-layer foreign keys over polymorphic `source_id` are weak. Where practical, use explicit columns (`event_role_id`, `goods_request_id`, etc.) with exactly-one check, or typed join tables and enforced foreign keys. Shown SQL is conceptual, not ready to run unchanged. Use `numeric` only for divisible goods; indivisible units should be integer. Add soft-delete and role audit policies if needed; never use a client-trusted verifier ID.

### Matching service

**Hard constraints:** volunteer opted in; confirmed eligibility and qualifications; no overlapping commitments; max workload; time and availability; safe role/location/age rules; goods compatibility and capacity; equipment reservation windows; host approval; recipient approval and driver acceptance.

**Soft objectives:** fill *critical* blockers first; improve total feasible outcome coverage; reduce unnecessary driving/downtime; avoid overusing a few volunteers; honor preferences; distribute opportunities fairly. **Lexicographic priorities** are safer than an opaque weighted sum: first feasibility, then critical coverage, then total completion, then preference and fairness.

```python
# Sketch: an extension of current OR-Tools proposals, not implementation code.
for each candidate assignment (v, role):
    x[v, role] = solver.BoolVar(...)
    forbid if ineligible, unavailable, unconsented, unsafe, or over-capacity
for each role:
    sum(x[v, role]) <= unfilled_slots[role]
for each volunteer:
    enforce time conflicts and workload budget
# Maximize critical missions saved first, then roles covered,
# then proximity/preference and balanced burden.
# Return proposals to host; never mutate commitments until both sides accept.
```

**Explainability:** Every proposed invitation gets a reason (`qualified`, `available Thursday`, `not booked elsewhere`) and every unfilled role lists why (`no opted-in driver with appropriate window`). No false 'optimal' claim when CP-SAT status is merely feasible or time-limited.

### Readiness and action rules (proposed deterministic first version)

```text
for each mission:
  evaluate each linked requirement from current canonical records
  display offered / reserved / accepted / verified as different measures
  mark blocker if critical requirement has unfilled accepted/confirmed capacity
  mark deadline risk if blocker cannot finish within remaining schedule
  derive recommended-action links from requirement kind and current role
  show partial completion separately from confirmed target outcome
```

**Boundary conditions:** race conditions on the last volunteer slot or last item; withdrawal during handoff; sender unable to edit recipient verification; equipment reservation overlap; duplicate webhook delivery; invitation expiration; time-zone/daylight-saving conversion; offline/failed email worker; deleted host; account suspension; canceled organization; review/dispute after a transcript is shared.

### Security / user privacy / safeguarding gates

- **Supabase Auth + Row Level Security:** if used for production, enforce RLS on all client-accessible tables and storage, plus server-side authorization for every privileged API. The Supabase service/secret key bypasses RLS and must never be exposed in browser bundles; audit public query filters. Test for horizontal privilege escalation between unrelated organizations.
- **Private locations:** public map only organization-approved facilities or coarse areas. Reveal private pickup/meeting addresses only after an authorized, accepted arrangement; avoid storing unnecessary location history.
- **Minors:** for an initial youth-facing pilot, prefer organization-moderated public group events and default-private profiles. Restrict unsolicited messaging, contacts and in-home assignments; add reporting/blocking and escalation. Verify local legal/policy requirements and organizer safeguarding procedures before enabling more sensitive flows.
- **COPPA:** US services collecting children's information under 13 can trigger parental-consent requirements. An age gate is not a magic compliance shield; do not onboard under-13 accounts without a reviewed compliant process. Other teen privacy rules may apply by location; seek proper advice if opening broadly.
- **Organization verification:** reviewed ≠ background checked ≠ government endorsed; label what was actually verified and by whom. Provide a path to revoke verified status.
- **Abuse controls:** rate-limit invites, messages, password resets, uploads and aid requests; moderation queue; block/report; audit logs; anti-impersonation controls; verified redirect and unsubscribe links; attachment safety.
- **Data governance:** privacy policy, terms, deletion/export pathways, retention schedules, minimal PII, scoped logs, encrypted transport, signed URLs, access reviews and backup restore testing.
- **Accessibility:** keyboard-accessible map alternative, labeled icons, contrast, visible focus, reduced motion and screen-reader flows; target WCAG 2.2 AA where feasible, explicitly test rather than claim compliance.
- **Resource data licensing:** do not scrape 211 or other organization directories without rights; use authorized APIs/partnerships, and maintain publication provenance and freshness. An organization can self-publish its needs.

### Production/operations checklist

**Must pass before inviting real users:**

- [ ] Production deployment uses independent environment variables, DB migrations, auth callback and email provider keys; no sandbox credentials leak.
- [ ] Fresh account can verify email, sign in/out, reset password and delete or request deletion.
- [ ] Role-based access + RLS/adversarial tests verify one user cannot read another organization's private data or pickup details.
- [ ] Real sign-up, host approval, invitation, withdrawal, announcement, check-in and outcome survive restarts and concurrent requests.
- [ ] Cron/queue worker and email reminders run with retries, idempotency and observability; opt-outs and quiet hours respected.
- [ ] Public map discloses only intentionally published locations, and list view works without map rendering.
- [ ] Sandbox uses truly separate records/permissions and cannot alter live metrics.
- [ ] Moderation/reporting, blocked users, organization review and emergency disable switches tested.
- [ ] Error reporting does not log sensitive content; backups and rollback rehearsed.
- [ ] Mobile widths, slow networks, keyboard navigation, empty states and stale data verified.
- [ ] Source-code/asset license inventory, AI-use disclosure, pre-existing-work disclosure, project URL and demo video prepared.

**Service-level targets for the pilot (targets, not achieved):** 99%+ successful main-path API calls under normal pilot load, p95 critical-page load under 3 seconds on a reasonable mobile connection, zero confirmed unauthorized disclosures, 100% production migration success, and an explicit host review of all public beneficiary needs. Measure rather than claim.

## 10. Funnel results and interpretation

Generated and screened **270 distinct feature experiments across 18 product areas**. This is a documented idea inventory, *not* 270 prototype implementations or 270 user-tested hypotheses.

| Disposition | Count | Meaning |
|---|---:|---|
| **NOW** | 31 | High-priority candidates including technical readiness items; **not all promised for this sprint** |
| **NEXT** | 92 | Strong hypotheses needing scoped delivery or partner feedback |
| **LATER** | 93 | Valid, but dependency-heavy, partnership-heavy or unproven |
| **CUT** | 54 | Inappropriate differentiation, safety, feasibility or scope |
| **TOTAL** | **270** | All individually enumerated in §13 |

**Second-stage gate:** Treat the 18 ranked bundles in §6 as finalists, then select only one main narrative and two supporting loops for the judged release. Safety and deployment work are mandatory regardless of label. Portfolio breadth is useful later, but immediate success is whether users can repeatedly *finish* projects.

**How to reevaluate a NEXT idea:** (a) hear the problem unprompted from at least two real organizers/volunteers, (b) demonstrate a task with a single clickable prototype or existing route, (c) identify whose responsibility it is to keep data current, (d) estimate opportunity cost to reliability, and (e) validate a meaningful improvement in outcome completion or coordinator time. Don't add features merely because they are technically clever.

---

## 11. Delivery roadmap: Nov 18 → submission and post-contest

### Days 0–2 (Nov 18–20): stabilize the real product first

**Parallel parity lane (strictly time-boxed):** audit existing time logging, organizer roster, attendance and exports using §17. Prioritize a verified `My Hours` view and printable/CSV transcript; reuse existing host-confirmed minutes. Do not create a second time ledger.


**P0** deploy the current release to a staging environment with production-like credentials; apply outstanding Supabase migrations in correct order to a fresh database; run auth adapter and Resend from external accounts; verify scheduled workers and idempotent retry; audit access boundaries. Re-run current test suite and write the results with date/build SHA. **Do not claim an external deployment is complete based on local 87 tests.** Resolve critical errors before visual polish.

**P1** introduce the `Mission Control` page to link one existing campaign's roles, supply shortages, equipment needs and transport status. Start read-only; supply one actionable link for each type of gap. Keep all underlying stores canonical.

**P1** design sandbox scenario: a workshop or pantry kit drive with a teacher/packing volunteer, needed supplies and a delivery dependency, all fictional and visibly labeled.

### Days 3–5 (Nov 21–23): make the story amazing

**Parity lane if foundations pass:** add one-tap host roster attendance/verification and an event report; connect proof to Mission Control. Keep recurring shifts/QR optional.


**P1** add blocker badges and deterministic readiness reasons, not ML probabilities. Test supply status differences, double-booking, withdrawal and dispute. Connect existing Shift Rescue to mission blocker state. Improve map previews so a judge sees the exact shortage, freshness and CTA immediately.

**P2 if stable** add Crew Mode as a share link + simple group application—not a full social network. Keep individual volunteer consent, host approvals and privacy by default.

**Demo check:** can a fresh visitor see `blocked: no driver`, trigger appropriate sandbox behavior, review replacement, accept with volunteer persona, and see `ready` without reloading dozens of disconnected screens? If not, cut ancillary work.

### Days 6–8 (Nov 24–26): pilot, impact, and polish

**One optional competitor-parity enhancement:** pending self-logged hours with approved status and audit, `.ics` calendar download, or QR attendance—choose by verified user need and remaining risk, rather than building all three.


Invite 1–2 appropriate partner contacts for **guided feedback** if they consent; test publishing one safe organization-approved need or a small supervised event. Avoid collecting unnecessary sensitive information. Implement a simple Service Passport view using existing verified records and a printable/exportable transcript if permissions and correctness are stable. Fix mobile flow, accessibility, first-time copy, empty states, and email latency/errors.

**Treat Thanksgiving/weekend availability as a constraint** if US-based collaborators or partner organizations are unavailable; keep asynchronous consent-based outreach rather than depending on a new in-person pilot.

### Days 9–11 (Nov 27–29): no feature creep

- Freeze schema changes other than high-severity defects.
- Test sandbox + live account isolation, a fresh organizer and a fresh volunteer on desktop/mobile, handoff states, and privacy permissions.
- Record a 90–120-second narrated demo using sample data *clearly labeled*; show live link with no credentials required for the sandbox.
- Create submission summary: problem, real user, why ordinary chat/group tools fail, novel coordinating engine, what was built **during** event, what was pre-existing, AI tool usage, technical lessons, limitations and next step.
- Finish before the earlier posted competition deadline. Screenshot the submitted timestamp and saved confirmation.

### Post-submission months 1–2: product/market fit tests

**Month 1:** two partner nonprofits and one student club; 3–5 live missions; crew join and verified service passport; organization response nudges; actual metrics. Partner count/mission numbers are **targets**, not current traction.

**Month 2:** measure organizer time saved, first response, eligible signups, attendance, repeat volunteering, resolution of shortages, and discrepancy/dispute rate. Only then invest in scheduling expansion, safe microtask qualification, delivery routing, embeds, and partnerships.

### Post-submission months 3–6: niche depth, not generic social media

Pick the best retention/utility loop: verified school service-hours workflow, pantry campaign operations, or recurring public-site stewardship. Improve full operational coverage; integrate authorized external datasets only with licenses. Expand to adjacent localities through partner organizations. Native mobile clients can wait until repeat web use is established.

### Work allocation for a four-person team (adapt to actual team size)

| Lead | Primary responsibility | Deliverable |
|---|---|---|
| Backend/data | Migrations, auth/RLS, canonical campaign read model, readiness evaluator | Secure real-user path and tests |
| UX/frontend | Mission Control, map tooltip, mobile/empty state, Crew Mode narrow slice | Five-click comprehensible core journey |
| Coordination/algorithm | OR-Tools integration, cancellation, test fixtures, actionable explanations | Demonstrable rescue with verified constraints |
| Validation/communication | Pilot outreach, test scenarios, deployment checklist, demo and AI/pre-existing disclosures | Evidence and judges' storyline |

A single developer can do the same sequentially; do not plan parallel work that depends on missing engineers.

---

## 12. Acquisition, measurement, and genuine competitive advantages

### The organic acquisition funnel

`Existing student club or nonprofit` → `share mission need link in familiar channel` → `visitor sees real shortage immediately without login` → `creates account only when committing` → `receives precise instructions and timely confirmation` → `volunteers with a crew` → `receives host-verified record` → `returns for recurring work / brings a friend`.

**Why this is defendable:** Facebook/Discord remain the distribution and discussion layer. LocalHands provides structured eligibility, commitment state, quantified shortages, task/transport dependencies, verification and recovery, which chats are poor at preserving consistently.

### First 12 experiments, in order of value

1. Compare landing page messaging: 'Volunteer near you' vs 'See what your community actually needs today'. Measure click to appropriate action.
2. Ask 3 hosts whether one action dashboard is more useful than their existing spreadsheet + chats; log specific tasks removed.
3. Test whether fresh need quantities improve pledge usefulness versus vague 'food donations wanted'.
4. Test mission blockers: host must correctly name top 2 blocking requirements without assistance.
5. Test whether a 3-person crew invitation raises participation versus standard single-person signup; tiny samples are directional, not causal proof.
6. Test applicant follow-through via reminder email and median host response time.
7. Time the 'withdrawal → eligible invitation → acceptance' sequence and count manual messages avoided.
8. Test whether users understand offered vs received vs completed without explanation.
9. Compare view of verified hours transcript with badge-only profile; ask if schools/teachers find the record useful (not automatically valid).
10. Check mobile map/list equivalence with keyboard and screen reader.
11. Pilot one public-setting school-supply packing mission with appropriate oversight and actual counts, if feasible.
12. Survey volunteer connection: 'Would you volunteer with these people again?' and retain only consented, minimally invasive response data.

### North-star metrics (definitions matter)

| Metric | Definition | Early pilot target / caution |
|---|---|---|
| **Verified missions completed** | Missions where host-confirmed measurable target is fulfilled by evidence, within date range | Focus on count and auditability; never use demo records |
| **Mission fulfillment rate** | Verified fully completed / missions started in cohort, with cancellation and partial status exposed | Avoid cherry-picking only completed missions |
| **Time to unblock** | Median from an actionable shortage flag to accepted eligible coverage | Compare to host's prior workflow if recorded |
| **Fresh need coverage** | Public active needs confirmed by owner within service-specific freshness threshold / all active needs | Primary map trust metric |
| **Application response time** | Median elapsed time to host decision | Core volunteer experience; measure by host |
| **Volunteer show-up rate** | Verified attendance / confirmed accepted eligible volunteers at start, separating cancellations | Interpret cautiously in very small cohorts |
| **Second-service rate** | New volunteer who completes a second **verified** action in 60 days / newly active volunteer cohort | Not a short-contest metric |
| **Real-world connections** | Opt-in count of volunteers who served together and voluntarily reconnect, plus qualitative feedback | Never automatically expose social graphs |
| **Safety incidents / unauthorized access** | Confirmed reports, disputes, access failures and resolution time | Zero tolerance for severe privacy breaches; report honestly |

### Growth principles

- Win a **community cluster**, not a nationwide empty marketplace.
- Acquire organizers first so volunteers don't see a barren feed.
- Show exactly which needs are fresh and actionable; hide stale listings by default.
- Build one low-effort host publishing workflow and one fast volunteer commitment workflow.
- Prefer recurring project teams to algorithmically addictive feeds.
- Capture genuine outcomes; never manufacture testimonials, volunteer data, or partner logos.

---

## 13. Complete candidate inventory (270 ideas)

**How to read:** These are brainstormed experiments, including improvements to LocalHands' already implemented features. Status labels are prioritization calls, not assertions that the feature is absent in the source code. Distinct concepts overlap intentionally where a combination creates end-to-end value; overlapping rows should be merged into one deliverable rather than built twice. 'CUT' items are documented so future development doesn't rediscover the same expensive dead ends.

### 01. Demand capture and nonprofit onboarding

1. **NOW** — Five-minute mission template turns a measurable goal into roles, supply needs and published links.
2. **NOW** — Single-click public mission link designed for existing group chats, school newsletters and QR posters.
3. **NOW** — Organization-owned freshness confirmation prevents stale needs from appearing current.
4. **NEXT** — Copy a completed campaign into a new drive with dates and quantities reset.
5. **NEXT** — Bulk-enter pantry shortages in a spreadsheet-style request editor.
6. **NEXT** — Quick review dashboard for organizations with pending public posts and correction requests.
7. **NEXT** — Import an organizer-provided event CSV, with preview and duplicate detection.
8. **LATER** — Organization website embed for live shortages and volunteer slots.
9. **LATER** — Delegated co-host approvals with granular role permissions.
10. **LATER** — Verified organization claim flow for previously invited staff.
11. **LATER** — Host-designed onboarding checklists for special-purpose opportunities.
12. **LATER** — Partner-to-partner need referrals with recipient consent.
13. **CUT** — Public directory of every business or charity regardless of its consent to participate.
14. **CUT** — AI-generated real beneficiary testimonials from fabricated stories.
15. **CUT** — Full fundraising CRM and payment processing as first-login functionality.

### 02. Volunteer discovery and matching

1. **NOW** — “I have 30 minutes” search maps spare time to suitable bite-sized missions.
2. **NOW** — Rank live needs by remaining verified gap, location, schedule and eligibility.
3. **NOW** — Plain-language reasons explain why a volunteer is or is not a fit for a role.
4. **NEXT** — Volunteer capacity calendar with separate hard commitments and tentative interest.
5. **NEXT** — No-car, accessible-venue and remote-only filters with verified organizer details.
6. **NEXT** — Save interest categories and subscribe to low-frequency local digest.
7. **NEXT** — Show unfilled critical roles without implying anyone is pre-approved.
8. **LATER** — Fairness-aware assignment objective to avoid overusing reliable volunteers.
9. **LATER** — Learning-appropriate roles for beginners with supervision required.
10. **LATER** — Transit-accessibility estimates using licensed routing data.
11. **LATER** — Volunteer availability recurring windows with granular privacy settings.
12. **LATER** — Skill-development recommendation based on verified completed tasks.
13. **CUT** — Auto-book people into shifts simply because a model predicts high likelihood.
14. **CUT** — Hidden behavioral ranking based on scraped private social data.
15. **CUT** — Infinite-scroll generic inspirational feed replacing task discovery.

### 03. Microvolunteering and short-help offers

1. **NOW** — Task cards disclose estimated minutes, deliverable, deadline and acceptance criteria.
2. **NOW** — Offer a short follow-up task after a volunteer finishes a verified mission.
3. **NEXT** — Allow hosts to split a larger deliverable into independently reviewable work units.
4. **NEXT** — Microtask templates for flyer proofreading, captioning, spreadsheet cleanup and translations.
5. **NEXT** — Remote-first volunteer onboarding requiring no unneeded location disclosure.
6. **NEXT** — One-click claim of low-risk task with host approval for protected materials.
7. **NEXT** — Time-limited microtask expiration and automatic return to an unclaimed state.
8. **LATER** — Peer quality review for low-risk non-sensitive deliverables.
9. **LATER** — Sequential task chaining from researcher to designer to reviewer.
10. **LATER** — Accessibility-specific microtasks that require demonstrated relevant skill.
11. **LATER** — Offline-first volunteer instructions for places with weak mobile connectivity.
12. **LATER** — Shared office-hour session for multiple small nonprofit assistance requests.
13. **CUT** — Unsupervised anonymous 'help me right now at home' matching.
14. **CUT** — Auto-approving AI-produced professional advice as verified volunteer work.
15. **CUT** — Paying microtask bounties in cryptocurrency at launch.

### 04. Mutual aid and resident requests

1. **NEXT** — Structured public-location small help requests with required boundaries and consent.
2. **NEXT** — Neighbor offer and request board with verified closure and optional gratitude.
3. **NEXT** — Specific pickup/delivery requests attached to a reviewed organization rather than individuals.
4. **NEXT** — Borrow-a-tool request with a public-meeting handoff or organization host.
5. **NEXT** — Community improvement idea converts to a managed and reviewable mission.
6. **LATER** — Accessible grocery pickup service only under vetted partner protocol.
7. **LATER** — Assistive technology setup help with documented supervision and liability boundaries.
8. **LATER** — Recurring curbside trash-bin help managed by a neighborhood group.
9. **LATER** — Public-space snow or storm debris cleanup request with permission and safety guidance.
10. **LATER** — Community garden harvest exchange linked to an organization-controlled pickup site.
11. **LATER** — Safe fixed-site package sorting help for qualified partner organizations.
12. **LATER** — Resource referral directory for specialized services outside platform scope.
13. **CUT** — Public pins on private homes requesting help from strangers.
14. **CUT** — Unrestricted vulnerable-person direct aid and unsupervised home visits.
15. **CUT** — Emergency dispatch or crisis response substitution for local emergency services.

### 05. Mission orchestration and dependencies

1. **NOW** — Single campaign view aggregates role, materials, equipment, transport and task blockers.
2. **NOW** — Critical-path checklist names the exact next action to unblock the mission.
3. **NOW** — Separate promised, accepted, reserved, verified and finished quantities in every panel.
4. **NOW** — Deterministic readiness explanation avoids fake AI confidence percentages.
5. **NEXT** — Mission templates encode dependencies for pantry kits, workshops and cleanups.
6. **NEXT** — Alternative plans: shrink output target or split work when one resource is missing.
7. **NEXT** — Milestone checkpoints with host-owned completion evidence.
8. **NEXT** — Automatic audit trail of status changes and permissioned corrections.
9. **LATER** — Cross-mission resource allocation across a nonprofit coalition.
10. **LATER** — What-if scenario: best outcome under 3 volunteer-hours fewer.
11. **LATER** — Public impact wall showing verified completed missions without private beneficiary details.
12. **LATER** — Long-range seasonal mission planning with realistic workload budgets.
13. **CUT** — A second independent inventory ledger that can contradict real receipts.
14. **CUT** — Generative AI declaring projects completed without authorized human checks.
15. **CUT** — Complex project Gantt editor as the default onboarding experience.

### 06. Reliability, shift rescue and communications

1. **NOW** — Show a cancellation instantly as a mission-level dependency gap.
2. **NOW** — Surface existing Shift Rescue options directly in mission action cards.
3. **NOW** — Visible delivery status for organizer communications and pending invitations.
4. **NEXT** — Polite 24-hour confirmation window for critical shifts with opt-out.
5. **NEXT** — Selective substitute invitation batches with expiry and fairness caps.
6. **NEXT** — Message templates for late arrival, location change and supply substitution.
7. **NEXT** — Host response-time nudges for unanswered volunteer applications.
8. **NEXT** — Backup list of consented, eligible volunteers without confirmed obligation.
9. **LATER** — Risk forecasts calibrated to actual opt-in historical cancellation data.
10. **LATER** — Alternate start time suggestion with aggregate availability only.
11. **LATER** — Weather-related event contingencies from a reliable data source.
12. **LATER** — Volunteer multi-event conflict resolution and reassignment options.
13. **CUT** — SMS blasting every nearby phone when a person cancels.
14. **CUT** — Punitive public no-show 'shame' leaderboard.
15. **CUT** — Replacing a volunteer without fresh consent from organizer and substitute.

### 07. Food bank, pantry and material shortages

1. **NOW** — Map tooltip lists exact top shortages and last organizer confirmation.
2. **NOW** — Accepted receipts, not donors’ offers, reduce remaining stock demand.
3. **NEXT** — Allowed food substitutions with organization-controlled acceptance rules.
4. **NEXT** — Donor packing checklist with package size and acceptable-condition details.
5. **NEXT** — Expiring seasonal food-drive campaigns with remaining quantities.
6. **NEXT** — Supply-kit limiting ingredient explanation to donors.
7. **NEXT** — Join a volunteer packing shift from the same request as the grocery pledge.
8. **LATER** — Multi-pantry demand comparison before directing a surplus delivery.
9. **LATER** — Cold chain/food-safety validation through an experienced partner.
10. **LATER** — Perishable pickup scheduling with documented handling controls.
11. **LATER** — Inventory import from partner-maintained pantry system.
12. **LATER** — Automated donation reminder limited to explicitly consented pledges.
13. **CUT** — Anonymous public listings of a family’s food insecurity details.
14. **CUT** — Claims that uninspected donated food is safe or edible.
15. **CUT** — Unlicensed direct food distribution logistics with no responsible host.

### 08. Donation pickup, handoff and transport

1. **NOW** — Show an unfilled delivery driver as a blocker on the underlying donation.
2. **NOW** — One visible chain: donor pledge → approved driver → pickup → recipient confirmation.
3. **NEXT** — Match eligible drivers to capacity, availability and allowed pickup windows.
4. **NEXT** — Bundle two nearby pickups only when organizations and drivers approve.
5. **NEXT** — Fallback to organization pickup option if no consenting driver is available.
6. **NEXT** — Handoff discrepancy report for missing or damaged items.
7. **NEXT** — Trip preparation checklist with item quantities and contact roles.
8. **LATER** — Route optimization with verified travel-time matrix and pickup time windows.
9. **LATER** — Vehicle suitability and lifting-assistance requirements per delivery.
10. **LATER** — Organization-defined package weight and handling restrictions.
11. **LATER** — Reusable partner pickup locations with opening windows and constraints.
12. **LATER** — Recurring delivery rota with driver caps and no automatic obligation.
13. **CUT** — Public map displaying private donors’ home addresses.
14. **CUT** — Paid commercial courier marketplace as first use case.
15. **CUT** — Volunteer transport of children, vulnerable people or medical patients in first release.

### 09. Equipment library and resource sharing

1. **NOW** — Show mission equipment shortage or confirmed reservation in Mission Control.
2. **NEXT** — Loan availability by date with reservations blocking overlapping requests.
3. **NEXT** — Condition photo evidence and return acknowledgment with visible disputes.
4. **NEXT** — Equipment substitution suggestions subject to lender acceptance.
5. **NEXT** — Equipment bundle templates for classrooms and community events.
6. **NEXT** — Lender-defined pickup site/time and usage instructions.
7. **LATER** — Maintenance and inspection status affecting bookable availability.
8. **LATER** — Organization-to-organization transfer recommendation for idle assets.
9. **LATER** — Community makerspace tools with prerequisite certification handling.
10. **LATER** — Booking waitlist for safe, low-risk borrowed items.
11. **LATER** — Shared storage-site inventory for clubs running repeat events.
12. **LATER** — Bring your own supplies checklist linked to registered participants.
13. **CUT** — High-value rentals with payments and deposits as a launch dependency.
14. **CUT** — Sharing hazardous power tools between unverified neighbors.
15. **CUT** — Automatic liability guarantees based solely on user accounts.

### 10. Student clubs and service verification

1. **NOW** — Volunteer Service Passport lists host-verified hours, roles, dates and corrections.
2. **NOW** — Crew invite link lets classmates apply together while consenting individually.
3. **NEXT** — Club leader dashboard of group commitments, attendance and verified impact.
4. **NEXT** — Printable shareable service record with expiry and verifier provenance.
5. **NEXT** — School/community-service project template with a staff supervisor.
6. **NEXT** — Recurring club shifts with limited active commitments per student.
7. **NEXT** — Service record dispute/appeal flow with documented corrections.
8. **LATER** — School approval workflow for clubs and verified school requirements.
9. **LATER** — Project-based service-learning reflection linked to an actual outcome.
10. **LATER** — Aggregate school-club impact comparison with student privacy controls.
11. **LATER** — Formal service-hour data exchange with schools under written agreements.
12. **LATER** — Student leadership rotation between co-host roles.
13. **CUT** — Claiming all verified records automatically qualify for graduation credits.
14. **CUT** — Unrestricted adult-to-minor private mentor matching.
15. **CUT** — Competitive volunteer rankings that expose minors’ schedules and identities.

### 11. Social connection and relationships

1. **NOW** — Private group join for friends serving on the same approved mission.
2. **NEXT** — Post-event optional connection request between confirmed co-participants.
3. **NEXT** — Group availability overlap without exposing detailed personal calendars.
4. **NEXT** — Volunteer again with this crew suggestion after a verified shared project.
5. **NEXT** — Organizer-led appreciation notes attached to completed work.
6. **NEXT** — Small invitation cards formatted for group chats and stories.
7. **NEXT** — Community crew identity with public alias and private member list.
8. **LATER** — Local affinity circles anchored to recurring real-world service.
9. **LATER** — Mentorship through group-supervised skill workshops, not unmoderated 1:1.
10. **LATER** — Meet-nearby-volunteers discovery limited to opted-in adults and co-participants.
11. **LATER** — Alumni volunteer cohorts reconnecting for annual drives.
12. **LATER** — Co-host collaboration between two existing community groups.
13. **CUT** — General-purpose meme/status feed unrelated to volunteering.
14. **CUT** — Engagement-optimized social graph with viral reply bait.
15. **CUT** — Public displays of who is currently attending an unapproved private location.

### 12. Tutoring, workshops and skill exchange

1. **NEXT** — Workshop readiness checklist for room, instructor, projector and learners.
2. **NEXT** — Supervised group tutoring event with slots, subjects and learning materials.
3. **NEXT** — Volunteer teaching-assistant microtasks with lesson preparation deliverables.
4. **NEXT** — Low-risk resume or coding workshop hosted by an approved community site.
5. **NEXT** — Equipment lending linked to community workshop checklist.
6. **NEXT** — Translation or captioning task linked to a multilingual workshop.
7. **LATER** — Repeated mentor office-hours staffed by verified, supervised partners.
8. **LATER** — Curriculum-based skill workshop series with attendance history.
9. **LATER** — Career Q&A session with safe group moderation and organization hosts.
10. **LATER** — Peer-led study groups with access and school-safety policies.
11. **LATER** — Digital-literacy help desks in public libraries.
12. **LATER** — Project learning records for volunteers teaching technical skills.
13. **CUT** — Unvetted 1:1 tutoring between unknown adults and minors.
14. **CUT** — Academic assignment completion-for-credit marketplace.
15. **CUT** — Live AI safety/clinical coaching disguised as professional tutoring.

### 13. Environmental and neighborhood stewardship

1. **NEXT** — Resident community idea converts to a cleanup mission with site permission checklist.
2. **NEXT** — Recurring adopted public-area cleanup with organizer accountability.
3. **NEXT** — Tool and bag supply requests linked to cleanups.
4. **NEXT** — Before/after completion photos only with consent and exact location rules.
5. **NEXT** — Neighborhood litter pickup roles split into small approved time slots.
6. **NEXT** — Tree-planting supplies and staff-approved planting locations.
7. **LATER** — Adopt-a-trail maintenance team with municipal or park partner.
8. **LATER** — Pollinator-garden starter kit drive at community sites.
9. **LATER** — Garden harvest redistribution through registered receiving nonprofits.
10. **LATER** — Beach cleanup supply and transport campaign across multiple groups.
11. **LATER** — Waste sorting volunteer training and host verification.
12. **LATER** — Public park improvement proposals routed to relevant authorities.
13. **CUT** — Anonymous environmental enforcement reports against private individuals.
14. **CUT** — Unpermitted construction, tree cutting or invasive maintenance tasks.
15. **CUT** — Reckless waste collection of needles, chemicals or hazardous debris.

### 14. Accessibility and inclusion

1. **NOW** — List view equivalent to the map, with full keyboard access.
2. **NEXT** — Verified accessibility attributes for venue entrances, toilets and transport.
3. **NEXT** — Low-bandwidth text-only opportunity details and organizer contacts.
4. **NEXT** — Opportunity language tags with a volunteer-supplied translated summary.
5. **NEXT** — Large-text and reduced-motion flow for critical volunteering tasks.
6. **NEXT** — Time/energy requirements specified rather than vague “all welcome” claims.
7. **NEXT** — Filter roles by seated work, remote participation and lifting restrictions.
8. **LATER** — Host-reviewed multilingual SMS/email invitation templates.
9. **LATER** — Group-accessible community workshops with partner accommodation plans.
10. **LATER** — Audio instructions supported by accessible transcripts.
11. **LATER** — Assistive tech lending only with capable partner review.
12. **LATER** — Community translators pool with confidentiality training for sensitive contexts.
13. **CUT** — Automatically inventing wheelchair-accessible claims for public venues.
14. **CUT** — Exposing disability or medical diagnoses as required public profile metadata.
15. **CUT** — Replacing professional accessibility or interpretation services in high-stakes scenarios.

### 15. Impact measurement and trustworthy recognition

1. **NOW** — Proof card contrasts promised, accepted and completed outcomes.
2. **NOW** — Every volunteer-hour total links back to host-verified, correction-aware entries.
3. **NEXT** — Mission outcome review with “met”, “partially met”, and “not met” labels.
4. **NEXT** — Public impact cards redact beneficiary and private pickup information.
5. **NEXT** — Explain badge eligibility based on accepted evidence, not raw activity.
6. **NEXT** — Give host and volunteer a chance to dispute attendance or hours.
7. **NEXT** — Organizations can audit materials receipts and handoff timestamps.
8. **LATER** — Outcome trends by neighborhood using privacy-preserving aggregates.
9. **LATER** — Survey participant feelings of connection through opt-in short feedback.
10. **LATER** — Longitudinal return-rate and first-to-second-service cohorts.
11. **LATER** — Impact outcome taxonomy across different nonprofit mission types.
12. **LATER** — Organization report export for grants with defensible metrics only.
13. **CUT** — Converting volunteer hours to a made-up dollar impact without sources.
14. **CUT** — Leaderboard based on unverified self-reported kindness claims.
15. **CUT** — Leaderboard rewards that encourage unsafe extra volunteering.

### 16. Integrations, acquisition and distribution

1. **NOW** — Shareable stable campaign URL and social preview with clear volunteer call-to-action.
2. **NOW** — Printed QR event cards that land on mobile-friendly need details.
3. **NEXT** — Copy invite template for email, school club messages and messaging apps.
4. **NEXT** — Low-friction organization-provided CSV import with deduplication.
5. **NEXT** — ICS calendar export for accepted shifts.
6. **NEXT** — Embeddable remaining-needs widget for a partner website.
7. **NEXT** — Weekly digest only for opted-in users within relevant area and skill.
8. **LATER** — OAuth/SSO for schools with formal agreements and role mapping.
9. **LATER** — Open API for organization-approved public event discovery.
10. **LATER** — Volunteer listing syndication to networks with proper terms and provenance.
11. **LATER** — Partner integrations to reduce duplicate postings and contradictory inventories.
12. **LATER** — Localized landing pages for each confirmed community partner.
13. **CUT** — Scrape and repost user-generated social posts without permission.
14. **CUT** — Automated bulk unsolicited social messages for user acquisition.
15. **CUT** — Expensive native mobile apps before stable mobile web deployment.

### 17. Safety, trust and production operations

1. **NOW** — RLS/API permission tests ensure private handoffs and organization records are isolated.
2. **NOW** — Report, block, moderation and organization review controls before public rollout.
3. **NOW** — Production migration, auth, email and worker smoke tests on clean accounts.
4. **NEXT** — Limited-access partner pilot with explicit responsible organizer and feedback channel.
5. **NEXT** — Audit trail for address disclosure to confirmed approved parties.
6. **NEXT** — Reason-coded organization review and repeat-offender ban procedure.
7. **NEXT** — Volunteer/host cancellation and no-show reporting without public shaming.
8. **LATER** — Independent security review before broad regional growth.
9. **LATER** — Fine-grained multi-organization admin roles and least-privilege delegation.
10. **LATER** — Formal retention, download and deletion self-service controls.
11. **LATER** — Age-appropriate guardian or institutional consent workflow after legal review.
12. **LATER** — Liability/insurance and partner procedure checklists per service category.
13. **CUT** — Automatic proof of background checks based on social profile or AI inference.
14. **CUT** — Unmoderated anonymous location-based messaging for minors.
15. **CUT** — Public deployment without isolated sandbox and privilege regression testing.

### 18. Miscellaneous specialized niches and long-run experiments

1. **NEXT** — Community maker sprint matches skilled volunteers to a school/nonprofit repairable project.
2. **NEXT** — Shelter wishlist of vetted non-sensitive goods with actual acceptance tracking.
3. **NEXT** — Public library “technology help day” slots linked to borrowed devices.
4. **NEXT** — Neighborhood fundraiser *volunteer staffing* without processing money.
5. **NEXT** — Emergency-preparedness kit packing hosted by an approved local organization.
6. **NEXT** — Lost-coverage last-minute organizer role in a community workshop.
7. **NEXT** — Sports league concession/event helper staffing with documented adult supervision.
8. **LATER** — Community arts mural prep and supply campaign with legal site approval.
9. **LATER** — Small-business nonprofit pro-bono advisory pool with qualification vetting.
10. **LATER** — Organization coalition donation redistribution suggestions.
11. **LATER** — Pet shelter enrichment-item drive with organization rules.
12. **LATER** — Local history digitization microtasks coordinated by a museum/library.
13. **CUT** — Unlicensed medical care, diagnosis or dispensing coordination.
14. **CUT** — Real-time disaster rescue dispatch or evacuation coordination as a generic social feature.
15. **CUT** — Unregulated money lending, crowdfunding custody or peer-to-peer cash transfer.

---

## 14. Detailed acceptance tests for the judge showcase

**Mission 1: school supplies (fictional sandbox fixture)**

**Given** a reviewed sandbox organization wants to assemble 40 kits; it has 40 bags, 25 notebook sets accepted, 40 pencil sets pledged but only 20 accepted, two packing volunteer roles (one confirmed), one unfilled driver role and an equipment reservation that ends before the event.

**When** visitor opens the mission: it must show exact independent shortages (15 notebooks, 20 pencil sets, 1 packing volunteer, 1 driver, invalid equipment window), **not** a misleading 80%-done single score. The organizer may ask a specific suitable volunteer, request donor substitutions and change dates. A donor's offer should *not* reduce received shortage without host acceptance.

**When** a suitable driver accepts invitation, the dashboard recovers driver coverage but must *not* show delivery complete. **When** a packing volunteer cancels, the existing Shift Rescue shows eligible replacement candidates, with quiet hours and invitation caps. **When** a recipient confirms receipt and an authorized host records 40 completed kits, the verified outcome card can show target met.

**Failure cases:** item offer withdrawn before acceptance; duplicate webhook/receipt; two donors pledge final missing item concurrently; driver reports pickup but not drop-off; user lacks permission to view address; unresolved equipment dispute; event already ended; invitation expires before acceptance.

**Security checks:** account A cannot fetch B's private pickup address by changing a URL parameter; an unauthenticated visitor cannot post a completion; another organization cannot confirm a receipt; sandbox actions never modify live inventory; underage accounts do not have unsafe default contact flows.

**Usability checks:** first-time judge navigates to demo in two clicks; can read every critical map finding in list mode; mobile user sees one obvious next action; written tutorial remains optional; web preview works without OAuth; tasks have clear success/error feedback and no silent failures.

**Pilot check:** a truly external organizer account can create an actual approved public-site event, a volunteer can sign up, an authorized host can verify attendance, and the resulting record survives a new session. Do not infer this from local simulation alone.

## 15. Demo outline: 110 seconds, tightly aligned to criteria

| Elapsed | Screen | Narration / proof |
|---|---|---|
| 0–12s | Resource map with one concrete shortage | 'Group chats spread requests; they don't tell us what remains needed or who owns the next step.' |
| 12–28s | Mission Control | 'A local organization needs 40 kits, volunteers and a driver. The app shows blockers, not vague engagement numbers.' |
| 28–48s | Capacity-aware matching proposal | 'Eligible, opted-in volunteers can be proposed while time commitments and skills are checked. The host reviews; each person accepts.' |
| 48–70s | Simulated cancellation → Shift Rescue | 'When the only driver withdraws, the mission becomes blocked. Approved replacement invitations restore coverage without overwriting other commitments.' |
| 70–90s | Goods accepted / recipient confirms | 'Donation offers are not counted as delivered. A verified handoff is the milestone.' |
| 90–102s | Crew Mode and Service Passport | 'Friends can serve together, and everyone gets a trustworthy record—not just likes.' |
| 102–110s | Real URL, sandbox flag, limitations | 'This is a working web app with isolated demonstration data. Here is what we built during Sparkathon, what predated it, and what still needs a real pilot.' |

**Presenter notes:** Explain CP-SAT in 10 seconds as constrained assignment that honors capacity/eligibility. Show that **feasible** is not always certified optimal. Avoid overstating that AI made decisions: your current live AI task decomposition is described as planned, while existing rule/solver proposals are current. The judges reward transparency and understanding.

## 16. Strategic 30/60/90-day decisions

**At 30 days**, if organizers cannot reliably publish fresh needs and verify one mission, stop developing features and repair reliability/onboarding. If volunteering with a crew produces signups but no actual completion, improve scheduling and host communications rather than social engagement mechanics.

**At 60 days**, decide based on operational evidence: schools/service clubs (transcript retention), pantry campaigns (cross-resource utility), or workshop organizers (skill/equipment orchestration). Each has a different onboarding and safeguarding burden. Choose one primary user acquisition loop.

**At 90 days**, if the team can demonstrate repeat verified outcomes with minimal organizer support, add richer optimization and external integrations; otherwise, reduce product scope. This is a go/no-go rule, not a projected success claim.

### Ten questions to ask before shipping any new niche

1. Who is unable to accomplish a specific real-world task today?
2. What do they use now, and why does it fail?
3. Does this require coordination **across** multiple people/assets/times, or is a chat enough?
4. What makes this action meaningfully different from the platform's existing workflows?
5. Can it produce a measurable, ethically verifiable outcome?
6. Can the correct actor authorize, consent to and revoke each step?
7. Who keeps the listing current? What happens when nobody does?
8. Does the feature generate a natural repeat or invitation loop without addiction design?
9. What sensitive information must never be public, particularly for minors?
10. Can the feature be piloted safely with one partner and rolled back independently?

### Final product narrative

> 'LocalHands helps people turn a local need into a real result. People can discover exactly what's missing, join with friends, lend skills and supplies, coordinate transport, recover from cancellations and receive verified credit for what they actually accomplished. Existing social platforms help people talk about helping. LocalHands helps them get the job done.'

---

## 17. Fast competitor-parity implementation pack — direct development specifications

This pack is intentionally separate from the **270 strategic niche ideas** in §13. Those ideas evaluate where LocalHands could expand. The features below are **baseline completion and product polish**, chosen because their usefulness is already demonstrated by established platforms. Some may already exist in the repository. Perform a short code audit first and implement only what is missing. Nothing in this section is claimed to be deployed or tested yet.

### 17.1 A 60-minute audit before writing features

Locate the existing tables, API handlers and UI screens for **events/goals**, **roles**, **participation/approvals**, **verified volunteer time**, **contribution/Community Points calculation**, **messages/reminders**, **organization review**, and **authorization**. In a tracking issue, tag every row in the §3A parity board as `WORKING`, `PARTIAL`, `NOT BUILT`, or `BLOCKED`; attach a code path and one manual test for `WORKING`. A screenshot or matching function name is not proof of complete behavior.

Enforce these invariants before development:

1. **One canonical verified-time ledger.** Display and export existing verified time; do not create a second parallel 'approved hours' total. Add claims/attendance as *sources* that feed the existing verification flow if possible.
2. **One membership/commitment record per volunteer and shift** with explicit eligibility/approval state. A person moving from waitlist → invited → confirmed must not occupy multiple slots.
3. **Only validated, verified minutes award Community Points/badges**, and a rejected, disputed, duplicate or provisional record contributes zero until resolved.
4. **Server-side authorization** determines who can view, verify, correct, export or bulk-message an organization's records; UI visibility alone is insufficient.
5. **Audit every verified record change**, and never silently erase the previous duration, verifier or reason.
6. **Youth/privacy safe defaults**: school information, contacts, check-in times, precise locations, verification documents and group membership are not public by default. Avoid adult–minor direct-contact shortcuts.
7. **Sandbox isolation**: sample records never affect real leaderboards, production emails, verified totals or organization analytics.

**Minimal release approach:** ship small, independently tested slices in this order: display existing hours → print/CSV → organizer roster/bulk update → pending hour claims → calendar → QR (optional) → recurrence/waitlist (later). This avoids building a large administrator suite before users can complete one real mission.

### 17.2 Hours logging and verification: five input methods, one consistent outcome

**Why users expect it:** POINT documents automatic time credit after check-in and admin added/approved hours; Golden documents kiosk attendance and organizer confirmation; Better Impact describes volunteer self-logging, timeclocks and automatic hours; GivePulse supports impact logs, timesheets and verification. Sources: [POINT time tracking](https://pointapp.org/nonprofit-features/volunteer-time-tracking/), [Golden attendance](https://support.goldenvolunteer.com/knowledge_base/how-can-i-track-hours-and-take-attendance), [Better Impact hours guide](https://support.betterimpact.com/en/articles/18325596-comprehensive-guide-to-hours), [GivePulse timesheets](https://support.givepulse.com/hc/en-us/articles/41280866580371-Deep-Dive-on-Impacts-and-Timesheets-User-Volunteer-Guide).

| Capture path | Volunteer flow | Host flow | Final authority | Launch order |
|---|---|---|---|---|
| Existing event confirmation | Join/participate in a listed event | Mark attended and verify *actual* minutes | Authorized host | **Already reported; verify UX first** |
| Manual service-hour claim | `My Hours → Add Hours` → date, host, work, start/end or minutes, optional note | `Pending Hours` queue: approve / adjust / reject / request correction | Authorized organization host | **First new workflow** |
| Organizer quick-add | Volunteer can later view the claimed entry | Roster → `Add/Adjust Hours`, select volunteer and reason | Authorized host | **First new workflow** |
| QR or kiosk attendance | At event, open authenticated QR page or check in at host's staffed station; later check out | See arrival/departure, resolve missed checkouts and approve | Authorized host | **Next**; attendance ≠ automatic verification |
| External imported hours | Volunteer requests import or org uploads controlled CSV | Preview, map host/source, review duplicate/validation status | Authorized host verifying imported source | **Later**, due to identity/deduplication risk |

**Volunteer screen:** `/me/hours` (adapt to router): summary of `Verified: 18h 30m`, `Pending: 2h`, `Rejected/Needs changes: 1`; filter by month, organization, role and verification status; `Add Hours`, `Download CSV`, `Print Service Record`. Show pending time separately from public impact. A pending claim can be revised or withdrawn until the host decides; then use a correction/dispute workflow.

**Organizer screen:** `/org/:id/hours` (adapt to routes): rows grouped by `Pending / Needs review / Verified / Rejected`; columns name, event or independent activity, date, submitted duration, check-in evidence, status; select rows → approve, request correction or decline. Verification should show the exact amount and organization under which it is being credited. **Bulk action** must report partial failures without approving the rest twice.

**Minimal data contract** (adapt names to existing tables; the following is a design, **not a drop-in migration**):

```text
service_time_claims
  id UUID; organization_id; volunteer_id; opportunity_id nullable;
  shift_occurrence_id nullable; date_of_service (date);
  started_at_utc nullable; ended_at_utc nullable; claimed_minutes integer;
  description (short); source enum(event, volunteer_self, organizer, qr, import);
  state enum(draft, submitted, needs_changes, approved, rejected, withdrawn, disputed);
  submitted_by; reviewed_by nullable; reviewed_at nullable;
  review_reason nullable; verified_contribution_id nullable;
  created_at; updated_at; client_request_key nullable

attendance_events (append-only)
  id; shift_occurrence_id or opportunity_id; volunteer_id;
  action enum(check_in, check_out, organizer_override);
  occurred_at_utc; recorded_at_utc; source; recorded_by; request_key

service_time_audit (append-only)
  id; claim_id; actor_id; old_state; new_state;
  previous_minutes; new_minutes; reason; created_at
```

**Engineering rules:** accept whole minutes (e.g. maximum 24 h per day; organizational policy may be tighter), reject negative/zero approval minutes, reject end before start, set per-entry maximums, define treatment for breaks, reject or require explanation for duplicates/overlaps, and use transactionally unique `client_request_key` or event/volunteer/source keys for retries. For events spanning midnight/DST, store UTC instants and a published event time zone, displaying the local service date. **Do not treat scheduled shift length as actual attendance.** If an org permits inferred hours, keep those provisional until a person confirms them.

**Service-hour approval transaction:** lock the claim; verify organization membership/permission, current state and claimed duration; check for duplicates against canonical existing contributions; change status; write audit entry; create or update *one* verified contribution; trigger an idempotent impact total recalculation/event; commit. Never separately increment points from both the QR event and the final approval. If approved hours are corrected, update the canonical record and recompute any score/badge progress according to existing rules.

**Minimum acceptance tests:** (a) 90-minute manual claim starts pending and contributes **zero** verified minutes; (b) an authorized host approves and only then it counts; (c) 3 repeated approval requests produce one contribution; (d) another organization's coordinator receives `403`; (e) disputed/corrected minutes update the ledger exactly once; (f) time zone and DST conversions are consistent; (g) volunteer export excludes private host notes and other people's data.

### 17.3 Attendance, check-in, QR and onsite roster

Start with **manual check-in from an organizer roster**. It is often more reliable than introducing a camera/scanner, permissions and device-state dependencies into a time-limited sprint. Provide `Present`, `Checked out`, `No show`, `Excused` on each confirmed volunteer. The host can search by name, filter to a role, and bulk mark selected attendees. A missing checkout is flagged rather than granting the full scheduled shift automatically. The check-in should be a dated attendance event, *not* the final time credit.

**Optional QR enhancement (P1):** display a QR for the active event, opening a signed-in attendance screen containing a short-lived single-use or session-bound server token. Require the user to be an eligible confirmed participant. Verify token, active window, event and volunteer server-side, throttle retries, and make re-scans idempotent. The QR must **not** embed a person's email, private event address or auth credentials. Provide `I can't scan` and staffed/manual fallback. A shared static public QR by itself must not be trusted as evidence of presence; organizer validation remains the fallback. Store the attendance trail in the existing audit model.

**Host screen** `/host/events/:id/checkin`: counts for confirmed, checked-in, checked-out, no-shows, unresolved durations; search box; batch button; `Resolve Missing Checkout` with reason; `Approve Hours` after review. **Judge demo:** check in two sandbox volunteers, correct a missed departure, approve actual 60 and 90 minutes, show the individual Service Passport updated with no duplicated scores.

### 17.4 Shift management and organizer scheduling: finish the workflow, not a second calendar product

POINT, VolunteerHub and Better Impact all offer variants of self-service shifts and coordinator scheduling; VolunteerHub also describes waitlists and group management. Sources: [VolunteerHub scheduling](https://volunteerhub.com/platform/volunteer-scheduling), [VolunteerHub plan comparison](https://volunteerhub.com/pricing), [Better Impact scheduling](https://www.betterimpact.com/how-we-help/volunteer-scheduling-software-features), [POINT platform](https://pointapp.org/).

**V1, three actions:** (1) organizer adds several time slots for an existing dated community event with required volunteer count; (2) volunteer sees capacity, signs up or requests approval for a specific slot; (3) host sees `3/4 filled`, can move an accepted volunteer only with consent, and can open Shift Rescue if the slot empties. Do not alter the semantics of undated **community goals** just to support this; tasks on goals remain flexible.

```text
shift_occurrences (if no equivalent already exists)
  id; event_id; role_id; starts_at_utc; ends_at_utc; time_zone;
  capacity; signup_opens_at; signup_closes_at; state;
  recurrence_series_id nullable

shift_registrations (if not represented by existing commitments)
  id; occurrence_id; volunteer_id; state
    (requested, approved, confirmed, waitlisted, withdrawn, canceled, no_show);
  waitlist_position nullable; accepted_at; canceled_at; source;
  unique(occurrence_id, volunteer_id) enforced across active states
```

**Concurrency rule:** when two users attempt the last slot, use a DB transaction / row-level lock or atomic `capacity_used < capacity` condition; do not trust frontend disabled buttons. Count **confirmed** or policy-reserved registrations only, not application clicks. A withdraw frees capacity exactly once. On waitlist release, invite the next *eligible* person with an expiry; they must actively accept before that slot becomes committed. Test expired offers, duplicate retries, changed qualifications and cancellations during approval.

**Recurring shifts (P1)**: `Repeat weekly on Tuesdays until [date]` is sufficient. Generate occurrences for the next 8–12 weeks in a bounded idempotent job, using the event's IANA time zone (not fixed UTC offsets), with an exception list for canceled dates. Edits to the series **must not** silently rewrite past attendance or committed sessions. Give organizers `edit this date` versus `edit future dates`; send notices when future changes affect confirmed participants.

**My Schedule (P0)**: one unified list/calendar showing upcoming confirmed shifts, pending requests, preparation instructions and cancellation links. Add **one-click `.ics`** download (`UID`, `DTSTART`, `DTEND`, `TZID` or UTC, `SUMMARY`, `DESCRIPTION` with public-safe information). Google/Apple/Outlook calendar export can begin as a file; OAuth calendar sync is not necessary for parity. Event address visibility must follow existing private-location rules.

### 17.5 Organization management, communication and onboarding

Avoid building Salesforce. Small local organizers primarily need a **clean, scoped volunteer roster and clear next actions**:

- **Organization Overview:** `Applications needing review`, `Hours awaiting verification`, `Upcoming shifts`, `At-risk roles`, `Unanswered messages`, plus a single `Create Event` CTA. Each count must deep-link to its existing handler.
- **People / Roster:** sortable volunteer name (only authorized people), role, registration state, availability/declared skills, activity history and hours within this organization. Search and filter; downloadable minimal CSV. Do not expose private profile data from other organizations.
- **Apply / Approve:** reuse current host approvals; add optional event-level questions such as `Can you lift 20 lb?` or `Are you part of this school club?` only when necessary. Questions should support a small set of controls and avoid unneeded sensitive information.
- **Communicate:** reuse existing announcements; add `Send to confirmed`, `Send to no-shows` (appropriate wording), `Send to waitlist`, `Send to selected roles`. Preview recipients and allow opt-out from nonessential messages. Keep critical event updates appropriately scoped.
- **Roles / permission:** `owner` (manage org and staff), `coordinator` (manage assigned events, rosters and hours), `check-in helper` (onsite attendance only), `volunteer` (own account and assignments). Permission checks happen in the API/RLS with organization and event scopes. `check-in helper` should **not** export addresses or approve unrelated hours.
- **Volunteer onboarding:** event-specific short instructions; required eligibility and supervision; confirmation email; preparation checklist (`what to bring`, `arrival instructions`, `contact path`) with restricted details after acceptance only. When a waiver is needed, attach a versioned document with explicit acknowledgment and guardian/legal requirements as reviewed by the organization; do not rely on a homemade generic waiver as proof of legality.
- **Groups/schools:** a group owner may coordinate a club's signups only with each volunteer's permission. Aggregate club hours should reflect individually verified entries. For students, keep nonpublic contact and attendance data restricted, and follow the relevant school/guardian rules rather than treating an invitation code as consent.

**First 3 screens for a nonprofit manager:** `Overview → Upcoming Event → Roster`; `Roster → Mark Attendance → Approve Hours`; `Reports → Filter Date Range → Export`. If these three work on mobile and desktop, LocalHands feels much more like mature management software even without a giant CRM.

### 17.6 Reports and exports: simple, trustworthy, useful

Competitors commonly provide built-in hours, event, volunteer and attendance reports; see [POINT report guide](https://support.pointapp.org/knowledge/how-to-run-reports), [Better Impact reporting](https://support.betterimpact.com/en/articles/18325604-comprehensive-guide-to-reporting) and [VolunteerHub reporting](https://volunteerhub.com/platform/reporting).

**Starter report menu (P0)**: `Hours by volunteer`, `Attendance by event/role`, `Hours over time`, `Event staffing / fill rate`, and `Supplies received / kits completed` (reuse existing campaign data). All filtered by organization and date range and by verification status. At the top show **distinct metrics**: `Registered`, `Attended`, `Verified hours`, `Actual goods received`, `Completed outputs`—do not sum promises with outcomes.

**CSV columns, minimum:** `volunteer_display_name, opportunity_title, role, service_date_local, minutes, status, organization_name, reviewed_at, record_id`. Only include email or other contact fields when authorized and explicitly selected. CSV exports must prevent spreadsheet formula injection (prefix cells beginning with `=`, `+`, `-`, `@` or tab/carriage return appropriately) and should not carry private location instructions. Provide a print-friendly `Service Passport` page and a unique verification reference on each approved record, plus a correction path. Optionally add a time-limited share token with minimal permissions; do **not** imply third-party school acceptance without a real agreement.

**Report query discipline:** verified hours come from the canonical ledger once; attendance is derived from distinct people/shift participation; a person volunteering at two different roles in one time window cannot earn duplicate clock time by accident; campaign supply metrics preserve accepted-versus-pledged semantics. Scope every query to the authenticated organization, with authorization tested at the database and API layers.

### 17.7 Tiny wins checklist: high perceived maturity, low implementation weight

These are worth shipping during a polish sprint *after* core hosting and security work. Each should reuse existing pages rather than introducing new global navigation sections.

| Tiny win | User value | Safest lean implementation |
|---|---|---|
| `Add to calendar` | Volunteer remembers commitment | ICS from existing confirmed event, correct time zone |
| `Copy event link` | Free distribution through school/social chats | Existing public-safe canonical URL, no private access token |
| `Duplicate this event` | Organizers save setup time | Clone roles/items/templates **without** copying participants or private messages |
| `Save as draft` | Nonprofits can publish when ready | Preserve incomplete metadata and validate upon public release |
| `Print roster` | Onsite coordination without internet | Printable authorized roster; no sensitive columns by default |
| `One-click thank-you` | Volunteers feel recognized | Opt-in template after hours are verified, no spam |
| `Cancel with reason (optional)` | Hosts react before failure | Use existing withdrawal and Shift Rescue; no coercive required reason |
| `My pending applications` | Volunteers know whether they are expected | One status list from existing host approval records |
| `Waitlist notification` | Filled slots still have a path | Explicit opt-in with expiry, eligibility check and acceptance |
| `Message delivery state` | Host can tell if updates failed | Status chips from existing inbox/email delivery records |
| `Qualification expires soon` | Avoid unsafe assignment | Simple date/approval field and host alert, no fake verification |
| `No results? Try nearby` | Reduce empty browsing | Keep user-controlled distance filters and privacy protections |
| `Role-specific checklist` | Better preparedness | 3–5 editable bullets shown after acceptance |
| `Need updated?` nudge | Less stale map data | Ask hosts to reconfirm freshness; never silently mark an unverified need fresh |
| `Export one record` | School proof without full transcript | Print single verified entry with host, date, minutes and receipt ID |
| `Report a listing` | Basic marketplace trust | Accessible flag to moderator queue and response process |
| `Accessible no-camera path` | QR check-in remains inclusive | Always retain host-assisted/manual attendance |
| `Onboarding tour (3 steps)` | New hosts discover basics | Short contextual help on existing create/roster/hours screens |

### 17.8 Exactly what to build this week: two bounded releases

**Release A — Must-have parity, only if production gates stay green.**

| Order | Smallest ship-worthy change | Dependency | Completion gate |
|---:|---|---|---|
| 1 | `My Hours` from existing verified ledger; statuses and explanation | Existing contribution records | Verified count equals current backend truth; unverified never treated as earned |
| 2 | Service Passport CSV + print | Step 1 | Export correct, safe, and readable; no private cross-org details |
| 3 | Organizer roster filter + bulk attendance decision | Existing host approval/participation system | Only authorized hosts edit; no-show never receives hours |
| 4 | One-click hours confirmation or correction from roster | Canonical ledger; audit history | Retry and cross-org tests pass; totals match exactly |
| 5 | `My Schedule` + add-to-calendar ICS | Existing approved events | Local time/DST correct; hidden venue not leaked |
| 6 | Four standard org report cards + event CSV | Steps 1–4 | Registration, attendance, verified hours, and outcomes are separate |

**Release B — high-value convenience, next if time allows:** pending self-submitted hours + host review; QR/manual kiosk; occurrence-based recurring shifts; capacity-and-waitlist behavior; volunteer organization directory; event templates; a basic post-event feedback prompt. For Sparkathon, choose *one* that most strengthens the Mission Control demo rather than attempting all seven.

**Suggested sequence with the main §11 roadmap:** Nov 18–20 audit and deliver Steps 1–3 only after deployment/security blockers; Nov 21–23 finish Steps 4–6 and connect verified hours to Mission Control; Nov 24–26 ship one Release B enhancement if the judge walkthrough and live authentication remain stable; Nov 27–29 feature freeze and end-to-end checks. This is an ordering strategy, not a commitment to shipping all six features in four days.

### 17.9 End-to-end acceptance scenarios and release gates

1. **Volunteer independently logs work:** 75 minutes submitted for a real reviewed org → `pending` and excluded from reputation; coordinator approves → one verified record and an exportable Service Passport row.
2. **Host runs a shift:** six applied, four approved, two present, one no-show → roster reflects true states, verified hours total only two present people with approved time, and Mission Control capacity reflects current commitments rather than mere applicants.
3. **Cancellation recovery:** confirmed participant withdraws; shift capacity opens; Shift Rescue proposal appears; host invites eligible replacement; volunteer accepts; unaccepted people never count as filled or receive verified time.
4. **Concurrency:** two people try for the final shift slot; exactly one receives the confirmed seat; the other receives a waitlist or clear capacity response.
5. **Audit/retry:** approving a time claim twice, submitting the same check-in twice, or retrying an import cannot create duplicate hours or awards.
6. **Permissions:** school-club coordinator cannot view another partner's roster; check-in helper cannot download private profiles; anonymous visitor sees only published public-safe details; volunteer sees only their own hours.
7. **Calendar:** event in America/New_York renders the same intended wall-clock time across a DST transition; ICS does not reveal an unpublished meeting address.
8. **Group / age safety:** no newly implemented feature publishes a minor's current location, home address, attendance, private notes or unapproved contact details.
9. **Real and sandbox accounts:** all actions in the sample sandbox are explicitly fictional and cannot alter production totals, send real invitations or create verified records for real users.
10. **Production readiness:** real signup/login, migration, role authorization, worker mail handling, password recovery, mobile navigation and basic error monitoring all pass before any claim that this is ready to host real users.

**Stop rule:** if a parity feature needs a second hour ledger, bypasses the existing host approval state, weakens security, or puts deployment at risk, ship the smaller UI/export/read-model version and postpone its advanced version. Useful, reliable basics beat unfinished enterprise features.

---

## 18. Source notes and links (accessed November 18, 2026)

**User-provided primary source:** `PLATFORM_OVERVIEW.md` (November 18, 2026). All descriptions of existing LocalHands implementation/status are based on this overview alone; no source code, deployment URL, additional tracker files, partner records, or live database was supplied for independent verification. Listed 87 backend tests and email tests are reported in the overview, **not independently reproduced here**.

**Official hackathon sources:**
- [CSC Winter Sparkathon main page](https://csc-winter-sparkathon.devpost.com/) — theme, general timing, AI use, prize criteria, entry format.
- [CSC Winter Sparkathon full rules](https://csc-winter-sparkathon.devpost.com/rules) — eligibility, pre-existing code disclosure, AI disclosure, privacy and public submission requirements; contains deadline discrepancy relative to main page.

**Competitor-parity research (official feature documentation):**
- [POINT platform features](https://pointapp.org/) and [organization tiers / standard admin tools](https://support.pointapp.org/knowledge/create-an-organization-on-point) — event scheduling, hours, kiosks, waivers, reports, communications.
- [POINT reporting](https://support.pointapp.org/knowledge/how-to-run-reports) — hours, event, volunteer and application reports.
- [Golden platform](https://goldenvolunteer.com/platform/) and [attendance guide](https://support.goldenvolunteer.com/knowledge_base/how-can-i-track-hours-and-take-attendance) — volunteer check-in, attendance and scheduling.
- [GivePulse nonprofit toolkit](https://learn.givepulse.com/nonprofit-toolkit) and [timesheets guide](https://support.givepulse.com/hc/en-us/articles/41280866580371-Deep-Dive-on-Impacts-and-Timesheets-User-Volunteer-Guide) — shifts, verified impact and manual timesheets.
- [Better Impact hour logging](https://support.betterimpact.com/en/articles/18325596-comprehensive-guide-to-hours), [scheduling](https://www.betterimpact.com/how-we-help/volunteer-scheduling-software-features) and [reporting](https://support.betterimpact.com/en/articles/18325604-comprehensive-guide-to-reporting) — timeclocks, shift management and analytics.
- [VolunteerHub platform](https://volunteerhub.com/platform), [hours tracking](https://volunteerhub.com/platform/volunteer-hour-tracking), [scheduling](https://volunteerhub.com/platform/volunteer-scheduling), [plans](https://volunteerhub.com/pricing) and [reports](https://volunteerhub.com/platform/reporting) — volunteer database, shifts, waitlists, attendance and reporting.

**Competitor/product sources:**
- [Idealist / VolunteerMatch merger](https://www.idealist.org/volunteermatch) — combined discovery marketplace.
- [POINT: Shift Management](https://pointapp.org/nonprofit-features/shift-management/) and [POINT check-in](https://pointapp.org/nonprofit-features/check-in-stations/) — shift signup and verified check-in.
- [Golden platform](https://goldenvolunteer.com/platform/) — scheduling, checks, notifications, attendance and reporting.
- [GivePulse impact verification](https://support.givepulse.com/hc/en-us/articles/206867777-Impact-Verification) and [transcripts/feature info](https://learn.givepulse.com/pricing) — verification and service reporting.
- [Catchafire](https://help.catchafire.org/en/articles/8380963-what-is-catchafire-and-how-do-i-join) — skills-based volunteer projects.
- [Be My Eyes](https://www.bemyeyes.com/bme-app/) and [GoodSAM](https://www.goodsamapp.org/volunteering?lang=en) — specialized rather than general-purpose service coordination.
- [Montana Nonprofit Association matching-platform field comparison (Aug 2025)](https://mtnonprofit.org/mna-resources/finding-volunteers-platform-options/) — options and marketplace friction.

**Research, compliance and implementation references:**
- [UK Government — Digital tools that support volunteering](https://www.gov.uk/government/publications/digital-tools-that-support-volunteering/digital-tools-that-support-volunteering) — fragmented tools, human relationships, admin burden and digitization trade-offs.
- [Scottish Third Sector Tracker, Spring 2026](https://scvo.scot/research/scottish-third-sector-tracker/waves/wave-twelve-spring-2026) — recruitment challenge survey.
- [FTC COPPA FAQs](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions) — children under 13 and consent requirements.
- [Supabase Row Level Security docs](https://supabase.com/docs/guides/database/postgres/row-level-security) and [product security checklist](https://supabase.com/docs/guides/security/product-security) — authorization and service-role cautions.
- [W3C WCAG 2.2](https://www.w3.org/TR/wcag/) — accessible web interface requirements.
- [211 National Data Platform](https://register.211.org/Home/FAQs) and [211 example licensing terms](https://search.wa211.org/legal/terms-of-use) — data access and permission caveats.

**Scope of claims:** The new parity checklists, schemas, routes and implementation sequencing are proposed, not a code audit or a claim that those additions have been implemented. Competitive comparisons reflect described public product capabilities, not exhaustive hands-on audits or benchmarking. Rankings and projections are product strategy hypotheses. No live users, signed partnerships, outcomes, solver benchmarks, production deployment or security certification are claimed. Safety recommendations are not legal advice.

