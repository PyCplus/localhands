from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details
from test_resource_map import approved, publish, query

from app.db import ResourcePublication, SessionLocal
from app.main import app


RULES={'new_only':True,'unopened':True,'original_packaging':True,'minimum_days':10,
       'collection_hours':'Weekdays 10–2 at the pantry desk.','substitutions':['Sealed soap kit']}


def case():
    host,owner=account('Pantry inventory coordinator')
    approved(host,owner)
    guest,_=account('Pantry inventory donor')
    project=create(host,roles=[],supplies=[{'id':'hygiene','title':'Sealed hygiene kit',
        'description':'A sealed kit with toothbrush and toothpaste.','item_category':'Hygiene','quantity':40,'unit':'kits'}])
    assert action(host,project,'set_supply_policy',{'supply_id':'hygiene','policy':RULES}).status_code==200
    assert publish(host,details(host,project)).status_code==200
    return host,guest,project


def item_offer(**changes):
    return {'version':1,'variant':'requested','condition':'new','clean':True,'unopened':True,
            'original_packaging':True,'expires_on':(datetime.now(timezone.utc)+timedelta(days=30)).date().isoformat(),**changes}


def pledge(client,project,quantity=10,**offer):
    return action(client,project,'pledge',{'supply_id':'hygiene','quantity':quantity,'item_offer':item_offer(**offer)})


def test_pantry_rules_validate_compatibility_and_receipts_track_only_verified_units():
    host,guest,project=case()
    other,_=account('Volunteer observing pantry')
    initial,=query(TestClient(app),project['id'],kind='giving')
    assert initial['properties']['items'][0]['acceptance']['version']==1
    assert initial['properties']['need_policy']=='quantity_and_deadline_v2'
    assert pledge(guest,project,unopened=False).status_code==422
    assert pledge(guest,project,condition='used').status_code==422
    assert pledge(guest,project,expires_on='2020-01-01').status_code==422
    assert pledge(guest,project,variant='substitution',offered_item='Aerosol can').status_code==422
    assert pledge(guest,project).status_code==200
    assert details(guest,project)['supply_progress']['hygiene']['received']==0
    record,=details(guest,project)['supply_pledges']
    assert action(other,project,'fulfill',{'pledge_id':record['id'],'quantity':8}).status_code==403
    total={'pledge_id':record['id'],'quantity':8,'rejected':2,'rejection_reason':'Two boxes arrived unsealed.'}
    assert action(host,project,'fulfill',total).status_code==200
    assert action(host,project,'fulfill',total).status_code==409
    canonical=details(guest,project)['supply_progress']['hygiene']
    feature,=query(other,project['id'],kind='giving')
    assert feature['properties']['items'][0]==canonical
    assert (canonical['pledged'],canonical['received'],canonical['rejected'],canonical['available'])==(0,8,2,32)
    assert 'Two boxes arrived' not in str(feature) and 'item_offer' not in str(feature)
    assert guest.get('/v1/impact').json()['points']==40


def test_alternatives_only_reserve_after_review_and_policy_versions_are_checked():
    host,guest,project=case()
    other,_=account('Another pantry donor')
    assert pledge(guest,project,quantity=35,variant='other',offered_item='Small sealed hygiene pack').status_code==200
    proposal,=details(guest,project)['supply_pledges']
    assert proposal['status']=='review_pending'
    partial=details(host,project)['supply_progress']['hygiene']
    assert (partial['awaiting_review'],partial['available'],partial['pledged'])==(35,40,0)
    assert action(host,project,'fulfill',{'pledge_id':proposal['id'],'quantity':12}).status_code==409
    assert pledge(other,project,quantity=10).status_code==200
    approval={'pledge_id':proposal['id'],'verified_compatibility':True}
    assert action(host,project,'approve_pledge',approval).status_code==409
    assert action(host,project,'set_supply_policy',{'supply_id':'hygiene','policy':{**RULES,'minimum_days':14}}).status_code==200
    assert pledge(guest,project,version=1).status_code==409
    assert action(host,project,'approve_pledge',approval).status_code==409
    assert action(guest,project,'cancel_pledge',{'pledge_id':proposal['id']}).status_code==200
    assert pledge(guest,project,quantity=20,version=2,variant='substitution',offered_item='Sealed soap kit').status_code==200
    newest=details(guest,project)['supply_pledges'][-1]
    assert action(host,project,'approve_pledge',{'pledge_id':newest['id']}).status_code==409
    assert action(host,project,'approve_pledge',{'pledge_id':newest['id'],'verified_compatibility':True}).status_code==200
    count=details(host,project)['supply_progress']['hygiene']
    assert (count['unreviewed_pledged'],count['approved'],count['available'])==(10,20,10)


def test_expired_pantry_needs_show_gray_and_require_reconfirmation():
    host,guest,project=case()
    with SessionLocal() as db:
        row=db.get(ResourcePublication,project['id'])
        row.expires_at=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat()
        db.commit()
    feature,=query(guest,project['id'],kind='giving')
    assert feature['properties']['need']=='unknown' and not feature['properties']['accepting_pledges']
    assert details(guest,project)['supply_intake_open'] is False
    assert pledge(guest,project).status_code==409
    assert publish(host,details(host,project)).status_code==200
    assert details(guest,project)['supply_intake_open'] is True
    assert pledge(guest,project).status_code==200


def test_concurrent_alternative_approvals_cannot_reserve_the_same_units():
    host,first,project=case()
    second,_=account('Second substitute donor')
    offers=[]
    for donor in (first,second):
        assert pledge(donor,project,quantity=25,variant='substitution',offered_item='Sealed soap kit').status_code==200
        offers.append(details(donor,project)['supply_pledges'][0]['id'])
    revision=details(host,project)['revision']
    barrier=Barrier(2)
    def approve(offer):
        client=TestClient(app,cookies=dict(host.cookies))
        barrier.wait()
        return client.post(f"/v1/projects/{project['id']}/community",json={
            'revision':revision,'action':'approve_pledge','data':{'pledge_id':offer,'verified_compatibility':True},
        }).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(approve,offers))==[200,409]
    progress=details(host,project)['supply_progress']['hygiene']
    assert (progress['approved'],progress['awaiting_review'],progress['available'])==(25,25,15)
