from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from test_api import account
from test_community import action, create, details, signup
from test_crews_outcomes import connect, event, outcome
from test_resource_map import approved
from test_service_records import confirmed, service
from app.db import Membership, Project, SessionLocal


def staff(client, p, operation, **data):
    revision = details(client, p)['revision']
    return client.post(f"/v1/projects/{p['id']}/staff", json=dict(revision=revision, action=operation, request_key=str(uuid4()), **data))


def delegation(role='coordinator'):
    host, owner = account('Staff owner'); approved(host, owner)
    client, user = account('Event teammate')
    connect(host, owner, client, user)
    p = event(host)
    invited = staff(host, p, 'invite', user_id=user['id'], role=role)
    assert invited.status_code == 200, invited.text
    return host, owner, client, user, p, invited.json()['invitation_id']


def test_staff_consent_scope_private_plans_and_immediate_revocation():
    host, owner, client, user, p, invitation = delegation()
    stranger, _ = account('Not invited')
    assert client.get(f"/v1/projects/{p['id']}/service").status_code == 403
    assert staff(stranger,p,'accept',invitation_id=invitation,consent=True).status_code == 404
    assert staff(client,p,'accept',invitation_id=invitation).status_code == 403
    assert staff(client,p,'accept',invitation_id=invitation,consent=True).status_code == 200
    assigned, = client.get('/v1/me/event-staff').json()
    assert assigned['status'] == 'accepted' and assigned['role'] == 'coordinator'
    assert client.get(f"/v1/projects/{p['id']}/staff-workspace").json()['capabilities']['hours']
    assert client.get(f"/v1/projects/{p['id']}").status_code == 404
    assert client.get(f"/v1/projects/{p['id']}/staff").status_code == 404
    assert 'event_staff' not in host.get(f"/v1/projects/{p['id']}").json()
    assert 'event_staff' not in details(client,p)
    with SessionLocal() as db:
        assert db.get(Membership,(p['id'],user['id'])) is None
    assert details(host,p)['host']['role_signups'] == []
    assert staff(client,p,'invite',user_id=owner['id'],role='coordinator').status_code == 403
    assert action(client,p,'edit',{}).status_code == 403
    assert outcome(client,p).status_code == 403
    other = create(host)
    assert client.get(f"/v1/projects/{other['id']}/service").status_code == 403
    assert staff(host,p,'revoke',invitation_id=invitation).status_code == 200
    assert client.get(f"/v1/projects/{p['id']}/staff-workspace").status_code == 403
    assert client.get(f"/v1/projects/{p['id']}/service.csv").status_code == 403
    assert client.get('/v1/me/event-staff').json() == []


def test_coordinator_uses_canonical_reviews_announcements_and_cannot_self_award():
    host, owner, client, user, p, invitation = delegation()
    assert staff(client,p,'accept',invitation_id=invitation,consent=True).status_code == 200
    volunteer, person = account('Community participant')
    row = signup(volunteer,p)
    assert action(client,p,'confirm_role',{'signup_id':row['id']}).status_code == 200
    assert action(client,p,'announce',{'subject':'Welcome team','body':'Please meet at the library table.','audience':'roles','role_ids':['crew']}).status_code == 200
    assert 'Please meet at the library table.' in volunteer.get('/v1/inbox').text
    assert service(volunteer,p,'claim',{'minutes':45,'service_date':datetime.now(ZoneInfo(p['timezone'])).date().isoformat(),'description':'Packed materials at the library table.'}).status_code == 200
    view = client.get(f"/v1/projects/{p['id']}/service").json()
    claim, = view['claims']
    assert 'credential_checked_at' not in view['rows'][0]
    assert service(client,p,'review_claim',{'claim_id':claim['id'],'decision':'approved'}).status_code == 200
    record, = volunteer.get('/v1/me/service').json()['records']
    assert record['minutes'] == 45 and record['verifier'] == user['name']
    assert service(client,p,'correct',{'signup_id':row['id'],'minutes':30,'reason':'Removed the break from the record.'}).status_code == 200
    assert volunteer.get('/v1/impact').json()['minutes'] == 30
    assert client.get(f"/v1/projects/{p['id']}/service.csv").status_code == 200
    mine = signup(client,p)
    assert action(host,p,'confirm_role',{'signup_id':mine['id']}).status_code == 200
    assert service(client,p,'verify',{'signup_id':mine['id'],'minutes':30}).status_code == 403
    assert action(client,p,'attendance',{'signup_id':mine['id'],'minutes':30}).status_code == 403
    own = signup(host,p)
    assert action(host,p,'confirm_role',{'signup_id':own['id']}).status_code == 200
    assert service(client,p,'verify',{'signup_id':own['id'],'minutes':30}).status_code == 403
    assert client.get('/v1/impact').json()['minutes'] == 0


def test_helper_redaction_attendance_window_no_credit_or_exports_and_revoked_replay():
    host, _, client, _, p, invitation = delegation('check_in')
    volunteer, _ = account('Check-in participant'); row = confirmed(host,volunteer,p)
    assert staff(client,p,'accept',invitation_id=invitation,consent=True).status_code == 200
    assert service(volunteer,p,'claim',{'minutes':30,'service_date':datetime.now(ZoneInfo(p['timezone'])).date().isoformat(),'description':'PRIVATE DESCRIPTION for the time reviewer.'}).status_code == 200
    view = client.get(f"/v1/projects/{p['id']}/service").json()
    assert set(view['rows'][0]) == {'id','name','role_id','status','role_title','attendance','attendance_at'}
    assert set(view['totals']) == {'registered','confirmed','attended'}
    assert view['claims'] == view['audit'] == []
    assert 'PRIVATE DESCRIPTION' not in str(view)
    assert client.get(f"/v1/projects/{p['id']}/service.csv").status_code == 403
    for operation, data in [('verify',{'signup_id':row['id'],'minutes':30}),('correct',{'signup_id':row['id'],'minutes':30,'reason':'Bad update attempt'}),('review_claim',{'claim_id':'private','decision':'approved'})]:
        assert service(client,p,operation,data).status_code == 403
    assert action(client,p,'announce',{'subject':'Not allowed','body':'No helper broadcasts.'}).status_code == 403
    key = str(uuid4()); revision = details(client,p)['revision']
    assert service(client,p,'mark_attendance',{'signup_id':row['id'],'mark':'present'},key=key,revision=revision).status_code == 200
    assert volunteer.get('/v1/impact').json()['minutes'] == 0
    with SessionLocal() as db:
        project = db.get(Project,p['id']); state = dict(project.state)
        state.update(starts_at=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(),ends_at=(datetime.now(timezone.utc)-timedelta(hours=7)).isoformat())
        project.state = state; db.commit()
    assert service(client,p,'mark_attendance',{'signup_id':row['id'],'mark':'checked_out'}).status_code == 409
    assert staff(host,p,'revoke',invitation_id=invitation).status_code == 200
    assert service(client,p,'mark_attendance',{'signup_id':row['id'],'mark':'present'},key=key,revision=revision).status_code == 404


def test_staff_expired_stale_and_specialist_application_review():
    host, _, client, user, p, invitation = delegation()
    revision = details(host,p)['revision']
    assert staff(client,p,'accept',invitation_id=invitation,consent=True).status_code == 200
    assert host.post(f"/v1/projects/{p['id']}/staff",json={'revision':revision,'action':'revoke','invitation_id':invitation,'request_key':str(uuid4())}).status_code == 409
    with SessionLocal() as db:
        project = db.get(Project,p['id']); state = dict(project.state)
        state['roles'] = [{**r,'credential':'First aid certificate'} for r in state['roles']]
        project.state = state; db.commit()
    volunteer, _ = account('Credential applicant')
    row = signup(volunteer,p)
    assert action(client,p,'confirm_role',{'signup_id':row['id'],'credential_checked':True}).status_code == 403
    view = client.get(f"/v1/projects/{p['id']}/service").json()
    assert not view['rows'][0]['can_confirm']
    assert staff(host,p,'revoke',invitation_id=invitation).status_code == 200
    offered = staff(host,p,'invite',user_id=user['id'],role='check_in').json()['invitation_id']
    with SessionLocal() as db:
        project = db.get(Project,p['id']); import copy
        state = copy.deepcopy(project.state)
        next(r for r in state['event_staff']['invitations'] if r['id']==offered)['expires_at'] = (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        project.state = state; db.commit()
    assert client.get('/v1/me/event-staff').json() == []
    assert staff(client,p,'accept',invitation_id=offered,consent=True).status_code == 409
