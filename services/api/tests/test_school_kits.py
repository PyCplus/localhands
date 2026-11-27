from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details
from test_resource_map import approved, publish, query

from app.main import app


def test_verified_school_kit_stock_is_allocated_once_across_recipe_versions():
    host,owner=account('School drive coordinator')
    donor,_=account('School drive donor')
    guest=TestClient(app)
    p=create(host,supplies=[{'id':sid,'title':sid.title(),'quantity':qty,'unit':sid,'item_category':'School supplies'}
                                for sid,qty in [('pencils',100),('folders',40),('notebooks',40)]])
    recipe={'title':'Grade school starter kits','target':40,'packing_role_id':'crew',
            'parts':[{'supply_id':sid,'per_kit':qty} for sid,qty in [('pencils',2),('folders',1),('notebooks',1)]]}
    assert action(host,p,'set_kit_recipe',recipe).status_code==409
    approved(host,owner)
    assert action(donor,p,'set_kit_recipe',recipe).status_code==403
    assert action(host,p,'set_kit_recipe',{**recipe,'packing_role_id':'unrelated'}).status_code==422
    assert action(host,p,'set_kit_recipe',recipe).status_code==200
    for sid,qty in [('pencils',100),('folders',40),('notebooks',8)]:
        assert action(donor,p,'pledge',{'supply_id':sid,'quantity':qty}).status_code==200
        pledge=details(donor,p)['supply_pledges'][-1]
        assert action(host,p,'fulfill',{'pledge_id':pledge['id']}).status_code==200
    assert action(donor,p,'pledge',{'supply_id':'notebooks','quantity':16}).status_code==200
    new_notebooks=details(donor,p)['supply_pledges'][-1]
    assert publish(host,details(host,p)).status_code==200
    stats=details(guest,p)['kits']
    assert 'allocations' not in stats and 'versions' not in stats
    assert (stats['materials_buildable'],stats['assembled'],stats['bottlenecks'])==(8,0,['notebooks'])
    feature,=query(guest,p['id'],kind='giving')
    assert feature['properties']['kit_progress']['bottlenecks']==['notebooks']
    assert feature['properties']['items'][0]['id']=='notebooks'

    barrier=Barrier(2)
    revision=details(host,p)['revision']
    def reserve(_):
        client=TestClient(app,cookies=dict(host.cookies))
        barrier.wait()
        return client.post(f"/v1/projects/{p['id']}/community",json={'revision':revision,'action':'reserve_kits',
                          'data':{'quantity':5}}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(reserve,range(2)))==[200,409]
    current=details(host,p)['host']['kits']
    assert (current['reserved'],current['can_reserve'],current['assembled'])==(5,3,0)
    assert action(host,p,'set_kit_recipe',{**recipe,'target':39}).status_code==409
    allocation,=current['allocations']
    build={'allocation_id':allocation['id'],'assembled':3,'checked_complete':True}
    assert action(host,p,'verify_kit_build',{**build,'checked_complete':False}).status_code==422
    assert action(host,p,'verify_kit_build',build).status_code==200
    assert action(host,p,'verify_kit_build',build).status_code==409
    assembled=details(guest,p)['kits']
    assert (assembled['reserved'],assembled['can_reserve'],assembled['assembled'])==(0,5,3)
    assert {line['supply_id']:line['used'] for line in assembled['parts']}=={'pencils':6,'folders':3,'notebooks':3}

    recipe['parts'][2]['per_kit']=2
    assert action(host,p,'set_kit_recipe',recipe).status_code==200
    assert details(guest,p)['kits']['can_reserve']==2
    assert action(host,p,'fulfill',{'pledge_id':new_notebooks['id']}).status_code==200
    raised=details(guest,p)['kits']
    assert (raised['version'],raised['assembled'],raised['can_reserve'])==(2,3,10)
    assert details(host,p)['host']['kits']['allocations'][0]['recipe_version']==1
    assert action(host,p,'reserve_kits',{'quantity':3}).status_code==200
    second=details(host,p)['host']['kits']['allocations'][0]
    assert action(host,p,'release_kit_reservation',{'allocation_id':second['id']}).status_code==200
    assert details(guest,p)['kits']['can_reserve']==10
