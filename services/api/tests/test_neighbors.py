from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from test_api import account, app
from test_community import action, create, details, payload, signup


def events(start_offset):
    start = datetime.now(timezone.utc) + timedelta(hours=start_offset)
    return dict(starts_at=start.isoformat(), ends_at=(start + timedelta(hours=2)).isoformat())


def post(client, path, body, status=200):
    response = client.post('/v1'+path, json=body)
    assert response.status_code == status, response.text
    return response.json()


def get(client, path, status=200):
    response=client.get('/v1'+path)
    assert response.status_code == status,response.text
    return response.json()


def test_small_request_privacy_completion_and_one_time_badge():
    requester,_=account('Requester')
    helper,identity=account('Helper')
    outsider,_=account('Outsider')
    request=create(requester, help_request=True, meeting_instructions='Use the numbered staff door.',
                   supplies=[],roles=[{**payload()['roles'][0],'minutes':30}],**events(-1))
    assert request['help_request'] and 'meeting_instructions' not in request
    assert any(p['id']==request['id'] for p in get(TestClient(app),'/discover?kind=help'))
    assert 'meeting_instructions' not in details(outsider,request)
    offer=signup(helper,request)
    assert 'meeting_instructions' not in details(helper,request)
    assert 'meeting_instructions' not in get(helper,f"/projects/{request['id']}")
    assert action(requester,request,'confirm_role',{'signup_id':offer['id']}).status_code==200
    assert details(helper,request)['meeting_instructions']=='Use the numbered staff door.'
    assert action(requester,request,'attendance',{'signup_id':offer['id'],'minutes':30}).status_code==200
    assert action(requester,request,'attendance',{'signup_id':offer['id'],'minutes':30}).status_code==409
    assert action(requester,request,'finish_help').status_code==200
    assert action(outsider,request,'request_role',{'role_id':'crew'}).status_code==409
    assert all(p['id']!=request['id'] for p in get(outsider,'/discover?kind=help'))
    impact=get(helper,'/impact')
    assert (impact['helps'],impact['minutes'],impact['events'])==(1,30,0)
    assert impact['community_points']==310
    assert [a['id'] for a in impact['awards']]==['first-help']
    post(outsider,'/impact/awards/first-help/seen',{},404)
    post(helper,'/impact/awards/first-help/seen',{})
    assert get(helper,'/impact')['awards']==[]
    get(TestClient(app),'/members/'+identity['id'],404)
    post(helper,'/profile',{'public_profile':True,'leaderboard_opt_in':True,'show_profile_locality':True,'city':'Claremont'})
    profile=get(TestClient(app),'/members/'+identity['id'])
    assert [b['id'] for b in profile['badges']]==['first-help']
    assert profile['impact']=={'events':0,'minutes':30,'helps':1,'organizes':0}
    assert profile['community_points']==impact['community_points']
    assert profile['global_rank']==next(r['rank'] for r in get(helper,'/leaderboard') if r['user_id']==identity['id'])
    assert profile['local_rank']==next(r['rank'] for r in get(helper,'/leaderboard?locality=Claremont') if r['user_id']==identity['id'])
    assert not {'email','address','history','skills'} & set(profile)
    post(helper,'/profile',{'public_profile':True,'leaderboard_opt_in':False})
    opted_out=get(outsider,'/members/'+identity['id'])
    assert opted_out['global_rank'] is None and opted_out['community_points'] is None
    assert get(helper,'/members/'+identity['id'])['community_points']==310


def test_community_priority_keeps_support_link_and_outcome():
    organizer,_=account('Pantry organizer');supporter,_=account('Neighbor')
    priority=post(organizer,'/priorities',{'title':'Open the pantry intake table',
        'description':'Clear the bottleneck and prepare grocery bags with neighbors.','location':payload()['location']})
    path='/priorities/'+priority['id']
    for kinds in (['time'],['time','time','supplies']):
        result=post(supporter,path+'/support',{'kinds':kinds,'notify':True})
        assert result['supporters']==1 and result['offers']['time']==1
    body=dict(priority_id=priority['id'],priority_revision=priority['revision'])
    event=create(organizer,**body,**events(-1))
    post(organizer,'/community',payload(**body),409)
    assert details(supporter,event)['priority_id']==priority['id']
    notice,=get(supporter,'/social')['notices']
    assert notice['kind']=='priority_opened' and notice['project_id']==event['id']
    linked=get(organizer,path)
    result=dict(revision=linked['revision'],project_id=event['id'],outcome='Sorted 24 pantry boxes before pickup.')
    post(supporter,path+'/outcome',result,403)
    completed=post(organizer,path+'/outcome',result)
    assert completed['status']=='completed' and completed['outcome']==result['outcome']
    followup=create(organizer,priority_id=priority['id'],priority_revision=completed['revision'],**events(72))
    board=get(TestClient(app),path)
    assert board['status']=='scheduled' and board['projects'][0]['id']==followup['id']
    assert board['projects'][1]['outcome']==result['outcome']


def test_connections_share_context_only_with_participant_and_decline_silently():
    host,_=account('Host')
    first,a=account('Maya Park');second,b=account('Nora Reed');third,c=account('Alex Rivera')
    post(second,'/profile',{'public_profile':True})
    post(third,'/profile',{'public_profile':True})
    event=create(host,**events(48),roles=[{**payload()['roles'][0],'slots':3}])
    for person in (first,second):
        row=signup(person,event)
        assert action(host,event,'confirm_role',{'signup_id':row['id']}).status_code==200
    pending=signup(third,event)
    assert get(third,f"/projects/{event['id']}/neighbors")==[]
    assert get(first,f"/projects/{event['id']}/neighbors")==[{'id':b['id'],'name':'Nora Reed'}]
    assert get(first,'/members?q=nora')==[{'id':b['id'],'name':'Nora Reed'}]
    to_nora='/members/'+b['id']+'/connection';to_maya='/members/'+a['id']+'/connection'
    post(first,to_nora,{'action':'request'})
    notice,=get(second,'/social')['notices']
    assert notice['project_title']==event['title'] and notice['project_id'] is None
    assert not get(third,'/social')['notices']
    post(second,to_maya,{'action':'accept'})
    assert get(first,'/social')['notices'][0]['kind']=='friend_accepted'
    msg=post(first,'/messages/'+b['id'],{'body':'Can we help at the pantry again?'})
    assert not get(second,'/social')['threads'][0]['unread']==0
    assert get(second,'/messages/'+a['id'])['messages'][0]['body']==msg['body']
    get(third,'/messages/'+b['id'],404)
    post(second,'/messages/'+a['id']+'/read',{})
    assert get(second,'/social')['threads'][0]['unread']==0
    post(first,'/members/'+b['id']+'/invite',{'project_id':event['id']})
    assert get(second,'/social')['notices'][0]['kind']=='friend_invite'
    post(second,to_maya,{'action':'block'})
    post(first,'/messages/'+b['id'],{'body':'Another message'},403)
    post(second,'/reports',{'kind':'message','target_id':msg['id'],'reason':'Please review this message.'})
    post(third,'/reports',{'kind':'message','target_id':msg['id'],'reason':'Cannot access this message.'},404)
    post(third,to_nora,{'action':'request'})
    notice,=get(second,'/social')['notices']
    assert notice['project_title'] is None
    post(second,'/members/'+c['id']+'/connection',{'action':'decline'})
    assert not get(third,'/social')['notices']
    assert get(third,'/members/'+b['id'])['connection']=='sent'
    assert action(host,event,'confirm_role',{'signup_id':pending['id']}).status_code==200
    post(third,'/profile',{'public_profile':True,'event_discoverable':False})
    assert get(second,f"/projects/{event['id']}/neighbors")==[]


def test_guest_repair_runs_solver_without_session():
    guest=TestClient(app)
    result=post(guest,'/walkthrough/pantry-repair',{})
    assert result['coverage_status']=='OPTIMAL'
    assert result['preserved']['name']=='Maya Rivera'
    assert [(p['name'],p['role_id']) for p in result['proposals']]==[('Alex Kim','intake')]
    get(guest,'/me',401)
