from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, payload
from test_resource_map import approved, publish, query

from app import delivery
from app.main import app


def transport_action(client,project,name,**data):
    return action(client,project,name,{'request_id':str(uuid4()),**data})


def clock_for_handoffs(monkeypatch,pickup,dropoff):
    apply=delivery.apply
    def run(db,project,state,user,name,data,instant,*args,**kwargs):
        if name in {'donor_pickup','driver_pickup'}:instant=pickup+timedelta(minutes=2)
        if name in {'driver_dropoff','recipient_receipt'}:instant=dropoff+timedelta(minutes=2)
        return apply(db,project,state,user,name,data,instant,*args,**kwargs)
    monkeypatch.setattr(delivery,'apply',run)


@pytest.mark.parametrize('outcome',['receipt','pickup_mismatch','withdrawal_after_pickup'])
def test_donation_transport_separates_giving_driver_and_verified_receipt(monkeypatch,outcome):
    host,receiver=account('Library receiving organization')
    donor,donating_org=account('Bookstore donating organization')
    driver,driver_user=account('Eligible delivery volunteer')
    small,small_user=account('Volunteer with a smaller vehicle')
    approved(host,receiver)
    approved(donor,donating_org)
    p=create(host,roles=[],location={**payload()['location'],'venue':'Claremont Public Library'},
        supplies=[{'id':'kits','title':'Boxed school supply kits','description':'Unopened and clean boxed kits.',
                   'quantity':30,'unit':'kits','item_category':'School supplies'}])
    assert publish(host,p).status_code==200
    assert action(donor,p,'pledge',{'supply_id':'kits','quantity':20}).status_code==200
    pledge,=details(donor,p)['supply_pledges']
    start=datetime.now(timezone.utc)+timedelta(hours=2)
    dropoff=start+timedelta(hours=1)
    private='Research bookstore loading desk, 250 fictional Cedar Street'
    proposal={'pledge_id':pledge['id'],'pickup_city':'Claremont','pickup_site':private,
              'pickup_start':start.isoformat(),'pickup_end':(start+timedelta(minutes=15)).isoformat(),
              'dropoff_start':dropoff.isoformat(),'dropoff_end':(dropoff+timedelta(minutes=30)).isoformat(),
              'planning_minutes':25,'kilograms':30,'liters':80,'lift_kilograms':10,
              'public_staffed_pickup':True,'lawful_packaged_goods':True}
    assert transport_action(donor,p,'propose_delivery',**{**proposal,'planning_minutes':50}).status_code==422
    post=transport_action(donor,p,'propose_delivery',**proposal)
    assert post.status_code==200,post.text
    job,=details(host,p)['delivery_jobs']
    assert job['pickup_site']==private and job['status']=='proposed'
    assert {item['properties']['kind'] for item in query(TestClient(app),p['id'])}=={'giving'}
    assert transport_action(driver,p,'approve_delivery',job_id=job['id'],verified_site_and_goods=True).status_code==403
    assert transport_action(host,p,'approve_delivery',job_id=job['id'],verified_site_and_goods=True).status_code==200
    features=query(TestClient(app),p['id'])
    assert {item['properties']['kind'] for item in features}=={'giving','volunteer'} and private not in str(features)
    assert private not in str(details(driver,p))
    assert private not in host.get(f"/v1/projects/{p['id']}").text
    for client,kg in ((driver,40),(small,20),(donor,40)):
        profile={'city':'Claremont','skills':['Transportation'],'matching_opt_in':True,
            'delivery':{'enabled':True,'kilograms':kg,'liters':100,'lift_kilograms':15}}
        assert client.post('/v1/profile',json=profile).status_code==200
    assert action(host,p,'find_volunteers').status_code==200
    candidates={item['user_id']:item for item in details(host,p)['host']['recruitment']['candidates']}
    assert small_user['id'] not in candidates and donating_org['id'] not in candidates
    match=candidates[driver_user['id']]
    assert action(host,p,'invite_volunteer',{'proposal_id':match['id']}).status_code==200
    offer,=driver.get('/v1/role-invitations').json()
    assert private not in str(offer)
    assert action(driver,p,'accept_role_invite',{'invitation_id':offer['id']}).status_code==422
    if outcome=='receipt':
        body={'revision':offer['revision'],'action':'accept_role_invite','data':{
            'invitation_id':offer['id'],'delivery_instructions_ack':True,
        }}
        barrier=Barrier(2)
        def accept(_):
            client=TestClient(app,cookies=dict(driver.cookies))
            barrier.wait()
            return client.post(f"/v1/projects/{p['id']}/community",json=body).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(accept,range(2)))==[200,409]
    else:
        assert action(driver,p,'accept_role_invite',{'invitation_id':offer['id'],'delivery_instructions_ack':True}).status_code==200
    assert details(driver,p)['delivery_jobs'][0]['pickup_site']==private
    assert details(small,p)['delivery_jobs']==[]
    if outcome=='receipt':
        other=create(small,starts_at=(start+timedelta(minutes=10)).isoformat(),
                     ends_at=(start+timedelta(hours=2)).isoformat())
        assert action(driver,other,'request_role',{'role_id':'crew'}).status_code==200
        parallel,=details(driver,other)['role_signups']
        assert action(small,other,'confirm_role',{'signup_id':parallel['id']}).status_code==409
    assert action(host,p,'fulfill',{'pledge_id':pledge['id'],'quantity':20}).status_code==409
    assert transport_action(donor,p,'donor_pickup',job_id=job['id'],quantity=18).status_code==409
    clock_for_handoffs(monkeypatch,start,dropoff)
    assert transport_action(donor,p,'donor_pickup',job_id=job['id'],quantity=18).status_code==200
    assert transport_action(host,p,'recipient_receipt',job_id=job['id'],quantity=17,rejected=1).status_code==409
    if outcome!='receipt':
        signup,=details(driver,p)['role_signups']
        if outcome=='pickup_mismatch':
            assert transport_action(driver,p,'driver_pickup',job_id=job['id'],quantity=16).status_code==200
        else:
            assert action(driver,p,'withdraw_role',{'signup_id':signup['id']}).status_code==200
        assert details(host,p)['delivery_jobs'][0]['status']=='exception'
        assert details(driver,p)['role_signups'][0]['status']=='confirmed'
        assert details(host,p)['supply_progress']['kits']['received']==0
        assert transport_action(host,p,'resolve_delivery_return',job_id=job['id'],custody_resolved=True,
                                reason='Both organizations confirmed return to the staffed pickup site.').status_code==200
        assert details(host,p)['delivery_jobs'][0]['status']=='returned'
        assert details(host,p)['supply_progress']['kits']['available']==30
        assert donor.get('/v1/impact').json()['points']==0
        assert driver.get('/v1/impact').json()['minutes']==0
        return
    assert transport_action(driver,p,'driver_pickup',job_id=job['id'],quantity=18).status_code==200
    assert transport_action(driver,p,'driver_dropoff',job_id=job['id'],quantity=18).status_code==200
    transit=details(host,p)['supply_progress']['kits']
    assert (transit['received'],transit['in_transit'],transit['approved'],transit['pledged'])==(0,18,2,20)
    revision=details(host,p)['revision']
    body={'revision':revision,'action':'recipient_receipt','data':{'request_id':str(uuid4()),'job_id':job['id'],'quantity':17,'rejected':1}}
    for _ in range(5):assert host.post(f"/v1/projects/{p['id']}/community",json=body).status_code==200
    complete=details(host,p)
    assert complete['revision']==revision+1
    assert complete['delivery_jobs'][0]['accepted_quantity']==17 and 'pickup_site' not in complete['delivery_jobs'][0]
    assert complete['supply_progress']['kits']['received']==17 and complete['supply_progress']['kits']['available']==13
    feature,=query(TestClient(app),p['id'],kind='giving')
    assert feature['properties']['items'][0]['received']==17
    assert driver.get('/v1/impact').json()['minutes']==90
    assert donor.get('/v1/impact').json()['points']==85
