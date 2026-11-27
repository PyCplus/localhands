# Community Resource & Volunteer Map — Product and Engineering Expansion Specification

**Status:** Proposed additive implementation specification  
**Version:** 1.0 — 2026-11-17  
**Audience:** Product designer, full-stack engineer, Codex implementation agent  
**Existing product:** A local, social-media-style volunteering application with community posts, project coordination, volunteer profiles, skill matching, and gamified participation.  
**Goal:** Expand the existing app; **do not replace or discard** the current feed, social graph, projects, optimizer, or existing user data.

> **One-sentence product proposition:** Help residents see exactly what nearby community organizations need—specific goods, specific skills, specific shifts, and specific help with transportation—and complete useful contributions with minimal friction.

---

## 0. Executive decisions: what we are actually building

This is **not** another directory of charities, a generic volunteer matching site, an emergency dispatch service, or a replacement for existing community social media. It is a **live, actionable community-needs map** backed by organization-controlled requests and verified fulfillment. The map becomes a discovery surface and the feed remains the social and relationship surface. Both show the same canonical opportunities.

**Non-negotiable map semantics:**

- **Triangle = giving opportunity**: a vetted organization is requesting goods, tools, food, supplies, equipment, or another tangible resource. Clicking leads to exactly what is accepted and how to donate.
- **Circle = volunteer opportunity**: an organization or approved community group needs a person's time or skill, including physical work, technical help, teaching/tutoring, certified help, or delivery/transportation.
- **Color indicates amount of help still needed, never the category:** **red** = high need; **amber** = moderate need; **green** = low need; **gray** = unknown/unconfirmed. Color and shape must be independent. Provide an explicit text badge and accessible list view so status isn't color-only.
- Show **both**, **giving only**, or **volunteering only**. These are filter toggles, not two separate map systems. By default both are enabled.
- Hover/focus a marker for a **short actionable preview**, click/tap for **full details in a side drawer or sheet**; keyboard and touch users get the same information.
- **Skills are first-class indexed attributes**: filter for technology, physical labor, teaching, tutoring, CPR/first aid, 3D printing, transportation, translation, design, event management, gardening, and more. Skills apply to volunteer circles; item categories apply to giving triangles.
- Organization/facility presence does **not** imply that it currently needs donations or volunteers. Only publish colored opportunity markers for explicitly published, current requests. A neutral optional facility layer can show directories separately.
- Preserve the app's current social feed, group chats if any, project task coordination, signups, and gamification. A project or social post can link to the same live opportunity object displayed on the map.

**Preferred first niche:** **food pantry and small community-organization needs**, with reusable workflows that also serve schools, libraries, mutual-aid partners, and neighborhood clubs. Do **not** build a food-only product. Food assistance is the strongest initial demonstration of the broader resource-and-skills system.

**Primary metrics:** confirmed donation need filled (quantity and units), volunteer shifts actually completed, unique organizations with fresh requests, and median time from a published need to accepted contribution. Not likes, impressions, or total points distributed.

---

## 1. User stories and the first high-quality demo

### 1.1 Residents/donors

> "I have several unopened hygiene kits and an hour available Saturday. Show me pantries nearby that actually want the kits, and show volunteer opportunities I can do afterward."

Acceptance:
1. Open `Explore > Map`; optional approximate location permission; otherwise search a place or use a broad preselected region.
2. See triangles and circles with red/amber/green need coloring and counts.
3. Toggle **Giving** and **Volunteering** on or off; use skill and item filters.
4. Hover/focus a triangle to see organization, 2–3 top requested items, remaining quantities, last confirmation, urgency, and hours where relevant.
5. Click to open full request details and donation acceptance rules.
6. Select a quantity (e.g., 4 hygiene kits), request/confirm a pledge, and receive appropriate drop-off instructions (subject to organizer approval where required).
7. Organization records actual receipt. The public need quantity decreases only after an appropriate confirmed event; pledged quantities are shown separately so others don't over-commit.
8. User sees verified impact in a feed story and profile. Do not equate a pledge with a completed donation.

### 1.2 Volunteer

> "I can tutor math, write Python, and drive on weekends. Show me where those skills are useful within 10 miles."

Acceptance:
1. Set skills, preference, travel radius, available days, modality, and optional credential metadata.
2. Filter map to circles and select `Teaching`, `Tutoring`, `Technology`, and optionally `Transportation`.
3. See a red circle if a program urgently needs two tutors before its next session.
4. Click for shift details: date/time, verified organizer, age requirements, location disclosure rules, prerequisite certifications, needed/filled slots, signup process.
5. Request a slot or opt into invitation/matching. **No automatic binding assignment without explicit acceptance.**
6. After the event, organizer confirms attendance/impact; verified hours and badges update.

### 1.3 Organization coordinator

> "Our pantry needs 40 boxes of shelf-stable milk, three sorters on Friday, and one driver with a vehicle. I shouldn't have to post three different social media messages to track the responses."

Acceptance:
1. Claim/verify organization and designated drop-off location; publish public acceptance policies.
2. Create one campaign linked to three opportunities: one giving triangle, two volunteer circles (or a volunteer request with multiple roles, each represented distinctly in drill-down).
3. Add exact item quantities/units and allowed substitutions; list time, qualification requirements, and contact/response behavior.
4. Confirm need ratings or provide structured values from which the server calculates color; set an expiry/reconfirmation date.
5. View pledges, accepted volunteer commitments, actual received goods, remaining need, and exceptions.
6. Correct requests without losing audit history; close automatically when fulfilled or manually with reason.
7. Share a linked feed post without duplicating state.

### 1.4 Pilot demo: one location, two symbols, two types of help

**All numbers below are synthetic DEMO fixtures, not observed local needs.**

- `Neighborhood Pantry` requests **60 boxes of shelf-stable milk** (18 confirmed received, 12 pledged, 30 currently unpledged). This produces a **red triangle** if threshold policy classifies the outstanding need as high.
- The same facility has a Saturday **packing shift with 2 of 3 spots filled**. This produces a **green circle** if its quantified need is low.
- Hover the triangle: `Milk: 30 unpledged of 60 target; accepts sealed shelf-stable cartons; confirmed 1 hour ago`.
- Click and pledge **10 boxes**; show separate `pledged` and `received` numbers. A pledge must not instantly award a donation-completed badge.
- Filter to `Volunteer > Transportation`: only the driver opportunity appears, and only if it is actually posted.
- Add `3D printing` skill filter: a nearby approved school club request becomes visible if it is tagged with that skill.
- Confirm receipt of the 10 boxes as the organizer. Refresh the same marker and the feed card; quantities and color recompute. Show the history of that update.
- Simulate a volunteer cancellation and explain how the **existing** matching or replan engine can suggest replacement candidates, with consent.

This single demo proves **actual state synchronization**, skill filtering, two distinct help types, transactional updates, and a meaningful path from awareness to confirmed contribution.

---

## 2. Detailed map UX/UI specification

### 2.1 Page structure

**Desktop:** navigation + left filter rail (roughly 280–340 px) + map canvas + optional right-side details drawer (roughly 360–440 px). Allow collapsible left rail and responsive resizing. Results list syncs to the current map viewport.

**Mobile:** full-width map; sticky filter chips and a button to switch between **Map** and **List**; tap opens a bottom sheet with summarized information and swipe-up/open-details action. Do **not** rely on hover.

Header controls:
- Search address, ZIP/postal code, city, organization or opportunity keyword.
- `Use approximate location` (opt-in; no automatic precise collection), `Search this area` after panning, `Reset filters`, and `Save search` (later phase).
- Results count and last-sync state.
- Optional map-style control only if implementation is simple; preserve accessible contrast.

### 2.2 Exact symbol system

| Dimension | Giving opportunity | Volunteer opportunity |
| --- | --- | --- |
| Shape | **Triangle** ▲ | **Circle** ● |
| Meaning | Specific accepted physical goods/equipment/resources | Specific human time/skill/shift contribution |
| Color | Red / amber / green / gray according to need | Same thresholds, independently calculated |
| Optional inner icon | Box, food, hygiene, equipment | Hand, education, transport, tools |
| Short hover | Top requested items + remaining quantities | Role, slots remaining, date + required skills |
| Click | Full donation details/pledge | Full volunteer details/signup |
| Multiple opportunities at same site | Separate records; controlled aggregation/offset | Same, without changing shape semantics |

**Accessibility:** shape differentiates category, color differentiates urgency, and textual legend labels both. Add 2px stroke, keyboard focus ring, adequate contrast, 44x44px touch target, tooltip reachable by Tab, and `aria-label` like `High need giving request — Neighborhood Pantry — rice, 20 bags needed`. Use reduced-motion-friendly animations. No information should require hover exclusively.

**Unknown is gray, not green.** Closed/full items are removed from active map (unless explicit `Show fulfilled` history is selected). Past-due requests are auto-suppressed or marked stale pending confirmation.

**Hybrid requests:** If a campaign requires **goods and volunteers**, create two linked public opportunity records with two independent markers/identities, each with its own color. In crowded views, group them under one site summary panel showing counts by type. **Never create a third ambiguous symbol**.

**Optional resource-facility layer:** An organization may appear as a neutral outlined building icon even when there is no active need. Default to **off** to prevent clutter. Such neutral directory locations must never be colored as though they have known active shortages.

### 2.3 Hover / focus preview

A preview card should render within 100–200ms after pointer entry where practical; focus opens instantly. It contains only safe, concise public data:

```
▲ HIGH NEED  ·  GIVING
Neighborhood Pantry                  Verified organization
Needs: Shelf-stable milk 30 boxes; rice 20 bags; soap 15 bars
Accepts: Sealed, unexpired items; drop-off before 5pm Fri
Updated: Confirmed today at 2:10 pm (source: organizer)
[View complete need]  [Save]
```

For circle:

```
● MODERATE NEED  ·  VOLUNTEER
Library Coding Club                  Verified organization
Need: 2 Python tutors (Saturday 10am–noon)
Skills: Python, teaching/tutoring · Ages: 16+ if approved
Updated: Confirmed 3 hours ago
[View shift]  [Save]
```

Rules:
- Hard cap preview to top 2–3 items or one role summary; full content is in drawer.
- Do not leak private mobile numbers, unpublished recipient addresses, volunteer details, or meeting coordinates.
- Display source, last verified timestamp, and `Needs may have changed — confirm before traveling` when freshness is limited.
- When keyboard/tab focus moves away, manage focus sensibly; card should stay open long enough to navigate into its interactive actions.

### 2.4 Full detail drawer

Sections, in order:
1. **Identity and trust:** name, status badge, organizer, last confirmed timestamp, source, public location (or area only), contact method.
2. **Request / shift:** detailed accepted items or role descriptions, quantities, dates, restrictions, priority, accepted substitute items, photos if allowed.
3. **Ways to help:** pledge amount, select a volunteer shift, offer transport, share to group, save, or contact approved organizer.
4. **Logistics:** drop-off hours, pickup policy, parking/accessibility, item preparation requirements, whether appointment/approval is necessary.
5. **Remaining progress:** target, confirmed completed, pledged/accepted, and unfilled; never silently treat promises as deliveries.
6. **Community context:** linked project/campaign, organization feed post, optional verified public impact updates.
7. **Report/correct listing** and data provenance.

Actions must have clear states: `request sent`, `pending organizer approval`, `accepted`, `declined`, `delivered`, `verified`, `cancelled`, `expired`. Never make an optimistic UI claim that a physical donation arrived.

### 2.5 Filtering system

**Layer toggles (two independent checkboxes, at least one enabled):**
- [x] Giving ▲
- [x] Volunteering ●
- Optional separate context layer: directory facilities (neutral icons), hidden by default.

**Skill filter multi-select**, with search and chips. Seed taxonomy:
- Technology: basic IT, web development, programming/Python, hardware repair, cybersecurity education (not offensive hacking), AV support.
- Education: teaching, tutoring, literacy mentoring, ESL, STEM.
- Hands-on: physical labor, packing/sorting, gardening, carpentry, painting, event setup.
- Making: 3D printing, CAD/design, sewing, fabrication.
- Logistics: driving, transport coordination, inventory, warehouse.
- Community: translation/interpreting, outreach, event planning, grant writing, design, photography, nonprofit administration.
- Qualified/certified: CPR/first aid, food handler training, licensed skills *when legitimately required*.

**Item/resource category filter** (for giving triangles): shelf-stable food, fresh food (only if recipient explicitly accepts), hygiene, clothing, school supplies, books, computer/equipment, household goods, materials/tools, miscellaneous.

**Additional filters:** distance/travel radius, date/time window, remote vs on-site, urgency, organization type (pantry, school, library, charity, mutual aid), wheelchair accessibility of volunteering venue when confirmed, age requirements, verified-only, `new since last visit`, `needs transport`, `my saved causes`, `family/group friendly`, and `one-time vs recurring`.

**Filtering semantics:** OR *within* a chosen group (e.g., Python OR tutoring); AND *between* groups (skill match AND on-site AND within 10 miles). Make this explicit in UI, with optional `Require all selected skills` advanced mode. Giving-only should disable or gray-out skill filters that do not apply to a giving request; optionally enable linked delivery-volunteer needs if volunteering is also selected. Filtering by a scarce skill **must not infer certification**.

**List view:** same query, same sorting, same counts, and same color/shape badges as map. Map selection scrolls the corresponding list result into view; selecting a list result highlights the map marker. `Show only results inside map` versus `Within N miles of search point` must be explicit; do not silently mix both scopes.

### 2.6 Sorting and clusters

Sorting choices: nearest, highest need (confirmed current), expiring soon, recently confirmed, skill fit, and `best match` (weighted but explainable). Default: a balanced relevance order prioritizing verified current opportunities, not just red urgency.

At low zoom cluster markers; a cluster label may read `12 opportunities (7 ▲ / 5 ●)`. Cluster summaries must retain separate category counts and need distribution. Clicking zooms/spiderfies or opens a list. At high zoom, slightly offset coincident features or open an organization-level fanout; never incorrectly move a facility to a fake street address.

**Do not use red as a substitute for volume.** A site with four small but urgent needs can be red; another with a large but well-covered event can be green. Explain why in the drawer.

---

## 3. Five targeted workflows (niches) built on one reusable system

The goal is **additive specialization**, not five independent apps. Reuse the same opportunity, organization, commitment, verification and feed architecture.

### Niche 1 — Food pantries: specific shortage visibility and fulfillment (P0)

**Problem:** A directory shows where a pantry exists, but not which *specific items* it can accept this week or how much help remains. Avoid assuming a food bank warehouse distributes directly to individuals; a food bank and pantry have different roles.

**Add:**
- Pantry organization page with service purpose, location, scheduled operating hours, donation acceptance windows, contact and verified source.
- Current item-need inventory: item taxonomy, quantity needed, unit, count pledged, count actually received, drop-off instructions, substitutions and expiry/reconfirmation time.
- Triangle shows top shortages; circle shows sorting/packing/driver roles if those shifts actually exist.
- An organizer can publish `We no longer need rice; most needed now: baby formula [only if organization accepts it], hygiene kits, dry beans` and see pins update.
- Donor pledges only accepted quantities; organizer approves/receives them. Prevent duplicate reservation or oversubscription via transaction/row locking, optimistic concurrency and idempotency keys.
- Optional `Request pickup` is a separate logistics request requiring opt-in from donor, driver and receiving organization.
- Strong food-safety safeguards: the receiving pantry controls accepted categories and perishable/cold-chain policies; never imply a donor can leave unsafe food at the doorstep.

**How to measure:** quantity of verified requested goods received by category and time to fulfillment. Do NOT report number of meals provided unless an organization explicitly provides the conversion and approves public attribution.

### Niche 2 — Skills that are hard to recruit through generic volunteer listings (P0/P1)

**Problem:** An organization needs a specific skill for a short job, not generic volunteer hours. In a broad feed, the right person never sees it.

**Add:**
- Structured `required_skills[]` and optional `nice_to_have_skills[]` with proficiency/credential requirements.
- Separate fast one-off skill-based slots: `teach a 60-minute coding lesson`, `3D print ten classroom models`, `set up event microphones`, `translate a brochure`, `repair donated equipment at a supervised event`.
- Search by skill plus travel radius, commitment size, date and role; preserve human consent and transparency.
- Allow organization to specify a tangible deliverable, acceptance criteria, estimated effort, and whether materials are supplied.
- Skill badges are **self-declared** by default; never call them externally verified without verification. CPR/first aid and professional licenses require valid credentials when role legitimately requires them. Avoid auto-matching medical/safety-critical tasks solely on keywords.
- Allow team roles (`one mentor + two assistants`) as distinct slots without requiring multi-volunteer optimizer redesign in the first phase.

**How to measure:** qualified role fill rate, time to accepted commitment, actual completed outcomes; don't optimize for high points awarded.

### Niche 3 — The missing delivery / last-mile handoff (P1)

**Problem:** A donor has supplies; a partner organization wants them; no one can transport them at the right time. A typical message thread cannot reliably coordinate three-party confirmation.

**Add:** one linked mini-workflow:
1. Partner confirms wanted item category, condition, quantity and delivery window.
2. Donor offers goods and elects an approved pickup location (private until authorization).
3. Volunteer driver expresses interest; eligibility, capacity, vehicle constraints and availability checked.
4. Donor, driver and recipient organization each opt in/confirm; system issues limited information to the right participant at the right time.
5. Record pickup and recipient-confirmed receipt as separate events, with cancellation and no-show recovery.

**Important:** Never publicly map a private person's address. Prefer public partner drop-off sites and controlled meeting locations. This is not on-demand courier dispatch, and it must not represent emergency services.

**How to measure:** completed verified handoffs and failure reasons, rather than just matched pairs.

### Niche 4 — Local equipment / materials sharing for service projects (P1)

**Problem:** A community clean-up needs tools, a school workshop needs 3D printers, and a library event needs folding tables. People may have the equipment but don't realize it can unblock nearby projects.

**Add:** approved organizational resource requests with **lend / donate / provide at event** subtypes. Examples: trash grabbers, folding tables, portable projector, tools, filament, printed teaching models.

Fields: requested count, condition, compatibility/specification, borrow duration, deposit policy if any, return deadline, liability acknowledgement, pickup/handoff arrangement and organizational approval. Only qualified operators handle powered or hazardous equipment. Do not add payments/deposits processing to MVP.

**How to measure:** fulfilled resource requests and confirmed returns.

### Niche 5 — Time-critical volunteer gaps with explicit confirmation (P2)

**Problem:** A preapproved event is missing one critical role tomorrow; posting to a group doesn't ensure anyone commits.

**Add:** `fill by date` plus slots remaining. An opt-in alert reaches people with matching selected skills/availability within a broad region. No spam or mass outreach by default. On acceptance, create exactly one binding commitment, update circle status and notify the organizer. Use deadline-specific reminders and cancellation/reopen logic.

**How to measure:** fraction of time-critical shifts actually filled and attended; note that a completed signup is not attendance.

---

## 4. Additional high-value features to prioritize

| Feature | User-facing purpose | Implementation note | Priority |
|---|---|---|---|
| **Organization verification + freshness** | Trust that a pantry's listed need is real and recent | Claim listing; manual review/verified-domain where appropriate; last-confirmed timestamp; periodic reconfirmation | P0 |
| **Public opportunity deep links** | Share a live need to Facebook, Instagram, Discord, and group chats | One canonical URL; open graph preview; state stays in app | P0 |
| **Need-specific pledge/sign-up** | Act rather than merely like a post | Quantities, slot capacity, status transitions, confirmation | P0 |
| **Verified community feed cards** | Make the social platform meaningful | Generate feed event only after coordinator verifies actual contribution, with consent | P0 |
| **Map/list equivalence** | Accessible browsing for everyone | Same query/filters; keyboard; mobile list | P0 |
| **Cause follow + notifications** | Keep users engaged with recurring local causes | Opt-in alerts for favorite organizations, item categories, skills | P1 |
| **Weekly shortage digest** | Give supporters a reason to return | Only organization-confirmed active requests, clustered by category | P1 |
| **Neighbor/team participation** | Groups coordinate service together | Group pledges and verified shared impact; avoid exposing member location | P1 |
| **Portable volunteer portfolio** | Document verified service outcomes | Hours + type + organization verification + downloadable report | P1 |
| **Rebalance surplus between organizations** | Keep useful goods moving | Only with both organizations' consent and confirmed inventory, no automatic transfers | P2 |
| **Demand heat map** | Surface geographic concentration of verified *requests* | Aggregated published organizational data; never infer needy households or individuals | P2 |
| **Route planning for committed drop-offs** | Help people complete multiple authorized trips | Link to external maps at MVP; later routing provider; never invent travel times | P2 |
| **Multilingual public-facing listing** | Increase reach and clarity | Human-verified translation for critical instructions; mark machine drafts | P2 |
| **Partner data imports and corrections** | Expand verified coverage | Permission/licensing checks, source attribution, conflict resolution | P2 |
| **Private organizer analytics** | Identify repeated shortages | Audit-based trends over verified receipts and shift completions | P2 |

### Anti-features: intentionally avoid

- Generic chatbot as the primary product differentiator.
- Public display of individual people requesting aid, their addresses, or inferred poverty levels.
- Automatically harvesting third-party sites and inventing current donation needs.
- Leaderboard rewards for self-reported hours, red urgency inflation, or unsafe tasks.
- Emergency response coordination, medical triage, rescue dispatch, or unvetted strangers contacting minors.
- Automatically accepting donations or dispatching volunteers without both sides' consent.
- Building a separate database of opportunities for the map and the social feed.

---

## 5. Need scoring and freshness: explicit, auditable rules

**Model need as its own state, not a marker color field edited by the browser.**

A public opportunity has `status`, `need_status`, `need_score`, `last_confirmed_at`, `expires_at`, `source`, and `confidence/provenance` fields. Example scoring below is an **MVP heuristic to validate with partners**, NOT a proven community-impact model.

For quantified giving requests:
- `target_quantity`: target units requested.
- `received_quantity`: verified received units.
- `pledged_quantity`: pending committed units; separate from received.
- `remaining_unfulfilled = max(0, target - received)`.
- `remaining_unpledged = max(0, target - received - active_pledges)` (under policy about whether a pledge reserves capacity).
- `shortage_ratio = remaining_unfulfilled / max(target, 1)`.

For volunteer shifts:
- `slots_required`, `slots_accepted`, `slots_attended`; `remaining_unfilled = max(0, slots_required - accepted)` until event.
- `shortage_ratio = remaining_unfilled / max(slots_required, 1)`.

Potential base score (0–100):

```
need_score = round(100 * (
  0.50 * shortage_ratio
+  0.30 * deadline_pressure
+  0.20 * organization_priority_normalized
))
```

Definitions:
- `deadline_pressure`: 0 far from the deadline; approaches 1 as the confirmed deadline nears; null/undated opportunities use a documented conservative default.
- `organization_priority_normalized`: 0, 0.5, or 1 based on organizer-provided `low`, `medium`, `high`, labeled **organization-reported**.
- Apply caps or exceptions for expired data, inappropriate urgency claims, and real-time constraints. Include the factors in organizer dashboard; source is visible to reviewers.

Suggested initial thresholds (tune with usability testing): **0–33 green**, **34–66 amber**, **67–100 red**. **Unknown or stale → gray regardless of last score.** Never use green to indicate completed/closed: suppress fulfilled items from active results.

If requested quantity is unknown, do **not** invent a shortage ratio. Allow an explicitly labeled organization-reported urgency but mark `no quantified need` and use gray until sufficiently verified, or show `priority: reported high` separately. Do not misrepresent objective need magnitude.

**Staleness policy:** organizer confirmation required periodically (e.g., within 7 days for highly changeable pantry requests, 14 days for stable events; configurable per category). Expired or superseded needs are excluded from default active search. Automated reminders can ask for reconfirmation. A directory entry may remain even when opportunity data is stale, but as a neutral directory record.

**Avoid misleading certainty:** a green circle can still be important to an organization; scoring is a visual approximation of outstanding capacity, not a moral ranking of causes. Never prioritize by people's protected traits or infer community need from personal demographics.

---

## 6. Data model and migrations (additive)

### 6.1 Integration approach

Inspect current application first. Prefer **adding tables, columns, constraints and indexes** to existing `organizations`, `projects`, `users/profiles`, `volunteer_skills`, `assignments`, and `posts`. If a table already provides the equivalent behavior, reuse it; **do not duplicate** or rename current canonical records without a migration plan. Maintain foreign keys to existing projects/posts so map and feed are synchronized.

Recommended conceptual entities:

| Entity | Key fields | Responsibility |
| --- | --- | --- |
| `organizations` (existing if possible) | `id`, name, verification status, owner | Trust and ownership |
| `community_locations` | `id`, `organization_id`, public name, type, `location geography(Point,4326)`, visibility, public address | Sites / facilities; may exist without an active need |
| `opportunities` | `id`, org/location/project linkage, `kind` (`giving`/`volunteer`), title, description, status, time window, version, last_confirmed, expiry | Single canonical actionable map/feed record |
| `requested_items` | `opportunity_id`, item taxonomy id, units, target, verified_received, pledged, substitutes, restrictions | Structured giving shortage |
| `volunteer_roles` | `opportunity_id`, role, slot capacity, dates, location/mode, prerequisites, min age if relevant | Structured volunteer roles |
| `skills` | id, slug, parent id, label, credential flag | Controlled skill vocabulary |
| `opportunity_skills` | opportunity/role, skill, required vs optional, proficiency | Filter/match criteria |
| `user_skills` (reuse) | user, skill, declared level, verification status | Opt-in skill matching; private details protected |
| `contributions` | opportunity, user/organization, action, quantity/slots, status, timestamps, idempotency key | Pledges, accepted slots, confirmation |
| `contribution_events` | contribution, actor, transition, reason, timestamp | Immutable audit log |
| `data_sources` | source URL/provider, license, imported time, last-confirmed, authority | Provenance and correction |
| `saved_searches` (later) | user, filters JSON, delivery preferences | Alerts / digest |

**Identity:** `opportunities.id` is the same ID used in map pins, social cards, saved listings, alerts, share links and commitments. Do not use different duplicated copies with asynchronous data drift. The `location` may be public or approximate according to privacy policy; private pickup/drop-off addresses must live in a separately access-controlled structure and never in public GeoJSON.

**Constraints:**
- `kind in ('giving','volunteer')`; link only valid child detail rows for that kind.
- `target_quantity >= 0`, `received_quantity >= 0`, `pledged_quantity >= 0`, compatible units and explicit rounding/decimal handling.
- Contribution status state machine: `draft → requested → approved/accepted → delivered/attended → verified`, with alternate `declined/cancelled/expired` transitions.
- Status mutations use database transactions and access checks. Update capacity and audit event atomically.
- Multiple roles and items per opportunity may use child tables; API exposes a normalized public summary.
- Never use the browser's claimed `organization_id` as authority. Server derives actual memberships.
- Keep created/updated/last-confirmed separate. Updating a photo should not magically extend verified shortage freshness.

### 6.2 Geographic storage and indexing

Use **PostGIS** in Supabase/PostgreSQL. Create spatial indexes on public facility coordinates; use geographic distance and viewport intersection server-side. A schematic SQL example (adapt to current extension schema and migrations):

```sql
-- Illustrative only: adapt table and extension schemas to the current repo.
ALTER TABLE public.community_locations
  ADD COLUMN IF NOT EXISTS location extensions.geography(Point, 4326);

CREATE INDEX IF NOT EXISTS community_locations_geo_gix
  ON public.community_locations USING GIST (location);

CREATE INDEX IF NOT EXISTS opportunities_active_kind_idx
  ON public.opportunities (status, kind, expires_at);
```

**Coordinate policy:** use WGS84 EPSG:4326; GeoJSON uses `[longitude, latitude]`, never reverse them. Validate lat in [-90,90], lon in [-180,180]. Normalize bounding boxes and handle antimeridian-crossing separately if product expands internationally. Do not expose precision finer than authorization permits. For a regional pilot, PostGIS-backed viewport queries plus capped result counts are sufficient; use vector tile approaches only if dataset grows substantially.

### 6.3 Data source and trust model

Sources can include: (a) organization-created and recently confirmed records, (b) manually reviewed partner-provided listings, (c) appropriately licensed public directory records such as OSM for neutral **facilities only**. Public directories generally do **not** assert what a pantry needs today.

Public fields include `source_type`, `source_name`, `source_url`, `imported_at`, `last_org_confirmation_at`, `verified_by`, and separate `listing_accuracy_status`. If the organization does not confirm current item requirements, show the site as a directory but **do not fabricate need triangles**.

Prevent duplicate facilities by matching stable partner identifiers, geography and name, with manual review for near-duplicates. Partners can claim listings; log corrections, preserve audit history, and honor opt-out/data correction requests.

---

## 7. API contract and frontend state design

### 7.1 Public viewport search

`GET /api/map/opportunities?bbox=west,south,east,north&kinds=giving,volunteer&skills=python,tutoring&items=rice,hygiene&start=...&end=...&verified_only=true&need=high,medium&limit=200&cursor=...`

Validate every query argument (Zod), cap rectangle area / size, and enforce maximum result count and rate limits. Use authenticated access only where data is not explicitly public. **Never return private pickup coordinates or direct contact information in public feature collections**.

Example response (demo values only):

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "id": "opp_demo_pantry_milk",
      "geometry": {"type": "Point", "coordinates": [-80.26, 26.64]},
      "properties": {
        "opportunityId": "opp_demo_pantry_milk",
        "kind": "giving",
        "symbol": "triangle",
        "needLevel": "high",
        "needScore": 81,
        "title": "Shelf-stable milk requested",
        "organizationName": "DEMO Neighborhood Pantry",
        "summary": "30 boxes not yet pledged",
        "confirmedAt": "2026-11-17T19:10:00Z",
        "verificationStatus": "verified",
        "sourceType": "organization"
      }
    }
  ],
  "nextCursor": null,
  "asOf": "2026-11-17T20:00:00Z",
  "resultCount": 1
}
```

Those coordinates are **fictional demo coordinates**, not a claim that a real pantry exists there. If using demos, clearly label records on-map and forbid mixing their counts with live impact metrics.

**Security:** expose only authorized public summary fields. For more than ~200 results, paginate or cluster server-side; never return all organizations/users to the browser. `asOf` is data retrieval time, **not** last need confirmation.

### 7.2 Detailed views and mutations

- `GET /api/opportunities/:id` — full public-safe opportunity details and current active quantities.
- `POST /api/opportunities` — create draft for an owned/managed organization.
- `PATCH /api/opportunities/:id` — owner/moderator edit with optimistic version check.
- `POST /api/opportunities/:id/publish` — validate required data, approved organization and freshness.
- `POST /api/opportunities/:id/confirm-current` — authorized organizer reconfirms actual needs (separate from cosmetic updates).
- `POST /api/opportunities/:id/pledges` — donor requests quantity; optional organizer approval.
- `POST /api/pledges/:id/approve` — organizer or allowed role approves.
- `POST /api/pledges/:id/confirm-received` — organization records physical receipt, updates quantities transactionally.
- `POST /api/volunteer-roles/:id/signup` — request/accept volunteer role, enforce skill/credential/age/slot rules.
- `POST /api/volunteer-assignments/:id/confirm-attendance` — authorized organizer verifies outcome.
- `POST /api/opportunities/:id/report` — report stale, unsafe, duplicate, inaccurate information.
- `GET /api/skills` and `GET /api/item-categories` — controlled taxonomies.
- `GET /api/organizations/:id/needs` — current list by that organization.

Mutating endpoints require authentication, ownership/role checks, input validation, CSRF considerations according to stack/auth scheme, idempotency, sane rate limits, explicit event/audit records and defense against concurrent requests. Return state/version so UI can detect stale details.

### 7.3 Recommended response behaviors

- Client debounces pan/zoom queries ~250–400ms; uses AbortController to cancel stale searches and displays a `Search this area` action rather than constantly flooding backend.
- Cache public search responses briefly (e.g., 15–60 seconds) with revalidation; short cache is not a promise of live inventory accuracy.
- On a pledge or accepted signup, invalidate map, detail, org page, social card and user dashboard for the same opportunity ID.
- If concurrent update wins, return HTTP 409 with current data and explain the new remaining capacity; never allow negative needs or double-filled slots.
- Gracefully handle offline, timeout, geolocation-denied, map-tiles-unavailable, zero-results, and stale-source states.
- Instrument event logging without exposing private precise location or recipient identities.

---

## 8. Recommended technical architecture

**Preserve current stack first.** If the existing app uses Next.js + Supabase + the internal volunteer optimizer, retain it and add:

- **Map rendering:** MapLibre GL JS with a properly licensed/commercially appropriate vector-tile provider and explicit attribution. MapLibre has official clustering and style-layer examples. Avoid high-volume misuse of public OSM tile infrastructure.
- **Geo storage/query:** Supabase PostgreSQL + PostGIS GiST index, server-side filtered bounding-box queries, and optional `ST_DWithin` for radius queries. Don't brute-force `SELECT *` then filter in JavaScript.
- **Search/filter domain:** TypeScript Zod schemas plus query builder/service; consistent data results for both map and list.
- **Resource-need domain:** service layer handles item units, pledge reservations, confirmed deliveries, expiry, and audited transitions.
- **Skill domain:** normalized taxonomy; explicit requirement levels and proof/credential checks when needed.
- **Social/feed integration:** canonical opportunity IDs in post attachments or polymorphic feed events. Public completion feed stories only after explicit organizer verification and permission for attribution.
- **Optimization integration:** preserve current deterministic solver for qualified volunteers where useful. Do **not** invoke a general integer optimizer on every pan/zoom; spatial discovery is a database query. Use solver for deliberate multi-constraint candidate/shift allocations or replanning after user action.

### 8.1 Sketch of end-to-end data flow

```mermaid
flowchart TD
  A[Organization publishes confirmed need] --> B[Server validates and persists canonical opportunity]
  B --> C[(Postgres with PostGIS and RLS)]
  C --> D[Viewport and filtered search API]
  D --> E[MapLibre markers and synchronized list]
  E --> F[Hover preview and detail drawer]
  F --> G{User action?}
  G -->|Pledge goods| H[Consent and quantity transaction]
  G -->|Volunteer| I[Signup or vetted invitation]
  H --> J[Organizer confirms receipt]
  I --> K[Organizer confirms attendance]
  J --> L[Audit event, need recalculation, verified impact]
  K --> L
  L --> C
  L --> M[Existing feed, group and badges]
```

### 8.2 Map component layout

```
src/
  app/explore/map/page.tsx
  components/community-map/
    CommunityMap.tsx           # MapLibre initialization and sources/layers
    MapFilters.tsx             # Controlled filter state
    MapLegend.tsx              # Shape and color semantics
    MapResultsList.tsx         # Accessible equivalent list
    OpportunityPreview.tsx    # Hover/focus quick card
    OpportunityDrawer.tsx     # Complete item/role details
    SearchThisArea.tsx
    MapEmptyState.tsx
  lib/community-map/
    filter-schema.ts           # Zod + skill/category semantics
    geo.ts                     # Bounding box and privacy utilities
    styles.ts                  # Triangle/circle + need colors
    fetch-opportunities.ts     # Typed query adapter
    score-need.ts              # Tested need-scoring logic
  lib/community-needs/
    opportunity-service.ts
    pledge-service.ts
    volunteer-role-service.ts
    verification-service.ts
  supabase/migrations/
    <timestamp>_community_map_and_needs.sql
  tests/
    community-map/
  docs/
    COMMUNITY_RESOURCE_MAP_EXPANSION.md
```

Exact paths can be adapted to current repo. **Do not split into unnecessary microservices.** Keep server authoritative; use RLS, privileged server endpoints only where appropriate, and audited service functions. The public browser must never receive a Supabase service-role key.

---

## 9. Privacy, trust, data integrity and safety

1. **No private-address map pins.** Only approved facility addresses, event venues or a generalized area. Donor residential pickup is revealed only after deliberate participation agreement and to authorized parties. Never publish a map of private households requesting food assistance.
2. **Schools and minors:** default to organization-managed opportunities; comply with school/parent policies, restrict direct contact and visibility as appropriate; don't create public profiles that reveal minors' routines.
3. **CPR and certified skills:** distinguish self-reported skills from active validated credentials. Organizers specify whether proof is mandatory; cert verification is required where appropriate. This platform is not an emergency services network.
4. **Donation safety:** receiving organization specifies whether it accepts perishable foods, opened goods, infant formula, medicines, electronics, or other restricted items. Reject unsupported categories in MVP; give non-medical and non-legal safety disclaimers. Do not suggest unsafe food transfers.
5. **Abuse prevention:** organization claim verification, listing reporting, moderator review, editing audit, anti-spam/rate limits, account limits, ban workflow and suspicious repetitive pledges alerting.
6. **No invented/current data:** sourced facility directories are **not** proof of current food shortages. Tag demo data explicitly. Partner-confirmed needs have clear timestamps. Stale needs become gray/hidden.
7. **RLS and least privilege:** public read only for published safe fields; organizer mutations only for managed organizations; pledge edits only by responsible parties; credential files protected; moderation requires privileged role; integration tests enforce cross-organization isolation.
8. **Consent and gamification:** do not expose donor full name, amount, private notes, or claimed home location in public feed without opt-in. Award points for appropriate verified outcomes, not pledges or inflated urgency.
9. **Honest impact reporting:** `20 boxes received` is credible if logged; `100 families fed` is not unless partner provides evidence. Don't translate physical goods into meals/hours/people using ungrounded conversion factors.
10. **Attribution/licensing:** follow map tile provider and OSM license requirements. The public Nominatim server is subject to strict usage policies and is not an unrestricted autocomplete provider; choose a compliant hosted geocoder or self-host if needed.

---

## 10. Implementation plan: preserve what exists, add in vertical slices

### Phase 0 — Audit current app (before editing)

- Read repository `AGENTS.md`, schema/migrations, auth/RLS, social feed, opportunity/task model, skill profiles and optimizer API.
- Identify tables/components already reusable; draw a simple mapping to proposed entities.
- Record an implementation matrix: `existing / partial / missing / blocked` for each P0 feature.
- Check `git status`, run current tests and record baseline. Do not overwrite user work or deploy without approval.

**Done when:** No duplicate opportunity store planned; existing user journeys still work.

### Phase 1 — Canonical opportunities + site/skill data

- Add location, opportunity kind, item needs, volunteer role slots, source/freshness, contributions and indexes with additive migrations.
- Build service functions + Zod input validators + ownership checks; RLS policy tests.
- Seed a small, **clearly labeled demo-only** fixture with multiple giving and volunteer records linked to the same facility; include at least one 3D printing and one CPR-qualified role, but no claim of real credential checks yet.

**Done when:** API can return truthful need quantities and safe public feature summaries; mutations are authorized and auditable.

### Phase 2 — Working map + exact visual semantics

- Implement MapLibre, correct marker shapes and need colors, hover/focus preview, click/tap detail sheet, filter rail and synchronized list.
- Implement `Giving / Volunteering / Both`, skill filters and item filters, radius/viewport, empty state, clusters, keyboard/touch accessibility.
- Display timestamps and provenance; don't show a colored marker for an unconfirmed directory facility.

**Done when:** Test cases prove the map returns the same IDs as list, every symbol/legend mapping is correct, and filters really change backend results.

### Phase 3 — Verified actions and changing map state

- Implement donor pledge and organization receipt confirmation with idempotent transactions and quantity validation.
- Implement volunteer role signups / acceptance, capacity limits and confirmation of attendance; connect to existing assignment system if present.
- Invalidate/revalidate map + feed + details using same canonical ID.

**Done when:** Two concurrent donors cannot claim more inventory than policy permits; receipt changes marker need and impact record exactly once.

### Phase 4 — Niche refinements

- Pantry acceptance windows, accepted substitute items, expiration/freshness reminders.
- Skill qualifications and work modality; short micro-volunteering opportunities.
- Optional donor-to-pantry delivery handoff with three-party consent.
- Gamification using only organizer-verified outcomes; group challenges that reward collective impact.

**Done when:** A fully demonstrated pantry-goods + qualified-volunteer + delivery scenario succeeds without revealing private addresses or granting fake points.

### Phase 5 — Pilot + polish

- Invite one or two consenting local partner groups to confirm their *own* needs and test the publishing flow; don't present fictional data as real.
- Run a usability test with desktop + mobile + keyboard-only.
- Measure time to find a fitting opportunity, success of signup/pledge flow, and whether details prevent avoidable wasted trips.
- Demo with synthetic data if partner permissions or confirmed needs are unavailable; label it plainly.

**Done when:** Reproducible 90–120-second demo, reliable app, protected data, and actual evidence for any user-impact claims.

---

## 11. Test specification (must automate)

### Domain/unit

- Triangle only if `kind = giving`; circle only if `kind = volunteer`; both can share one location.
- Red/amber/green thresholds exactly match documented rule; stale/unknown are gray; fulfilled/expired absent from active search.
- Unit conversion cannot mix `boxes` with `pounds` without explicit validated conversion; reject negative quantities.
- Reconfirming a need requires authorized role and should not be caused by unrelated cosmetic edits.
- Skill filters OR within selected group, AND with time/radius/verification; specialized credential constraints not implied by simple skill text.
- `Only Giving`, `Only Volunteering`, and `Both` produce expected category counts.
- GeoJSON coordinates are `[longitude, latitude]`; invalid coordinates rejected.
- Pledges and receipts use legal state transitions. Delivery/attendance verification is idempotent.

### Integration / security

- Two concurrent quantity pledges never oversubscribe an accepted capacity; clear 409 reconciliation.
- User from organization B cannot edit opportunity A; public read cannot access private pickup address or credential file.
- Panning and filters don't cause complete database scan; query plan uses spatial index for expected access pattern.
- `Search this area` stops previous requests and discards late responses.
- Map tile errors show a usable list view rather than blank UI.
- Different UI surfaces display consistent canonical opportunity status after mutations.

### E2E and accessibility

- Desktop hover reveals preview; click opens complete details; keyboard focus/Enter and touchscreen tap provide equivalent access.
- Map/list filtering stays in sync; selected list row highlights correct map marker.
- Colorblind usability: shape and textual need labels remain understandable without colors.
- Organization updates need → public marker freshness and quantities update → donor commits → organization confirms receipt → verified impact appears.
- Existing app’s feed, projects, existing signups, auth and gamification still pass regression tests.

---

## 12. Codex implementation instructions / AGENTS.md amendment

**Important:** The earlier RelayGraph `AGENTS.md` included `geolocation` as out of scope. This **explicit newer product request supersedes that older out-of-scope item for the public opportunity map only**. It does *not* authorize publishing anyone's private address or expanding to emergency dispatch.

Add the following to the repository's existing `AGENTS.md`, adapting naming to current code:

```md
## New priority: Community Resource & Volunteer Map
- Read `docs/COMMUNITY_RESOURCE_MAP_EXPANSION.md` before any map, discovery, organization, volunteer, donation, or skill-matching changes.
- Preserve all existing social feed, groups, projects, auth, volunteer assignments, optimizer, and gamification. Extend canonical entities; do not create duplicate opportunity state.
- Implement giving as triangle markers and volunteering as circle markers. Marker color is exclusively current verified need level: red high, amber medium, green low, gray unknown/stale. Shapes, legends, and list view must remain accessible without color alone.
- Show hover/focus short previews and click/tap full details. Map and list must use the same backend filters and record IDs.
- Default to showing both kinds; support giving-only and volunteer-only, skill filters (Python, tutoring, teaching, CPR, 3D printing, physical labor, etc.), requested-item categories, verified-only, radius, date and urgency.
- Map location is public authorized organization/event location or appropriately generalized area, never a public user's private address.
- Do not infer real-time food shortages from directories, scrape unlicensed listings, fabricate need quantities, or treat donation pledges as received goods.
- Extend existing Supabase/RLS policies, migrations, audit logging, and real signup/confirmation flows. No demo-only front-end interactions passed off as functioning features.
- Inspect current repository and tests first; implement vertical slices with unit, integration, E2E and accessibility coverage. Document actual limitations and changes per milestone.
```

### One copy-paste Codex task

```text
Read AGENTS.md and docs/COMMUNITY_RESOURCE_MAP_EXPANSION.md in full. Inspect the existing application and record which current features/tables can be reused. We are EXPANDING the current social volunteering app, not rebuilding it.

Implement the Community Resource & Volunteer Map specification in vertical phases, beginning with an integration plan and Phase 1/Phase 2: canonical giving/volunteer opportunities with verified source/freshness, PostGIS-backed map search, MapLibre map, triangle/circle marker semantics, red/amber/green/gray need coloring, hover/focus previews, click/tap full detail drawer, both/giving/volunteering toggles, skill category filtering, item category filtering, and synchronized accessible list view.

Then implement real pledge/receipt and volunteer signup/attendance transitions with RLS, idempotent transactions, audit events and data consistency across the existing feed and map. Preserve existing volunteer matching and gamification, but award verified impact only when confirmed by an authorized organizer.

Do not assume our repository is empty. Do not destroy old data, deploy, push remote branches, overwrite existing modules, or invent external data. Use sourced facility information only as directory locations; only organizer-confirmed requests may show current need. Implement and run real tests; report changed files, migrations, manual setup, tests run, remaining blockers, and next steps.
```

---

## 13. Final acceptance checklist

- [ ] Existing social/media, volunteer/projects, gamification and auth remain functional.
- [ ] One canonical opportunity object powers map, details, feed, alerts and signup.
- [ ] A facility can have both triangle and circle opportunities with independent need colors.
- [ ] Giving-only, volunteering-only and both filters work; skill/item filters work on real data.
- [ ] Hover/focus preview is compact; click/tap opens full details with action, logistics and provenance.
- [ ] Detailed pantry needs use real organization-confirmed item names, counts, units and accepted conditions.
- [ ] Needs update after verified receipt/attendance, not mere interest or likes.
- [ ] Urgency scoring is auditable; stale/unknown isn't mislabeled low-need.
- [ ] No private home addresses, minor profiles, credentials or unauthorized organizer data leak publicly.
- [ ] Map and list have equivalent functionality on desktop/mobile/keyboard.
- [ ] DB enforces capacity, authorization, idempotency and audits.
- [ ] A reproducible example proves giving + volunteering + specialized skill + verified impact.
- [ ] Demo fixtures are clearly labeled; any real-world success claims are supported.

---

## 14. Research/reference links (consult for real implementation)

These references substantiate infrastructure and competitor context; they **do not** provide actual current need quantities for any specific pantry.

**Mapping and databases**
- MapLibre GL JS, clustering: https://maplibre.org/maplibre-gl-js/docs/examples/create-and-style-clusters/
- MapLibre GL JS, examples: https://maplibre.org/maplibre-gl-js/docs/examples/
- Supabase PostGIS guidance: https://supabase.com/docs/guides/database/extensions/postgis
- Supabase Row Level Security: https://supabase.com/docs/guides/database/postgres/row-level-security
- OpenStreetMap tile use policy: https://operations.osmfoundation.org/policies/tiles/
- Public Nominatim restrictions: https://operations.osmfoundation.org/policies/nominatim/
- OpenStreetMap data/license considerations: https://osmfoundation.org/wiki/License/Licence_and_Legal_FAQ

**Food bank/pantry discovery, not live shortages**
- Feeding America food-bank locator: https://www.feedingamerica.org/find-your-local-foodbank
- Feeding America free food help: https://www.feedingamerica.org/need-help-find-food
- USDA donation/food safety guidance: https://www.usda.gov/about-food/food-safety/food-loss-and-waste/donating
- FDA food donation considerations: https://www.fda.gov/food/retail-food-industryregulatory-assistance-training/key-steps-donating-food-retail-food-establishments

**Relevant existing products (do not claim these workflows are unprecedented)**
- PantryLink: https://pantry-link.org/
- PantryDonate: https://www.pantrydonate.com/download
- MealConnect: https://www.mealconnect.org/
- NeedNoMore: https://neednomore.com/

**Qualifications**
- American Red Cross certificate verification: https://www.redcross.org/take-a-class/digital-certificate

**Practical note:** Validate current provider APIs, pricing, license terms, and partner permission before implementation; preserve legal attribution and avoid unsupported scraping.
