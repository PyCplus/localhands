from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from threading import Barrier

from fastapi.testclient import TestClient

from test_api import account
from test_community import action,create,details
from test_resource_map import approved,query
from app.main import app
from app.equipment import fits


def test_inventory_calendar_and_quantity_sweep():
    now=datetime.now(timezone.utc)
    def window(a,b,quantity=1):return {'starts_at':(now+timedelta(hours=a)).isoformat(),
                                      'ends_at':(now+timedelta(hours=b)).isoformat(),'quantity':quantity}
    first={'id':'one','status':'approved',**window(0,2)}
    second={'id':'two','status':'approved',**window(2,4)}
    stock={'quantity':2,'reservations':[first,second]}
    assert fits(stock,window(0,4))
    stock['quantity']=1
    assert not fits(stock,window(1,3)) and fits(stock,window(4,5))
    first['status']='checked_out'
    assert not fits(stock,window(4,5))
    first['status']='returned'
    assert fits(stock,window(4,5))


def test_equipment_lending_keeps_assets_out_of_public_giving_and_tracks_returns():
    lender,owner=account('Equipment lender')
    borrower,group=account('Library borrowing club')
    other,other_group=account('Another borrowing club')
    outsider,_=account('Equipment observer')
    guest=TestClient(app)
    asset_body={'title':'Projector and carry case','description':'A working projector with power cable and case.',
                'quantity':1,'location':{'city':'Claremont','venue':'Library front desk'},
                'terms':'Collect from the staffed desk. Keep dry and return with both cables.'}
    assert lender.post('/v1/equipment',json=asset_body).status_code==409
    approved(lender,owner);approved(borrower,group);approved(other,other_group)
    result=lender.post('/v1/equipment',json=asset_body)
    assert result.status_code==200,result.text
    asset=result.json();aid=asset['id']
    for client in (borrower,guest):
        public=client.get('/v1/equipment').json()['items']
        assert aid in {row['id'] for row in public} and 'reservations' not in str(public)
    assert aid not in {row['id'] for row in guest.get('/v1/discover').json()}
    assert query(guest,aid)==[]

    def target(client):
        return create(client,title='Projector for the community workshop',
             supplies=[{'id':'projector','title':'Projector and carry case','kind':'lend','quantity':1,'unit':'projectors'}])
    first,second=target(borrower),target(other)
    now=datetime.now(timezone.utc)
    windows={'starts_at':(now-timedelta(minutes=5)).isoformat(),'ends_at':(now+timedelta(hours=3)).isoformat(),
             'quantity':1,'terms_accepted':True,'supply_id':'projector'}
    for client,p in ((borrower,first),(other,second)):
        revision=client.get(f'/v1/equipment/{aid}').json()['revision']
        offered=client.post(f'/v1/equipment/{aid}/reservations',json={**windows,'target_project':p['id'],'revision':revision})
        assert offered.status_code==200,offered.text
    mine=lender.get(f'/v1/equipment/{aid}').json()
    barrier=Barrier(2)
    def approve(row):
        client=TestClient(app,cookies=dict(lender.cookies));barrier.wait()
        return client.post(f'/v1/equipment/{aid}/actions',json={'action':'approve','reservation_id':row['id'],'revision':mine['revision']}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(approve,mine['reservations']))==[200,409]
    rows=lender.get(f'/v1/equipment/{aid}').json()['reservations']
    loan=next(row for row in rows if row['status']=='approved')
    winner=borrower if loan['borrower_id']==group['id'] else other
    destination=first if winner==borrower else second
    assert len(outsider.get(f'/v1/equipment/{aid}').json()['reservations'])==0
    assert len(winner.get(f'/v1/equipment/{aid}').json()['reservations'])==1
    pledge,=details(winner,destination)['host']['supply_pledges']
    assert pledge['status']=='approved' and details(guest,destination)['supply_counts']['projector']==1
    assert action(winner,destination,'fulfill',{'pledge_id':pledge['id']}).status_code==409

    def change(client,action_name,**kwargs):
        row=client.get(f'/v1/equipment/{aid}').json()
        return client.post(f'/v1/equipment/{aid}/actions',json={'revision':row['revision'],
            'action':action_name,'reservation_id':loan['id'],**kwargs})
    condition={'acknowledged':True,'condition':'Projector and both cables are present and working.'}
    assert change(lender,'checkout',**condition).status_code==409
    assert change(winner,'borrower_checkout',**condition).status_code==200
    assert change(lender,'checkout',**condition).status_code==200
    assert details(guest,destination)['supply_progress']['projector']['received']==1
    readiness_path=f"/v1/projects/{destination['id']}/mission-control"
    equipment_need=next(r for r in winner.get(readiness_path).json()['requirements'] if r['kind']=='equipment')
    assert equipment_need['fulfilled']==1 and equipment_need['status']=='complete'
    assert change(winner,'borrower_return',**condition).status_code==200
    assert change(lender,'dispute',acknowledged=True,condition='Checking a scratch reported on the case.').status_code==200
    disputed=winner.get(readiness_path).json()
    equipment_need=next(r for r in disputed['requirements'] if r['kind']=='equipment')
    assert equipment_need['fulfilled']==0 and equipment_need['status']=='blocked'
    assert change(winner,'borrower_return',**condition).status_code==200
    assert change(lender,'confirm_return',**condition).status_code==200
    assert next(r for r in winner.get(readiness_path).json()['requirements'] if r['kind']=='equipment')['fulfilled']==1
    assert change(lender,'confirm_return',**condition).status_code==409
    assert details(winner,destination)['host']['supply_pledges'][0]['returned_at']
    assert change(lender,'hide').status_code==200
    assert guest.get(f'/v1/equipment/{aid}').status_code==404
    assert aid in {row['id'] for row in winner.get('/v1/equipment').json()['items']}
