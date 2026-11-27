from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, payload
from test_resource_map import approved, publish, query
from app.main import app


def mission(mode='remote', **updates):
    return payload(
        title='Translate the pantry flyer', supplies=[],
        roles=[{'id':'translate','title':'Flyer translator','description':'Translate the approved flyer.',
                'slots':1,'minutes':75,'skills':[' Translation ']}],
        microtask={'work_mode':mode,'deliverable':'One accessible pantry flyer in Spanish.',
                   'checklist':['Keep the existing dates','Include the pantry phone number'],
                   'due_at':(datetime.now(timezone.utc)+timedelta(days=3)).isoformat(),
                   'min_minutes':30,'preferred_skills':[' DESIGN ']},
        **updates,
    )


def set_skills(client,*skills,remote=False):
    result=client.post('/v1/profile',json={'skills':skills,'matching_opt_in':True,'matching_remote':remote})
    assert result.status_code==200,result.text
    return result.json()


def test_publication_discovery_and_remote_matching():
    host,owner=account('Mission publisher')
    worker,worker_user=account('Mission translator')
    second,second_user=account('Translator without preferred skill')
    outsider,_=account('Local-only translator')
    raw=mission()
    assert host.post('/v1/community',json=raw).status_code==409
    draft=create(host,**{**raw,'visibility':'private'})
    assert outsider.get(f"/v1/projects/{draft['id']}/community").status_code==404
    approved(host,owner)
    assert action(host,draft,'edit',raw).status_code==200
    listing=details(host,draft)
    assert listing['microtask']['preferred_skills']==['Design']
    assert listing['roles'][0]['skills']==['Translation']
    assert listing['location']['city']=='' and listing['location']['lat'] is None
    assert publish(host,listing).status_code==422
    assert query(outsider,draft['id'])==[]
    cards=outsider.get('/v1/discover',params={'kind':'microtask','q':'accessible pantry flyer'}).json()
    assert any(card['id']==draft['id'] for card in cards)
    assert set_skills(worker,'translation',' DESIGN ','Coding','Programming',remote=True)['skills']==[
        'Translation','Design','Programming',
    ]
    set_skills(second,'Translation',remote=True)
    set_skills(outsider,'Translation')
    assert action(host,draft,'find_volunteers').status_code==200
    run=details(host,draft)['host']['recruitment']
    all_candidates={row['user_id']:row for row in run['candidates']}
    winner=all_candidates[worker_user['id']]
    assert winner['score']>all_candidates[second_user['id']]['score']
    assert 'Preferred skills: Design' in winner['reason']
    assert not any(row['opportunity']['id']==draft['id'] for row in outsider.get('/v1/recommendations').json()['items'])
    assert action(host,draft,'invite_volunteer',{'proposal_id':winner['id']}).status_code==200
    invite,=worker.get('/v1/role-invitations').json()
    assert details(host,draft)['host']['role_signups']==[]
    assert action(worker,draft,'accept_role_invite',{'invitation_id':invite['id']}).status_code==200
    assert details(worker,draft)['role_signups'][0]['status']=='confirmed'
    assert host.post('/v1/resource-map/organization',json={'name':'Changed organization','kind':'Pantry'}).status_code==200
    assert outsider.get(f"/v1/projects/{draft['id']}/community").status_code==404
    assert draft['id'] not in {row['id'] for row in outsider.get('/v1/discover').json()}


def test_mission_submission_review_privacy_and_exactly_once_credit():
    host,owner=account('Skill Mission reviewer')
    worker,_=account('Skill Mission assistant')
    outsider,_=account('Mission stranger')
    approved(host,owner)
    set_skills(worker,'Translation')
    project=create(host,**mission('onsite',location={**payload()['location'],'venue':'Public library'}))
    assert publish(host,project).status_code==200
    feature,=query(outsider,project['id'])
    assert feature['properties']['kind']=='volunteer'
    assert feature['properties']['microtask']['deliverable']==project['microtask']['deliverable']
    assert action(outsider,project,'request_role',{'role_id':'translate'}).status_code==422
    assert action(worker,project,'request_role',{'role_id':'translate'}).status_code==200
    signup,=details(worker,project)['role_signups']
    data={'signup_id':signup['id']}
    assert action(worker,project,'submit_mission',{**data,'note':'Draft attached outside the app.'}).status_code==409
    assert action(host,project,'confirm_role',data).status_code==200
    assert action(host,project,'attendance',{**data,'minutes':45}).status_code==409
    note='A private draft was delivered through the organizer’s approved channel.'
    assert action(worker,project,'submit_mission',{**data,'note':note}).status_code==200
    assert note not in str(details(outsider,project))
    assert note not in str(outsider.get('/v1/discover').json())
    assert 'mission_work' not in worker.get(f"/v1/projects/{project['id']}").json()
    assert note in str(details(host,project)['mission_work'])
    assert worker.get('/v1/impact').json()['minutes']==0
    assert action(worker,project,'verify_mission',{**data,'minutes':45,'checklist_confirmed':True}).status_code==403
    assert action(host,project,'verify_mission',{**data,'minutes':45}).status_code==409
    assert action(host,project,'revise_mission',{**data,'note':'Use the current pantry hours.'}).status_code==200
    assert action(worker,project,'submit_mission',{**data,'note':'Corrected the hours and shared the final version.'}).status_code==200
    current=details(host,project)
    verify={'revision':current['revision'],'action':'verify_mission',
            'data':{**data,'minutes':45,'checklist_confirmed':True}}
    barrier=Barrier(2)

    def verify_concurrently():
        client=TestClient(app,cookies=dict(host.cookies))
        barrier.wait()
        return client.post(f"/v1/projects/{project['id']}/community",json=verify).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:verify_concurrently(),range(2)))
    assert sorted(results)==[200,409]
    work=details(worker,project)['mission_work'][signup['id']]
    assert [row['status'] for row in work['updates']]==['submitted','revision_requested','submitted','verified']
    impact=worker.get('/v1/impact').json()
    assert impact['minutes']==45 and impact['events']==0 and impact['community_points']>0
    assert any('Skill Mission work was verified' in row['subject'] for row in worker.get('/v1/inbox').json())


def test_credential_requires_an_organization_review_valid_through_work():
    host,owner=account('Organization reviewer')
    worker,_=account('Qualified volunteer')
    approved(host,owner)
    set_skills(worker,'Translation',remote=True)
    raw=mission()
    raw['roles'][0]['credential']='Organization translation approval'
    project=create(host,**raw)
    assert action(host,project,'find_volunteers').status_code==200
    assert details(host,project)['host']['recruitment']['candidates']==[]
    assert action(worker,project,'request_role',{'role_id':'translate'}).status_code==200
    signup,=details(worker,project)['role_signups']
    confirmation={'signup_id':signup['id'],'credential_checked':True}
    assert action(host,project,'confirm_role',confirmation).status_code==422
    expires_early=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    assert action(host,project,'confirm_role',{**confirmation,'credential_valid_through':expires_early}).status_code==409
    expires_later=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
    assert action(host,project,'confirm_role',{**confirmation,'credential_valid_through':expires_later}).status_code==200
    assert expires_later not in details(worker,project)
    for client in (worker,host,TestClient(app)):
        assert 'mission_credential_reviews' not in str(details(client,project))


def test_reusable_skill_review_is_private_scoped_and_rechecked_at_acceptance():
    host,owner=account('Skill review issuer')
    other,other_owner=account('Unrelated review issuer')
    volunteer,user=account('Review consent volunteer')
    approved(host,owner)
    approved(other,other_owner)
    set_skills(volunteer,'Translation',remote=True)
    raw=mission()
    raw['microtask']['organization_reviewed_skills']=['Translation']
    first=create(host,**raw)
    next_mission=create(host,**raw)
    outside=create(other,**raw)
    long_window=mission()
    long_window['microtask'].update(organization_reviewed_skills=['Translation'],
        due_at=(datetime.now(timezone.utc)+timedelta(days=15)).isoformat())
    later=create(host,**long_window)

    def matches(client,p):
        assert action(client,p,'find_volunteers').status_code==200
        return [row for row in details(client,p)['host']['recruitment']['candidates'] if row['user_id']==user['id']]

    assert matches(host,next_mission)==[]
    assert action(volunteer,first,'request_role',{'role_id':'translate','reuse_organization_skill_review':True}).status_code==200
    signup,=details(volunteer,first)['role_signups']
    assert details(host,first)['host']['missing_skill_reviews']=={signup['id']:['Translation']}
    assert action(host,first,'confirm_role',{'signup_id':signup['id']}).status_code==409
    deadline=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
    assert action(host,first,'confirm_role',{'signup_id':signup['id'],
        'reviewed_skills_confirmed':True,'reviewed_skills_valid_through':deadline}).status_code==200
    private,=volunteer.get('/v1/skill-evidence').json()['items']
    assert private['active'] and private['skill']=='Translation'
    assert other.get('/v1/skill-evidence').json()['items']==[]
    assert other.post(f"/v1/skill-evidence/{private['id']}/revoke").status_code==404
    assert private['id'] not in str(details(other,next_mission))
    assert matches(other,outside)==[]
    assert matches(host,later)==[]
    proposal,=matches(host,next_mission)
    assert 'valid through the work window' in proposal['reason']
    recommended=volunteer.get('/v1/recommendations').json()['items']
    assert next_mission['id'] in {row['opportunity']['id'] for row in recommended}
    assert outside['id'] not in {row['opportunity']['id'] for row in recommended}
    assert action(host,next_mission,'invite_volunteer',{'proposal_id':proposal['id']}).status_code==200
    offer,=volunteer.get('/v1/role-invitations').json()
    assert volunteer.post(f"/v1/skill-evidence/{private['id']}/revoke").status_code==200
    assert action(volunteer,next_mission,'accept_role_invite',{'invitation_id':offer['id']}).status_code==409
    assert volunteer.get('/v1/role-invitations').json()==[]
    assert details(host,next_mission)['role_counts']['translate']==0
    assert any('canceled after a skill review changed' in row['subject'] for row in host.get('/v1/inbox').json())
    assert details(volunteer,first)['role_signups'][0]['status']=='confirmed'
    assert volunteer.get('/v1/skill-evidence').json()['items']==[]
