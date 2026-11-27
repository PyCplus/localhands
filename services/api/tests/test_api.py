import os, tempfile, uuid
os.environ['AUTH_MODE']='local'
os.environ.pop('DATABASE_SCHEMA',None)
os.environ['DATABASE_URL']='sqlite:///'+os.path.join(tempfile.gettempdir(),'relaygraph-test-'+uuid.uuid4().hex+'.db').replace('\\','/')
from fastapi.testclient import TestClient
from app.main import app, limits

def account(name):
    limits.clear();client=TestClient(app)
    r=client.post('/v1/auth/register',json={'name':name,'email':uuid.uuid4().hex+'@test.example','password':'a-good-test-password'})
    assert r.status_code==200,r.text
    return client,r.json()
def project(client,**kwargs):
    r=client.post('/v1/projects',json={'title':'Test community workshop','goal':'Teach 30 students how to program','starter':True,**kwargs});assert r.status_code==200,r.text;return r.json()
def act(client,p,action,data=None):
    return client.post('/v1/projects/'+p['id']+'/actions',json={'revision':p['revision'],'action':action,'data':data or {}})
def test_accounts_and_shared_project_permissions():
    owner,_=account('Organizer');volunteer,_=account('Volunteer');outside,_=account('Outsider');p=project(owner)
    assert outside.get('/v1/projects/'+p['id']).status_code==404
    r=volunteer.post('/v1/join',json={'code':p['join_code']});assert r.status_code==200
    assert len(r.json()['members'])==2
    assert r.json()['join_code'] is None
    assert act(volunteer,r.json(),'approve_plan').status_code==403
    assert len(volunteer.get('/v1/projects').json())==1
def test_stale_revision_and_duplicate_approval_rejected():
    c,_=account('Owner');p=project(c)
    approved=act(c,p,'approve_plan');assert approved.status_code==200
    assert act(c,p,'approve_plan').status_code==409
    assert act(c,approved.json(),'approve_plan').status_code==409
def test_two_users_consent_and_capacity():
    c,_=account('Owner');v,u=account('Helper');p=project(c)
    p=v.post('/v1/join',json={'code':p['join_code']}).json()
    p=act(v,p,'participation',{'skills':['Programming','Teaching','Logistics','Coordination','Outreach'],'capacity':2400,'available':True}).json()
    p=act(c,p,'approve_plan').json();p=act(c,p,'optimize').json();assert p['match']['covered']==8
    # Choose work assigned to the actual volunteer.
    proposal=next(x for x in p['match']['proposals'] if x['member_id']==u['id'])
    p=act(c,p,'invite',{'task_ids':[proposal['task_id']]}).json();a=p['assignments'][0]
    assert act(c,p,'accept',{'assignment_id':a['id']}).status_code==403
    p=act(v,p,'accept',{'assignment_id':a['id']}).json()
    assert act(v,p,'participation',{'capacity':0}).status_code==409
    assert act(v,p,'accept',{'assignment_id':a['id']}).status_code==409
    p=act(v,p,'withdraw',{'assignment_id':a['id']}).json()
    assert [a['task_id'],u['id']] in p['declines']
def test_demo_recovery_preserves_committed_assignments_and_progress_rules():
    c,_=account('Owner');p=project(c,demo=True)
    p=act(c,p,'approve_plan').json();p=act(c,p,'optimize').json()
    proposals=p['match']['proposals'];ids=[x['task_id'] for x in proposals if not x['preserved']]
    p=act(c,p,'invite',{'task_ids':ids}).json()
    assert act(c,p,'invite',{'task_ids':ids}).status_code==409
    first=next(a for a in p['assignments'] if a['member_id'].startswith('sample-') and a['task_id']=='t7')
    p=act(c,p,'accept',{'assignment_id':first['id']}).json()
    assert act(c,p,'complete',{'assignment_id':first['id']}).status_code==409
    other=next(a for a in p['assignments'] if a['id']!=first['id'] and a['member_id'].startswith('sample-'))
    p=act(c,p,'decline',{'assignment_id':other['id']}).json();p=act(c,p,'optimize').json()
    assert any(x['task_id']==first['task_id'] and x['member_id']==first['member_id'] and x['preserved'] for x in p['match']['proposals'])
def test_logout_revokes_session_and_cross_origin_writes_fail():
    c,_=account('Owner')
    assert c.post('/v1/projects',headers={'origin':'https://untrusted.example'},json={'title':'Test','goal':'A long enough goal'}).status_code==403
    assert c.post('/v1/auth/logout').status_code==200
    assert c.get('/v1/me').status_code==401

def test_concurrent_invitation_approval_writes_only_once():
    from concurrent.futures import ThreadPoolExecutor
    c,_=account('Owner');p=project(c,demo=True)
    p=act(c,p,'approve_plan').json();p=act(c,p,'optimize').json()
    data={'task_ids':[x['task_id'] for x in p['match']['proposals']]}
    with ThreadPoolExecutor(max_workers=2) as executor:
        results=list(executor.map(lambda _:act(c,p,'invite',data),range(2)))
    assert sorted(r.status_code for r in results)==[200,409]
    saved=c.get('/v1/projects/'+p['id']).json()
    assert len(saved['assignments'])==8

def test_invalid_manual_plan_does_not_replace_existing_plan():
    c,_=account('Owner');p=project(c)
    r=act(c,p,'save_plan',{'tasks':[{'title':'Incomplete task'}]})
    assert r.status_code==422
    saved=c.get('/v1/projects/'+p['id']).json()
    assert saved['revision']==p['revision'] and len(saved['tasks'])==8
