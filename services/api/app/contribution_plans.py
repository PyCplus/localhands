"""Conditional component bundles over the existing recipe and pledge inventory."""
import hashlib
import json
from datetime import datetime, timezone

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .campaign_status import is_closed
from .db import Project, ResourcePublication, SessionLocal, resource_map_available
from .inventory import FRESHNESS, ItemOffer, supply_quantities
from .preparation import kit_scenario, source_evidence, viewable


class Component(BaseModel):
    model_config=ConfigDict(extra='forbid')
    supply_id: str = Field(min_length=1,max_length=100)
    quantity: int = Field(ge=1,le=10000,strict=True)


class OfferedComponent(Component):
    item_offer: ItemOffer | None = None


class Bundle(BaseModel):
    model_config=ConfigDict(extra='forbid')
    target_kits: int = Field(ge=1,le=1000,strict=True)
    items: list[OfferedComponent] = Field(min_length=1,max_length=12)
    consent: bool = Field(strict=True)
    request_key: str = Field(min_length=8,max_length=100)


def bundle_data(data):
    try:return Bundle.model_validate(data).model_dump(mode='json',exclude_none=True)
    except ValidationError as exc:
        raise HTTPException(422,exc.errors()[0]['msg']) from None


class CombinedPreview(BaseModel):
    additions: list[Component] = Field(default_factory=list,max_length=12)
    target: int | None = Field(default=None,ge=1,le=1000,strict=True)

    @model_validator(mode='after')
    def distinct(self):
        if len({r.supply_id for r in self.additions}) != len(self.additions):
            raise ValueError('Choose each component once.')
        return self


def combined_scenario(state, body):
    view=kit_scenario(state,target=body.target)
    additions={r.supply_id:r.quantity for r in body.additions}
    if set(additions)-{p['supply_id'] for p in view['parts']}:
        raise HTTPException(422,'Choose components from the current kit recipe.')
    for part in view['parts']:
        amount=additions.get(part['supply_id'],0)
        if amount>part['unreceived']:
            raise HTTPException(422,'Preview no more than the unreceived quantity requested for each component.')
        part['preview_available']=part['available']+amount
        part['incoming']=amount
    remaining=max(0,view['target']-view['assembled']-view['reserved'])
    after=min(remaining,min(p['preview_available']//p['per_kit'] for p in view['parts']))
    for part in view['parts']:
        part['shortfall']=max(0,remaining*part['per_kit']-part['preview_available'])
        part['limiting']=remaining>after and part['preview_available']//part['per_kit']==after
    view.update(buildable_after=after,additional_kits=after-view['buildable_now'],material_total_after=view['assembled']+view['reserved']+after)
    return view


def contribution_plan(state, target):
    view=kit_scenario(state,target=target)
    supplies={s['id']:s for s in state['supplies']}
    quantities=supply_quantities(state)
    rows=[]
    for part in view['parts']:
        amount=part['shortfall']
        if not amount:continue
        item=quantities[part['supply_id']]
        rows.append(dict(supply_id=part['supply_id'],title=part['title'],unit=part['unit'],quantity=amount,
            available_to_offer=item['available'],unavailable=max(0,amount-item['available']),
            supply=supplies[part['supply_id']],policy=state.get('supply_policies',{}).get(part['supply_id'])))
    remaining=max(0,view['current_target']-view['assembled']-view['reserved'])
    max_new=min(remaining,min((p['available']+quantities[p['supply_id']]['available'])//p['per_kit'] for p in view['parts']))
    return dict(target=target,current_target=view['current_target'],recipe_version=view['recipe_version'],minimum_target=view['minimum_target'],
        material_total_now=view['material_total_now'],max_offerable_target=view['assembled']+view['reserved']+max_new,
        items=rows,quantities_available=bool(rows) and not any(r['unavailable'] for r in rows),
        explanation='A plan for the shared stock pool, not reserved kits or guaranteed personal impact. Every item needs a host-confirmed receipt; preparation and assembly still need their own reviews. Preview effects from different donors are not additive.')


def request_receipt(state,user_id,data):
    data=bundle_data(data)
    key=data.get('request_key')
    if not isinstance(key,str) or not 8<=len(key)<=100:
        raise HTTPException(422,'Use a valid request key for this contribution plan.')
    digest=hashlib.sha256(json.dumps({k:v for k,v in data.items() if k!='request_key'},sort_keys=True).encode()).hexdigest()
    identifier=user_id+':'+key
    saved=state.get('contribution_requests',{}).get(identifier)
    if saved and saved['digest']!=digest:
        raise HTTPException(409,'Use a new request key for a different contribution plan.')
    return identifier,digest,saved


def validate_plan(state,data):
    data=bundle_data(data)
    target=data.get('target_kits')
    if type(target) is not int or not 1<=target<=1000 or data.get('consent') is not True:
        raise HTTPException(422,'Choose a whole kit target and explicitly agree to offer the listed items.')
    plan=contribution_plan(state,target)
    if not plan['quantities_available']:
        raise HTTPException(409,'Some quantities are already promised or no longer needed. Refresh the plan or choose a smaller target.')
    items=data.get('items')
    if not isinstance(items,list) or not 1<=len(items)<=12 or any(not isinstance(r,dict) or not isinstance(r.get('supply_id'),str) or type(r.get('quantity')) is not int for r in items):
        raise HTTPException(422,'Review the exact component quantities in your contribution plan.')
    expected={r['supply_id']:r['quantity'] for r in plan['items']}
    actual={r['supply_id']:r['quantity'] for r in items}
    if len(actual)!=len(items) or actual!=expected:
        raise HTTPException(409,'These items no longer match the contribution plan. Refresh and review its exact quantities.')
    if any(r.get('item_offer') and r['item_offer'].get('variant')!='requested' for r in items):
        raise HTTPException(422,'Offer substitutes separately so the host can review each alternative.')
    return items


def install(app,current):
    @app.post('/v1/projects/{pid}/kit-scenarios')
    def preview(pid:str,body:CombinedPreview,request:Request):
        with SessionLocal() as db:
            user=current(request,db,optional=True);p=db.get(Project,pid)
            if not viewable(db,p,user):raise HTTPException(404,'Community effort not found.')
            result=combined_scenario(p.state,body)
            result.update(revision=p.revision,preparation=source_evidence(db,p,user.id if user else None))
            return result

    @app.get('/v1/projects/{pid}/contribution-plan')
    def plan(pid:str,request:Request,target:int=Query(ge=1,le=1000)):
        with SessionLocal() as db:
            user=current(request,db,optional=True);p=db.get(Project,pid)
            if not viewable(db,p,user):raise HTTPException(404,'Community effort not found.')
            result=contribution_plan(p.state,target)
            at=datetime.now(timezone.utc);s=p.state
            publication=db.get(ResourcePublication,pid) if resource_map_available(db) else None
            stale=bool(publication and (datetime.fromisoformat(publication.expires_at)<=at or at-datetime.fromisoformat(publication.confirmed_at)>FRESHNESS))
            ended=bool(s.get('ends_at') and datetime.fromisoformat(s['ends_at'])<at)
            reason='Sign in to offer these items.' if not user else 'Hosts cannot offer supplies to their own request.' if user.id==p.owner_id else 'This effort is closed or ended.' if is_closed(s) or ended else 'The host needs to reconfirm this published request.' if stale else ''
            result.update(revision=p.revision,can_offer=not reason and result['quantities_available'],offer_reason=reason)
            return result
