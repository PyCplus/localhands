from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, signup
from test_resource_map import approved, publish, query

from app.main import app


def test_campaign_links_independent_giving_and_staffing_outcomes():
    host,owner=account('Campaign coordinator')
    helpers=[account(f'Campaign helper {i}')[0] for i in range(3)]
    guest=TestClient(app)
    project=create(host,category='Food & essentials',
        roles=[{'id':'pack','title':'Pantry packing shift','description':'Pack donated goods into boxes.','slots':4,'minutes':60},
               {'id':'checkin','title':'Check-in helpers','description':'Welcome the pantry team.','slots':2,'minutes':60}],
        supplies=[{'id':'hygiene','title':'Sealed hygiene kits','quantity':40,'unit':'kits','item_category':'Hygiene'}])
    config={'title':'Pantry weekend campaign','supply_ids':['hygiene'],'role_ids':['pack']}
    assert action(host,project,'set_pantry_campaign',config).status_code==409
    approved(host,owner)
    assert action(host,project,'set_pantry_campaign',{**config,'role_ids':['not-on-this-project']}).status_code==422
    assert action(helpers[0],project,'set_pantry_campaign',config).status_code==403
    assert action(host,project,'set_pantry_campaign',config).status_code==200
    records=[signup(helper,project,'pack') for helper in helpers]
    for row in records:
        assert action(host,project,'confirm_role',{'signup_id':row['id']}).status_code==200
    tomorrow=datetime.now(timezone.utc)+timedelta(days=1)
    assert publish(host,details(host,project),expires_at=tomorrow.isoformat(),priority='low').status_code==200
    campaign=details(guest,project)['pantry_campaign']
    features=query(guest,project['id'])
    giving=next(item['properties'] for item in features if item['properties']['kind']=='giving')
    pack=next(item['properties'] for item in features if item['properties'].get('role',{}).get('id')=='pack')
    checkin=next(item['properties'] for item in features if item['properties'].get('role',{}).get('id')=='checkin')
    assert giving['campaign']['id']==pack['campaign']['id']==campaign['id']
    # One hour is still uncovered a day before expiry. Two uncovered hours
    # at check-in carry more weight, independently of the campaign's stock.
    assert giving['need']=='high' and pack['need']=='moderate'
    assert pack['role']['unfilled']*pack['role']['minutes']==60
    assert pack['score'] < checkin['score'] and checkin['campaign'] is None
    assert query(guest,project['id'],kind='giving')[0]['properties']==giving
    assert campaign['roles'][0]['confirmed']==3 and campaign['roles'][0]['verified']==0
    assert action(host,project,'attendance',{'signup_id':records[0]['id'],'minutes':60}).status_code==200
    updated=details(guest,project)['pantry_campaign']
    assert updated['roles'][0]['verified']==1 and updated['supplies']==campaign['supplies']
    assert action(helpers[0],project,'pledge',{'supply_id':'hygiene','quantity':10}).status_code==200
    pledge=details(helpers[0],project)['supply_pledges'][0]
    assert action(host,project,'fulfill',{'pledge_id':pledge['id'],'quantity':8}).status_code==200
    final=details(guest,project)['pantry_campaign']
    assert final['supplies'][0]['received']==8 and final['roles']==updated['roles']
