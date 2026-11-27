"""School supply kit recipes, component reservations, and verified builds."""
from collections import Counter
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .inventory import supply_quantities

ACTIONS={'set_kit_recipe','reserve_kits','verify_kit_build','release_kit_reservation'}


class Part(BaseModel):
    supply_id:str=Field(min_length=1,max_length=100)
    per_kit:int=Field(ge=1,le=1000,strict=True)


class Recipe(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    title:str=Field(min_length=3,max_length=100)
    target:int=Field(ge=1,le=1000,strict=True)
    parts:list[Part]=Field(min_length=1,max_length=12)
    packing_role_id:str|None=Field(default=None,max_length=100)

    @model_validator(mode='after')
    def distinct_parts(self):
        if len({part.supply_id for part in self.parts})!=len(self.parts):
            raise ValueError('Each component can appear only once in a kit recipe.')
        return self


def fail(message,status=409):
    raise HTTPException(status,message)


def projection(state,progress=None,*,host=False):
    program=state.get('kit_program')
    if not program:
        return None
    recipe=program['recipes'][-1]
    recipes={row['version']:row for row in program['recipes']}
    received=progress if progress is not None else supply_quantities(state)
    held,used=Counter(),Counter()
    reserved=assembled=0
    for row in program['allocations']:
        version=recipes[row['recipe_version']]
        if row['status']=='reserved':
            reserved+=row['quantity']
            for part in version['parts']:held[part['supply_id']]+=part['per_kit']*row['quantity']
        elif row['status']=='verified':
            assembled+=row['assembled']
            for part in version['parts']:used[part['supply_id']]+=part['per_kit']*row['assembled']
    parts=[]
    target_remaining=max(0,recipe['target']-assembled-reserved)
    for part in recipe['parts']:
        sid=part['supply_id'];item=received[sid]
        available=max(0,item['received']-used[sid]-held[sid])
        parts.append({**part,'title':item['title'],'unit':item['unit'],'received':item['received'],
                      'available':available,'allocated':held[sid],'used':used[sid],
                      'kit_capacity':available//part['per_kit'],
                      'still_needed':max(0,target_remaining*part['per_kit']-available),
                      'can_pledge':item['available']>0})
    buildable=min(part['kit_capacity'] for part in parts)
    bottlenecks=[part['supply_id'] for part in parts if part['kit_capacity']==buildable] if buildable<target_remaining else []
    for part in parts:part['bottleneck']=part['supply_id'] in bottlenecks
    view={'title':recipe['title'],'target':recipe['target'],'version':recipe['version'],'packing_role_id':recipe['packing_role_id'],
          'reserved':reserved,'assembled':assembled,'materials_buildable':buildable,
          'can_reserve':min(buildable,target_remaining),'parts':parts,'bottlenecks':bottlenecks}
    if host:
        view['allocations']=list(reversed(program['allocations']))
        view['versions']=[{'version':row['version'],'title':row['title'],'at':row['at']} for row in reversed(program['recipes'])]
    return view


def validate_edit(state,new):
    program=state.get('kit_program')
    if not program:return
    active_versions={row['recipe_version'] for row in program['allocations'] if row['status'] in {'reserved','verified'}}
    active_versions.add(program['recipes'][-1]['version'])
    parts={part['supply_id'] for recipe in program['recipes'] if recipe['version'] in active_versions for part in recipe['parts']}
    old={item['id']:item for item in state['supplies']}
    current={item['id']:item for item in new['supplies']}
    for sid in parts:
        updated=current.get(sid)
        if not updated or any(old[sid].get(field)!=updated.get(field) for field in ('kind','title','unit','item_category')):
            fail('Keep the name, unit, and category of components used by this kit drive.')
    packing_id=program['recipes'][-1]['packing_role_id']
    if packing_id and not any(role['id']==packing_id for role in new['roles']):
        fail('Change the kit’s packing role before removing the linked role.')


def apply(state,action,data,instant):
    program=state.get('kit_program')
    if action=='set_kit_recipe':
        try:recipe=Recipe.model_validate(data).model_dump()
        except ValidationError as exc:fail(exc.errors()[0]['msg'],422)
        if state.get('microtask') or state.get('help_request') or state['demo']:
            fail('Create a regular community opportunity for the kit drive.',422)
        items={item['id']:item for item in state['supplies'] if item['kind']=='donate' and item.get('item_category')=='School supplies'}
        if any(part['supply_id'] not in items for part in recipe['parts']):
            fail('Choose existing school supply donations for every kit component.',422)
        if recipe['packing_role_id'] and not any(role['id']==recipe['packing_role_id'] and not role.get('delivery') for role in state['roles']):
            fail('Choose an existing packing role.',422)
        current=projection(state) if program else None
        if current:
            previous=program['recipes'][-1]
            if all(previous[key]==value for key,value in recipe.items()):return
            if current['reserved']:fail('Resolve current component reservations before changing the recipe.')
            if recipe['target']<current['assembled']:fail('The target cannot be below the number of verified kits.')
        else:
            program=state.setdefault('kit_program',{'recipes':[],'allocations':[]})
        program['recipes'].append({**recipe,'version':len(program['recipes'])+1,'at':instant.isoformat()})
        return
    if not program:fail('Set a school kit recipe before reserving materials.',404)
    if action=='reserve_kits':
        current=projection(state)
        count=data.get('quantity')
        if type(count) is not int or count<1:fail('Reserve materials for a positive whole number of kits.',422)
        if count>current['can_reserve']:fail('Verified stock or the remaining kit target is too small for this reservation.')
        program['allocations'].append({'id':str(uuid4()),'recipe_version':current['version'],'status':'reserved',
                                      'quantity':count,'at':instant.isoformat()})
        return
    allocation=next((row for row in program['allocations'] if row['id']==data.get('allocation_id')),None)
    if not allocation:fail('Kit reservation not found.',404)
    if allocation['status']!='reserved':fail('This kit reservation has already been resolved.')
    if action=='release_kit_reservation':
        allocation.update(status='released',closed_at=instant.isoformat())
        return
    count=data.get('assembled')
    if type(count) is not int or not 1<=count<=allocation['quantity'] or data.get('checked_complete') is not True:
        fail('Confirm the number of complete kits checked against the recipe.',422)
    allocation.update(status='verified',assembled=count,closed_at=instant.isoformat())
