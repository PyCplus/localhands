"""Serve or verify a disposable LocalHands demo using the normal application API."""
import argparse
from uuid import uuid4
import os
import sys
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from fastapi.testclient import TestClient
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = 'localhands-demo-2026'
PORT = 8004
CLAREMONT = {
    'city': 'Claremont', 'region': 'California', 'country': 'United States',
    'lat': 34.0967, 'lng': -117.7198,
}


def request(client, path, body=None):
    response = client.get(path) if body is None else client.post(path, json=body)
    if not response.is_success:
        raise RuntimeError(f'{response.request.method} {path}: {response.status_code} {response.text}')
    return response.json()


def register(client, name, email):
    return request(client, '/v1/auth/register', {
        'name': name, 'email': email, 'password': PASSWORD, 'confirmation_password': PASSWORD,
    })


def set_profile(client, skills, interests, **changes):
    profile = request(client, '/v1/profile')
    return request(client, '/v1/profile', {
        **profile, **CLAREMONT, 'skills': skills, 'interests': interests,
        'discovery_locality': 'Claremont', 'matching_opt_in': True, 'onboarding_completed': True,
        'onboarding_step': 3, **changes,
    })


def role(role_id, title, skills=(), minutes=120):
    return {
        'id': role_id, 'title': title, 'description': f'Help the team as a {title.lower()}.',
        'skills': list(skills), 'minutes': minutes, 'slots': 1,
    }


def opportunity(client, title, category, roles, *, days=None, location=None, supplies=()):
    dates = {}
    if days is not None:
        start = (datetime.now(timezone.utc) + timedelta(days=days)).replace(hour=18, minute=0, second=0, microsecond=0)
        dates = {'starts_at': start.isoformat(), 'ends_at': (start + timedelta(hours=2)).isoformat()}
    return request(client, '/v1/community', {
        'title': f'Demo · {title}', 'goal': f'Work together on {title.lower()} and help our neighbors.',
        'category': category, 'visibility': 'public', 'roles': roles,
        'location': {**CLAREMONT, 'venue': 'Demo community center', **(location or {})},
        'timezone': 'America/Los_Angeles', 'supplies': list(supplies), **dates,
    })['id']


def details(client, project_id):
    return request(client, f'/v1/projects/{project_id}/community')


def community_action(client, project_id, action, **data):
    path = f'/v1/projects/{project_id}/community'
    return request(client, path, {'revision': request(client, path)['revision'], 'action': action, 'data': data})


def confirm_place(host, volunteer, project_id, role_id):
    community_action(volunteer, project_id, 'request_role', role_id=role_id)
    signup = details(volunteer, project_id)['role_signups'][-1]
    community_action(host, project_id, 'confirm_role', signup_id=signup['id'])
    return signup['id']


def task_action(client, project_id, action, **data):
    path = f'/v1/projects/{project_id}'
    return request(client, f'{path}/actions', {'revision': request(client, path)['revision'], 'action': action, 'data': data})


def seed(app, clients):
    people = {}
    users = {}
    profiles = {
        'host': ('Maya Rivera', ['Coordination'], ['Education']),
        'avery': ('Avery Chen', ['Programming', 'Teaching'], ['Education']),
        'jordan': ('Jordan Lee', ['Programming', 'Teaching'], ['Education']),
        'priya': ('Priya Patel', ['Gardening', 'Carpentry'], ['Environment']),
        'casey': ('Casey Morgan', ['Logistics', 'Outreach', 'Coordination'], ['Food & essentials']),
    }
    for key, (name, skills, interests) in profiles.items():
        client = clients.enter_context(TestClient(app))
        people[key] = client
        users[key] = register(client, name, f'{key}@localhands.test')
        set_profile(client, skills, interests, leaderboard_opt_in=key == 'casey',
                    public_profile=True, show_profile_locality=True)

    host = people['host']
    mentor = role('mentor', 'Coding mentor', ['Programming', 'Teaching'])
    starter = opportunity(host, 'Saturday Code Lab', 'Education', [mentor], days=7)
    opportunity(host, 'Neighborhood garden build', 'Environment',
                [role('beds', 'Garden bed builder', ['Gardening'])], days=10)
    opportunity(host, 'Neighborhood book swap', 'Neighborhood', [role('books', 'Book table helper')], days=11)
    distant = opportunity(host, 'Seattle Coding Club', 'Education', [mentor], days=12, location={
        'city': 'Seattle', 'region': 'Washington', 'lat': 47.6062, 'lng': -122.3321,
    })
    recovery = opportunity(host, 'Library workshop standby', 'Education',
                           [mentor, role('welcome', 'Check-in helper', ['Logistics'], 60)], days=14)
    withdrawal = confirm_place(host, people['jordan'], recovery, 'mentor')
    preserved = confirm_place(host, people['casey'], recovery, 'welcome')

    pantry = opportunity(host, 'Community pantry restock', 'Food & essentials',
                         [role('pantry', 'Pantry helper', ['Logistics'])], supplies=[{
        'id': 'bags', 'title': 'Reusable bags', 'description': 'Clean bags for pantry pickup.',
        'kind': 'donate', 'quantity': 12, 'unit': 'bags',
    }])
    attendance = confirm_place(host, people['casey'], pantry, 'pantry')
    community_action(host, pantry, 'attendance', signup_id=attendance, minutes=120)
    community_action(people['casey'], pantry, 'pledge', supply_id='bags', quantity=4)
    pledge = details(people['casey'], pantry)['supply_pledges'][-1]
    community_action(host, pantry, 'fulfill', pledge_id=pledge['id'])
    community_action(host, pantry, 'announce', subject='Demo · Pantry thank-you',
                     body='Thanks for helping stock the shelves and delivering reusable bags.', audience='roles',
                     role_ids=['pantry'])

    priority = request(host, '/v1/priorities', {
        'title': 'Demo · Make pantry intake easier',
        'description': 'Donations arrive every week. Ask neighbors to sort boxes, bring reusable bags, and help clear the intake table.',
        'location': CLAREMONT,
    })
    request(people['priya'], f"/v1/priorities/{priority['id']}/support", {'kinds':['supplies'], 'notify':True})
    request(people['casey'], f"/v1/priorities/{priority['id']}/support", {'kinds':['time','organizing'], 'notify':True})
    window_start = datetime.now(timezone.utc) - timedelta(minutes=15)
    help_request = request(host, '/v1/community', {
        'title': 'Demo · Carry pantry boxes', 'goal': 'Help bring grocery boxes from the entrance to the intake table.',
        'category': 'Neighborhood', 'visibility': 'public', 'help_request': True,
        'location': {**CLAREMONT, 'venue':'Community pantry'},
        'meeting_instructions': 'Meet the requester by the entrance next to the intake table.',
        'starts_at': window_start.isoformat(), 'ends_at': (window_start+timedelta(days=1)).isoformat(),
        'timezone': 'America/Los_Angeles', 'roles':[role('helper','Extra hand',minutes=30)],
    })['id']
    shared = opportunity(host, 'Pantry welcome shift', 'Food & essentials',
                         [role('table','Welcome table'),role('bags','Bag station')], days=17)
    confirm_place(host, people['avery'], shared, 'table')
    confirm_place(host, people['casey'], shared, 'bags')

    graph = request(host, '/v1/projects', {
        'title': 'Demo · Coding workshop task plan', 'goal': 'Host a free programming workshop for 30 students.',
        'starter': True,
    })
    for key in ('avery', 'jordan', 'casey'):
        request(people[key], '/v1/join', {'code': graph['join_code']})
        task_action(people[key], graph['id'], 'participation', skills=profiles[key][1], capacity=960)

    return people, users, {
        'starter': starter, 'distant': distant, 'recovery': recovery, 'withdrawal': withdrawal,
        'preserved': preserved, 'pantry': pantry, 'graph': graph['id'], 'priority':priority['id'],
        'quick_help':help_request, 'shared':shared,
    }


def verify(app, clients, people, users, ids):
    volunteer = clients.enter_context(TestClient(app))
    fresh = register(volunteer, 'Demo volunteer', 'new@localhands.test')
    set_profile(volunteer, ['Programming', 'Teaching', 'First aid'], ['Education'])
    assert request(volunteer, '/v1/me')['id'] == fresh['id']
    items = request(volunteer, '/v1/recommendations')['items']
    assert items[0]['opportunity']['id'] == ids['starter']
    assert 'interest in Education' in items[0]['reason']
    assert not any(item['opportunity']['id'] == ids['distant'] for item in items)
    set_profile(volunteer, ['Programming', 'First aid'], ['Education'])
    assert not any(item['opportunity']['id'] == ids['starter']
                   for item in request(volunteer, '/v1/recommendations')['items'])
    set_profile(volunteer, ['Programming', 'Teaching', 'First aid'], ['Education'])

    helper = people['priya']
    host = people['host']
    offer = confirm_place(host, helper, ids['quick_help'], 'helper')
    community_action(host, ids['quick_help'], 'attendance', signup_id=offer, minutes=30)
    community_action(host, ids['quick_help'], 'finish_help')
    assert request(helper, '/v1/impact')['awards'][0]['id']=='first-help'
    request(helper, '/v1/impact/awards/first-help/seen', {})
    assert not request(helper, '/v1/impact')['awards']
    account_id = users['casey']['id']
    request(people['avery'], f'/v1/members/{account_id}/connection', {'action':'request'})
    friend_notice = next(n for n in request(people['casey'],'/v1/social')['notices'] if n['kind']=='friend_request')
    assert friend_notice['project_title']=='Demo · Pantry welcome shift'
    avery_id = users['avery']['id']
    request(people['casey'], f'/v1/members/{avery_id}/connection', {'action':'accept'})
    request(people['avery'], f'/v1/messages/{account_id}', {'body':'Want to volunteer together again?'})
    assert request(people['casey'], f'/v1/messages/{avery_id}')['messages'][0]['body']=='Want to volunteer together again?'

    priority = request(host, f"/v1/priorities/{ids['priority']}")
    organized = request(host, '/v1/community', {
        'title':'Demo · Saturday pantry sort', 'goal':'Work through the intake backlog together and sort grocery donations.',
        'category':'Food & essentials', 'visibility':'public', 'location':CLAREMONT,
        'roles':[role('sort','Sorting table helper')], 'priority_id':priority['id'],'priority_revision':priority['revision'],
    })
    priority = request(host, f"/v1/priorities/{ids['priority']}")
    completed = request(host, f"/v1/priorities/{ids['priority']}/outcome", {
        'revision':priority['revision'],'project_id':organized['id'],'outcome':'Sorted 24 pantry boxes before pickup.',
    })
    assert completed['status']=='completed' and completed['projects'][0]['outcome']==completed['outcome']
    assert set(completed['trail'].keys())=={'idea','organizer_response','planned_action','verified_activity','host_outcome','unresolved_needs'}
    assert completed['trail']['verified_activity']['verified_minutes']==0 and completed['trail']['host_outcome']['completed'] is True
    followed=request(people['avery'],f"/v1/priorities/{ids['priority']}/support",{'kinds':[],'notify':True})
    assert followed['followers']>=1 and followed['my_notify'] is True and followed['my_support']==[]
    request(people['avery'],f"/v1/priorities/{ids['priority']}/support",{'kinds':[],'notify':False})
    assert 'matches' in request(host,'/v1/ideas/similar?city=Claremont&region=California&country=United+States&q=pantry')
    assert 'recurring_themes' in request(host,'/v1/ideas?city=Claremont&region=California&country=United+States')
    assert host.post(f"/v1/projects/{organized['id']}/pilot-feedback",json={'clarity_rating':5,'consent_to_share_with_organizer':False}).status_code==422
    fb=request(host,f"/v1/projects/{organized['id']}/pilot-feedback",{'clarity_rating':5,'admin_minutes_spent':15,'friction_point':'Clear checklist','improvement_suggestion':'Add folding signage','consent_to_share_with_organizer':True,'allow_anonymized_summary':True})
    assert fb['aggregate']['response_count']==1 and fb['aggregate']['avg_clarity_rating']==5.0

    host = people['host']
    new_event = opportunity(host, 'First-aid practice', 'Neighborhood',
                            [role('guide', 'First-aid guide', ['First aid'])], days=5)
    assert any(item['opportunity']['id'] == new_event for item in request(volunteer, '/v1/recommendations')['items'])
    community_action(host, new_event, 'find_volunteers')
    proposals = details(host, new_event)['host']['recruitment']['proposals']
    assert [proposal['user_id'] for proposal in proposals] == [fresh['id']]
    community_action(host, new_event, 'invite_volunteer', proposal_id=proposals[0]['id'])
    invitation = request(volunteer, '/v1/role-invitations')[0]
    community_action(volunteer, new_event, 'accept_role_invite', invitation_id=invitation['id'], availability_confirmed=True)
    assert details(host, new_event)['host']['role_signups'][0]['status'] == 'confirmed'

    set_profile(volunteer, ['Programming', 'Teaching', 'First aid'], ['Education'], matching_opt_in=False)
    community_action(people['jordan'], ids['recovery'], 'withdraw_role', signup_id=ids['withdrawal'])
    recovery = details(host, ids['recovery'])['host']
    assert recovery['recruitment']['trigger'] == 'cancellation'
    assert [proposal['user_id'] for proposal in recovery['recruitment']['proposals']] == [users['avery']['id']]
    assert any(signup['id'] == ids['preserved'] and signup['status'] == 'confirmed' for signup in recovery['role_signups'])
    community_action(host, ids['recovery'], 'invite_volunteer', proposal_id=recovery['recruitment']['proposals'][0]['id'])
    replacement = request(people['avery'], '/v1/role-invitations')[0]
    community_action(people['avery'], ids['recovery'], 'accept_role_invite',
                     invitation_id=replacement['id'], availability_confirmed=True)
    assert any(signup['user_id'] == users['avery']['id'] and signup['status'] == 'confirmed'
               for signup in details(host, ids['recovery'])['host']['role_signups'])

    assert any(item['id'] == ids['starter'] for item in request(volunteer, '/v1/discover?locality=Claremont'))
    impact = request(people['casey'], '/v1/impact')
    assert (impact['events'], impact['minutes'], impact['points']) == (1, 120, 20)
    assert impact['badges'][0]['earned']
    for suffix in ('', '?locality=Claremont'):
        assert any(row['user_id'] == users['casey']['id'] for row in request(host, '/v1/leaderboard' + suffix))
    inbox = request(people['casey'], '/v1/inbox')
    assert any(message['subject'] == 'Demo · Pantry thank-you' for message in inbox)
    assert not any(message['subject'] == 'Demo · Pantry thank-you' for message in request(people['avery'], '/v1/inbox'))
    overview = request(host, '/v1/organizer/overview')
    assert overview['hosted_count'] >= 1
    dup_raw = request(host, f'/v1/projects/{new_event}/duplicate', {})
    dup = details(host, dup_raw['id'])
    assert dup['visibility'] == 'private' and dup['starts_at'] is None and dup['ends_at'] is None
    assert dup['title'].startswith('Copy of ') and dup['roles'][0]['id'] != details(host, new_event)['roles'][0]['id']
    assert dup['host']['role_signups'] == []
    community_action(host, ids['pantry'], 'announce', subject='Demo · Verified follow-up',
                     body='Thank you again for your verified contribution at the pantry.', audience='verified')
    assert any(m['subject'] == 'Demo · Verified follow-up' for m in request(people['casey'], '/v1/inbox'))
    assert not any(m['subject'] == 'Demo · Verified follow-up' for m in request(people['avery'], '/v1/inbox'))
    apps = request(volunteer, '/v1/me/applications')
    assert any(r['project_id'] == new_event for r in apps['confirmed_roles'])
    reports = request(host, '/v1/organizer/reports')
    assert reports['totals']['verified_minutes'] >= 120 and len(reports['by_event']) >= 1
    tok = request(host, f'/v1/projects/{new_event}/checkin-token', {})
    chk = request(volunteer, f'/v1/projects/{new_event}/checkin', {'code': tok['code']})
    assert chk['status'] == 'present'

    graph = task_action(host, ids['graph'], 'approve_plan')
    assert graph['plan_source'] == 'fixture'
    graph = task_action(host, ids['graph'], 'optimize')
    assert graph['match']['covered'] == 8
    graph = task_action(host, ids['graph'], 'invite', task_ids=['t1', 't3', 't5'])
    by_task = {assignment['task_id']: assignment for assignment in graph['assignments']}
    by_user = {user['id']: people[key] for key, user in users.items()}
    accepted = by_task['t3']
    task_action(by_user[accepted['member_id']], ids['graph'], 'accept', assignment_id=accepted['id'])
    declined = by_task['t5']
    repaired = task_action(by_user[declined['member_id']], ids['graph'], 'decline', assignment_id=declined['id'])
    assert any(proposal['task_id'] == 't3' and proposal['preserved'] for proposal in repaired['match']['proposals'])
    blocked = by_user[accepted['member_id']].post(f"/v1/projects/{ids['graph']}/actions", json={
        'revision': repaired['revision'], 'action': 'complete', 'data': {'assignment_id': accepted['id']},
    })
    assert blocked.status_code == 409 and 'prerequisites' in blocked.json()['detail']
    prerequisite = by_task['t1']
    prerequisite_owner = by_user[prerequisite['member_id']]
    task_action(prerequisite_owner, ids['graph'], 'accept', assignment_id=prerequisite['id'])
    task_action(prerequisite_owner, ids['graph'], 'complete', assignment_id=prerequisite['id'])
    completed = task_action(by_user[accepted['member_id']], ids['graph'], 'complete', assignment_id=accepted['id'])
    assert next(task for task in completed['tasks'] if task['id'] == 't3')['done']
    print('Demo verified: quick help, priorities and outcomes, connections and messages, badge reveals, signup, matching, recovery, supplies, inbox, rankings, and graph repair.')


def verify_sandbox(app, clients):
    guest=clients.enter_context(TestClient(app))
    observer=clients.enter_context(TestClient(app))
    assert guest.get('/v1/me').status_code==401
    request(guest,'/v1/sandbox/start',{})
    request(observer,'/v1/sandbox/start',{'name':'Sandbox judge'})
    account=request(guest,'/v1/me')
    assert account['name']=='Demo Neighbor'
    assert account['id']!=request(observer,'/v1/me')['id']
    snapshot=request(guest,'/v1/sandbox')
    visit=snapshot['visit_id']
    assert len(snapshot['neighbors'])==9
    assert {'Nora Reed','Alex Kim','Priya Patel','Jordan Lee'} <= {p['name'] for p in snapshot['neighbors']}
    maya=next(person for person in snapshot['neighbors'] if person['name']=='Maya Rivera')
    assert request(guest,f"/v1/members/{maya['id']}")['showcase']['featured_badge_ids']==['first-step']
    visible={event['title'] for event in request(guest,'/v1/discover')}
    assert {'Pantry welcome shift','Maple Street garden workday','Library coding lab'} <= visible
    assert observer.get(f'/v1/projects/{visit}/community').status_code==404
    assert observer.get(f"/v1/members/{snapshot['neighbors'][0]['id']}").status_code==404
    bookmark=f'/v1/saved-opportunities/{visit}'
    request(guest,bookmark,{'saved':True})
    assert [item['id'] for item in request(guest,'/v1/saved-opportunities')]==[visit]
    assert not request(observer,'/v1/saved-opportunities')
    request(guest,bookmark,{'saved':False})
    community_action(guest,visit,'request_role',role_id='welcome')
    request(guest,'/v1/sandbox/advance',{'action':'host_reply'})
    assert any(msg['subject']=='Meet at the pantry check-in table' for msg in request(guest,'/v1/inbox'))
    schedule=next(item for item in request(guest,'/v1/me/schedule') if item['id']==visit)
    assert schedule['status']=='confirmed'
    calendar=guest.get(f'/v1/me/schedule/{visit}.ics')
    assert calendar.status_code==200 and 'BEGIN:VEVENT' in calendar.text and 'green sign' not in calendar.text
    request(guest,'/v1/sandbox/advance',{'action':'verify_visit'})
    passport=request(guest,'/v1/me/service')
    assert passport['verified_minutes']==60 and len(passport['records'])==1
    assert passport['records'][0]['verifier']=='Nora Reed'
    assert guest.get('/v1/me/service.csv').status_code==200
    assert request(observer,'/v1/me/service')['verified_minutes']==0
    assert guest.get(f'/v1/projects/{visit}/service').status_code==403
    assert observer.get(f'/v1/projects/{visit}/mission-control').status_code==404
    mission=request(guest,f'/v1/projects/{visit}/mission-control')
    assert any(row['kind']=='goods' and row['fulfilled']==18 for row in mission['requirements'])
    assert any(award['id']=='first-step' for award in request(guest,'/v1/impact')['awards'])
    showcase={'about':'I like helping at the pantry.','featured_badge_ids':['first-step']}
    request(guest,'/v1/members/me/showcase',showcase)
    assert request(guest,f"/v1/members/{account['id']}")['showcase']==showcase
    assert guest.post('/v1/sandbox/advance',json={'action':'verify_visit'}).status_code==409
    assert any(item['user_id']==account['id'] and item['community_points']==594
               for item in request(guest,'/v1/leaderboard?locality=Claremont'))

    path='/v1/ideas?city=Claremont&region=California&country=United+States'
    board=request(guest,path)
    main=board['ideas'][0]
    answers=[{'idea_id':main['id'],'note':'Add a second pickup table.'},
             {'title':'Build a free little library'},{'title':'Clean the park path'}]
    request(guest,'/v1/ideas/ballot',{'location':CLAREMONT,'answers':answers})
    revised=[answers[1],{**answers[0],'note':'Borrow a folding pickup table.'},answers[2]]
    request(guest,'/v1/ideas/ballot',{'location':CLAREMONT,'answers':revised})
    assert request(guest,path)['ballot'][1]['note']=='Borrow a folding pickup table.'
    assert not request(observer,path)['ballot']
    assert request(guest,path)['ideas'][0]['mentions']==main['mentions']+1
    priority_id=request(guest,f"/v1/ideas/{main['id']}/organize",{})['priority_id']
    priority=request(guest,f'/v1/priorities/{priority_id}')
    start=datetime.now(timezone.utc)+timedelta(days=8)
    pid=request(guest,'/v1/community',{
        'title':'Organize pantry pickup','goal':'Run a practice pantry event and organize donations with neighbors.',
        'category':'Food & essentials','visibility':'public','location':CLAREMONT,
        'starts_at':start.isoformat(),'ends_at':(start+timedelta(hours=2)).isoformat(),
        'roles':[role('intake','Intake coordinator',['Logistics']),role('welcome','Welcome helper')],
        'priority_id':priority_id,'priority_revision':priority['revision'],
    })['id']
    for operation in ('send_signups',):
        request(guest,'/v1/sandbox/advance',{'action':operation,'project_id':pid})
    signups=details(guest,pid)['host']['role_signups']
    assert len(signups)==2
    for signup in signups:community_action(guest,pid,'confirm_role',signup_id=signup['id'])
    request(guest,'/v1/sandbox/advance',{'action':'cancel_specialist','project_id':pid})
    host=details(guest,pid)['host']
    assert any(row['role_id']=='welcome' and row['status']=='confirmed' for row in host['role_signups'])
    run=host['recruitment']
    assert run['trigger']=='cancellation' and len(run['candidates'])>=2
    assert all('Logistics' in person['skills'] for person in run['candidates'])
    alternative=next(person for person in run['candidates'] if person['id']!=run['proposals'][0]['id'])
    community_action(guest,pid,'invite_volunteer',proposal_id=alternative['id'],note='Can you take over the intake desk?')
    request(guest,'/v1/sandbox/advance',{'action':'reply_to_invitation','project_id':pid})
    assert any(row['user_id']==alternative['user_id'] and row['status']=='confirmed' for row in details(guest,pid)['host']['role_signups'])
    request(guest,'/v1/sandbox/advance',{'action':'wrap_hosted_event','project_id':pid})
    attendee=next(row for row in details(guest,pid)['host']['role_signups'] if row['status']=='confirmed')
    community_action(guest,pid,'attendance',signup_id=attendee['id'],minutes=60)
    priority=request(guest,f'/v1/priorities/{priority_id}')
    request(guest,f'/v1/priorities/{priority_id}/outcome',{'revision':priority['revision'],'project_id':pid,
                                                         'outcome':'We sorted 24 boxes and opened a second pickup table.'})
    assert any(item['id']=='idea-to-action' for item in request(guest,'/v1/impact')['awards'])

    for title,skill,days in [('Garden repair','Carpentry',10),('Coding workshop','Programming',12)]:
        start=datetime.now(timezone.utc)+timedelta(days=days)
        project_id=request(guest,'/v1/community',{
            'title':title,'goal':'Practice hosting a project to support people in the community.',
            'visibility':'public','location':CLAREMONT,'starts_at':start.isoformat(),
            'ends_at':(start+timedelta(hours=2)).isoformat(),
            'roles':[role('specialist','Skilled volunteer',[skill]),role('welcome','Welcome helper')],
        })['id']
        request(guest,'/v1/sandbox/advance',{'action':'send_signups','project_id':project_id})
        signups=details(guest,project_id)['host']['role_signups']
        assert len(signups)==2
        for signup in signups:
            community_action(guest,project_id,'confirm_role',signup_id=signup['id'])
        request(guest,'/v1/sandbox/advance',{'action':'cancel_specialist','project_id':project_id})
        candidates=details(guest,project_id)['host']['recruitment']['candidates']
        assert len(candidates)>=2 and all(person['role_id']=='specialist' and skill in person['skills'] for person in candidates)

    map_path='/v1/resource-map?bbox=-117.9,34,-117.5,34.2'
    shelf=next(feature for feature in request(guest,map_path+'&kind=giving')['features']
               if feature['properties']['project_id']==visit)
    assert shelf['properties']['items'][0]['received']==18
    assert shelf['properties']['items'][0]['pledged']==12
    assert all(feature['properties']['demo'] for feature in request(guest,map_path)['features'])
    assert all(feature['properties']['project_id']!=visit for feature in request(observer,map_path)['features'])
    for skill in ('Transportation','3D printing','First aid'):
        found=request(guest,map_path+'&kind=volunteer&'+urlencode({'skill':skill}))['features']
        assert len(found)==1 and skill in found[0]['properties']['role']['skills']
    assert not request(guest,'/v1/sandbox')['pantry_pledge_pending']
    community_action(guest,visit,'pledge',supply_id='milk',quantity=10,item_offer={
        'version':shelf['properties']['items'][0]['acceptance']['version'],'variant':'requested','condition':'new',
        'clean':True,'unopened':True,'original_packaging':True,
        'expires_on':(datetime.now(timezone.utc)+timedelta(days=30)).date().isoformat(),
    })
    assert request(guest,'/v1/sandbox')['pantry_pledge_pending']
    assert not request(observer,'/v1/sandbox')['pantry_pledge_pending']
    pending=next(feature for feature in request(guest,map_path+'&kind=giving')['features'] if feature['id']==shelf['id'])
    assert pending['properties']['items'][0]['pledged']==22
    assert pending['properties']['need']==shelf['properties']['need']
    request(guest,'/v1/sandbox/advance',{'action':'confirm_map_receipt','project_id':visit})
    assert not request(guest,'/v1/sandbox')['pantry_pledge_pending']
    received=next(feature for feature in request(guest,map_path+'&kind=giving')['features'] if feature['id']==shelf['id'])
    assert received['properties']['items'][0]['received']==28
    assert received['properties']['score']<shelf['properties']['score']
    assert details(guest,visit)['supply_progress']['milk']==received['properties']['items'][0]

    mission=snapshot['mission_id']
    assert observer.get(f'/v1/projects/{mission}/community').status_code==404
    assert [item['id'] for item in request(guest,'/v1/discover?kind=microtask')]==[mission]
    before=request(guest,'/v1/impact')['minutes']
    community_action(guest,mission,'request_role',role_id='proofread')
    request(guest,'/v1/sandbox/advance',{'action':'confirm_mission'})
    mission_signup,=details(guest,mission)['role_signups']
    community_action(guest,mission,'submit_mission',signup_id=mission_signup['id'],note='Clarified the pickup hours in the practice flyer.')
    request(guest,'/v1/sandbox/advance',{'action':'verify_seeded_mission'})
    assert request(guest,'/v1/sandbox')['mission_status']=='verified'
    assert request(guest,'/v1/impact')['minutes']==before+30

    shift=request(guest,'/v1/sandbox/advance',{'action':'setup_shift_rescue'})['project_id']
    assert request(guest,'/v1/sandbox/advance',{'action':'setup_shift_rescue'})['project_id']==shift
    original=details(guest,shift)['host']['role_signups']
    assert len(original)==2 and all(row['status']=='confirmed' for row in original)
    request(guest,'/v1/sandbox/advance',{'action':'cancel_specialist','project_id':shift})
    incident,=details(guest,shift)['host']['shift_rescue']['incidents']
    assert incident['status']=='open' and incident['accepted']==1
    community_action(guest,shift,'search_shift_rescue',rescue_id=incident['id'])
    incident,=details(guest,shift)['host']['shift_rescue']['incidents']
    candidates=incident['search']['candidates']
    assert {row['name'] for row in candidates}=={'Riley Chen','Jo Garcia'}
    community_action(guest,shift,'invite_volunteer',rescue_id=incident['id'],proposal_id=candidates[0]['id'])
    request(guest,'/v1/sandbox/advance',{'action':'reply_to_invitation','project_id':shift})
    assert details(guest,shift)['host']['shift_rescue']['incidents'][0]['status']=='filled'

    transport=request(guest,'/v1/sandbox/advance',{'action':'setup_delivery'})['project_id']
    assert observer.get(f'/v1/projects/{transport}/community').status_code==404
    trip,=details(guest,transport)['delivery_jobs']
    community_action(guest,transport,'approve_delivery',request_id=str(uuid4()),job_id=trip['id'],verified_site_and_goods=True)
    community_action(guest,transport,'find_volunteers')
    driver,=details(guest,transport)['host']['recruitment']['candidates']
    assert driver['name']=='Sam Brooks'
    community_action(guest,transport,'invite_volunteer',proposal_id=driver['id'])
    request(guest,'/v1/sandbox/advance',{'action':'reply_to_invitation','project_id':transport})
    request(guest,'/v1/sandbox/advance',{'action':'sandbox_delivery_pickup'})
    request(guest,'/v1/sandbox/advance',{'action':'sandbox_delivery_dropoff'})
    before=details(guest,transport)['supply_progress']['kits']
    assert before['received']==0 and before['pledged']==20
    community_action(guest,transport,'recipient_receipt',request_id=str(uuid4()),job_id=trip['id'],quantity=17,rejected=1)
    after=details(guest,transport)['supply_progress']['kits']
    assert after['received']==17 and after['available']==13

    kit_drive=request(guest,'/v1/sandbox/advance',{'action':'setup_school_kit_drive'})['project_id']
    assert observer.get(f'/v1/projects/{kit_drive}/community').status_code==404
    current=details(guest,kit_drive)
    assert current['kits']['can_reserve']==8 and current['kits']['bottlenecks']==['notebooks']
    community_action(guest,kit_drive,'reserve_kits',quantity=5)
    allocation=details(guest,kit_drive)['host']['kits']['allocations'][0]
    community_action(guest,kit_drive,'verify_kit_build',allocation_id=allocation['id'],assembled=3,checked_complete=True)
    state=details(guest,kit_drive)
    assert state['kits']['assembled']==3 and state['kits']['can_reserve']==5
    readiness=request(guest,f'/v1/projects/{kit_drive}/mission-control')
    assert readiness['proof']['kits_completed']==3
    assert next(row for row in readiness['requirements'] if row['kind']=='kits')['fulfilled']==3
    assert request(guest,f'/v1/projects/{kit_drive}/service')['totals']['kits_completed']==3
    notebooks=next(item for item in state['host']['supply_pledges'] if item['supply_id']=='notebooks' and item['status']=='pledged')
    community_action(guest,kit_drive,'fulfill',pledge_id=notebooks['id'])
    state=details(guest,kit_drive)['kits']
    assert state['assembled']==3 and state['can_reserve']==21

    asset=request(guest,'/v1/sandbox/advance',{'action':'setup_equipment'})['equipment_id']
    loan=request(guest,f'/v1/equipment/{asset}')['reservations'][0]
    assert observer.get(f'/v1/equipment/{asset}').status_code==404
    request(guest,'/v1/sandbox/advance',{'action':'equipment_lender_turn'})
    condition={'acknowledged':True,'condition':'The projector, screen, and cables are working.'}
    def equipment_action(name):
        current=request(guest,f'/v1/equipment/{asset}')
        request(guest,f'/v1/equipment/{asset}/actions',{
            'revision':current['revision'],'action':name,'reservation_id':loan['id'],**condition,
        })
    equipment_action('borrower_checkout')
    request(guest,'/v1/sandbox/advance',{'action':'equipment_lender_turn'})
    assert request(guest,f'/v1/equipment/{asset}')['reservations'][0]['status']=='checked_out'
    equipment_action('borrower_return')
    request(guest,'/v1/sandbox/advance',{'action':'equipment_lender_turn'})
    returned=request(guest,f'/v1/equipment/{asset}')
    assert returned['reservations'][0]['status']=='returned' and not returned['calendar']

    crew_event=request(guest,'/v1/sandbox/advance',{'action':'setup_crew'})['project_id']
    def crew_step(action_name,**data):
        view=request(guest,f'/v1/projects/{crew_event}/crews')
        return request(guest,f'/v1/projects/{crew_event}/crews',{'revision':view['revision'],'action':action_name,'request_key':str(uuid4()),**data})
    crew_id=crew_step('create',name='Library friends',consent=True)['crew_id']
    friend=next(p for p in request(guest,f'/v1/projects/{crew_event}/crews')['friends'] if p['name']=='Maya Rivera')
    crew_step('invite',crew_id=crew_id,user_id=friend['id'])
    assert not details(guest,crew_event)['role_signups']
    request(guest,'/v1/sandbox/advance',{'action':'crew_friend_reply'})
    crew_step('windows',crew_id=crew_id,windows=['middle','last'])
    group=request(guest,f'/v1/projects/{crew_event}/crews')['crews'][0]
    assert group['common_windows']==['middle'] and group['accepted_count']==2
    assert observer.get(f'/v1/projects/{crew_event}/crews').status_code==404
    community_action(guest,crew_event,'request_role',role_id='pack')
    request(guest,'/v1/sandbox/advance',{'action':'crew_host_review'})
    before=request(guest,'/v1/impact')['minutes']
    request(guest,'/v1/sandbox/advance',{'action':'crew_verify_visit'})
    assert request(guest,'/v1/impact')['minutes']==before+60

    review_goal=request(guest,'/v1/sandbox/advance',{'action':'setup_outcome_review'})['project_id']
    def review(decision):
        revision=details(guest,review_goal)['revision']
        return guest.post(f'/v1/projects/{review_goal}/outcome',json={'revision':revision,'decision':decision,
            'explanation':'The ten starter packs were checked at the library.','request_key':str(uuid4())})
    assert review('met').status_code==409
    record=details(guest,review_goal)['host']
    community_action(guest,review_goal,'fulfill',pledge_id=record['supply_pledges'][0]['id'])
    community_action(guest,review_goal,'attendance',signup_id=record['role_signups'][0]['id'],minutes=30)
    assert review('met').status_code==200
    assert request(guest,f'/v1/projects/{review_goal}/outcome')['closed']
    assert 'Ten school starter packs' not in {p['title'] for p in request(guest,'/v1/discover')}
    assert review('reopen').status_code==200

    staff_event=request(guest,'/v1/sandbox/advance',{'action':'setup_event_staff'})['project_id']
    assert observer.get(f'/v1/projects/{staff_event}/staff-workspace').status_code==404
    def accept_staff():
        offer=next(r for r in request(guest,'/v1/me/event-staff') if r['project_id']==staff_event)
        request(guest,f'/v1/projects/{staff_event}/staff',{'revision':offer['revision'],'action':'accept','invitation_id':offer['id'],'consent':True,'request_key':str(uuid4())})
    accept_staff()
    roster=request(guest,f'/v1/projects/{staff_event}/service')
    assert roster['capabilities']['role']=='check_in' and not roster['claims'] and not roster['audit']
    attendee=next(r for r in roster['rows'] if r['status']=='confirmed')
    assert 'minutes' not in attendee and 'user_id' not in attendee
    request(guest,f'/v1/projects/{staff_event}/service',{'revision':roster['revision'],'action':'mark_attendance','data':{'signup_id':attendee['id'],'mark':'present'},'request_key':str(uuid4())})
    assert guest.get(f'/v1/projects/{staff_event}/service.csv').status_code==403
    assert guest.get(f'/v1/projects/{staff_event}').status_code==404
    request(guest,'/v1/sandbox/advance',{'action':'staff_owner_upgrade'})
    assert guest.get(f'/v1/projects/{staff_event}/staff-workspace').status_code==403
    accept_staff()
    roster=request(guest,f'/v1/projects/{staff_event}/service')
    assert roster['capabilities']['role']=='coordinator'
    awaiting=next(r for r in roster['rows'] if r['status']=='requested')
    community_action(guest,staff_event,'confirm_role',signup_id=awaiting['id'])
    roster=request(guest,f'/v1/projects/{staff_event}/service')
    request(guest,f'/v1/projects/{staff_event}/service',{'revision':roster['revision'],'action':'verify','data':{'signup_id':attendee['id'],'minutes':30},'request_key':str(uuid4())})
    assert guest.get(f'/v1/projects/{staff_event}/service.csv').status_code==200
    community_action(guest,staff_event,'announce',subject='Thanks everyone',body='Thank you for welcoming neighbors at the library.',audience='confirmed')
    request(guest,'/v1/sandbox/advance',{'action':'staff_owner_revoke'})
    assert guest.get(f'/v1/projects/{staff_event}/service').status_code==403
    assert request(guest,'/v1/sandbox/advance',{'action':'setup_event_staff'})['project_id']==staff_event
    assert next(r for r in request(guest,'/v1/me/event-staff') if r['project_id']==staff_event)['status']=='invited'

    owned_staff=request(guest,'/v1/community',{
        'title':'Team-managed library afternoon','goal':'Welcome our neighbors together at the public library desk.',
        'visibility':'public','category':'Education','location':{**CLAREMONT,'venue':'Claremont Library public desk'},
        'roles':[role('welcome','Welcome helper')],
        'starts_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        'ends_at':(datetime.now(timezone.utc)+timedelta(days=1,hours=2)).isoformat(),
    })['id']
    manager=request(guest,f'/v1/projects/{owned_staff}/staff')
    nora=next(c for c in manager['contacts'] if c['name']=='Nora Reed')
    offer=request(guest,f'/v1/projects/{owned_staff}/staff',{'revision':manager['revision'],'action':'invite','user_id':nora['id'],'role':'check_in','request_key':str(uuid4())})
    request(guest,'/v1/sandbox/advance',{'action':'staff_invitee_reply','project_id':owned_staff})
    manager=request(guest,f'/v1/projects/{owned_staff}/staff')
    assert manager['invitations'][0]['status']=='accepted'
    request(guest,f'/v1/projects/{owned_staff}/staff',{'revision':manager['revision'],'action':'revoke','invitation_id':offer['invitation_id'],'request_key':str(uuid4())})

    connected=request(guest,'/v1/sandbox/advance',{'action':'setup_connected_campaign'})['project_id']
    assert observer.get(f'/v1/projects/{connected}/community').status_code==404
    mission=request(guest,f'/v1/projects/{connected}/mission-control')
    assert mission['preparation_blocks_assembly']
    source=mission['preparation'][0]['source_project_id']
    preview=request(guest,f'/v1/projects/{connected}/kit-scenario?quantity=16&supply_id=notebooks')
    assert (preview['buildable_now'],preview['buildable_after'],preview['additional_kits'])==(8,24,16)
    def blocked_assembly():
        current=details(guest,connected)
        assert guest.post(f'/v1/projects/{connected}/community',json={'revision':current['revision'],'action':'reserve_kits','data':{'quantity':1}}).status_code==409
    blocked_assembly()
    designer=details(guest,source)['host']['role_signups'][0]
    community_action(guest,source,'confirm_role',signup_id=designer['id'])
    request(guest,'/v1/sandbox/advance',{'action':'connected_prepare_withdraw'})
    assert request(guest,f'/v1/projects/{connected}/mission-control')['preparation'][0]['committed']==0
    request(guest,'/v1/sandbox/advance',{'action':'connected_prepare_replace'})
    designer=next(r for r in details(guest,source)['host']['role_signups'] if r['status']=='requested')
    community_action(guest,source,'confirm_role',signup_id=designer['id'])
    request(guest,'/v1/sandbox/advance',{'action':'connected_prepare_submit'})
    blocked_assembly()
    community_action(guest,source,'verify_mission',signup_id=designer['id'],minutes=30,checklist_confirmed=True)
    assert not request(guest,f'/v1/projects/{connected}/mission-control')['preparation_blocks_assembly']
    request(guest,'/v1/sandbox/advance',{'action':'connected_offer_notebooks'})
    for row in details(guest,connected)['host']['supply_pledges']:
        if row['status']=='pledged':community_action(guest,connected,'fulfill',pledge_id=row['id'])
    assert request(guest,f'/v1/projects/{connected}/kit-scenario')['buildable_now']==40
    community_action(guest,connected,'reserve_kits',quantity=40)
    allocation=details(guest,connected)['host']['kits']['allocations'][0]
    community_action(guest,connected,'verify_kit_build',allocation_id=allocation['id'],assembled=40,checked_complete=True)
    packer=details(guest,connected)['host']['role_signups'][0]
    community_action(guest,connected,'attendance',signup_id=packer['id'],minutes=60)
    final=request(guest,f'/v1/projects/{connected}/mission-control')
    assert final['status']=='complete' and final['proof']['kits_completed']==40 and final['proof']['verified_minutes']==60
    assert final['preparation'][0]['fulfilled']==1
    request(guest,f'/v1/projects/{connected}/outcome',{'revision':details(guest,connected)['revision'],'decision':'met',
        'explanation':'Forty school starter kits were checked after the preparation guide was verified.','request_key':str(uuid4())})
    giving=request(guest,'/v1/sandbox/advance',{'action':'setup_contribution_campaign'})['project_id']
    points_before=request(guest,'/v1/impact')['points']
    combined=request(guest,f'/v1/projects/{giving}/kit-scenarios',{'additions':[{'supply_id':'notebooks','quantity':3},{'supply_id':'pencils','quantity':3}]})
    assert combined['buildable_now']==2 and combined['buildable_after']==5
    plan=request(guest,f'/v1/projects/{giving}/contribution-plan?target=5')
    assert plan['can_offer'] and len(plan['items'])==2
    receipt_key=str(uuid4())
    bundle_body={'revision':plan['revision'],'action':'pledge_bundle','data':{'target_kits':5,'consent':True,'request_key':receipt_key,
        'items':[{'supply_id':r['supply_id'],'quantity':r['quantity'],'item_offer':{'version':r['policy']['version'],'variant':'requested',
            'condition':'new','clean':True,'unopened':True,'original_packaging':False}} for r in plan['items']]}}
    for _ in range(2):request(guest,f'/v1/projects/{giving}/community',bundle_body)
    assert len(details(guest,giving)['supply_pledges'])==2 and request(guest,'/v1/impact')['points']==points_before
    request(guest,'/v1/sandbox/advance',{'action':'contribution_host_receive'})
    assert request(guest,'/v1/impact')['points']==points_before+30
    request(guest,'/v1/sandbox/advance',{'action':'contribution_host_pack'})
    assert details(guest,giving)['kits']['assembled']==5
    assert request(guest,f'/v1/projects/{giving}/mission-control')['proof']['kits_completed']==5

    # M2 read-only brief & ways_to_help check
    visit_before=details(guest,visit)
    visit_mc=request(guest,f'/v1/projects/{visit}/mission-control')
    assert details(guest,visit)['revision']==visit_before['revision']
    assert visit_mc['brief']['organization']['verified'] and visit_mc['brief']['location_policy']['mode']=='public_venue'
    assert isinstance(visit_mc['ways_to_help'],list) and len(visit_mc['ways_to_help'])>=1

    # M3 explainable recovery rehearsal
    rec_id=request(guest,'/v1/sandbox/advance',{'action':'setup_recovery_rehearsal'})['project_id']
    assert observer.get(f'/v1/projects/{rec_id}/recovery').status_code==404
    request(guest,'/v1/sandbox/advance',{'action':'recovery_cancel_specialist'})
    rec=request(guest,f'/v1/projects/{rec_id}/recovery')
    assert [r['name'] for r in rec['before_after']['preserved_commitments']]==['Nora Reed']
    assert len(rec['disruptions']['missing_volunteers']['items'])>=1 and len(rec['disruptions']['missing_stock']['items'])==1
    assert rec['pool_diagnostics']['filtered_schedule_conflict']>=1 and 'Jo Garcia' not in str(rec)
    assert any(u['title']=='Bilingual neighborhood guide' and len(u['honest_next_steps'])>=1 for u in rec['unfilled'])
    first_backup=next(p for p in rec['proposals'] if p['role_id']=='lead_carpenter')
    community_action(guest,rec_id,'invite_volunteer',proposal_id=first_backup['id'])
    request(guest,'/v1/sandbox/advance',{'action':'recovery_invitee_decline'})
    rec2=request(guest,f'/v1/projects/{rec_id}/recovery')
    assert any(ex['user_id']==first_backup['user_id'] for ex in rec2['excluded_for_role'])
    assert not any(p['user_id']==first_backup['user_id'] for p in rec2['proposals'])
    # Send announcement -> stale proposal -> 409 on stale invite -> recalculate clears stale -> invite alternate -> accept
    community_action(guest,rec_id,'announce',subject='Workday update',body='Gloves and water will be at the shed.',audience='confirmed')
    stale_rec=request(guest,f'/v1/projects/{rec_id}/recovery')
    assert stale_rec['solver_analysis']['is_stale'] is True
    assert guest.post(f'/v1/projects/{rec_id}/community',json={'revision':details(guest,rec_id)['revision'],'action':'invite_volunteer','data':{'proposal_id':stale_rec['proposals'][0]['id']}}).status_code==409
    community_action(guest,rec_id,'find_volunteers')
    fresh_rec=request(guest,f'/v1/projects/{rec_id}/recovery')
    assert fresh_rec['solver_analysis']['is_stale'] is False
    replacement=next(p for p in fresh_rec['proposals'] if p['role_id']=='lead_carpenter')
    community_action(guest,rec_id,'invite_volunteer',proposal_id=replacement['id'])
    request(guest,'/v1/sandbox/advance',{'action':'recovery_invitee_accept'})
    confirmed_names={r['name'] for r in details(guest,rec_id)['host']['role_signups'] if r['status']=='confirmed'}
    assert confirmed_names=={'Nora Reed',replacement['name']}
    request(guest,'/v1/sandbox/advance',{'action':'wrap_hosted_event','project_id':rec_id})
    for row in details(guest,rec_id)['host']['role_signups']:
        if row['status']=='confirmed':
            community_action(guest,rec_id,'attendance',signup_id=row['id'],minutes=60)
    assert request(guest,f'/v1/projects/{rec_id}/mission-control')['proof']['verified_minutes']==120

    # M4 & M5 sandbox guard + M6 partner coordination + M7 recurring waitlist rehearsals
    sim_sandbox=request(guest,'/v1/ideas/similar?city=Claremont&region=California&country=United+States&q=library')
    assert any('library' in row['title'].lower() for row in sim_sandbox['matches'])
    assert guest.post(f'/v1/projects/{rec_id}/pilot-feedback',json={'clarity_rating':4,'consent_to_share_with_organizer':True}).status_code in {403,409}

    partner_pid=request(guest,'/v1/sandbox/advance',{'action':'setup_partner_coordination'})['project_id']
    assert observer.get(f'/v1/projects/{partner_pid}/partners').status_code==404
    partner_view=request(guest,f'/v1/projects/{partner_pid}/partners')
    assert any(link['status']=='invited' for link in partner_view['dependencies'])
    request(guest,'/v1/sandbox/advance',{'action':'partner_accept_link'})
    assert request(guest,'/v1/sandbox')['partner_link_status']=='active'
    assert any(dep['status']=='active' for dep in request(guest,f'/v1/projects/{partner_pid}/mission-control')['partner_dependencies'])
    request(guest,'/v1/sandbox/advance',{'action':'partner_revoke_link'})
    assert request(guest,'/v1/sandbox')['partner_link_status']=='revoked'

    wl_pid=request(guest,'/v1/sandbox/advance',{'action':'setup_recurring_waitlist'})['project_id']
    assert 'steward' in request(guest,f'/v1/projects/{wl_pid}/waitlist')['roles']
    request(guest,'/v1/sandbox/advance',{'action':'waitlist_cancel_confirmed'})
    assert request(guest,'/v1/sandbox')['waitlist_stage']=='offered'
    request(guest,'/v1/sandbox/advance',{'action':'waitlist_expire_offer'})
    wl_after=request(guest,f'/v1/projects/{wl_pid}/waitlist')['roles']['steward']
    assert len(wl_after['offers'])>=1
    sbx_overview=request(guest,'/v1/organizer/overview')
    assert sbx_overview['hosted_count']>=1 and sbx_overview['waitlist_waiting']>=0

    # Roadmap M2–M6 sandbox checks
    m2_fit=request(guest,'/v1/discover?max_minutes=45&commitment=one_off&transit_accessible=true&no_cost=true&step_free=true')
    assert any('reading buddy' in item['title'].lower() for item in m2_fit)
    rb_item=next(item for item in m2_fit if 'reading buddy' in item['title'].lower())
    assert guest.get(f"/v1/projects/{rb_item['id']}/roles/buddy/intake").json()['template']['role_scope']=='reading-helper'
    prog_projects=request(guest,'/v1/organizer/program-recovery/projects')['items']
    branch_ids=[item['id'] for item in prog_projects if 'Branch' in item['title']]
    assert len(branch_ids)>=2
    prog_prev=request(guest,'/v1/organizer/program-recovery/preview',{'project_ids':branch_ids[:2],'travel_buffer_minutes':30,'max_contacts_per_volunteer':1})
    assert any(p['id']=='max_coverage' and p['total_covered']>=1 for p in prog_prev['plans'])
    rcards=request(guest,'/v1/result-cards')['items']
    assert len(rcards)>=1
    rerun_draft=request(guest,f"/v1/projects/{rcards[0]['project_id']}/run-again",{'title':'Demo 10-Kit Drive','target_kits':10})
    assert rerun_draft['visibility']=='private' and details(guest,rerun_draft['id'])['kits']['target']==10

    previous_cookies=dict(guest.cookies.items())
    request(guest,'/v1/sandbox/exit',{})
    assert guest.get('/v1/me').status_code==401
    guest.cookies.update(previous_cookies)
    assert guest.get('/v1/me').status_code==401
    observer_cookies=dict(observer.cookies.items())
    request(observer,'/v1/auth/logout',{})
    assert 'localhands_sandbox' not in observer.cookies
    observer.cookies.update(observer_cookies)
    assert observer.get('/v1/me').status_code==401
    assert observer.get('/v1/sandbox').status_code==404
    assert 'Pantry welcome shift' not in {event['title'] for event in request(observer,'/v1/discover')}
    print('Sandbox verified: credential-free entry, map, pledges, isolation, impact, Service Passport, calendar, Mission Control, host reports, Crew Mode, outcome review/reopening, scoped staff consent/revocation, linked preparation, combined material previews, atomic contribution plans, verified donor receipts, replacement consent and a verified 40-kit outcome, ballot, Skill Missions, Shift Rescue, Donation Transport, equipment loans, and exit.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['serve', 'check'])
    args = parser.parse_args()
    with TemporaryDirectory(prefix='localhands-hackathon-') as directory:
        for name in ('DATABASE_SCHEMA', 'AI_PLANNER_URL', 'AI_PLANNER_KEY', 'SUPABASE_URL',
                     'SUPABASE_PUBLISHABLE_KEY', 'ALLOWED_ORIGINS'):
            os.environ.pop(name, None)
        os.environ.update({
            'DATABASE_URL': 'sqlite:///' + (Path(directory) / 'demo.db').as_posix(),
            'AUTH_MODE': 'local', 'COOKIE_SECURE': 'false', 'LOCALHANDS_HACKATHON_DEMO': '1',
            'WEB_DIST': str(ROOT / '.data' / 'demo-web'),
        })
        sys.path.insert(0, str(ROOT / 'services' / 'api'))
        from app.db import engine
        from app.main import app

        try:
            with ExitStack() as clients:
                people, users, ids = seed(app, clients)
                if args.mode == 'check':
                    verify(app, clients, people, users, ids)
                    verify_sandbox(app, clients)
                    return
            print(f'Open the LocalHands hackathon demo at http://127.0.0.1:{PORT}/', flush=True)
            print(f'Demo sign-in: host@localhands.test or avery@localhands.test | Password: {PASSWORD}', flush=True)
            uvicorn.run(app, host='127.0.0.1', port=PORT)
        finally:
            engine.dispose()


if __name__ == '__main__':
    main()
