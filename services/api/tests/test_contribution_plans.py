import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details
from test_preparation_impact import campaign, preparation, link, verify
from test_resource_map import approved, publish
from test_inventory import item_offer, RULES
from test_crews_outcomes import outcome
from app.db import Project, ResourcePublication, SessionLocal
from app.main import app
from app.community_domain import CommunityDetails


def bundle(client,p,*,target=4,items=None,revision=None,key=None,consent=True):
    return client.post(f"/v1/projects/{p['id']}/community",json={'revision':details(client,p)['revision'] if revision is None else revision,
        'action':'pledge_bundle','data':{'target_kits':target,'consent':consent,'request_key':key or str(uuid4()),
        'items':items if items is not None else [{'supply_id':'paper','quantity':2},{'supply_id':'pens','quantity':2}]}})


def test_combined_preview_explains_complementary_components_and_does_not_write():
    host,owner=account('Combined preview host');approved(host,owner)
    p,donor=campaign(host,target=10,stock=2,pen_stock=2)
    path=f"/v1/projects/{p['id']}/kit-scenarios"
    before=host.get(f"/v1/projects/{p['id']}").json()
    one=donor.post(path,json={'additions':[{'supply_id':'paper','quantity':3}]}).json()
    both=donor.post(path,json={'additions':[{'supply_id':'paper','quantity':3},{'supply_id':'pens','quantity':3}]}).json()
    assert one['additional_kits']==0 and both['additional_kits']==3 and both['buildable_after']==5
    assert host.get(f"/v1/projects/{p['id']}").json()==before
    plan=donor.get(f"/v1/projects/{p['id']}/contribution-plan?target=5").json()
    assert plan['can_offer'] and {r['supply_id']:r['quantity'] for r in plan['items']}=={'paper':3,'pens':3}
    for additions in ([{'supply_id':'paper','quantity':True}],[{'supply_id':'paper','quantity':9}],
        [{'supply_id':'paper','quantity':1}]*2,[{'supply_id':'unknown','quantity':1}]):
        assert donor.post(path,json={'additions':additions}).status_code==422
    assert not TestClient(app).get(f"/v1/projects/{p['id']}/contribution-plan?target=5").json()['can_offer']


def test_bundle_policy_failure_is_atomic_retry_is_safe_and_only_receipts_earn_credit():
    host,owner=account('Bundle host');approved(host,owner)
    p,_=campaign(host,pen_stock=2);donor,user=account('Bundle neighbor')
    assert action(host,p,'set_supply_policy',{'supply_id':'pens','policy':RULES}).status_code==200
    assert bundle(donor,p).status_code==422
    assert not details(donor,p)['supply_pledges'] and donor.get('/v1/projects').json()==[]
    items=[{'supply_id':'paper','quantity':2},{'supply_id':'pens','quantity':2,'item_offer':item_offer()}]
    key=str(uuid4());revision=details(donor,p)['revision']
    first=bundle(donor,p,items=items,key=key,revision=revision)
    assert first.status_code==200,first.text
    second=bundle(donor,p,items=items,key=key,revision=revision)
    assert second.status_code==200 and second.json()['replayed'] and second.json()['plan_id']==first.json()['plan_id']
    rows=details(donor,p)['supply_pledges'];assert len(rows)==2
    assert {r['contribution_plan_id'] for r in rows}=={first.json()['plan_id']}
    assert 'contribution_requests' not in donor.get(f"/v1/projects/{p['id']}").json()
    assert donor.get('/v1/impact').json()['points']==0
    assert details(donor,p)['kits']['materials_buildable']==2
    for row in rows:assert action(host,p,'fulfill',{'pledge_id':row['id']}).status_code==200
    assert details(donor,p)['kits']['materials_buildable']==4
    impact=donor.get('/v1/impact').json();assert impact['points']==20 and impact['community_points']==0
    changed=copy.deepcopy(items);changed[0]['quantity']=1
    assert bundle(donor,p,items=changed,key=key).status_code==409


def test_current_exact_quantities_consent_privacy_and_policy_versions_are_required():
    host,owner=account('Plan validation host');approved(host,owner)
    p,_=campaign(host,pen_stock=2);donor,_=account('Plan validation donor')
    assert bundle(donor,p,consent=False).status_code==422
    for items in ([{'supply_id':'paper','quantity':2}],[{'supply_id':'paper','quantity':2}]*2,
        [{'supply_id':'paper','quantity':True},{'supply_id':'pens','quantity':2}],
        [{'supply_id':'paper','quantity':2},{'supply_id':'pens','quantity':2,'item_offer':[]} ]):
        assert bundle(donor,p,items=items).status_code in {409,422}
    assert action(host,p,'set_supply_policy',{'supply_id':'pens','policy':RULES}).status_code==200
    assert action(host,p,'set_supply_policy',{'supply_id':'pens','policy':{**RULES,'collection_hours':'Saturday 10–2 at the library.'}}).status_code==200
    assert bundle(donor,p,items=[{'supply_id':'paper','quantity':2},{'supply_id':'pens','quantity':2,'item_offer':item_offer()}]).status_code==409
    assert not donor.get('/v1/projects').json()
    private=create(host,visibility='private')
    assert donor.get(f"/v1/projects/{private['id']}/contribution-plan?target=2").status_code==404
    assert donor.post(f"/v1/projects/{private['id']}/kit-scenarios",json={'additions':[]}).status_code==404
    assert bundle(host,p).status_code==403


def test_competing_bundles_reserve_every_component_once_with_no_partial_loser():
    host,owner=account('Concurrent bundle host');approved(host,owner)
    p,_=campaign(host,pen_stock=2)
    first,_=account('First bundle donor');second,_=account('Second bundle donor')
    revision=details(host,p)['revision']
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda client:bundle(client,p,revision=revision),(first,second)))
    assert sorted(r.status_code for r in results)==[200,409]
    rows=details(host,p)['host']['supply_pledges']
    offered=[r for r in rows if r['status']=='pledged']
    assert len(offered)==2 and len({r['user_id'] for r in offered})==1
    assert sorted(len(c.get('/v1/projects').json()) for c in (first,second))==[0,1]


def test_plans_distinguish_existing_promises_and_respect_closure_and_freshness():
    host,owner=account('Freshness bundle host');approved(host,owner)
    p,existing=campaign(host,pen_stock=2);donor,_=account('Later bundle donor')
    assert action(existing,p,'pledge',{'supply_id':'paper','quantity':2}).status_code==200
    plan=donor.get(f"/v1/projects/{p['id']}/contribution-plan?target=4").json()
    assert not plan['quantities_available'] and next(r for r in plan['items'] if r['supply_id']=='paper')['unavailable']==2
    assert bundle(donor,p).status_code==409
    assert outcome(host,p,'abandoned').status_code==200
    assert bundle(donor,p).status_code==409
    assert outcome(host,p,'reopen').status_code==200
    assert publish(host,details(host,p)).status_code==200
    with SessionLocal() as db:
        db.get(ResourcePublication,p['id']).confirmed_at=(datetime.now(timezone.utc)-timedelta(days=8)).isoformat();db.commit()
    assert not donor.get(f"/v1/projects/{p['id']}/contribution-plan?target=3").json()['can_offer']
    assert bundle(donor,p,target=3,items=[{'supply_id':'paper','quantity':1},{'supply_id':'pens','quantity':1}]).status_code==409


def test_outcome_ignores_source_announcements_but_retains_meaningful_change_detection():
    host,owner=account('Meaningful evidence host');approved(host,owner)
    volunteer,_=account('Guide author');p,_=campaign(host,target=2,stock=2);source=preparation(host)
    assert link(host,p,source).status_code==200;verify(host,source,volunteer)
    assert action(host,p,'reserve_kits',{'quantity':2}).status_code==200
    allocation=details(host,p)['host']['kits']['allocations'][0]
    assert action(host,p,'verify_kit_build',{'allocation_id':allocation['id'],'assembled':2,'checked_complete':True}).status_code==200
    assert outcome(host,p,'met').status_code==200
    path=f"/v1/projects/{p['id']}/outcome";before=host.get(path).json()
    assert action(host,source,'announce',{'subject':'Thank you for the guide','body':'Thank you for helping the packing team.','audience':'all'}).status_code==200
    after=host.get(path).json()
    assert not after['latest']['needs_review'] and after['history'][0]['snapshot']==before['history'][0]['snapshot']
    edited={k:v for k,v in details(host,source).items() if k in CommunityDetails.model_fields}
    edited['goal']+=' Include an additional accessibility review.'
    assert action(host,source,'edit',edited).status_code==200
    assert host.get(path).json()['latest']['needs_review']
    with SessionLocal() as db:
        project=db.get(Project,p['id']);state=copy.deepcopy(project.state)
        for ref in state['outcome_reviews']['history'][0]['snapshot']['preparation']:ref.pop('source_fingerprint',None)
        project.state=state;db.commit()
    # Legacy snapshots compare only the evidence fields they actually recorded.
    legacy=host.get(path).json();assert not legacy['latest']['needs_review']
    assert action(host,source,'unpublish').status_code==200
    assert host.get(path).json()['latest']['needs_review']
