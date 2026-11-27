# LocalHands

**Tagline**  
Turn community needs into coordinated action.

## Inspiration

A food drive can have plenty of willing volunteers and still stall because nobody has the right supplies, a shift loses its lead, or people can't tell what has already arrived. We built LocalHands to help organizers and neighbors coordinate those details in one place.

## What it does

Neighbors can find local opportunities and offer time, skills, or supplies. Organizers review applications, track received goods and confirmed volunteers, and see which dependencies still block the work. After the event, hosts verify what actually happened. Volunteers can see their verified time in a private Service Passport.

## How we built it

The web client uses TypeScript, React, Expo Router, and Leaflet. FastAPI and SQLAlchemy handle application permissions and transactions. The hosted app uses a private Supabase PostgreSQL schema. The guest demo runs in an isolated temporary SQLite workspace with fictional people and events. Docker and Caddy serve the web app.

We use Google OR-Tools CP-SAT to propose assignments and recovery options. The solver checks constraints such as required skills, availability, capacity, and overlapping commitments where schedules are recorded. It preserves unaffected commitments. An organizer reviews the proposal before inviting a replacement, and the volunteer then chooses whether to accept.

## What makes it different

Mission Control shows why the work is blocked. For a kit drive, the contribution preview calculates the effect of more supplies using the recipe and received, unused, unreserved stock. An offer stays a promise until someone records receipt. The kit count becomes a verified outcome after the host checks the finished kits. The same distinction applies to people. A role recommendation can lead to an application, an accepted place, and verified service.

## What we learned

We had to model pending offers and confirmed contributions separately. Counting promises as inventory can make an organizer believe they can start packing too soon. We also had to protect existing assignments during recovery. The optimizer can cover an opening while leaving other volunteers' commitments fixed.

## AI and asset disclosure

Codex and ChatGPT assisted with planning, interface and code changes, tests, debugging, and submission materials. The contribution calculations and assignment solver run on deterministic application code and OR-Tools. The demo uses labeled fictional fixtures. The task planner supports manual plans and an example template.

Before submitting, add the other AI tools the team actually used, any significant pre-event code or designs, credits for major outside imagery and resources, and what each team member reviewed or implemented. Confirm team names and roles with each member.

## Demo and evidence

- [Live LocalHands](https://localhands.ameliorateconditions.com/)
- [Verified public sandbox entry](https://localhands.ameliorateconditions.com/demo)
- [Explore the sandbox](https://localhands.ameliorateconditions.com/demo?sandbox=1) or [watch the guided story](https://localhands.ameliorateconditions.com/demo?demo=1). Choose **Show me around** inside the sandbox for hands-on guidance.
- Describe all sandbox examples as fictional. Add real pilot observations only after a participant has tried the workflow and given any necessary publication permission.

## 1 minute 50 second recording plan

| Time | Screen and action | Suggested narration |
| --- | --- | --- |
| 0:00–0:12 | Open the homepage and open the sandbox. | LocalHands gives neighbors one place to see what needs doing and what has already been done. |
| 0:12–0:29 | Open the map, then view the pantry role. | On the map we can see published requests. To help at the welcome table, I ask the host for a place. |
| 0:29–0:45 | Request the role and let the practice host confirm. | The host reviews my request. My place is now confirmed. |
| 0:45–1:05 | Open the kit preview and compare notebook and pencil sets. | The recipe shows which supplies are holding up the welcome kits. Combining the two donations can make more kits possible. |
| 1:05–1:28 | Simulate a cancellation, inspect recovery, and invite a backup. | The solver proposes eligible replacements and keeps existing commitments. Sending the invitation leaves the decision with the volunteer. |
| 1:28–1:50 | Verify attendance and open Service Passport. | The host verifies the time after the work takes place. This is fictional practice data. You can try the same workflow from the project link. |

Keep the fictional demo label visible in the recording. The screenshots should show the map, a real result from the Finder or its honest empty state, the computed contribution preview, recovery, and a verified record. Add a video link after recording and review.

Earlier fictional rehearsal captures are available for drafting the submission. Refresh them against the final deployed build if the interface has changed.

- [Combined supply preview](screenshots/combined-contribution-preview.jpg)
- [Replacement candidate after a cancellation](screenshots/localhands-recovery.jpg)
- [Completed campaign and host-reviewed outcome](screenshots/mission-connected-outcome-desktop.jpg)
- [Verified service in the Service Passport](screenshots/service-passport-desktop.jpg)

## Submission review

- The event overview lists November 30 at 12:00 a.m. Pacific, or 3:00 a.m. Eastern. The full rules list noon Pacific. Use the earlier deadline. [Event overview](https://csc-winter-sparkathon.devpost.com/) · [Official rules](https://csc-winter-sparkathon.devpost.com/rules)
- Confirm team names, credits, and the source link or files the team can share.
- The Innovation Award opt-in requires a publicly viewable project and permission for CSC to feature it. The team must make that choice when submitting. [Official rules](https://csc-winter-sparkathon.devpost.com/rules)
