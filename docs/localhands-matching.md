# LocalHands volunteer matching

## Implementation sequence

1. Rename the product, Expo metadata, API title, and current documentation to LocalHands. Keep existing database names, cookie keys, and provider identity issuers compatible with saved accounts.
2. Add an explicit volunteer matching preference, availability switch, and maximum effort per opportunity. Store an indexed search profile and skill postings when the volunteer saves their preferences. Existing users start with matching disabled.
3. Retrieve candidates using indexed skill intersection and locality predicates. Check every required skill, distance, capacity, existing project involvement, recorded event overlaps, and previous withdrawals. Keep addresses and coordinates private.
4. Jointly allocate vacant role places with OR-Tools CP-SAT. First maximize coverage, then maximize fit while preserving that coverage. One person can receive at most one proposal in a project. Use bounded candidate pools and a shared one-second solve budget. Expose honest solver status, input revision, scope, and explanations.
5. Give volunteers a personalized list of suitable public opportunities. Give hosts a reviewable recruitment panel. Organizer approval creates an in-app invitation. Only the recipient can accept or decline, and dated events require an explicit availability acknowledgment.
6. A withdrawal or decline automatically recalculates the affected project's vacant roles in the same revisioned transaction and notifies its host in-app. Keep existing invitations and confirmed places fixed. Exclude people who already withdrew or declined the unchanged role.
7. Verify candidate exclusions, a case where greedy matching loses coverage, privacy, stale proposals, invitation ownership, repeated responses, and recovery. Apply the additional private tables to the existing Supabase project and verify its policies.

## Algorithm and scope

The skill posting table uses a composite primary key starting with the skill identifier. SQL intersects these postings for required skills before loading profiles. Locality and availability indexes narrow the search. Exact spherical distance is checked after retrieval. Each role examines at most 200 profiles and retains its best 20 eligible candidates with a bounded heap. The solver handles the resulting sparse candidate-role graph rather than a full cross-product of all users and opportunities.

For every eligible role-person edge, binary x means a proposed invitation. The sum for each role cannot exceed its uncovered places, and the sum for each person cannot exceed one. Confirmed places, pending requests, and existing pending invitations reduce vacancies and are preserved. The first solve maximizes the number of covered places. Only a proven optimal coverage is frozen before optimizing the sum of fit scores. A feasible result is labeled as feasible when optimality is unproven.

Maximum effort is per opportunity, with existing task and role reservations counted once. Known overlapping dated events are excluded. External calendars and a universal weekly schedule remain outside the model. Recommendations are estimates that still require volunteer confirmation.

The model also limits proposals for new participants to the remaining project member capacity, including outstanding invitations. This keeps suggestions feasible under the current twenty-member project limit. Existing pending role invitations reserve effort in the task optimizer and are removed from those reservations when accepted, declined, or canceled.

Profiles without coordinates use a matching city and compatible region/country. Coordinates use the volunteer's own radius. Hosts receive names, relevant declared skills, coarse locality, and fit explanations only for volunteers who opted in. Volunteers can turn matching off at any time. Invitations are revalidated against current profile and project data before being sent or accepted.

The initial implementation computes bounded recovery synchronously in the API worker after the explicit cancellation. The saved cancellation, recruitment result, and host notification commit atomically with the project revision. Process crashes cannot leave an untracked background search. Other projects and saved proposals are rechecked when opened or acted on.
