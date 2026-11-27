from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, signup
from test_crews_outcomes import outcome
from test_preparation_impact import campaign, link, preparation
from test_recruitment import searchable
from test_resource_map import approved, publish
from app.db import Project, ResourcePublication, SessionLocal
from app.main import app


def test_campaign_brief_exposes_org_readiness_summary_and_hides_private_instructions():
    host, owner = account('Campaign brief host')
    approved(host, owner)
    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(hours=2)
    parent = create(
        host,
        title='School kits with briefing',
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        location={'venue': '', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        roles=[
            {'id': 'pack', 'title': 'Kit packer', 'description': 'Pack kits safely.', 'minutes': 60, 'slots': 2, 'skills': []},
            {'id': 'lead', 'title': 'Carpentry lead', 'description': 'Build crates.', 'minutes': 90, 'slots': 1, 'skills': ['Carpentry']},
        ],
        supplies=[
            {'id': 'paper', 'title': 'Notebooks', 'quantity': 4, 'unit': 'sets', 'item_category': 'School supplies'},
            {'id': 'pens', 'title': 'Pencil sets', 'quantity': 4, 'unit': 'sets', 'item_category': 'School supplies'},
        ],
    )
    assert action(host, parent, 'set_kit_recipe', {
        'title': 'Starter kits', 'target': 4, 'parts': [{'supply_id': 'paper', 'per_kit': 1}, {'supply_id': 'pens', 'per_kit': 1}],
    }).status_code == 200
    source = preparation(host)
    assert link(host, parent, source).status_code == 200

    # Ensure private meeting_instructions from a help-style field or private fields never appear in brief.
    with SessionLocal() as db:
        row = db.get(Project, parent['id'])
        row.state = {**row.state, 'meeting_instructions': 'SECRET DOOR CODE 9912'}
        db.commit()

    volunteer, _ = account('Campaign volunteer')
    searchable(volunteer, skills=['Logistics'], matching_available=True)
    # Signed-in volunteer requests 'pack' and gets confirmed -> accepted state vs verified state
    row = signup(volunteer, parent, 'pack')
    assert action(host, parent, 'confirm_role', {'signup_id': row['id']}).status_code == 200

    guest = TestClient(app)
    mc = guest.get(f"/v1/projects/{parent['id']}/mission-control")
    assert mc.status_code == 200, mc.text
    body = mc.json()
    assert 'SECRET DOOR CODE 9912' not in mc.text
    assert body['viewer_status'] is None
    assert body['brief']['organizer_name'] == 'Campaign brief host'
    assert body['brief']['organization']['verified'] is True
    assert body['brief']['location_policy']['mode'] == 'approximate_area'
    summary = body['brief']['readiness_summary']
    assert summary['missing_count'] >= 2
    assert summary['primary_blocker']['kind'] == 'preparation'
    assert summary['primary_blocker']['blocks_assembly'] is True


def test_ways_to_help_matches_skills_prompts_availability_flags_conflicts_and_never_mutates():
    host, owner = account('Ways host')
    approved(host, owner)
    start = datetime.now(timezone.utc) + timedelta(days=5)
    end = start + timedelta(hours=2)

    # Conflicting event for the volunteer
    other_host, _ = account('Other conflict host')
    conflict_event = create(
        other_host,
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        roles=[{'id': 'other', 'title': 'Other shift', 'description': 'Busy shift.', 'minutes': 60, 'slots': 1, 'skills': []}],
    )

    p = create(
        host,
        title='Dated school packs drive',
        starts_at=start.isoformat(),
        ends_at=end.isoformat(),
        roles=[
            {'id': 'prep_helper', 'title': 'Prep helper', 'description': 'Sort supplies.', 'minutes': 60, 'slots': 1, 'skills': ['Logistics']},
            {'id': 'carpenter', 'title': 'Crate builder', 'description': 'Build crates.', 'minutes': 60, 'slots': 1, 'skills': ['Carpentry']},
            {'id': 'conflict_role', 'title': 'Welcome desk', 'description': 'Greet guests.', 'minutes': 60, 'slots': 1, 'skills': []},
        ],
        supplies=[
            {'id': 'paper', 'title': 'Notebooks', 'quantity': 4, 'unit': 'sets', 'item_category': 'School supplies'},
            {'id': 'pens', 'title': 'Pencil sets', 'quantity': 4, 'unit': 'sets', 'item_category': 'School supplies'},
        ],
    )
    donor, _ = account('Kit donor')
    for sid in ('paper', 'pens'):
        assert action(donor, p, 'pledge', {'supply_id': sid, 'quantity': 2}).status_code == 200
        pid_pledge = details(donor, p)['supply_pledges'][-1]['id']
        assert action(host, p, 'fulfill', {'pledge_id': pid_pledge}).status_code == 200
    assert action(host, p, 'set_kit_recipe', {
        'title': 'Starter packs', 'target': 4,
        'parts': [{'supply_id': 'paper', 'per_kit': 1}, {'supply_id': 'pens', 'per_kit': 1}],
    }).status_code == 200

    # Volunteer has Logistics (not Carpentry) and is already confirmed at an overlapping time on conflict_event
    volunteer, _ = account('Tailored volunteer')
    searchable(volunteer, skills=['Logistics'], matching_available=False)
    c_signup = signup(volunteer, conflict_event, 'other')
    assert action(other_host, conflict_event, 'confirm_role', {'signup_id': c_signup['id']}).status_code == 200

    before_proj = host.get(f"/v1/projects/{p['id']}").json()
    res = volunteer.get(f"/v1/projects/{p['id']}/mission-control")
    assert res.status_code == 200, res.text
    mc = res.json()
    # Read-only guarantee: project revision and memberships unchanged
    assert host.get(f"/v1/projects/{p['id']}").json() == before_proj

    # Because volunteer is booked at the exact same window on conflict_event, all roles on p overlap!
    assert len(mc['availability_conflicts']) == 2  # prep_helper and conflict_role (carpenter skipped due to missing Carpentry)
    assert not any(w['kind'] == 'role' for w in mc['ways_to_help'])
    assert any(w['kind'] == 'contribution_plan' and w['target'] == 'lh-contribution-plan' for w in mc['ways_to_help'])

    # Now create a non-overlapping goal so Logistics role appears with availability_prompt (paused availability)
    goal_proj = create(
        host,
        title='Flexible logistics goal',
        roles=[
            {'id': 'logi', 'title': 'Logistics helper', 'description': 'Sort boxes.', 'minutes': 60, 'slots': 1, 'skills': ['Logistics']},
            {'id': 'carp', 'title': 'Woodworker', 'description': 'Build shelves.', 'minutes': 60, 'slots': 1, 'skills': ['Carpentry']},
        ],
    )
    goal_mc = volunteer.get(f"/v1/projects/{goal_proj['id']}/mission-control").json()
    role_ways = [w for w in goal_mc['ways_to_help'] if w['kind'] == 'role']
    assert [w['target'] for w in role_ways] == ['logi']
    assert role_ways[0]['eligibility'] == 'check_availability'
    assert 'paused' in role_ways[0]['availability_prompt'].lower()


def test_closed_and_stale_campaigns_withhold_new_contribution_suggestions():
    host, owner = account('Closed campaign host')
    approved(host, owner)
    p, _ = campaign(host, target=4, stock=2, pen_stock=2)
    assert publish(host, details(host, p)).status_code == 200
    with SessionLocal() as db:
        db.get(ResourcePublication, p['id']).confirmed_at = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        db.commit()

    donor, _ = account('Stale donor')
    searchable(donor, skills=[])
    stale_mc = donor.get(f"/v1/projects/{p['id']}/mission-control").json()
    assert stale_mc['stale'] is True
    assert not any(w['kind'] in {'contribution_plan', 'goods', 'equipment'} for w in stale_mc['ways_to_help'])

    assert outcome(host, p, 'abandoned').status_code == 200
    closed_mc = donor.get(f"/v1/projects/{p['id']}/mission-control").json()
    assert closed_mc['ways_to_help'] == []
    assert 'closed' in closed_mc['ways_to_help_note'].lower()
