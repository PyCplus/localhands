from dataclasses import asdict
from itertools import combinations

from test_api import account
from test_community import action, create, details
from test_microtasks import mission
from test_resource_map import approved

from app.mission_batch import restore_snapshot
from app.mission_batch_engine import Batch, Mission, Pair, Volunteer, greedy, metrics, solve, valid_assignment


def test_batch_matches_exact_small_baseline_and_respects_conflicts_and_capacity():
    missions=(Mission('access',60,1,1,1),Mission('flyer',60,1,1,1),Mission('gardens',60,2,2,1))
    people=(Volunteer('specialist',120,2),Volunteer('general',60,1),Volunteer('new',60,1))
    pairs=(Pair('access','specialist',1200,True),Pair('access','general',1100,True),
           Pair('flyer','specialist',1150,True),Pair('gardens','specialist',1000,False),
           Pair('gardens','general',970,True),Pair('gardens','new',920,True))
    batch=Batch(missions,people,pairs,(('access','flyer'),))
    options=(selection for size in range(len(pairs)+1) for selection in combinations(pairs,size))
    best=max(tuple(metrics(batch,selection).values()) for selection in options if valid_assignment(batch,selection))
    selected,result=solve(batch)
    assert result['status']=='OPTIMAL' and result['coverage_bound']==best[0]
    assert valid_assignment(batch,selected) and tuple(result['objective'].values())==best
    assert result['greedy']==metrics(batch,greedy(batch)) and result['objective']['places']>result['greedy']['places']
    assert set(selected)=={pairs[1],pairs[2],pairs[3],pairs[5]}
    assert restore_snapshot(asdict(batch)).digest==batch.digest


def test_saved_batch_proposals_replay_and_use_normal_consent_and_capacity_checks():
    host,owner=account('Mission batch host')
    expert,expert_id=account('Mission batch specialist')
    beginner,beginner_id=account('Mission batch generalist')
    observer,_=account('Mission batch other host')
    approved(host,owner)

    common=['Gardening','3D printing']
    for client,skills in ((expert,[*common,'Translation','Design']),(beginner,common)):
        assert client.post('/v1/profile',json={'skills':skills,'matching_opt_in':True,'matching_remote':True}).status_code==200

    first=mission()
    first['title']='Prepare batch materials'
    first['roles'][0]['skills']=common
    second=mission()
    second['title']='Translate batch materials'
    second['microtask']['preferred_skills']=[]
    second['roles'][0]['skills']=[*common,'Translation']
    one,two=create(host,**first),create(host,**second)
    path=f"/v1/projects/{one['id']}/mission-batch"
    assert observer.get(path).status_code==404
    assert observer.get(path+'/replay').status_code==404
    assert {item['id'] for item in host.get(path).json()['projects']} >= {two['id']}
    result=host.post(path,json={'revision':one['revision'],'other_projects':[two['id']]})
    assert result.status_code==200,result.text
    batch=result.json()
    assert batch['objective']['places']==2 and batch['objective']['places']>=batch['greedy']['places']
    assert 'snapshot' not in batch
    assert 'mission_batch' not in host.get(f"/v1/projects/{one['id']}").json()
    assert host.get(path).json()['latest']['id']==batch['id']
    replay=host.get(path+'/replay').json()
    assert replay['snapshot_hash']==batch['snapshot_hash'] and replay['objective']==batch['objective']
    proposals={item['project_id']:item for item in batch['proposals']}
    assert proposals[one['id']]['user_id']==beginner_id['id']
    assert proposals[two['id']]['user_id']==expert_id['id']
    assert expert.get('/v1/role-invitations').json()==[]

    invite={'batch_project_id':one['id'],'batch_id':batch['id'],'proposal_id':proposals[two['id']]['id']}
    assert action(observer,two,'invite_volunteer',invite).status_code==403
    assert action(host,one,'invite_volunteer',invite).status_code==404
    assert action(host,two,'invite_volunteer',invite).status_code==200
    assert details(expert,two)['role_signups']==[]
    offer,=expert.get('/v1/role-invitations').json()
    profile=expert.get('/v1/profile').json()
    assert expert.post('/v1/profile',json={**profile,'matching_batch_capacity_minutes':0}).status_code==200
    assert action(expert,two,'accept_role_invite',{'invitation_id':offer['id']}).status_code==409
    assert expert.post('/v1/profile',json=profile).status_code==200
    assert action(expert,two,'accept_role_invite',{'invitation_id':offer['id']}).status_code==200
    assert details(expert,two)['role_signups'][0]['status']=='confirmed'
