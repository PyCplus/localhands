# Community Resource Map implementation

The map gives residents one place to find current pantry requests, skilled volunteer roles, equipment loans, and transport shifts. Projects remain the source for descriptions, supply and role IDs, commitments, receipts, attendance, and impact. One project can produce a giving triangle and separate volunteer circles. Every marker links to the existing listing and uses the same actions as Discover.

| Capability | Starting point | Implementation |
| --- | --- | --- |
| Public listings and sharing | Existing project visibility, detail, save, and links | Add verified organization publishing from the hosting panel |
| Pledges, receipts, signups, attendance | Existing revision checks, host authorization and immutable contribution keys | Preserve transitions and expose separate public counts for pending and verified quantities |
| Skill matching | Existing taxonomy and recruitment solver | Add targeted skills and a manual confirmation check for qualified roles |
| Public location search | Existing city and region plus approximate coordinates | Add a shared map and list query with indexed bounds in PostgreSQL |
| Trust and freshness | Existing organizer permissions | Add operator-reviewed organization claims and explicit seven-day reconfirmation |
| Hacker demo | Existing private simulation and synthetic organizers | Extend the same fixtures and receipt workflow to the map |

Publications contain the organization association, public logistics and approximate area coordinates. The map rounds independently entered venue coordinates and uses them only after deliberate organizer consent. A publication is discoverable only while its project is public and its owner’s organization is approved. Never read private profile addresses or coordinates for a public marker. Checked credentials mean the organizer reviewed proof for that role. LocalHands does not store certificates or infer verification from profile skills.

The server uses separate shortage and reservation counts. Giving shortage uses verified received units per item. For each supply line, blend the fraction missing (55%) with outstanding units divided by outstanding units plus five (45%). Average the largest line score and the mean line score so that a bottleneck remains visible without adding unlike units. Volunteer shortage uses the fraction of places unfilled and the outstanding volunteer minutes at the same weights, using 120 minutes as the scale instead of five items. Confirmed and attended places count toward coverage. Pending requests and invitations are shown separately. The score is 50% shortage, 30% deadline pressure in the final 72 hours, and 20% organizer priority. Scores 0–33 are low, 34–66 moderate, and 67–100 high. After seven days without explicit reconfirmation a listing is gray. Expired and fulfilled results are suppressed. Links and contribution histories stay available through the canonical listing.

MapLibre uses OpenFreeMap's Liberty style with attribution. Camera changes animate unless reduced motion is enabled. Markers follow the camera during movement and regroup after it settles. Public venue addresses supplied by the host can be opened on OpenStreetMap. The map JavaScript and its same-origin worker load when the map opens. The list remains available if map tiles or WebGL fail. Live map queries use a private PostGIS index. SQLite uses equivalent filtering for local and demo sessions.

Hosts can leave all location fields empty for community events and goals. Discover lists requests without a published area after local matches. Radius searches only show results with a known distance. Skill and interest recommendations can surface an event with no published area and identify its travel distance as unconfirmed. Nearby recruitment and resource map publication still require a known area. Hosts can choose **Confirmed volunteers only** when sending an announcement from the hosting panel.

## Review and publish a real organization

1. Apply `20261117233647_community_resource_map.sql` to the private Supabase schema, then restart the API. Use the project’s administrator migration connection and its PostGIS `extensions` schema. Existing community flows can run before the map migration. Hosted data-role privileges stay limited to the private schema.
2. An organizer creates a public community goal or event with supplies, roles, or both, then requests review under **Hosting panel → Community resource map**. A LocalHands operator confirms the organizer represents the group using contact information already published by the organization. Review public drop-off arrangements and the venue or general area.
3. Use the private database to find the approved claim in `relaygraph.resource_organizations` and record its approval. Match the exact `owner_id` and reviewed name. Run the update as an operator, with the placeholders replaced using bound parameters. Revoke approval by setting `verified_at` to `NULL`. Changing the organization’s name, type, or website sends it back to review and removes its existing map publications.

   ```sql
   update relaygraph.resource_organizations
   set verified_at = to_char(current_timestamp at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS') || '+00:00'
   where owner_id = :reviewed_owner_id and name = :reviewed_name and verified_at is null;
   ```

4. The host reloads the hosting panel and publishes the current supplies or roles with a deadline, public instructions, and explicit location consent. Use the existing supply instructions to list accepted conditions, substitutions and loan pickup or return arrangements. Confirm each receipt using actual quantity. Confirm an equipment return separately when it happens.

## Pilot boundaries

The first release covers organizer-published needs and does not ingest facility directories, store credential documents, or expose residential pickup. Delivery discovery uses consent-based transport roles for organizer-managed public handoffs. Three-party pickup agreements, ZIP/address geocoding, automated review and partner analytics remain later work. The practice map uses fictional requests in a private session. No live partner needs or impact are claimed.
