"""Policy-bound pledges and the shared inventory projection for every giving surface."""
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator, ValidationError


FRESHNESS=timedelta(days=7)
RESERVED_STATUSES={'pledged','approved'}
ACTIVE_STATUSES=RESERVED_STATUSES|{'review_pending'}


class AcceptancePolicy(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    new_only:bool=False
    unopened:bool=False
    original_packaging:bool=False
    minimum_days:int|None=Field(default=None,ge=0,le=730,strict=True)
    collection_hours:str=Field(min_length=5,max_length=240)
    substitutions:list[Annotated[str,Field(min_length=2,max_length=100)]]=Field(default_factory=list,max_length=8)

    @model_validator(mode='after')
    def distinct_substitutions(self):
        if len({item.casefold() for item in self.substitutions})!=len(self.substitutions):
            raise ValueError('Each substitute must be listed once.')
        return self


class ItemOffer(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    version:int=Field(ge=1,strict=True)
    variant:Literal['requested','substitution','other']
    offered_item:str=Field(default='',max_length=100)
    condition:Literal['new','used']
    clean:bool
    unopened:bool=False
    original_packaging:bool=False
    expires_on:date|None=None


def policy_for(state,supply_id):
    return state.get('supply_policies',{}).get(supply_id)


def set_policy(state,supply,source,instant):
    if supply['kind']!='donate':
        raise HTTPException(422,'Use donation acceptance rules for goods being donated.')
    try:
        data=AcceptancePolicy.model_validate(source).model_dump()
    except ValidationError as exc:
        raise HTTPException(422,exc.errors()[0]['msg']) from None
    previous=policy_for(state,supply['id'])
    if previous and all(previous[key]==value for key,value in data.items()):
        return previous
    history=state.setdefault('supply_policy_history',{}).setdefault(supply['id'],[])
    last_version=max(previous['version'] if previous else 0,history[-1]['version'] if history else 0)
    saved={**data,'version':last_version+1,'authored_at':instant.isoformat()}
    history.append(saved)
    state.setdefault('supply_policies',{})[supply['id']]=saved
    return saved


def check_offer(policy,offered,today):
    try:
        offer=ItemOffer.model_validate(offered)
    except ValidationError:
        raise HTTPException(422,'Complete the item checklist for this donation.') from None
    if offer.version!=policy['version']:
        raise HTTPException(409,'The organization updated the item rules. Review the current checklist and try again.')
    if not offer.clean:
        raise HTTPException(422,'The organization can accept only clean, uncontaminated items.')
    if policy['unopened'] and not offer.unopened:
        raise HTTPException(422,'The organization requires these items to be unopened.')
    if policy['original_packaging'] and not offer.original_packaging:
        raise HTTPException(422,'The organization requires original packaging.')
    minimum=policy['minimum_days']
    if minimum is not None and (not offer.expires_on or offer.expires_on<today+timedelta(days=minimum)):
        raise HTTPException(422,f'Choose items dated at least {minimum} days from today.')
    if offer.expires_on and offer.expires_on<today:
        raise HTTPException(422,'The organization cannot accept items past their date.')
    if policy['new_only'] and offer.condition!='new':
        raise HTTPException(422,'The organization requires new, unused items.')
    if offer.variant=='substitution' and offer.offered_item not in policy['substitutions']:
        raise HTTPException(422,'Select a listed alternative or ask the organization about another item.')
    if offer.variant=='other' and len(offer.offered_item)<3:
        raise HTTPException(422,'Describe the alternative so the organization can review it.')
    if offer.variant=='requested' and offer.offered_item:
        raise HTTPException(422,'Select the alternative approval option for a different item.')
    return offer.model_dump(mode='json')


def supply_quantities(state):
    items={s['id']:{**s,'item_category':s.get('item_category','Other'),'pledged':0,'awaiting_review':0,
        'unreviewed_pledged':0,'approved':0,'in_transit':0,'custody_exception':0,'received':0,'rejected':0}
        for s in state['supplies']}
    trips={job['pledge_id']:job for job in state.get('delivery_jobs',[])
           if job['status'] in {'open','scheduled','in_transit','exception'}}
    for pledge in state['supply_pledges']:
        item=items.get(pledge['supply_id'])
        if not item:
            continue
        amount=pledge['quantity']
        status=pledge['status']
        item['rejected']+=pledge.get('rejected_quantity',0)
        if status=='fulfilled':
            item['received']+=amount
        elif status=='review_pending':
            item['awaiting_review']+=amount
        elif status in RESERVED_STATUSES:
            item['pledged']+=amount  # Compatibility total. The four buckets below are disjoint.
            trip=trips.get(pledge['id'])
            if trip and trip['status']=='exception':
                item['custody_exception']+=amount
            elif trip and trip['status']=='in_transit':
                aboard=next(event['quantity'] for event in trip['events'] if event['stage']=='driver_pickup')
                item['in_transit']+=aboard
                item['approved']+=amount-aboard
            elif trip or status=='approved':
                item['approved']+=amount
            else:
                item['unreviewed_pledged']+=amount
    for item in items.values():
        if policy:=policy_for(state,item['id']):
            item['acceptance']=policy
        item['unfulfilled']=max(0,item['quantity']-item['received'])
        item['available']=max(0,item['unfulfilled']-item['pledged'])
    return items
