from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, payload, signup
from test_delivery import transport_action
from test_preparation_impact import link, preparation
from test_recruitment import find, invite, isolated_candidate_pool, searchable
from test_resource_map import approved, publish
from app.main import app


def test_recovery_endpoint_enforces_organizer_only_authorization():
    host, owner = account('Recovery auth host')
    approved(host, owner)
    volunteer, _ = account('Recovery member')
    outsider, _ = account('Recovery outsider')
    pub = create(host, visibility='public', roles=[
        {'id': 'welcome', 'title': 'Welcome desk', 'description': 'Greet guests.', 'minutes': 60, 'slots': 1, 'skills': []},
    ])
    priv = create(host, visibility='private', roles=[
        {'id': 'priv', 'title': 'Private role', 'description': 'Private work.', 'minutes': 60, 'slots': 1, 'skills': []},
    ])

    s_row = signup(volunteer, pub, 'welcome')
    assert action(host, pub, 'confirm_role', {'signup_id': s_row['id']}).status_code == 200

    assert TestClient(app).get(f"/v1/projects/{pub['id']}/recovery").status_code == 401
    assert outsider.get(f"/v1/projects/{priv['id']}/recovery").status_code == 404
    assert outsider.get(f"/v1/projects/{pub['id']}/recovery").status_code == 403
    assert volunteer.get(f"/v1/projects/{pub['id']}/recovery").status_code == 403
    assert host.get(f"/v1/projects/{pub['id']}/recovery").status_code == 200


def test_recovery_separates_four_disruption_buckets_cleanly():
    host, owner = account('Four buckets host')
    approved(host, owner)
    start = datetime.now(timezone.utc) + timedelta(days=4)
    end = start + timedelta(hours=2)
    source = preparation(host)
    p = create(
        host,
        title='Campaign with four separated buckets',
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        location={'city': 'Claremont', 'venue': 'Claremont Library'},
        roles=[{'id': 'carp', 'title': 'Repair lead', 'description': 'Fix shelves.', 'minutes': 60, 'slots': 1, 'skills': ['Carpentry']}],
        supplies=[{'id': 'wood', 'title': 'Pine boards', 'kind': 'donate', 'quantity': 5, 'unit': 'boards'}],
    )
    assert link(host, p, source, blocks_kits=False).status_code == 200
    r_p = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert len(r_p['disruptions']['missing_volunteers']['items']) == 1
    assert len(r_p['disruptions']['missing_stock']['items']) == 1
    assert len(r_p['disruptions']['blocked_preparation']['items']) == 1
    assert r_p['disruptions']['missing_transport']['items'] == []

    # Add a pending transport job to verify the missing_transport bucket
    d_donor, d_org = account('Delivery donating org')
    approved(d_donor, d_org)
    d_proj = create(
        host,
        roles=[],
        location={**payload()['location'], 'venue': 'Claremont Library'},
        supplies=[{'id': 'kits', 'title': 'Boxed kits', 'kind': 'donate', 'quantity': 10, 'unit': 'kits', 'item_category': 'School supplies'}],
    )
    assert publish(host, d_proj).status_code == 200
    assert action(d_donor, d_proj, 'pledge', {'supply_id': 'kits', 'quantity': 5}).status_code == 200
    pledge, = details(d_donor, d_proj)['supply_pledges']
    pickup = datetime.now(timezone.utc) + timedelta(hours=2)
    dropoff = pickup + timedelta(hours=1)
    assert transport_action(d_donor, d_proj, 'propose_delivery',
        pledge_id=pledge['id'], pickup_city='Claremont', pickup_site='Loading dock 250 Cedar St',
        pickup_start=pickup.isoformat(), pickup_end=(pickup + timedelta(minutes=15)).isoformat(),
        dropoff_start=dropoff.isoformat(), dropoff_end=(dropoff + timedelta(minutes=30)).isoformat(),
        planning_minutes=25, kilograms=20, liters=40, lift_kilograms=10,
        public_staffed_pickup=True, lawful_packaged_goods=True,
    ).status_code == 200
    r_d = host.get(f"/v1/projects/{d_proj['id']}/recovery").json()
    assert len(r_d['disruptions']['missing_transport']['items']) == 1
    assert len(r_d['disruptions']['missing_stock']['items']) == 1
    assert r_d['disruptions']['missing_volunteers']['items'] == []


def test_recovery_preserves_commitments_excludes_decliners_and_hides_conflicted_names():
    host, owner = account('Preservation host')
    approved(host, owner)
    other_host, _ = account('Conflict event host')
    start = datetime.now(timezone.utc) + timedelta(days=6)
    end = start + timedelta(hours=2)

    nora, nora_u = account('Nora Unaffected')
    taylor, taylor_u = account('Taylor Withdrawing')
    jo, jo_u = account('Jo BusySecretName')
    priya, priya_u = account('Priya Declining')
    riley, riley_u = account('Riley Backup')

    searchable(nora, skills=['Logistics'])
    searchable(taylor, skills=['Carpentry'])
    searchable(jo, skills=['Carpentry'])
    searchable(priya, skills=['Carpentry'])
    searchable(riley, skills=['Carpentry'])

    # Book Jo on an overlapping event so Jo has a real LocalHands schedule conflict
    conflict = create(
        other_host,
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        roles=[{'id': 'busy', 'title': 'Busy role', 'description': 'Busy.', 'minutes': 60, 'slots': 1, 'skills': ['Carpentry']}],
    )
    jo_signup = signup(jo, conflict, 'busy')
    assert action(other_host, conflict, 'confirm_role', {'signup_id': jo_signup['id']}).status_code == 200

    p = create(
        host,
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        roles=[
            {'id': 'carp', 'title': 'Carpentry lead', 'description': 'Repair beds.', 'minutes': 90, 'slots': 1, 'skills': ['Carpentry']},
            {'id': 'welcome', 'title': 'Welcome helper', 'description': 'Greet people.', 'minutes': 60, 'slots': 1, 'skills': []},
        ],
    )
    nora_s = signup(nora, p, 'welcome')
    taylor_s = signup(taylor, p, 'carp')
    assert action(host, p, 'confirm_role', {'signup_id': nora_s['id']}).status_code == 200
    assert action(host, p, 'confirm_role', {'signup_id': taylor_s['id']}).status_code == 200

    # Taylor withdraws -> triggers recovery automatically
    assert action(taylor, p, 'withdraw_role', {'signup_id': taylor_s['id']}).status_code == 200
    rec_res = host.get(f"/v1/projects/{p['id']}/recovery")
    assert rec_res.status_code == 200, rec_res.text
    rec = rec_res.json()

    assert 'Jo BusySecretName' not in rec_res.text
    assert rec['pool_diagnostics']['filtered_schedule_conflict'] >= 1
    assert rec['pool_diagnostics']['filtered_declined_or_withdrawn'] >= 1
    assert [row['user_id'] for row in rec['before_after']['preserved_commitments']] == [nora_u['id']]
    assert rec['before_after']['before_confirmed_count'] == 2
    assert rec['before_after']['after_confirmed_count'] == 1
    assert any(item['name'] == 'Taylor Withdrawing' for item in rec['excluded_for_role'])
    assert rec['solver_analysis']['optimality_proven'] is True
    assert rec['solver_analysis']['is_stale'] is False
    assert len(rec['proposals']) == 1
    first_choice = rec['proposals'][0]
    assert first_choice['user_id'] in {priya_u['id'], riley_u['id']}
    assert len(first_choice['constraints_checked']) >= 4

    # Invite first candidate, let them decline, and verify exclusion and second candidate proposal
    first_client = priya if first_choice['user_id'] == priya_u['id'] else riley
    second_u = riley_u if first_choice['user_id'] == priya_u['id'] else priya_u
    invite(host, p, first_choice)
    inv_id = first_client.get('/v1/role-invitations').json()[0]['id']
    assert action(first_client, p, 'decline_role_invite', {'invitation_id': inv_id}).status_code == 200

    after_decline = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert [prop['user_id'] for prop in after_decline['proposals']] == [second_u['id']]
    assert any(ex['user_id'] == first_choice['user_id'] for ex in after_decline['excluded_for_role'])
    assert any(row['user_id'] == nora_u['id'] for row in after_decline['before_after']['preserved_commitments'])


def test_stale_proposals_live_drift_read_only_and_no_feasible_replacement():
    host, owner = account('Stale recovery host')
    approved(host, owner)
    candidate, cand_u = account('Drift candidate')
    member, _ = account('Confirmed helper')
    searchable(candidate, skills=['Carpentry'])
    start = datetime.now(timezone.utc) + timedelta(days=8)
    p = create(
        host,
        starts_at=start.isoformat(),
        ends_at=(start + timedelta(hours=2)).isoformat(),
        roles=[
            {'id': 'carp', 'title': 'Lead carpenter', 'description': 'Fix beds.', 'minutes': 60, 'slots': 1, 'skills': ['Carpentry']},
            {'id': 'trans', 'title': 'Bilingual guide', 'description': 'Translate instructions.', 'minutes': 60, 'slots': 1, 'skills': ['Translation']},
            {'id': 'wel', 'title': 'Welcome helper', 'description': 'Greet guests.', 'minutes': 60, 'slots': 1, 'skills': []},
        ],
    )
    m_s = signup(member, p, 'wel')
    assert action(host, p, 'confirm_role', {'signup_id': m_s['id']}).status_code == 200

    run = find(host, p)
    assert [prop['user_id'] for prop in run['proposals']] == [cand_u['id']]

    # Calling GET /recovery is strictly read-only
    before = host.get(f"/v1/projects/{p['id']}").json()
    rec1 = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert host.get(f"/v1/projects/{p['id']}").json() == before
    assert rec1['solver_analysis']['is_stale'] is False
    assert rec1['solver_analysis']['optimality_proven'] is True
    # No-feasible-replacement role ('Bilingual guide' requiring 'Translation') has honest next steps
    trans_unfilled = next(u for u in rec1['unfilled'] if u['role_id'] == 'trans')
    assert trans_unfilled['places'] == 1 and len(trans_unfilled['honest_next_steps']) >= 1

    # Advance revision via announcement -> proposals become stale and invite_volunteer rejects with 409
    assert action(host, p, 'announce', {'subject': 'Update', 'body': 'Bringing extra wood screws.', 'audience': 'all'}).status_code == 200
    stale_rec = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert stale_rec['solver_analysis']['is_stale'] is True
    assert stale_rec['solver_analysis']['input_revision'] < stale_rec['solver_analysis']['current_revision']
    assert action(host, p, 'invite_volunteer', {'proposal_id': stale_rec['proposals'][0]['id']}).status_code == 409

    # Recalculate clears revision staleness
    find(host, p)
    fresh_rec = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert fresh_rec['solver_analysis']['is_stale'] is False

    # Candidate turns off matching_opt_in -> live_drift triggers stale flag and 409 on invite
    searchable(candidate, skills=['Carpentry'], matching_opt_in=False)
    drift_rec = host.get(f"/v1/projects/{p['id']}/recovery").json()
    assert drift_rec['solver_analysis']['is_stale'] is True
    assert drift_rec['solver_analysis']['live_drift'] is True
    assert action(host, p, 'invite_volunteer', {'proposal_id': drift_rec['proposals'][0]['id']}).status_code == 409
