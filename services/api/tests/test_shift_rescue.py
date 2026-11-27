from datetime import datetime, timedelta, timezone

from test_api import account
from test_community import action, create, details, payload, signup
from test_resource_map import approved

from app.community_domain import Preferences
from app.shift_rescue import standby_deadline


def test_standby_deadline_uses_quiet_hours_travel_and_contact_limits():
    now=datetime(2026,11,17,23,30,tzinfo=timezone.utc)
    state={'starts_at':(now+timedelta(hours=2)).isoformat(),'category':'Environment',
           'shift_rescue':{'policy':{'response_minutes':90}}}
    profile=Preferences(matching_opt_in=True,short_notice={'enabled':True,'categories':['Environment'],
        'timezone':'UTC','quiet_start':22,'quiet_end':7}).model_dump()
    assert standby_deadline(state,profile,now) is None
    profile['short_notice'].update(quiet_start=None,quiet_end=None)
    assert standby_deadline(state,profile,now)==(now+timedelta(hours=1)).isoformat()
    assert standby_deadline(state,profile,now,day=1) is None
    assert standby_deadline(state,profile,now,week=3) is None
    assert standby_deadline(state,profile,now,day=1,sending=False)
    profile['short_notice']['travel_minutes']=120
    assert standby_deadline(state,profile,now) is None


def test_confirmed_cancellation_opens_only_its_seat_and_replacement_accepts():
    host,owner=account('Shift coordinator')
    first,_=account('Original shift volunteer')
    stable,stable_user=account('Remaining shift volunteer')
    opted,backup=account('Short notice backup')
    local_only,_=account('Regular matching only')
    wrong_skill,_=account('Short notice different skill')
    starts=datetime.now(timezone.utc)+timedelta(hours=5)
    project=create(host,starts_at=starts.isoformat(),ends_at=(starts+timedelta(hours=2)).isoformat(),
        location={**payload()['location'],'venue':'Community garden gate'},supplies=[],
        roles=[{'id':'pack','title':'Garden supply lead','description':'Sort hand tools and plant markers.',
                'slots':3,'minutes':120,'skills':['Gardening']}])
    policy={'enabled':True,'window_hours':12,'response_minutes':30}
    assert action(host,project,'configure_shift_rescue',policy).status_code==409
    approved(host,owner)
    assert action(host,project,'configure_shift_rescue',policy).status_code==200
    for client in (first,stable,opted,local_only,wrong_skill):
        profile={'city':'Claremont','region':'California','country':'United States',
                 'skills':['Cooking' if client==wrong_skill else 'Gardening'],'matching_opt_in':True,
                 'short_notice':{'enabled':client in {opted,wrong_skill},'categories':['Environment']}}
        assert client.post('/v1/profile',json=profile).status_code==200
    a,b=signup(first,project,'pack'),signup(stable,project,'pack')
    for row in (a,b):assert action(host,project,'confirm_role',{'signup_id':row['id']}).status_code==200
    assert details(host,project)['host']['shift_rescue']['incidents']==[]
    assert action(first,project,'withdraw_role',{'signup_id':a['id']}).status_code==200
    incident,=details(host,project)['host']['shift_rescue']['incidents']
    assert incident['status']=='open' and incident['target']==2 and incident['accepted']==1
    assert 'shift_rescue' not in details(local_only,project)
    search={'rescue_id':incident['id']}
    assert action(local_only,project,'search_shift_rescue',search).status_code==403
    assert action(host,project,'search_shift_rescue',search).status_code==200
    incident,=details(host,project)['host']['shift_rescue']['incidents']
    proposal,=incident['search']['candidates']
    assert proposal['user_id']==backup['id']
    assert action(host,project,'invite_volunteer',{**search,'proposal_id':proposal['id']}).status_code==200
    assert details(host,project)['host']['shift_rescue']['incidents'][0]['responses']=={'invited':1}
    offer,=opted.get('/v1/role-invitations').json()
    assert offer['rescue'] and local_only.get('/v1/role-invitations').json()==[]
    accept={'invitation_id':offer['id'],'availability_confirmed':True}
    profile=opted.get('/v1/profile').json()
    blocked={**profile,'short_notice':{**profile['short_notice'],'enabled':False}}
    assert opted.post('/v1/profile',json=blocked).status_code==200
    assert action(opted,project,'accept_role_invite',accept).status_code==409
    assert opted.post('/v1/profile',json=profile).status_code==200
    assert action(opted,project,'accept_role_invite',accept).status_code==200
    host_view=details(host,project)['host']
    incident,=host_view['shift_rescue']['incidents']
    assert incident['status']=='filled' and incident['filled_at'] and incident['responses']=={'accepted':1}
    assert {row['user_id'] for row in host_view['role_signups'] if row['status']=='confirmed'}=={backup['id'],stable_user['id']}
    assert any(row['subject']=='A Shift Rescue replacement accepted' for row in host.get('/v1/inbox').json())
