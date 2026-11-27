from uuid import uuid4

from fastapi.testclient import TestClient

from test_api import account
from test_community import action, create, details, signup
from test_microtasks import mission
from test_resource_map import approved
from test_crews_outcomes import outcome
from app.main import app


def campaign(host, *, target=4, stock=2, pen_stock=None):
    donor,_=account('Materials neighbor')
    p=create(host,title='School packs with reviewed preparation',roles=[],supplies=[
        {'id':sid,'title':title,'quantity':target,'unit':'sets','item_category':'School supplies'}
        for sid,title in [('paper','Notebooks'),('pens','Pencil sets')]])
    assert action(host,p,'set_kit_recipe',{'title':'Student starter packs','target':target,'parts':[
        {'supply_id':'paper','per_kit':1},{'supply_id':'pens','per_kit':1}]}).status_code==200
    for sid,amount in [('paper',stock),('pens',target if pen_stock is None else pen_stock)]:
        assert action(donor,p,'pledge',{'supply_id':sid,'quantity':amount}).status_code==200
        pledge=details(donor,p)['supply_pledges'][-1]
        assert action(host,p,'fulfill',{'pledge_id':pledge['id']}).status_code==200
    return p,donor


def preparation(host, *, slots=1, visibility='public'):
    response=host.post('/v1/community',json={**mission(),'title':'Prepare the accessible packing guide','visibility':visibility,
        'roles':[{'id':'guide','title':'Packing guide writer','description':'Write clear instructions for the packing team.','slots':slots,'minutes':30,'skills':[]}]})
    assert response.status_code==200,response.text
    return response.json()


def link(host,parent,source,**changes):
    data=dict(revision=details(host,parent)['revision'],action='link',source_project_id=source['id'],source_revision=details(host,source)['revision'],
        reason='Clear instructions help our volunteers pack complete kits.',blocks_kits=True,share_result=True,request_key=str(uuid4()))
    data.update(changes)
    return host.post(f"/v1/projects/{parent['id']}/preparation",json=data)


def verify(host,source,volunteer):
    row=signup(volunteer,source,'guide')
    assert action(host,source,'confirm_role',{'signup_id':row['id']}).status_code==200
    assert action(volunteer,source,'submit_mission',{'signup_id':row['id'],'note':'PRIVATE SUBMISSION: finished the packing checklist.'}).status_code==200
    assert action(host,source,'verify_mission',{'signup_id':row['id'],'minutes':30,'checklist_confirmed':True}).status_code==200
    return row


def test_preparation_consent_scope_retry_and_no_second_credit_or_private_submission():
    host,owner=account('Campaign host');approved(host,owner)
    outsider,_=account('Other organization');p,_=campaign(host);source=preparation(host)
    assert link(host,p,source,share_result=False).status_code==403
    assert link(host,p,source,source_revision=999).status_code==409
    assert link(outsider,p,source).status_code==403
    assert outsider.get(f"/v1/projects/{p['id']}/preparation").status_code==404
    key=str(uuid4());revision=details(host,p)['revision']
    first=link(host,p,source,request_key=key,revision=revision)
    assert first.status_code==200,first.text
    assert link(host,p,source,request_key=key,revision=revision).json()['replayed']
    assert link(host,p,source).status_code==409
    assert 'preparation_links' not in host.get(f"/v1/projects/{p['id']}").json()
    volunteer,_=account('Skilled guide writer');verify(host,source,volunteer)
    view=TestClient(app).get(f"/v1/projects/{p['id']}/mission-control").json()
    assert view['preparation'][0]['complete'] and view['preparation'][0]['source_project_id']==source['id']
    assert 'PRIVATE SUBMISSION' not in str(view) and 'Skilled guide writer' not in str(view)
    assert view['proof']['verified_minutes']==0
    assert volunteer.get('/v1/me/service').json()['verified_minutes']==30


def test_submissions_do_not_unlock_assembly_all_places_require_verified_work():
    host,owner=account('Dependency host');approved(host,owner)
    first,_=account('First preparer');second,_=account('Second preparer')
    p,_=campaign(host);source=preparation(host,slots=2)
    assert link(host,p,source).status_code==200
    assert action(host,p,'reserve_kits',{'quantity':1}).status_code==409
    verify(host,source,first)
    row=signup(second,source,'guide')
    assert action(host,source,'confirm_role',{'signup_id':row['id']}).status_code==200
    assert action(second,source,'submit_mission',{'signup_id':row['id'],'note':'Draft instructions ready for host review.'}).status_code==200
    assert action(host,p,'reserve_kits',{'quantity':1}).status_code==409
    assert action(host,source,'verify_mission',{'signup_id':row['id'],'minutes':30,'checklist_confirmed':True}).status_code==200
    assert action(host,p,'reserve_kits',{'quantity':1}).status_code==200
    allocation=details(host,p)['host']['kits']['allocations'][0]
    item=host.get(f"/v1/projects/{p['id']}/preparation").json()['links'][0]
    assert host.post(f"/v1/projects/{p['id']}/preparation",json={'revision':details(host,p)['revision'],'action':'remove','link_id':item['id'],
        'reason':'We are changing the preparation requirement.','request_key':str(uuid4())}).status_code==409
    assert action(host,source,'unpublish').status_code==200
    assert action(host,p,'verify_kit_build',{'allocation_id':allocation['id'],'assembled':1,'checked_complete':True}).status_code==409
    assert action(host,p,'release_kit_reservation',{'allocation_id':allocation['id']}).status_code==200


def test_source_visibility_removal_and_cyclic_or_foreign_links_are_rejected():
    host,owner=account('Private source host');approved(host,owner)
    other,other_user=account('Foreign host');approved(other,other_user)
    p,_=campaign(host);source=preparation(host);foreign=preparation(other)
    assert link(host,p,foreign).status_code==404
    assert link(host,source,p).status_code==404
    assert link(host,p,p).status_code==404
    made=link(host,p,source);assert made.status_code==200
    assert action(host,source,'unpublish').status_code==200
    view=TestClient(app).get(f"/v1/projects/{p['id']}/mission-control").json()
    assert view['preparation'][0]['source_project_id'] is None
    assert source['title'] not in str(view) and source['id'] not in str(view)
    assert view['preparation_blocks_assembly']
    removed=host.post(f"/v1/projects/{p['id']}/preparation",json={'revision':details(host,p)['revision'],'action':'remove','link_id':made.json()['link_id'],
        'reason':'We will use the existing reviewed guide instead.','request_key':str(uuid4())})
    assert removed.status_code==200
    history=host.get(f"/v1/projects/{p['id']}/preparation").json()
    assert not history['links'] and len(history['history'])==2
    assert action(host,p,'reserve_kits',{'quantity':1}).status_code==200


def test_resource_preview_limiting_ingredient_pending_offers_and_target_are_read_only():
    host,owner=account('Impact preview host');approved(host,owner)
    p,donor=campaign(host,target=10,stock=2)
    assert action(donor,p,'pledge',{'supply_id':'paper','quantity':5}).status_code==200
    before=host.get(f"/v1/projects/{p['id']}").json()
    path=f"/v1/projects/{p['id']}/kit-scenario"
    initial=donor.get(path).json();assert initial['buildable_now']==2
    preview=donor.get(path,params={'supply_id':'paper','quantity':5}).json()
    assert (preview['buildable_after'],preview['additional_kits'],preview['material_total_after'])==(7,5,7)
    paper=next(r for r in preview['parts'] if r['supply_id']=='paper')
    assert paper['shortfall']==3 and paper['can_pledge_quantity']==3
    smaller=donor.get(path,params={'target':2}).json()
    assert smaller['buildable_now']==2 and all(r['shortfall']==0 for r in smaller['parts'])
    assert host.get(f"/v1/projects/{p['id']}").json()==before
    assert donor.get('/v1/impact').json()['minutes']==0
    for params in ({'quantity':1},{'supply_id':'paper','quantity':0},{'supply_id':'paper','quantity':9},{'supply_id':'paper','quantity':1.5},{'target':11}):
        assert donor.get(path,params=params).status_code==422
    assert action(host,p,'reserve_kits',{'quantity':2}).status_code==200
    reserved=donor.get(path).json()
    assert reserved['reserved']==2 and reserved['buildable_now']==0
    assert donor.get(path,params={'target':1}).status_code==422
    private=create(host,visibility='private')
    assert donor.get(f"/v1/projects/{private['id']}/kit-scenario").status_code==404


def test_one_more_component_can_have_zero_effect_when_another_component_limits_output():
    host,owner=account('Limiting factor host');approved(host,owner)
    p,donor=campaign(host,target=10,stock=2,pen_stock=2)
    path=f"/v1/projects/{p['id']}/kit-scenario"
    scenario=donor.get(path,params={'supply_id':'paper','quantity':5}).json()
    assert scenario['buildable_after']==2 and scenario['additional_kits']==0
    assert next(p for p in scenario['parts'] if p['supply_id']=='pens')['limiting']


def test_outcome_records_source_evidence_and_flags_later_source_visibility_change():
    host,owner=account('Linked outcome host');approved(host,owner)
    volunteer,_=account('Preparation author')
    p,_=campaign(host,target=2,stock=2);source=preparation(host)
    assert link(host,p,source).status_code==200
    assert outcome(host,p,'met').status_code==409
    verify(host,source,volunteer)
    assert action(host,p,'reserve_kits',{'quantity':2}).status_code==200
    allocation=details(host,p)['host']['kits']['allocations'][0]
    assert action(host,p,'verify_kit_build',{'allocation_id':allocation['id'],'assembled':2,'checked_complete':True}).status_code==200
    assert outcome(host,p,'met').status_code==200
    review=host.get(f"/v1/projects/{p['id']}/outcome").json()
    reference=review['latest']['id']
    assert review['history'][0]['snapshot']['preparation'][0]['source_project_id']==source['id']
    assert not review['latest']['needs_review']
    assert action(host,source,'unpublish').status_code==200
    changed=host.get(f"/v1/projects/{p['id']}/outcome").json()
    assert changed['latest']['id']==reference and changed['latest']['needs_review']
    assert changed['history'][0]['snapshot']==review['history'][0]['snapshot']
