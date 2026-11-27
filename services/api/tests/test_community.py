from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from test_api import account
from app.main import app

def payload(**overrides):
    return {'title':'Build a welcoming community garden','goal':'Create raised garden beds, plant native seedlings, and make a space our neighbors can share.','category':'Environment','visibility':'public','location':{'city':'Claremont','region':'California','country':'United States','lat':34.0967,'lng':-117.7198},'roles':[{'id':'crew','title':'Planting crew','description':'Help plant and water seedlings. Beginners are welcome.','slots':1,'minutes':120,'skills':[]},{'id':'lead','title':'Garden coordinator','description':'Coordinate supplies and planting teams.','slots':1,'minutes':180,'skills':['Coordination']}],'supplies':[{'id':'shovels','title':'Shovels','description':'Lend a shovel for the workday.','kind':'lend','quantity':3,'unit':'shovels'},{'id':'plants','title':'Native plants','description':'Donate local plants.','kind':'donate','quantity':100,'unit':'plants'}],**overrides}
def create(c,**kw):
    r=c.post('/v1/community',json=payload(**kw));assert r.status_code==200,r.text;return r.json()
def details(c,p):
    r=c.get('/v1/projects/'+p['id']+'/community');assert r.status_code==200,r.text;return r.json()
def action(c,p,a,d=None):
    current=details(c,p)
    return c.post('/v1/projects/'+p['id']+'/community',json={'revision':current['revision'],'action':a,'data':d or {}})
def signup(c,p,role='crew'):
    r=action(c,p,'request_role',{'role_id':role});assert r.status_code==200,r.text
    return details(c,p)['role_signups'][-1]

def test_location_optional_and_meeting_point_sent_only_to_confirmed_volunteers():
    host,_=account('Private Venue Host')
    volunteer,helper=account('Confirmed Helper')
    pending,_=account('Pending Helper')
    for client in (volunteer,pending):
        assert client.post('/v1/profile',json={'city':'Claremont','country':'United States','skills':['Programming']}).status_code==200
    start=datetime.now(timezone.utc)+timedelta(days=3)
    project=create(host,title='Workshop with private meeting instructions',location={},
                   starts_at=start.isoformat(),ends_at=(start+timedelta(hours=2)).isoformat(),
                   roles=[{'id':'crew','title':'Coding mentor','description':'Help students learn programming.',
                           'slots':2,'minutes':90,'skills':['Programming']}])
    guest=TestClient(app)
    in_area=guest.get('/v1/discover',params={'locality':'Claremont','q':'private meeting instructions'}).json()
    assert [item['id'] for item in in_area]==[project['id']]
    assert guest.get('/v1/discover',params={'lat':34.1,'lng':-117.72,
                                           'q':'private meeting instructions'}).json()==[]
    recommended=next(item for item in volunteer.get('/v1/recommendations').json()['items']
                     if item['opportunity']['id']==project['id'])
    assert 'Travel distance is unconfirmed' in recommended['reason']
    assert action(host,project,'find_volunteers').status_code==200
    assert details(host,project)['host']['recruitment']['candidates']==[]
    accepted=signup(volunteer,project)
    signup(pending,project)
    assert action(host,project,'confirm_role',{'signup_id':accepted['id']}).status_code==200
    assert accepted['user_id']==helper['id']
    secret='Meet at 123 Private Lane.'
    assert action(host,project,'announce',{'subject':'Meeting point','body':secret,'audience':'confirmed'}).status_code==200
    assert secret in volunteer.get('/v1/inbox').text
    assert secret not in pending.get('/v1/inbox').text
    assert secret not in guest.get(f"/v1/projects/{project['id']}/community").text
def test_discovery_excludes_private_and_sample_records_and_keeps_addresses_private():
    host,_=account('Host');v,_=account('Neighbor')
    pub=create(host);private=create(host,visibility='private');demo=create(host,demo=True)
    assert v.post('/v1/profile',json={'address':'123 PRIVATE STREET','city':'Claremont','region':'California','country':'United States'}).status_code==200
    found=v.get('/v1/discover?locality=Claremont').json();ids={x['id'] for x in found}
    assert pub['id'] in ids and private['id'] not in ids and demo['id'] not in ids
    assert 'PRIVATE STREET' not in str(found) and 'join_code' not in str(found) and 'members' not in str(found)
    assert v.get('/v1/projects/'+private['id']+'/community').status_code==404
    assert 'host' not in details(v,pub)

    guest=TestClient(app)
    guest_found=guest.get('/v1/discover?locality=Claremont').json()
    guest_ids={item['id'] for item in guest_found}
    assert pub['id'] in guest_ids and private['id'] not in guest_ids and demo['id'] not in guest_ids
    assert not {'host','role_signups','supply_pledges','join_code','members'} & details(guest,pub).keys()
    assert guest.get(f"/v1/projects/{private['id']}/community").status_code==404
    assert guest.get(f"/v1/projects/{demo['id']}/community").status_code==404
    assert action(guest,pub,'request_role',{'role_id':'crew'}).status_code==401
def test_real_radius_filter_and_datetime_validation():
    h,_=account('Host');p=create(h)
    near=h.get('/v1/discover?lat=34.0967&lng=-117.7198&radius_km=5').json()
    far=h.get('/v1/discover?lat=40.7128&lng=-74.006&radius_km=5').json()
    assert p['id'] in {x['id'] for x in near} and p['id'] not in {x['id'] for x in far}
    assert h.post('/v1/community',json=payload(starts_at='2026-11-15T10:00:00')).status_code==422
    assert h.post('/v1/community',json=payload(starts_at='2026-11-15T10:00:00Z',ends_at='2026-11-15T09:00:00Z')).status_code==422
def test_required_skills_headcount_and_volunteer_consent():
    h,_=account('Host');v,_=account('Volunteer');w,_=account('Other');p=create(h)
    assert action(v,p,'request_role',{'role_id':'lead'}).status_code==422
    assert v.post('/v1/profile',json={'skills':['Coordination']}).status_code==200
    lead=signup(v,p,'lead')
    assert action(w,p,'confirm_role',{'signup_id':lead['id']}).status_code==403
    assert action(h,p,'confirm_role',{'signup_id':lead['id']}).status_code==200
    w.post('/v1/profile',json={'skills':['Coordination']})
    assert action(w,p,'request_role',{'role_id':'lead'}).status_code==409
    assert action(w,p,'withdraw_role',{'signup_id':lead['id']}).status_code==403
    assert action(v,p,'withdraw_role',{'signup_id':lead['id']}).status_code==200
def test_targeted_announcements_are_private_and_recipient_checked():
    h,_=account('Host');v,vu=account('Planter');w,wu=account('Coordinator');outsider,ou=account('Outsider');p=create(h)
    signup(v,p);w.post('/v1/profile',json={'skills':['Coordination']});signup(w,p,'lead')
    r=action(h,p,'announce',{'subject':'Planting crew update','body':'Meet near the greenhouse at the north entrance.','audience':'roles','role_ids':['crew']});assert r.status_code==200,r.text
    inbox=v.get('/v1/inbox').json();assert len(inbox)==1
    assert not w.get('/v1/inbox').json() and not outsider.get('/v1/inbox').json()
    assert 'greenhouse' not in str(w.get('/v1/projects/'+p['id']).json())
    assert w.post('/v1/inbox/'+inbox[0]['id']+'/read').status_code==404
    assert v.post('/v1/inbox/'+inbox[0]['id']+'/read').status_code==200
    assert v.get('/v1/inbox').json()[0]['read_at']
    assert action(h,p,'announce',{'subject':'Secret note','body':'Not for outsiders.','audience':'people','user_ids':[ou['id']]}).status_code==403
    assert action(v,p,'announce',{'subject':'No permission','body':'A volunteer cannot send host announcements.'}).status_code==403
def test_confirmed_contributions_award_once_and_populate_opt_in_local_and_global_rankings():
    h,_=account('Host');v,u=account('Volunteer');p=create(h)
    v.post('/v1/profile',json={'city':'Claremont','region':'California','country':'United States','address':'PRIVATE ADDRESS'})
    s=signup(v,p)
    assert action(h,p,'attendance',{'signup_id':s['id'],'minutes':120}).status_code==409
    assert action(h,p,'confirm_role',{'signup_id':s['id']}).status_code==200
    assert action(h,p,'attendance',{'signup_id':s['id'],'minutes':120}).status_code==200
    assert action(h,p,'attendance',{'signup_id':s['id'],'minutes':120}).status_code==409
    assert v.get('/v1/impact').json()['community_points']==646
    assert action(v,p,'pledge',{'supply_id':'shovels','quantity':2}).status_code==200
    pledge=details(v,p)['supply_pledges'][-1]
    assert v.get('/v1/impact').json()['points']==0
    assert action(h,p,'fulfill',{'pledge_id':pledge['id']}).status_code==200
    assert action(h,p,'fulfill',{'pledge_id':pledge['id']}).status_code==409
    impact=v.get('/v1/impact').json();assert (impact['events'],impact['minutes'],impact['points'])==(1,120,10)
    assert impact['community_points']==646
    assert impact['activity_breakdown']=={'attendance':150,'volunteer_time':120}
    assert impact['badges'][0]['earned']
    updates=[m for m in v.get('/v1/inbox').json() if m['project_id']==p['id']]
    assert {m['subject'] for m in updates}=={'Your volunteer place is confirmed','Your attendance was verified','Your supplies were received'}
    assert len(updates)==3 and all(m['kind']=='host' and m['sender_name']=='Host' for m in updates)
    assert h.get('/v1/inbox').json()==[]
    ranking=h.get('/v1/leaderboard?locality=Claremont').json()
    assert next(x for x in ranking if x['user_id']==u['id'])['community_points']==impact['community_points']
    assert any(x['user_id']==u['id'] for x in ranking) and 'PRIVATE ADDRESS' not in str(ranking)
    assert next(x for x in h.get('/v1/leaderboard').json() if x['user_id']==u['id'])['community_points']==646
    second=create(h)
    second_signup=signup(v,second)
    assert action(h,second,'confirm_role',{'signup_id':second_signup['id']}).status_code==200
    assert action(h,second,'attendance',{'signup_id':second_signup['id'],'minutes':60}).status_code==200
    assert v.get('/v1/impact').json()['community_points']==783
    assert next(x for x in h.get('/v1/leaderboard').json() if x['user_id']==u['id'])['community_points']==783
    v.post('/v1/profile',json={'leaderboard_opt_in':False})
    assert not any(x['user_id']==u['id'] for x in h.get('/v1/leaderboard').json())
def test_supply_quantity_limits_and_points_cap_across_split_pledges():
    h,_=account('Host');v,user=account('Neighbor');p=create(h)
    assert action(v,p,'pledge',{'supply_id':'shovels','quantity':4}).status_code==409
    for quantity in [20,20]:
        assert action(v,p,'pledge',{'supply_id':'plants','quantity':quantity}).status_code==200
        pledge=details(v,p)['supply_pledges'][-1]
        assert action(h,p,'fulfill',{'pledge_id':pledge['id']}).status_code==200
    assert v.get('/v1/impact').json()['points']==100
    assert v.get('/v1/impact').json()['community_points']==0
    assert all(row['user_id']!=user['id'] for row in h.get('/v1/leaderboard').json())
    assert details(v,p)['supply_counts']['plants']==40
def test_hosts_cannot_self_award_and_samples_do_not_earn():
    h,_=account('Host');p=create(h);s=signup(h,p)
    assert action(h,p,'confirm_role',{'signup_id':s['id']}).status_code==200
    assert action(h,p,'attendance',{'signup_id':s['id'],'minutes':60}).status_code==403
    demo=create(h,demo=True);ds=signup(h,demo)
    assert action(h,demo,'confirm_role',{'signup_id':ds['id']}).status_code==200
    assert action(h,demo,'attendance',{'signup_id':ds['id'],'minutes':60}).status_code==200
    assert h.get('/v1/impact').json()['events']==0
    assert h.get('/v1/impact').json()['community_points']==0
def test_future_attendance_and_committed_role_edits_are_rejected():
    h,_=account('Host');v,_=account('Volunteer')
    start=datetime.now(timezone.utc)+timedelta(days=30);p=create(h,starts_at=start.isoformat(),ends_at=(start+timedelta(hours=2)).isoformat())
    s=signup(v,p);action(h,p,'confirm_role',{'signup_id':s['id']})
    assert action(h,p,'attendance',{'signup_id':s['id'],'minutes':120}).status_code==422
    change=payload(starts_at=p['starts_at'],ends_at=p['ends_at']);change['roles'][0]['slots']=5
    assert action(h,p,'edit',change).status_code==409

def test_event_reminders_respect_confirmation_and_keep_read_state():
    host,_=account('Host');volunteer,_=account('Volunteer');pending,_=account('Pending')
    def dated(hours, **kw):
        start=datetime.now(timezone.utc)+timedelta(hours=hours)
        return create(host,starts_at=start.isoformat(),ends_at=(start+timedelta(hours=2)).isoformat(),**kw)
    project=dated(14)
    dated(48)
    dated(-1)
    dated(14,demo=True)
    confirmed=signup(volunteer,project)
    signup(pending,project)
    assert action(host,project,'confirm_role',{'signup_id':confirmed['id']}).status_code==200
    def reminders(client):
        r=client.get('/v1/inbox');assert r.status_code==200,r.text
        return [m for m in r.json() if m['kind']=='reminder']
    assert not reminders(pending)
    host_reminder,=reminders(host)
    volunteer_reminder,=reminders(volunteer)
    assert host_reminder['project_id']==volunteer_reminder['project_id']==project['id']
    assert host_reminder['id']!=volunteer_reminder['id']
    assert host_reminder['read_at'] is None and volunteer_reminder['read_at'] is None
    path='/v1/inbox/'+volunteer_reminder['id']+'/read'
    assert host.post(path,json={}).status_code==404
    assert volunteer.post(path,json={}).status_code==200
    read_at=reminders(volunteer)[0]['read_at']
    assert volunteer.post(path,json={}).status_code==200 and reminders(volunteer)[0]['read_at']==read_at
    assert read_at and reminders(host)[0]['read_at'] is None
    assert volunteer.post('/v1/settings',json={'event_reminders_in_app':False}).status_code==200
    assert not reminders(volunteer)
    assert reminders(host)[0]['id']==host_reminder['id']
    assert any(m['kind']=='host' for m in volunteer.get('/v1/inbox').json())
    assert volunteer.post('/v1/settings',json={'event_reminders_in_app':True}).status_code==200
    assert reminders(volunteer)[0]['read_at']==read_at
    assert action(volunteer,project,'withdraw_role',{'signup_id':confirmed['id']}).status_code==200
    assert not reminders(volunteer)

def test_guest_walkthrough_matches_skills_without_creating_a_session():
    guest=TestClient(app)
    path='/v1/walkthrough/recommendations'
    r=guest.post(path,json={'skills':['Gardening']})
    assert r.status_code==200,r.text
    matches=r.json()
    assert matches[0]['role']['title']=='Seedling guide'
    assert all(set(item['role']['skills'])<={'Gardening'} for item in matches)
    r=guest.post(path,json={'skills':[]})
    assert r.status_code==200 and all(not item['role']['skills'] for item in r.json())
    assert guest.post(path,json={'skills':['Unknown']}).status_code==422
    assert guest.get('/v1/me').status_code==401
