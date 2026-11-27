import copy, itertools, random
import pytest
from app.domain import validate_tasks, match

def task(id='t1',skills=None,minutes=60,deps=None):
    return dict(id=id,title=id,description='',minutes=minutes,skills=skills or ['Programming'],deps=deps or [],done=False)
def member(id='v1',skills=None,capacity=120):
    return dict(id=id,name=id,skills=skills or ['Programming'],capacity=capacity,available=True,opted_in=True)
def state(tasks,members,assignments=None,declines=None):
    return dict(tasks=tasks,members=members,assignments=assignments or [],declines=declines or [],match=None)
def test_graph_rejects_cycles_missing_and_duplicate_ids():
    for tasks in [[task(deps=['t1'])],[task(deps=['missing'])],[task(),task()],[task('t1',deps=['t2']),task('t2',deps=['t1'])]]:
        with pytest.raises(ValueError): validate_tasks(tasks)
def test_greedy_trap_uses_specialist_for_exclusive_work():
    s=state([task('shared'),task('exclusive',['Teaching'])],[member('flex',['Teaching','Programming'],60),member('coder',capacity=60)])
    result=match(s)
    assert result['covered']==2
    assert next(p for p in result['proposals'] if p['task_id']=='exclusive')['member_id']=='flex'
def test_all_skills_opt_in_and_decline_are_hard_constraints():
    s=state([task(skills=['Teaching','Programming'])],[member('one',['Programming']),member('two',['Programming','Teaching'])],declines=[['t1','two']])
    assert match(s)['covered']==0
    s['declines']=[];s['members'][1]['opted_in']=False
    assert match(s)['covered']==0
def test_recovery_preserves_accepted_work():
    s=state([task('t1'),task('t2')],[member('one'),member('two')],assignments=[{'task_id':'t1','member_id':'one','status':'accepted'}],declines=[['t2','one']])
    result=match(s)
    assert result['covered']==2
    assert any(p['task_id']=='t1' and p['member_id']=='one' and p['preserved'] for p in result['proposals'])
def test_pending_and_completed_capacity_is_not_freed_or_double_counted():
    s=state([task('t1'),task('t2')],[member(capacity=120)],assignments=[{'task_id':'t1','member_id':'v1','status':'invited'}])
    assert match(s)['covered']==2
    s['tasks'][0]['done']=True;s['assignments'][0]['status']='completed';s['members'][0]['capacity']=60
    assert match(s)['covered']==0
def test_invalid_fixed_commitments_are_conflicts():
    s=state([task(minutes=120)],[member(capacity=60)],assignments=[{'task_id':'t1','member_id':'v1','status':'accepted'}])
    with pytest.raises(ValueError):match(s)

def test_confirmed_role_hours_reserve_capacity_for_task_matching():
    s=state([task(minutes=60)],[member(capacity=120)])
    s['roles']=[{'id':'crew','minutes':90}]
    s['role_signups']=[{'role_id':'crew','user_id':'v1','status':'confirmed'}]
    assert match(s)['covered']==0
    s['role_signups'][0]['status']='withdrawn'
    assert match(s)['covered']==1
def test_random_small_coverage_matches_exhaustive_oracle():
    rng=random.Random(7)
    for _ in range(12):
        tasks=[task(f't{i}',[rng.choice(['Programming','Teaching'])],rng.choice([30,60])) for i in range(4)]
        people=[member(f'v{i}',rng.choice([['Programming'],['Teaching'],['Teaching','Programming']]),rng.choice([30,60,90])) for i in range(3)]
        best=0
        for choices in itertools.product([-1,0,1,2],repeat=4):
            load=[0,0,0];valid=True
            for t,c in zip(tasks,choices):
                if c<0:continue
                if not all(sk in people[c]['skills'] for sk in t['skills']):valid=False;break
                load[c]+=t['minutes']
            if valid and all(n<=m['capacity'] for n,m in zip(load,people)):best=max(best,sum(c>=0 for c in choices))
        result=match(state(tasks,people));assert result['covered']==best;assert result['coverage_status']=='OPTIMAL'
