"""Links a public pantry project’s giving lines and volunteer roles without duplicating state."""
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .inventory import supply_quantities


class CampaignInput(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    title:str=Field(min_length=3,max_length=100)
    supply_ids:list[str]=Field(min_length=1,max_length=30)
    role_ids:list[str]=Field(min_length=1,max_length=20)


def configure(state,data):
    try:details=CampaignInput.model_validate(data).model_dump()
    except ValidationError as exc:raise HTTPException(422,exc.errors()[0]['msg']) from None
    if state['category']!='Food & essentials' or state['visibility']!='public' or state.get('demo'):
        raise HTTPException(409,'Use a public Food & essentials project for a pantry campaign.')
    validate_links(details,state)
    old=state.get('pantry_campaign')
    state['pantry_campaign']={**details,'id':old['id'] if old else str(uuid4())}


def validate_links(config,state):
    for name,available in (
        ('supply_ids',{item['id'] for item in state['supplies'] if item['kind']=='donate'}),
        ('role_ids',{item['id'] for item in state['roles']}),
    ):
        values=config[name]
        if len(set(values))!=len(values) or not set(values)<=available:
            raise HTTPException(422,'Choose existing, distinct donation lines and roles for this campaign.')


def project_campaign(state,progress=None):
    config=state.get('pantry_campaign')
    if not config or state['visibility']!='public':return None
    stock=progress if progress is not None else supply_quantities(state)
    supplies=[{'id':sid,'title':stock[sid]['title'],'unit':stock[sid]['unit'],
               'requested':stock[sid]['quantity'],'received':stock[sid]['received'],
               'available':stock[sid]['available']} for sid in config['supply_ids']]
    source_roles={role['id']:role for role in state['roles']}
    roles=[]
    for rid in config['role_ids']:
        role=source_roles[rid]
        signup_states=[row['status'] for row in state['role_signups'] if row['role_id']==rid]
        roles.append({'id':rid,'title':role['title'],'places':role['slots'],
            'confirmed':sum(status in {'confirmed','attended'} for status in signup_states),
            'verified':signup_states.count('attended'),
            'closed':(role.get('delivery') or {}).get('status') in {'canceled','returned','delivered'}})
    return {'id':config['id'],'title':config['title'],'supplies':supplies,'roles':roles}
