from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from test_api import account
from test_community import action, create, details, signup
from test_resource_map import approved
from test_service_records import service, confirmed


def event(host):
    start = datetime.now(timezone.utc) - timedelta(minutes=15)
    return create(host, starts_at=start.isoformat(), ends_at=(start+timedelta(hours=2)).isoformat(),
        location={'city':'Claremont','venue':'Library public service desk'}, supplies=[],
        roles=[{'id':'crew','title':'Packing team','description':'Pack school supplies together.','minutes':60,'slots':8,'skills':[]}])


def connect(first, first_user, second, second_user):
    assert second.post('/v1/profile',json={'public_profile':True}).status_code == 200
    assert first.post(f"/v1/members/{second_user['id']}/connection",json={'action':'request'}).status_code == 200
    assert second.post(f"/v1/members/{first_user['id']}/connection",json={'action':'accept'}).status_code == 200


def crew(client, project, operation, *, revision=None, key=None, **data):
    path=f"/v1/projects/{project['id']}/crews"
    if revision is None:
        response=client.get(path)
        assert response.status_code == 200, response.text
        revision=response.json()['revision']
    return client.post(path,json={'revision':revision,'action':operation,'request_key':key or str(uuid4()),**data})


def outcome(host, project, decision='partial', *, revision=None, key=None, public=False, text='We reviewed the actual community result.'):
    return host.post(f"/v1/projects/{project['id']}/outcome",json={'revision':details(host,project)['revision'] if revision is None else revision,
        'decision':decision,'explanation':text,'publish_explanation':public,'request_key':key or str(uuid4())})


def test_crews_individual_consent_private_windows_and_independent_role_commitments():
    host, host_user=account('Crew host');approved(host,host_user)
    first, one=account('Crew creator');second, two=account('Crew friend');outsider,_=account('Crew observer')
    connect(first,one,second,two)
    p=event(host)
    made=crew(first,p,'create',name='Library friends',consent=True)
    assert made.status_code == 200, made.text
    cid=made.json()['crew_id']
    assert crew(first,p,'invite',crew_id=cid,user_id=two['id']).status_code == 200
    assert details(host,p)['host']['role_signups'] == []
    invitation,=second.get('/v1/me/crew-invitations').json()
    assert invitation['id']==cid
    assert crew(first,p,'accept',crew_id=cid,consent=True).status_code == 409
    assert crew(second,p,'accept',crew_id=cid,consent=False).status_code == 403
    key=str(uuid4());rev=second.get(f"/v1/projects/{p['id']}/crews").json()['revision']
    for _ in range(3):
        assert crew(second,p,'accept',crew_id=cid,consent=True,key=key,revision=rev).status_code == 200
    assert details(host,p)['host']['role_signups'] == []
    assert crew(first,p,'windows',crew_id=cid,windows=['first','middle']).status_code == 200
    assert crew(second,p,'windows',crew_id=cid,windows=['middle','last']).status_code == 200
    shared=second.get(f"/v1/projects/{p['id']}/crews").json()['crews'][0]
    assert shared['common_windows']==['middle'] and shared['accepted_count']==2
    assert outsider.get(f"/v1/projects/{p['id']}/crews").json()['crews']==[]
    assert 'event_crews' not in details(outsider,p)
    a=signup(first,p);b=signup(second,p)
    assert action(host,p,'confirm_role',{'signup_id':a['id']}).status_code == 200
    assert action(host,p,'confirm_role',{'signup_id':b['id']}).status_code == 200
    assert 'event_crews' not in first.get(f"/v1/projects/{p['id']}").json()
    assert crew(second,p,'leave',crew_id=cid).status_code == 200
    assert next(r for r in details(second,p)['role_signups'] if r['id']==b['id'])['status']=='confirmed'
    assert second.get(f"/v1/projects/{p['id']}/crews").json()['crews']==[]
    assert first.get('/v1/impact').json()['minutes']==0


def test_crew_blocking_permissions_and_decline_reserve_no_event_places():
    host, owner=account('Reviewed crew host');approved(host,owner)
    first, one=account('Inviter');second,two=account('Recipient');stranger,other=account('Stranger')
    connect(first,one,second,two)
    p=event(host)
    cid=crew(first,p,'create',name='Weekend crew',consent=True).json()['crew_id']
    assert crew(first,p,'invite',crew_id=cid,user_id=other['id']).status_code == 403
    assert crew(first,p,'invite',crew_id=cid,user_id=two['id']).status_code == 200
    assert crew(stranger,p,'close',crew_id=cid).status_code == 404
    assert crew(second,p,'close',crew_id=cid).status_code == 403
    assert second.post(f"/v1/members/{one['id']}/connection",json={'action':'block'}).status_code == 200
    assert second.get('/v1/me/crew-invitations').json()==[]
    assert second.get(f"/v1/projects/{p['id']}/crews").json()['crews']==[]
    assert crew(second,p,'accept',crew_id=cid,consent=True).status_code == 403
    assert crew(second,p,'decline',crew_id=cid).status_code == 200
    assert details(host,p)['roles_filled']==0
    assert TestClient(app).get(f"/v1/projects/{p['id']}/crews").status_code == 401


def test_last_crew_place_concurrency_does_not_exceed_five_and_never_reserves_roles():
    host, owner=account('Capacity crew host');approved(host,owner)
    first, one=account('Group creator');p=event(host)
    cid=crew(first,p,'create',name='Five friends',consent=True).json()['crew_id']
    contacts=[]
    for index in range(5):
        client,user=account(f'Group member {index}')
        connect(first,one,client,user);contacts.append((client,user))
        assert crew(first,p,'invite',crew_id=cid,user_id=user['id']).status_code == 200
    for client,_ in contacts[:3]:
        assert crew(client,p,'accept',crew_id=cid,consent=True).status_code == 200
    revision=first.get(f"/v1/projects/{p['id']}/crews").json()['revision']
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda person:crew(person[0],p,'accept',crew_id=cid,consent=True,revision=revision),contacts[3:]))
    assert sorted(r.status_code for r in results)==[200,409]
    assert first.get(f"/v1/projects/{p['id']}/crews").json()['crews'][0]['accepted_count']==5
    assert details(host,p)['host']['role_signups']==[]


def test_outcome_requires_actual_evidence_and_has_private_history_replay_and_reopen():
    host,_=account('Outcome host');volunteer,_=account('Outcome helper');other,_=account('Outcome observer')
    p=create(host,roles=[{'id':'crew','title':'Packing helper','description':'Pack the kits.','minutes':60,'slots':1,'skills':[]}],supplies=[])
    assert outcome(host,p,'met').status_code==409
    row=confirmed(host,volunteer,p)
    assert outcome(host,p,'met').status_code==409
    assert service(host,p,'verify',{'signup_id':row['id'],'minutes':60}).status_code==200
    assert outcome(volunteer,p,'met').status_code==403
    rev=details(host,p)['revision'];key=str(uuid4())
    for _ in range(3):
        result=outcome(host,p,'met',revision=rev,key=key,text='PRIVATE reviewer explanation about the result.')
        assert result.status_code==200,result.text
    path=f"/v1/projects/{p['id']}/outcome"
    own=host.get(path).json()
    assert own['closed'] and len(own['history'])==1 and not own['latest']['needs_review']
    public=TestClient(app).get(path).json()
    assert public['latest']['explanation']=='' and public['history'] is None and 'snapshot' not in str(public)
    assert 'PRIVATE reviewer' not in details(other,p).__str__()
    assert p['id'] not in {r['id'] for r in other.get('/v1/discover').json()}
    assert action(other,p,'request_role',{'role_id':'crew'}).status_code==409
    assert service(host,p,'correct',{'signup_id':row['id'],'minutes':45,'reason':'Corrected actual time after review.'}).status_code==200
    assert host.get(path).json()['latest']['needs_review']
    assert outcome(host,p,'reopen',public=True,text='We reopened the effort to review the corrected service record.').status_code==200
    assert not host.get(path).json()['closed']
    assert len(host.get(path).json()['history'])==2
    assert p['id'] in {r['id'] for r in other.get('/v1/discover').json()}
    assert 'reopened' in TestClient(app).get(path).json()['latest']['explanation']


def test_partial_stays_open_abandoned_preserves_commitments_and_private_project_access():
    host,_=account('Partial host');volunteer,_=account('Committed helper');outsider,_=account('Outside reviewer')
    p=create(host)
    row=confirmed(host,volunteer,p)
    assert outcome(host,p,'partial').status_code==200
    assert not host.get(f"/v1/projects/{p['id']}/outcome").json()['closed']
    assert outcome(host,p,'abandoned').status_code==200
    assert outcome(host,p,'partial').status_code==409
    assert details(volunteer,p)['role_signups'][0]['status']=='confirmed'
    assert action(volunteer,p,'withdraw_role',{'signup_id':row['id']}).status_code==200
    assert outsider.get(f"/v1/projects/{p['id']}/outcome").json()['history'] is None
    private=create(host,visibility='private')
    assert outsider.get(f"/v1/projects/{private['id']}/outcome").status_code==404
    assert outcome(host,private,'partial',text='          ').status_code==422


def test_accepted_crew_honors_later_blocking_and_clears_departing_windows():
    host,owner=account('Privacy crew host');approved(host,owner)
    first,one=account('Privacy creator');second,two=account('Privacy friend')
    connect(first,one,second,two);p=event(host)
    cid=crew(first,p,'create',name='Evening team',consent=True).json()['crew_id']
    assert crew(first,p,'invite',crew_id=cid,user_id=two['id']).status_code==200
    assert crew(second,p,'accept',crew_id=cid,consent=True).status_code==200
    for client in (first,second):
        assert crew(client,p,'windows',crew_id=cid,windows=['middle']).status_code==200
    assert second.post(f"/v1/members/{one['id']}/connection",json={'action':'block'}).status_code==200
    view=second.get(f"/v1/projects/{p['id']}/crews").json()['crews'][0]
    assert view['privacy_limited'] and not view['common_windows']
    assert 'Privacy creator' not in str(view) and view['creator_id'] is None
    assert crew(second,p,'leave',crew_id=cid).status_code==200


def test_outcome_closure_filters_map_and_stale_receipts_cannot_be_marked_met():
    from app.db import Project, ResourcePublication, SessionLocal
    from test_resource_map import query
    host,owner=account('Published outcome host');approved(host,owner)
    donor,_=account('Published donor')
    p=create(host,roles=[],supplies=[{'id':'packs','title':'Notebook packs','description':'New student notebook packs.','kind':'donate','quantity':10,'unit':'packs'}])
    now=datetime.now(timezone.utc)
    with SessionLocal() as db:
        db.add(ResourcePublication(project_id=p['id'],organization_id=owner['id'],latitude=34.10,longitude=-117.72,
            confirmed_at=now.isoformat(),expires_at=(now+timedelta(days=3)).isoformat(),priority='normal',logistics='Use the staffed public service desk.'))
        db.commit()
    assert query(donor,p['id'])
    assert outcome(host,p,'abandoned').status_code==200
    assert query(donor,p['id'])==[]
    assert action(donor,p,'pledge',{'supply_id':'packs','quantity':10}).status_code==409
    assert outcome(host,p,'reopen').status_code==200
    assert query(donor,p['id'])
    assert action(donor,p,'pledge',{'supply_id':'packs','quantity':10}).status_code==200
    pledge=details(host,p)['host']['supply_pledges'][0]
    assert action(host,p,'fulfill',{'pledge_id':pledge['id']}).status_code==200
    with SessionLocal() as db:
        db.get(ResourcePublication,p['id']).confirmed_at=(now-timedelta(days=30)).isoformat();db.commit()
    assert outcome(host,p,'met').status_code==409
    with SessionLocal() as db:
        db.get(ResourcePublication,p['id']).confirmed_at=now.isoformat();db.commit()
    assert outcome(host,p,'met').status_code==200
