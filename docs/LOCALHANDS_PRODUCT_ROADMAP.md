# LocalHands product roadmap

**November 20, 2026 · Current milestone guide.** Start with school service clubs and small community organizations that run a recurring program together. Their weekly question is concrete. Can we run Saturday's session with the people, materials and preparation we actually have? Give the volunteer an equally useful answer to “What could I do with the time and transportation I have?”

**Release status.** All six milestones have local software implementations. The release image has also run the two-account workflow against a disposable PostgreSQL database using the restricted application login. Public HTTPS, hosted authentication and mail, and independent participant observations still need the live environment. See [release instructions](web-deployment.md) and [implementation evidence](implementation-status.md).

## What the app can already do

The inventory below reflects the November 20 workspace. The [implementation record](implementation-status.md) documents local browser and API checks, the [release audit](release-audit.md) covers operational checks, and the [platform audit](m8-platform-audit.md) records build limits.

| Workflow | Existing foundation | Boundary that matters for planning |
| --- | --- | --- |
| Find people and needs | Accounts and onboarding, location preferences, map and list discovery, saved opportunities, skill recommendations, ranked priorities, similar ideas, followers and an idea-to-outcome trail | Someone can find a nearby event and still be unable to afford the trip or stay for the whole shift. |
| Form a team | Small help requests, dated events and flexible goals, friend crews, inboxes, scoped announcements, reminders, role applications, confirmation and preparation checklists | Reusable organizational onboarding and qualification renewal are distinct from a post-acceptance checklist. |
| Plan and recover | Editable task dependencies, capacity-constrained matching, Skill Missions, batch proposals, standby recruitment, cancellation recovery with preserved commitments and explanations | A campaign repair and a multi-mission staffing proposal exist. Comparing simultaneous rescue options across shifts is a further decision. Check live planning-provider evidence before demonstrating AI generation. |
| Run the day | Safe event duplication, recurring series, eligible FIFO waitlists, time-limited offers, calendar export, delegated staff, rotating onsite check-in, roster, withdrawal notes and no-show follow-up | A volunteer-owned phone and a host-operated shared arrival station are different onsite workflows. |
| Coordinate tangible resources | Pantry acceptance rules, multi-item pledges, kit recipes, equipment custody, donation transport, preparation gates, partner dependencies and Mission Control | Estimated material capacity, goods actually received and kits actually checked each have their own meaning. |
| Show the result | Host outcome reviews, verified hours and corrections, Service Passport, printable receipts, organizer reports and CSV, badges, Community Points, rankings and consented pilot feedback | Current organizer reports establish a baseline for comparing administrative effort and completed outcomes across programs. |
| Reach users | Responsive web app, account-free fictional demo, native client work and Windows shell | Public two-account operation, a real partner pilot and installation of platform binaries need separate evidence. |

## What people report

| Research finding | Product decision to test |
| --- | --- |
| Among US youth who had never volunteered, 53% cited difficulty finding opportunities, 52% insufficient time and 39% transportation. The national study covered ages 12–25. [Gallup and The Allstate Foundation, p. 9](https://www.gallup.com/file/analytics/702665/Gallup_Allstate_Foundation-Youth-Services_Report.pdf) | Let a student start with “one hour, reachable by bus” and reach a real opening. Measure whether they can decide before contacting the host. |
| In NCVO's British survey, 34% of non-volunteers cited reluctance to make an ongoing commitment. Worry about being out of pocket rose from 5% in 2019 to 14% in 2023. [NCVO, Time Well Spent](https://www.ncvo.org.uk/news-and-insights/news-index/time-well-spent-2023/at-a-glance/) | Make one-off participation, likely costs, supplied equipment and the host's expense policy visible at the role level. |
| Participants described barriers from inaccessible venues and information, and variation in the kind and timing of work they could undertake. [NCVO, diversity and volunteering](https://www.ncvo.org.uk/news-and-insights/news-index/time-well-spent-diversity-and-volunteering/6-what-are-the-key-issues-and-learnings/) | Let hosts describe the work and venue in concrete terms. Let volunteers filter privately without disclosing a diagnosis. |
| VolunteerPro's 2024 manager report ranked recruitment first at 31.3%. Coordinators also described scheduling, shift coverage and competing demands on their time. [Volunteer Management Progress Report](https://s3.amazonaws.com/kajabi-storefronts-production/file-uploads/sites/60619/themes/1474670/downloads/d43b23d-dd71-4a42-e2ff-ac2c1a66d3_2024_VMPR_Report.pdf) | Time a coordinator handling two cancellations. Count manual searches, individual contacts and shifts successfully covered. |

These studies describe different populations. The proposed features and success thresholds below are LocalHands hypotheses. Use observed club and nonprofit workflows to decide which ones earn further investment.

## Competitive baseline

Compare a job someone can finish in each product. Vendor documentation establishes advertised capabilities. Comparative speed and usability need hands-on measurement.

| Documented competitor workflow | LocalHands today | Next practical parity target |
| --- | --- | --- |
| POINT lets volunteers use a shared kiosk, with optional same-day registration and non-event time tracking. [POINT kiosk guide](https://support.pointapp.org/knowledge/how-do-volunteers-check-in-using-a-kiosk) | Confirmed people can check in by code and staff can mark attendance. | Shared-device arrival and supervised walk-in registration with capacity checks. |
| Better Impact offers application tracking, e-learning, scheduling, communications and reporting. [Better Impact buyer guide](https://betterimpact.com/hubfs/VMSbuyersguide.pdf) | Applications, schedules, targeted messages and exports exist. Hosts can review specialist evidence. | Reusable role applications, orientation and scoped training records with renewal dates. |
| GivePulse documents configurable mobile attendance and hour verification, plus registration questions and individual impact submissions. [Attendance settings](https://support.givepulse.com/hc/en-us/articles/47799991915539-Configure-Mobile-App-Settings-for-Events-Admins) · [Participant workflows](https://learn.givepulse.com/blog/iphone-android-givepulse-mobile-app-2-0) | LocalHands verifies actual minutes, supports disputes and prints individual receipts for project work. | Let a student submit service performed outside a listed event to a willing reviewer, then include verified service in one transcript. |

## Implementation milestones

### 1. Make the first hosted program reproducible

Give one school organizer and one volunteer separate sessions on the public build. Run signup and password recovery to controlled inboxes, create a shift, fill and release its last place, approve a replacement and verify actual service. Exercise simultaneous responses against hosted PostgreSQL, reload both sessions, and check that a fresh demo visitor stays isolated. Record build, devices, delivery results and rollback procedure. Use the existing release and pilot checklists.

**Exit evidence.** Both people can reproduce the workflow from a fresh link. A tester can retrieve the receipt after signing in again. Record failed steps explicitly. This is the release prerequisite for measuring real adoption. Local work on milestone 2 can proceed alongside it.

### 2. Show which openings a person can actually take

Extend each role with expected duration, one-off or recurring commitment, remote or onsite participation, physical tasks, venue access, public transit notes, equipment provided and a host-declared expense policy. Distinguish unknown details from confirmed availability. Let hosts reuse the fields when duplicating a program. Add a time-budget filter in Discover and explain why a result fits, linking directly to the existing application. Keep private meeting instructions in participant messages.

**Acceptance scenario.** A student with 45 minutes, no car and no money for supplies finds a one-off library role and explains how to get there, what to bring and who confirms attendance. A role with unknown travel details invites a question. Test on a phone and keyboard. Proposed pilot target is four of five first-time testers completing this task unaided in two minutes. Ask those who abandon which missing fact changed their decision.

### 3. Qualify once for recurring work

Give a reviewed organization a versioned role intake template with short questions, orientation material, a completion check and an optional renewal date. Start with one library's reading-helper orientation. Link the resulting staff review to existing skill evidence with the volunteer's consent. In the application queue, show only what this reviewer needs and what the applicant still has to do. Limit reusable records to the agreeing organization and role scope.

**Acceptance scenario.** A returning helper applies to a second session without repeating current orientation. An expired or materially revised requirement triggers a visible renewal. Revocation immediately closes staff access. Compare repeat questions and staff minutes per approved returning helper across two occurrences.

### 4. Open the door to walk-ins and outside service

Build the arrival station first. A delegated helper opens a single-event session on a shared tablet. A registered volunteer presents a private code. A walk-in requests an available place or joins the waitlist. Clear the display after each person. Reuse attendance, seat reservations and the normal host verification flow.

Add outside-service claims as a separate deliverable. A volunteer enters the activity, actual minutes and participating organization. An authorized organization reviewer can request a correction, decline or verify. Issue a stable receipt for verified work and retain the existing dispute path. Check overlapping or duplicate claims before awarding credit.

**Exit evidence.** Two devices competing for the final place produce one reservation. A second person at the tablet cannot read the first person's details. Arrival alone earns zero hours. Retrying verification of an outside claim produces one ledger entry. Ask a school coordinator to review the resulting transcript before claiming it satisfies a school's requirements.

### 5. Compare recovery plans across a whole program

Let a coordinator preview repairs when two simultaneous programs lose qualified volunteers. Extend the existing bounded solver with shared candidate availability, travel allowances, waitlist precedence and contact limits. Freeze accepted roles. Compare feasible proposals by critical requirements covered, invitation count and disruption. Show the constraint behind an uncovered role, the inputs' revision and any solve time limit. Reuse the existing invitation and acceptance flows.

**Acceptance scenario.** Two library branches need a driver and a packer. One person can do either job and a second can only pack. The preview shows why offering the driver role to the first person can cover both shifts. If the second declines, show the remaining gap. Before sending, recheck all affected projects and candidates. Two coordinators approving competing plans must see a conflict or a fresh proposal. Compare coverage, host time and contacts per filled role against today's one-shift-at-a-time workflow on the same fixtures.

### 6. Give the neighborhood a reusable record of what worked

Connect the existing idea trail, partner evidence, event duplication and outcome review. After a campaign, offer a host-reviewed public result card showing the resident's original need, actual receipts, checked outputs, remaining need and an optional partner comment. Add **Run this again** to turn a successful result into a private draft with the recipe, role descriptions and public preparation steps. Each new host reviews requirements and secures fresh commitments.

**Acceptance scenario.** A second club takes a completed five-kit library drive and plans a ten-kit drive. It can see which ingredient limited the first run and what the partner verified. The new event starts with zero people, stock and earned hours. Corrections flag the original card for review. Measure time to a usable draft and whether the receiving club can explain the difference between an offered item and a delivered kit.

## How to choose the next investment

For the hackathon, demonstrate milestones 2 and 5 around the same library program and show its verified outcome. For the first partner, prioritize milestone 3 if repeat onboarding consumes staff time, or milestone 4 if arrivals and service verification dominate. Pick one using observations. Keep compiled mobile and Windows release checks on the [platform release checklist](release-checklist.md).

Recruit a willing service club, a recurring-program coordinator and several first-time volunteers. With permission, observe their last real signup, cancellation and report using their current tools. Record elapsed time, people contacted, repeated fields and unresolved questions. Repeat the same tasks in LocalHands with comparable roles. Report counts and exceptions alongside timings. Measure outcomes for volunteers who decline or abandon as well as those who finish. Publish claims of improvement only for workflows that the comparison supports.
