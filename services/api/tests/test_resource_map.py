from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, payload
from app.db import ResourceOrganization, ResourcePublication, SessionLocal
from app.main import app
from app.resource_map import outstanding_need, score_need


BOUNDS = '-117.9,34,-117.5,34.2'
NOW = datetime(2026, 11, 17, 20, tzinfo=timezone.utc)


def query(client, project_id, **filters):
    response = client.get('/v1/resource-map', params={'bbox': BOUNDS, **filters})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['type'] == 'FeatureCollection'
    return [f for f in result['features'] if f['properties']['project_id'] == project_id]


def approved(client, owner):
    data = {'name': 'Test Pantry', 'kind': 'Pantry', 'verified_at': NOW.isoformat()}
    response = client.post('/v1/resource-map/organization', json=data)
    assert response.status_code == 200 and response.json()['verified_at'] is None
    with SessionLocal() as db:
        db.get(ResourceOrganization, owner['id']).verified_at = NOW.isoformat()
        db.commit()


def publication(project):
    return {
        'revision': project['revision'],
        'expires_at': (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat(),
        'priority': 'normal', 'logistics': 'Meet a host at the public facility.',
        'latitude': 34.09671, 'longitude': -117.71981, 'public_location': True,
    }


def publish(client, project, **changes):
    return client.post(f"/v1/resource-map/publication/{project['id']}", json={**publication(project), **changes})


def test_need_scales_with_units_hours_and_deadline():
    later = NOW + timedelta(days=4)
    def score(amount, scale, deadline):
        return score_need(outstanding_need(1, amount, scale), deadline, NOW, 'normal', NOW)[1]
    assert score(2, 5, later) < score(50, 5, later) < score(50, 5, NOW)
    assert score(30, 120, later) < score(480, 120, later) < score(480, 120, NOW)


def test_need_thresholds_and_staleness():
    later = NOW + timedelta(days=3)
    assert score_need(.66, later, NOW, 'low', NOW) == ('low', 33)
    assert score_need(.68, later, NOW, 'low', NOW) == ('moderate', 34)
    assert score_need(.92, later, NOW, 'high', NOW) == ('moderate', 66)
    assert score_need(.94, later, NOW, 'high', NOW) == ('high', 67)
    assert score_need(1, NOW, NOW, 'high', NOW-timedelta(days=8)) == ('unknown', None)
    assert score_need(None, NOW, NOW, 'high', NOW) == ('unknown', None)


def test_publication_requires_review_and_freshness_is_explicit():
    host, owner = account('Pantry Host')
    outsider, _ = account('Other Owner')
    guest = TestClient(app)
    project = create(host)
    assert publish(host, project).status_code == 409
    assert publish(outsider, project).status_code == 404
    assert query(guest, project['id']) == []
    approved(host, owner)
    assert publish(host, project, public_location=False).status_code == 422
    assert publish(host, project, latitude=100).status_code == 422
    assert publish(host, project, expires_at='2020-01-01T00:00:00Z').status_code == 422
    assert publish(host, project).status_code == 200
    assert publish(host, project).status_code == 409
    project_id = project['id']
    features = query(guest, project_id)
    assert {f['properties']['kind'] for f in features} == {'giving', 'volunteer'}
    assert all(f['geometry']['coordinates'] == [-117.72, 34.10] for f in features)
    assert not any('venue' in f['properties'] or 'host_name' in f['properties'] for f in features)
    with SessionLocal() as db:
        row = db.get(ResourcePublication, project_id)
        row.confirmed_at = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        db.commit()
    result = action(host, project, 'edit', payload(title='A different title for the community garden'))
    assert result.status_code == 200, result.text
    assert all(f['properties']['need'] == 'unknown' for f in query(guest, project_id))
    assert publish(host, details(host, project)).status_code == 200
    assert all(f['properties']['need'] != 'unknown' for f in query(guest, project_id))
    assert action(host, project, 'unpublish').status_code == 200
    assert query(guest, project_id) == []


def test_map_shows_only_the_published_venue():
    host, owner = account('Public Venue Host')
    approved(host, owner)
    assert host.post('/v1/profile',json={'address':'123 Private Lane'}).status_code == 200
    location={**payload()['location'],'venue':'Community Center, 90 Civic Plaza'}
    project=create(host,location=location)
    assert publish(host,project).status_code==200
    features=query(TestClient(app),project['id'])
    assert features and all(f['properties']['public_venue']==location['venue'] for f in features)
    assert '123 Private Lane' not in str(features)


def test_filters_and_canonical_receipt_counts():
    host, owner = account('Pantry Host')
    donor, _ = account('Donor')
    guest = TestClient(app)
    approved(host, owner)
    project = create(host, supplies=[{'id':'milk', 'title':'Shelf-stable milk', 'quantity':10,
                                    'unit':'boxes', 'item_category':'Pantry food'}],
                     roles=[{'id':'driver', 'title':'Delivery driver', 'description':'Pick up sealed food at the public facility.',
                             'slots':2, 'minutes':90, 'skills':['Transportation']},
                            {'id':'maker', 'title':'3D printing mentor', 'description':'Help print sample models for teaching.',
                             'slots':1, 'minutes':60, 'skills':['3D printing']}])
    assert publish(host, project).status_code == 200
    project_id = project['id']
    assert len(query(guest, project_id, kind='giving', item='Pantry food')) == 1
    assert query(guest, project_id, kind='giving', item='Hygiene') == []
    assert query(guest, project_id, lat=34, lng=-117.9, radius_km=1) == []
    assert len(query(guest, project_id, kind='volunteer', skill=['Transportation','3D printing'])) == 2
    assert query(guest, project_id, kind='volunteer', skill='Tutoring') == []
    assert len(query(guest, project_id, q='test pantry')) == 3
    assert guest.get('/v1/resource-map', params={'bbox':'-180,-90,180,90'}).status_code == 422
    first, = query(guest, project_id, kind='giving')
    assert first['properties']['need'] == 'high'
    assert action(donor, project, 'pledge', {'supply_id':'milk','quantity':10}).status_code == 200
    pledged, = query(guest, project_id, kind='giving')
    assert pledged['id'] == first['id']
    assert pledged['properties']['score'] == first['properties']['score']
    item, = pledged['properties']['items']
    assert (item['received'], item['pledged'], item['available']) == (0,10,0)
    assert donor.get('/v1/impact').json()['points'] == 0
    pledge, = details(host, project)['host']['supply_pledges']
    receipt = {'pledge_id':pledge['id'], 'quantity':8}
    assert action(donor, project, 'fulfill', receipt).status_code == 403
    assert action(host, project, 'fulfill', {**receipt,'quantity':11}).status_code == 422
    assert action(host, project, 'fulfill', receipt).status_code == 200
    assert action(host, project, 'fulfill', receipt).status_code == 409
    received, = query(guest, project_id, kind='giving')
    item, = received['properties']['items']
    assert (item['received'], item['pledged'], item['available']) == (8,0,2)
    assert received['properties']['score'] < first['properties']['score']
    assert details(guest, project)['supply_progress']['milk'] == item
    discover = next(row for row in guest.get('/v1/discover').json() if row['id'] == project_id)
    assert discover['supply_progress']['milk'] == item
    assert donor.get('/v1/impact').json()['points'] == 40
    assert action(donor, project, 'pledge', {'supply_id':'milk','quantity':2}).status_code == 200
    follow_up = details(host, project)['host']['supply_pledges'][-1]
    assert action(host, project, 'fulfill', {'pledge_id':follow_up['id']}).status_code == 200
    assert query(guest, project_id, kind='giving') == []


def test_simultaneous_pledges_cannot_oversubscribe():
    host, _ = account('Pantry Host')
    a, _ = account('First Donor')
    b, _ = account('Second Donor')
    project = create(host, roles=[], supplies=[{'id':'milk','title':'Milk','quantity':3,'unit':'boxes'}])
    route = f"/v1/projects/{project['id']}/community"
    revision = details(host, project)['revision']
    gate = Barrier(2)

    def pledge(client):
        gate.wait(timeout=10)
        return client.post(route, json={'revision':revision,'action':'pledge','data':{'supply_id':'milk','quantity':3}}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(pledge, (a,b))) == [200,409]
    assert details(host, project)['supply_progress']['milk']['pledged'] == 3


def test_role_requires_host_credential_check():
    host, owner = account('First Aid Host')
    volunteer, _ = account('Applicant')
    profile = volunteer.get('/v1/profile').json()
    assert volunteer.post('/v1/profile', json={**profile,'skills':['First aid'],'matching_opt_in':True,
                                              'city':'Claremont','region':'California','country':'United States'}).status_code == 200
    approved(host, owner)
    project = create(host, supplies=[], roles=[{'id':'aid','title':'First aid desk','description':'Staff a scheduled event desk.',
                                                'slots':1,'minutes':90,'skills':['First aid'],'credential':'Current first aid certificate'}])
    assert publish(host, project).status_code == 200
    assert action(host, project, 'find_volunteers').status_code == 200
    assert details(host, project)['host']['recruitment']['candidates'] == []
    assert action(volunteer, project, 'request_role', {'role_id':'aid'}).status_code == 200
    signup, = details(host, project)['host']['role_signups']
    request = {'signup_id':signup['id']}
    assert action(host, project, 'confirm_role', request).status_code == 409
    assert action(volunteer, project, 'confirm_role', {**request,'credential_checked':True}).status_code == 403
    assert action(host, project, 'confirm_role', {**request,'credential_checked':True}).status_code == 200
    assert query(TestClient(app),project['id'],kind='volunteer') == []


def test_equipment_return_records_a_separate_host_action():
    host, _ = account('Equipment Host')
    lender, _ = account('Tool Lender')
    project = create(host, supplies=[{'id':'tool','title':'Hand trowel','kind':'lend','quantity':2,'unit':'tools'}])
    assert action(lender, project, 'pledge', {'supply_id':'tool','quantity':2}).status_code == 200
    pledge, = details(host, project)['host']['supply_pledges']
    request = {'pledge_id':pledge['id']}
    assert action(host, project, 'return_loan', request).status_code == 409
    assert action(host, project, 'fulfill', request).status_code == 200
    assert action(lender, project, 'return_loan', request).status_code == 403
    assert action(host, project, 'return_loan', request).status_code == 200
    assert action(host, project, 'return_loan', request).status_code == 409
    personal, = details(lender, project)['supply_pledges']
    assert personal['status'] == 'fulfilled' and personal['returned_at']
    assert lender.get('/v1/impact').json()['points'] == 10
