from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import delete

from test_api import account
from test_community import action, create, details, payload, signup
from app.recruitment_engine import allocate
from app.db import Project, RoleInvitation, SessionLocal, VolunteerSearch, VolunteerSkill
from app.domain import role_minutes
from app.role_offers import response_deadline
from test_resource_map import approved, publish, query


@pytest.fixture(autouse=True)
def isolated_candidate_pool():
    # test_api selects a disposable database before app imports.
    with SessionLocal() as db:
        db.execute(delete(VolunteerSkill))
        db.execute(delete(VolunteerSearch))
        db.commit()


def searchable(client, **updates):
    profile = client.get('/v1/profile').json()
    profile.update(
        city='Claremont', region='California', country='United States',
        matching_opt_in=True, matching_available=True, matching_capacity_minutes=480,
    )
    profile.update(updates)
    response = client.post('/v1/profile', json=profile)
    assert response.status_code == 200, response.text
    return response.json()


def find(host, project):
    response = action(host, project, 'find_volunteers')
    assert response.status_code == 200, response.text
    return details(host, project)['host']['recruitment']


def invite(host, project, proposal):
    response = action(host, project, 'invite_volunteer', {'proposal_id': proposal['id']})
    assert response.status_code == 200, response.text


def test_offer_window_uses_work_deadline_and_host_choice():
    now=datetime.now(timezone.utc)
    start=now+timedelta(hours=1)
    state={'starts_at':start.isoformat(),'ends_at':(start+timedelta(hours=2)).isoformat()}
    assert response_deadline(state,now,30)==(now+timedelta(minutes=30)).isoformat()
    assert response_deadline(state,now)==start.isoformat()
    with pytest.raises(ValueError,match='less than five minutes'):
        response_deadline(state,start-timedelta(minutes=1))
    with pytest.raises(ValueError,match='five minutes to seven days'):
        response_deadline({},now,True)


def test_expired_role_offer_releases_seat_and_time_across_read_models():
    host,owner=account('Offer deadline host')
    volunteer,worker=account('Offer deadline volunteer')
    outsider,_=account('Offer deadline observer')
    searchable(volunteer)
    approved(host,owner)
    project=create(host,roles=[payload()['roles'][0]])
    pid=project['id']
    assert publish(host,project).status_code==200
    assert outsider.post(f'/v1/saved-opportunities/{pid}',json={'saved':True}).status_code==200
    proposal=next(row for row in find(host,project)['candidates'] if row['user_id']==worker['id'])
    assert action(host,project,'invite_volunteer',{'proposal_id':proposal['id'],'response_minutes':30}).status_code==200
    offer,=volunteer.get('/v1/role-invitations').json()
    assert datetime.fromisoformat(offer['expires_at'])>datetime.now(timezone.utc)
    assert details(outsider,project)['role_counts']['crew']==1
    before,=query(outsider,pid,kind='volunteer')
    assert before['properties']['role']['available']==0
    with SessionLocal() as db:
        row=db.get(Project,pid)
        assert role_minutes(row.state,worker['id'])==120
        hold={**row.state['role_invite_reservations'][0],
              'expires_at':(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()}
        row.state={**row.state,'role_invite_reservations':[hold]}
        assert role_minutes(row.state,worker['id'])==0
        db.commit()
    assert volunteer.get('/v1/role-invitations').json()==[]
    reply=action(volunteer,project,'accept_role_invite',{'invitation_id':offer['id']})
    assert reply.status_code==409 and 'expired' in reply.json()['detail']
    assert details(outsider,project)['role_counts']['crew']==0
    assert next(row for row in outsider.get('/v1/discover').json() if row['id']==pid)['role_counts']['crew']==0
    saved,=outsider.get('/v1/saved-opportunities').json()
    assert saved['role_counts']['crew']==0
    released,=query(outsider,pid,kind='volunteer')
    assert released['properties']['role']['available']==1
    proposal=next(row for row in find(host,project)['candidates'] if row['user_id']==worker['id'])
    invite(host,project,proposal)
    replacement,=volunteer.get('/v1/role-invitations').json()
    assert replacement['id']!=offer['id']
    with SessionLocal() as db:
        assert db.get(RoleInvitation,offer['id']).status=='expired'
    assert action(volunteer,project,'accept_role_invite',{'invitation_id':replacement['id']}).status_code==200


def test_joint_allocation_fills_specialist_role_when_greedy_would_waste_specialist():
    roles = [{'id': 'general', 'vacancies': 1}, {'id': 'coding', 'vacancies': 1}]
    edges = [
        {'role_id': 'general', 'user_id': 'specialist', 'score': 1200},
        {'role_id': 'general', 'user_id': 'beginner', 'score': 1000},
        {'role_id': 'coding', 'user_id': 'specialist', 'score': 1100},
    ]
    result = allocate(roles, edges)
    assert result['coverage_status'] == result['status'] == 'OPTIMAL'
    assert {(item['role_id'], item['user_id']) for item in result['proposals']} == {
        ('general', 'beginner'), ('coding', 'specialist'),
    }
    constrained = allocate(
        [{'id': 'crew', 'vacancies': 3}],
        [{'role_id': 'crew', 'user_id': name, 'score': 1000, 'new_member': name != 'existing'}
         for name in ('existing', 'first', 'second')],
        new_member_capacity=1,
    )
    assert len(constrained['proposals']) == 2


def test_skill_intersection_locality_capacity_and_opt_in_are_hard_exclusions():
    host, _ = account('Host')
    expert, expert_user = account('Expert')
    missing, _ = account('Missing required teaching skill')
    distant, _ = account('Distant')
    opted_out, _ = account('Private')
    low_capacity, _ = account('Too little time')
    role = {'id': 'mentor', 'title': 'Coding mentor', 'description': 'Teach an introductory coding lesson.',
            'minutes': 180, 'slots': 1, 'skills': ['Programming', 'Teaching']}
    project = create(host, roles=[role])
    searchable(expert, skills=['Programming', 'Teaching'], address='PRIVATE HOME ADDRESS')
    searchable(missing, skills=['Programming'])
    searchable(distant, skills=['Programming', 'Teaching'], lat=40.7128, lng=-74.006, radius_km=5)
    searchable(opted_out, skills=['Programming', 'Teaching'], matching_opt_in=False)
    searchable(low_capacity, skills=['Programming', 'Teaching'], matching_capacity_minutes=60)
    run = find(host, project)
    assert [item['user_id'] for item in run['proposals']] == [expert_user['id']]
    assert 'PRIVATE HOME ADDRESS' not in str(run) and "'lat'" not in str(run) and "'email'" not in str(run)
    recommendations = expert.get('/v1/recommendations').json()['items']
    assert any(item['opportunity']['id'] == project['id'] for item in recommendations)
    stale = run['proposals'][0]
    searchable(expert, matching_opt_in=False)
    assert action(host, project, 'invite_volunteer', {'proposal_id': stale['id']}).status_code == 409
    assert expert.get('/v1/role-invitations').json() == []


def test_invitation_consent_revision_private_access_and_response_ownership():
    host, _ = account('Host')
    volunteer, user = account('Volunteer')
    outsider, _ = account('Outsider')
    start = datetime.now(timezone.utc) + timedelta(days=10)
    project = create(host, roles=[payload()['roles'][0]], starts_at=start.isoformat(),
                     ends_at=(start + timedelta(hours=2)).isoformat())
    searchable(volunteer,matching_capacity_minutes=120)
    proposal = find(host, project)['proposals'][0]
    before = details(host, project)
    invite(host, project, proposal)
    # Sending an invitation reserves a place but does not add a confirmed signup.
    assert details(host, project)['host']['role_signups'] == []
    assert action(host, project, 'invite_volunteer', {'proposal_id': proposal['id']}).status_code == 409
    invitation = volunteer.get('/v1/role-invitations').json()[0]
    assert outsider.get('/v1/role-invitations').json() == []
    assert action(outsider, project, 'accept_role_invite', {'invitation_id': invitation['id']}).status_code == 403
    assert action(volunteer, project, 'accept_role_invite', {'invitation_id': invitation['id']}).status_code == 422
    assert action(host, project, 'unpublish').status_code == 200
    assert details(volunteer, project)['visibility'] == 'private'
    response = volunteer.post(f"/v1/projects/{project['id']}/community", json={
        'revision': before['revision'], 'action': 'accept_role_invite',
        'data': {'invitation_id': invitation['id'], 'availability_confirmed': True},
    })
    assert response.status_code == 409
    response = action(volunteer, project, 'accept_role_invite', {
        'invitation_id': invitation['id'], 'availability_confirmed': True,
    })
    assert response.status_code == 200, response.text
    assert details(host, project)['host']['role_signups'][0]['status'] == 'confirmed'
    assert action(volunteer, project, 'accept_role_invite', {
        'invitation_id': invitation['id'], 'availability_confirmed': True,
    }).status_code == 409
    assert volunteer.get('/v1/role-invitations').json() == []
    assert 'recruitment' not in volunteer.get('/v1/projects/' + project['id']).json()


def test_withdrawal_automatically_finds_backup_preserves_other_place_and_excludes_decliners():
    host, _ = account('Host')
    first, first_user = account('Original volunteer')
    fixed, fixed_user = account('Unaffected volunteer')
    backup, backup_user = account('Replacement')
    project = create(host, roles=[{**payload()['roles'][0], 'slots': 2}])
    searchable(first)
    searchable(backup)
    first_signup = signup(first, project)
    fixed_signup = signup(fixed, project)
    assert action(host, project, 'confirm_role', {'signup_id': first_signup['id']}).status_code == 200
    assert action(host, project, 'confirm_role', {'signup_id': fixed_signup['id']}).status_code == 200
    response = action(first, project, 'withdraw_role', {'signup_id': first_signup['id']})
    assert response.status_code == 200, response.text
    after = details(host, project)
    run = after['host']['recruitment']
    assert run['trigger'] == 'cancellation' and run['revision'] == after['revision']
    assert [item['user_id'] for item in run['proposals']] == [backup_user['id']]
    assert any(item['user_id'] == fixed_user['id'] and item['status'] == 'confirmed'
               for item in after['host']['role_signups'])
    assert host.get('/v1/inbox').json()[0]['subject'] == 'A volunteer place needs attention'
    invite(host, project, run['proposals'][0])
    invitation = backup.get('/v1/role-invitations').json()[0]
    assert action(backup, project, 'decline_role_invite', {'invitation_id': invitation['id']}).status_code == 200
    final_run = details(host, project)['host']['recruitment']
    assert not any(item['user_id'] in {first_user['id'], backup_user['id']} for item in final_run['proposals'])


def test_recorded_event_overlap_excludes_an_otherwise_qualified_candidate():
    host, _ = account('Host')
    other_host, _ = account('Other host')
    volunteer, _ = account('Busy volunteer')
    start = datetime.now(timezone.utc) + timedelta(days=15)
    timing = {'starts_at': start.isoformat(), 'ends_at': (start + timedelta(hours=2)).isoformat()}
    project = create(host, roles=[payload()['roles'][0]], **timing)
    other = create(other_host, roles=[payload()['roles'][0]], **timing)
    searchable(volunteer)
    place = signup(volunteer, other)
    assert action(other_host, other, 'confirm_role', {'signup_id': place['id']}).status_code == 200
    assert find(host, project)['proposals'] == []
    # Turning matching off removes the searchable skill postings without removing the profile.
    searchable(volunteer, matching_opt_in=False)
    assert volunteer.get('/v1/profile').json()['city'] == 'Claremont'
