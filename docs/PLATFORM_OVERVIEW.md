# LocalHands

**Turn community goals into coordinated action.**

Platform overview · November 19, 2026

## 1. What the platform does

LocalHands helps people identify community needs, find a useful way to contribute, coordinate the people and supplies involved, and recognize completed work.

A resident can suggest something their neighborhood needs, offer a small amount of help, volunteer for an event, contribute supplies, or use a specific skill. An organizer can turn that need into a project, recruit suitable people, communicate with participants, and track what actually gets done. Community organizations can also coordinate pantry requests, school supply kits, equipment loans, and donation deliveries.

The platform connects these activities through shared profiles, opportunities, messages, commitments, and contribution records. A community idea can become an event, the event can recruit volunteers and supplies, and its verified outcome can appear in participants' impact history.

## 2. Who it serves

| Person or group | What they can accomplish |
| --- | --- |
| Residents | Suggest local improvements, ask for a small hand, and find ways to help nearby. |
| Volunteers | Find opportunities that fit their skills, interests, location, and capacity. |
| Event organizers | Recruit people, fill roles, request supplies, send updates, and confirm contributions. |
| Schools, clubs, libraries, and nonprofits | Coordinate workshops, service projects, and specific skilled assignments. |
| Reviewed community organizations | Publish resource needs and use specialized pantry, transport, and equipment workflows. |

## 3. The main experience

### Discover a way to help

People can browse published opportunities before creating an account. Search supports locality and opportunity filters. Signed-in members can save opportunities and receive recommendations based on their declared skills, interests, availability, and matching preferences.

Location setup is optional. Members can use a city, state, or country, or privately provide an address and a search radius. A private home address stays out of public profiles and map markers. An organizer can leave an event's address unpublished and share meeting information with the appropriate participants.

The platform uses **community event** for an opportunity with an exact date and time and **community goal** for one without an exact date and time.

### Join and coordinate

A listing explains its purpose, schedule when applicable, volunteer roles, skill requirements, and requested supplies. Volunteers can request a role or respond to an invitation. Hosts manage approvals and communicate through the hosting panel.

Hosts can send announcements to the full group, specific roles, selected participants, or confirmed volunteers. Participants receive these updates in their inbox. Upcoming event reminders help hosts and volunteers prepare.

### Complete work and receive recognition

Hosts confirm participation, volunteer time, and accepted supplies. Those verified records update impact totals, badge progress, and applicable rankings. Members can see their contributions and display earned badges on an optional public profile.

## 4. Community connection beyond events

### Small requests for help

People can post a smaller request, receive offers, confirm a helper, share restricted meeting instructions, and close the request after confirming the work. This supports contributions that fit into a shorter amount of time.

### Community ideas and priorities

Residents can submit up to three ranked suggestions for their community, edit their answers, and add personal notes to existing ideas. Results show which needs receive the most mentions, with rank points resolving ties.

An idea can become a community priority. People can offer time, supplies, or organizing help, and an organizer can create a linked event or goal. Publishing an outcome connects the original suggestion to the work that followed. A badge recognizes turning community ideas into completed action.

### Friends, messages, and profiles

**Crew Mode** helps friends attend a reviewed organization's public-venue event together. A crew has up to five people. Friends receive invitations and individually choose whether to join. Members can share coarse windows for that event and see where their choices overlap. Each person still applies for their own role, receives a host decision and earns only their own verified service time. Crew membership and availability remain private to opted-in crew members and the host. The feature does not create a public attendance list or new group chat.

Members can connect with other users, accept friend requests, send direct messages, and share opportunities with friends. Confirmed participants can discover people they have helped alongside, subject to their visibility choices.

Optional public profiles showcase an introduction, verified impact, featured badges, and leaderboard standing. Profile visibility, participant discovery, and leaderboard participation have their own controls.

## 5. Intelligent coordination

### Sharing event operations

An owner at a reviewed organization can invite a participant or friend to help staff one dated public-venue event. A coordinator can review ordinary role requests, attendance and actual hours, export the roster and send participant announcements. A check-in helper can see a reduced attendance roster and mark arrivals/departures during the onsite window. The recipient must accept the specific permissions, and the owner can end access. Staff roles do not enroll someone as a volunteer, grant private planning access or let a coordinator approve their own time.

### Mission Control

Each community event or goal has a Mission Control view connecting its existing roles, goods, equipment, deliveries, kit assembly and task prerequisites. It shows what is missing and provides direct actions into the original workflows. Accepted resource coverage and verified progress are separate measures. An invitation is not an accepted place, and a pledge is not a receipt. Stale needs, unresolved custody, cancellations and unfinished prerequisites remain visible.

The host can record whether the target was met, partly achieved, or abandoned. A met outcome requires verified completion of every requirement and a current listing. Completed or abandoned efforts stop new applications and pledges; existing commitments remain intact. Reopening is explicit. Each review preserves an evidence snapshot, and subsequent corrections flag it for review. Sharing the host's explanation is optional.

### Small preparation, connected to a bigger result

A host can connect up to six of their organization’s public Skill Missions to a normal goal or event. A designer’s packing guide or an accessible workshop handout can become a visible prerequisite for the larger effort. The owner can require verified preparation before kit assembly. Volunteers still apply and receive an individual review through the original mission. Parent progress reads that evidence, while hours are recorded once on the source mission. Private submissions stay private. If a source becomes unavailable, the larger effort shows the blocker again.

### See which donation would help most

For kit campaigns, an interactive preview uses the actual recipe and received stock to show what additional supplies would enable. For example, eight notebook sets can limit a campaign with enough folders and pencils for forty kits; receiving sixteen more notebook sets makes materials available for sixteen additional kits. Another limiting component can make a donation’s immediate effect zero. A smaller-target preview also shows the exact remaining gaps. These previews create no pledge or credit, change no target and do not promise people, transport or a safe schedule.

Neighbors can also combine several ingredients in one preview and choose a target to get an exact contribution shopping list. Each item shows its own acceptance checklist. One deliberate offer saves every eligible requested item together, with safe retries and no partial shopping lists. Hosts still review and receive each ordinary item separately, and supply credit follows actual receipt. Already promised quantities may limit what can be offered. The previews use shared community stock, so different people's projected effects are not guaranteed or additive.

### Matching people to suitable work

LocalHands searches opted-in volunteer profiles and checks the requirements of each role. Required skills, availability, capacity, location where relevant, existing commitments, and previous declines affect eligibility. Interests and preferred skills help rank suitable matches.

Hosts receive a shortlist with explanations and can review suggested assignments before sending invitations. Each invited person decides whether to accept. Recommendations and solver proposals require these human decisions before they become commitments.

### Allocating limited volunteer capacity

The backend uses Google OR-Tools CP-SAT, a mathematical constraint solver, to propose feasible assignments. Its models prioritize coverage and then improve assignment quality within the applicable constraints. Cross-mission matching can consider several Skill Missions together so that a flexible volunteer's capacity is used where it is most useful.

Results include explanations and solver status. A result with unproven optimality is identified accordingly. Constraints and capacity limits depend on the workflow. The application checks known scheduled commitments in supported recruitment flows, while the task planner uses a project-specific effort budget.

### Recovering after cancellations

A decline or withdrawal can trigger new host-reviewable suggestions while preserving unaffected commitments. Shift Rescue adds an explicit short-notice volunteer pool, response deadlines, quiet hours, and contact limits for eligible organization-hosted events. The host selects replacement invitations, and a replacement volunteer must accept.

### Planning tasks and dependencies

The coordination workspace supports editable tasks, effort estimates, required skills, and prerequisite relationships. The server validates the dependency graph and prevents task progress from bypassing unfinished prerequisites. The assignment solver allocates tasks within volunteer capacity and supports recovery after a decline.

Live AI-assisted decomposition remains a planned capability. The current planning experience supports manual editing and labeled templates. A live model integration still needs implementation and verification.

## 6. Specialized community workflows

These workflows have local implementations and fictional demonstration scenarios. Some require a reviewed organization.

| Workflow | What it supports |
| --- | --- |
| Skill Missions | A specific deliverable with required or preferred skills, a deadline, work mode, private submission, revision requests, and host verification. Some skills can require an organization review. |
| Shift Rescue | Finding consenting replacement volunteers after a confirmed participant cancels, with expiring offers and fresh eligibility checks. |
| Donation Transport | Linking a goods pledge, receiving organization, and volunteer driver through approval, pickup reports, drop-off reports, and confirmed receipt. |
| Pantry requests | Tracking individual shortages, donation requirements, recipient-approved alternatives, accepted receipts, and request freshness. |
| School supply kits | Defining a recipe, identifying the limiting component, reserving received materials, and verifying completed kits. |
| Pantry campaigns | Connecting supply requests and volunteer roles in one campaign while tracking goods and staffing independently. |
| Equipment library | Publishing available equipment, linking a loan to a borrowing request, reserving quantities for a date window, acknowledging condition, and confirming checkout and return. |

Donation totals distinguish offers, reservations, and actual accepted receipts. Equipment awaiting return or under dispute continues to block availability. Kit progress distinguishes materials that could make a kit from kits that have actually been assembled.

## 7. The community resource map

The map and its companion list show published needs from reviewed organizations. Giving triangles represent requests for goods, and volunteer circles represent requests for work. One campaign can have both shapes, with each retaining its own progress.

Markers communicate need and freshness and link to the same listing and actions used elsewhere in the application. Public locations come from deliberate organizer publication. Available equipment has a separate Equipment library.

The map makes it possible to find a nearby need, inspect its remaining requirements, and open the relevant supply request or volunteer role. A list view also supports browsing when the map is unavailable.

## 8. Recognition and Community Points

Volunteers also have a private **Service Passport** with verified activity dates, roles, hosts, reviewers and unique receipt references. They can download CSV, print a filtered record, submit actual time for a confirmed role, and ask for an incorrect entry to be corrected. Hosts use a filterable roster to mark attendance, review claims, approve actual minutes in bulk and export an event report. Pending claims and arrivals do not earn credit. Disputed time stops counting until resolved; corrections preserve a private review history and update the same contribution record. The transcript does not imply that a school or other institution has agreed to accept it.

**My Schedule** gathers dated commitments, pending applications and events a person hosts. Confirmed events can be downloaded to a calendar. Donation drivers see the trip's own time window. Private meeting messages stay out of calendar exports.

The recognition system includes illustrated badges, progress toward milestones, animated badge reveals, verified volunteer time, participation totals, supply credits, and optional local and global rankings. Reduced-motion behavior supports members who prefer simpler animations.

Community Points currently use verified volunteer minutes and participation. The score uses an integer cube-root growth curve, so additional points generally become harder to accumulate as activity increases. A small guaranteed increment recognizes each further distinct verified effort. Supply contributions have separate credits and badge progress.

Community Points act as a reputation score for contribution. Badges also recognize different kinds of involvement, including small acts of help and organizing an outcome around a community idea.

## 9. The account-free sandbox

Judges and visitors can enter a sandbox without supplying an email address or password. It contains fictional people, opportunities, skills, messages, and resource needs.

The sandbox uses the application's normal pages and workflow routes. Optional practice controls let a visitor simulate the other participants' actions, such as a host confirming attendance, a volunteer canceling, a donor recording a handoff, or a lender approving a loan. A header identifies the sandbox experience.

Visitors can explore signup for a role, announcements, verified participation, rewards, community ideas, hosting, replacement recruitment, and the specialized resource workflows. Sandbox records remain isolated from real accounts and public contribution totals.

## 10. An example connecting the features

1. Residents identify a lack of free programming activities through Community ideas.
2. An organizer creates a workshop event with teaching, setup, and outreach roles, plus requests for materials and a projector.
3. LocalHands recommends suitable opportunities to volunteers and gives the organizer a shortlist of opted-in candidates.
4. The organizer sends invitations, and volunteers accept their roles.
5. An eligible organization can request an available projector through the Equipment library and complete the lending process.
6. If a confirmed teacher cancels, LocalHands proposes replacements for host review while retaining other commitments.
7. The host sends preparation information to the relevant roles and confirms actual participation afterward.
8. Participants receive verified impact credit and any earned badges. The organizer can post an outcome linked to the original community idea.

This is an illustrative use case. The current demonstrations use fictional activities and participants.

## 11. Current delivery and future direction

The current product is a responsive web application backed by a persistent API and database. It includes real account and shared community workflows alongside the isolated sandbox. The latest local verification recorded 120 passing backend tests, a successful web build and type check, demo checks, and browser walkthroughs.

Supabase PostgreSQL support and a Supabase Auth adapter exist. Resend email delivery was verified in a controlled test for confirmation, password recovery, an opted-in message alert, and an event reminder. Public deployment, account migration, worker configuration, and deployment of the latest expansion migrations still require completion and verification.

The [competitive product strategy](COMPETITIVE_PRODUCT_STRATEGY.md) prioritizes live release verification and one safe partner pilot after the connected Mission Control journey. Event-scoped coordinator and check-in helper roles now work through recipient-approved invitations. Organization-wide staff administration, cross-organization requirement links and richer shift scheduling remain pending. Other niche ideas remain a screened backlog. Advanced transport routing and specialized accessibility/public maintenance workflows require additional provider or partner inputs.

The intended distribution includes web, iOS, Android, and Windows. Native mobile screens, installable builds, the Windows installer, and app store publication remain roadmap deliverables.

## 12. Further project detail

- [Feature progress tracker](FEATURE_PROGRESS_TRACKER.md) records expansion milestones and remaining work.
- [Implementation status](implementation-status.md) records verification and deployment history.
- [Demo walkthrough](demo-script.md) explains the available demonstration scenarios.
- [Architecture](architecture.md) explains the application structure.
- [AI-use disclosure](ai-disclosure.md) documents AI assistance and product integration status.
