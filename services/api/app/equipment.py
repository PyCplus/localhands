"""Reviewed organization equipment inventory and revisioned lending reservations."""
import copy
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update

from .community_domain import Location, supply_quantities
from .campaign_status import is_closed
from .db import InboxMessage, Membership, Project, ResourceOrganization, SessionLocal, mission_organization_approved

ACTIVE={'approved','checked_out','return_pending','disputed'}


class AssetInput(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    title:str=Field(min_length=3,max_length=100)
    description:str=Field(min_length=20,max_length=1000)
    quantity:int=Field(ge=1,le=100,strict=True)
    location:Location
    terms:str=Field(min_length=10,max_length=1000)

    @model_validator(mode='after')
    def public_site(self):
        if not self.location.city or not self.location.venue:
            raise ValueError('Choose a city and an approved public pickup venue.')
        return self


class ReservationInput(BaseModel):
    target_project:UUID
    supply_id:str=Field(min_length=1,max_length=100)
    starts_at:datetime
    ends_at:datetime
    quantity:int=Field(ge=1,le=100,strict=True)
    terms_accepted:bool
    revision:int=Field(ge=0)

    @model_validator(mode='after')
    def valid(self):
        if self.starts_at.utcoffset() is None or self.ends_at.utcoffset() is None:
            raise ValueError('Use timezone-aware lending windows.')
        if not self.starts_at<self.ends_at:
            raise ValueError('Return must be after checkout.')
        if not self.terms_accepted:
            raise ValueError('Review and accept the organization’s lending terms.')
        return self


class AssetAction(BaseModel):
    revision:int=Field(ge=0)
    action:str
    reservation_id:UUID|None=None
    condition:str=Field(default='',max_length=500)
    acknowledged:bool=False


def intersects(a,b):
    return datetime.fromisoformat(a['starts_at'])<datetime.fromisoformat(b['ends_at']) and datetime.fromisoformat(b['starts_at'])<datetime.fromisoformat(a['ends_at'])


def reserved_at(reservation,window):
    if reservation['status'] not in ACTIVE:return False
    if reservation['status'] in {'checked_out','return_pending','disputed'}:
        return datetime.fromisoformat(reservation['starts_at'])<datetime.fromisoformat(window['ends_at'])
    return intersects(reservation,window)


def fits(asset,window,*,ignore=None):
    others=[row for row in asset['reservations'] if row['id']!=ignore and reserved_at(row,window)]
    # Sweep interval boundaries, so non-overlapping reservations are not summed together.
    first=datetime.fromisoformat(window['starts_at']);last=datetime.fromisoformat(window['ends_at'])
    boundaries=[]
    for row in others:
        begin=max(first,datetime.fromisoformat(row['starts_at']))
        end=last if row['status'] in {'checked_out','return_pending','disputed'} else min(last,datetime.fromisoformat(row['ends_at']))
        if begin<end:boundaries.extend([(begin,row['quantity']),(end,-row['quantity'])])
    used=peak=0
    for _,change in sorted(boundaries,key=lambda item:(item[0],item[1])):
        used+=change;peak=max(peak,used)
    return peak+window['quantity']<=asset['quantity']


def asset_view(project,organization,actor_id=None,*,full=False):
    state=project.state['equipment_asset']
    result={key:state[key] for key in ('title','description','quantity','location','terms','listed')}
    result.update(id=project.id,revision=project.revision,organization=organization.name,
                  is_owner=actor_id==project.owner_id,
                  calendar=[{key:row[key] for key in ('starts_at','ends_at','quantity')} for row in state['reservations'] if row['status'] in ACTIVE])
    if full and actor_id:
        result['reservations']=[row for row in state['reservations'] if project.owner_id==actor_id or row['borrower_id']==actor_id]
    return result


def install(app,current,persist,event,rate):
    def approved(db,user_id):
        if not mission_organization_approved(db,user_id):
            raise HTTPException(409,'A reviewed organization is required for equipment lending.')
        return db.get(ResourceOrganization,user_id)

    def asset(db,asset_id,actor,*,lock=False):
        project=db.get(Project,str(asset_id),with_for_update=lock)
        value=project.state.get('equipment_asset') if project else None
        if not value:raise HTTPException(404,'Equipment listing not found.')
        own=actor and project.owner_id==actor.id
        participant=actor and any(row['borrower_id']==actor.id for row in value['reservations'])
        if not (own or participant or value['listed'] and mission_organization_approved(db,project.owner_id)):
            raise HTTPException(404,'Equipment listing not found.')
        return project

    def tell(db,p,actor,recipient,message):
        if actor.id==recipient:return
        db.add(InboxMessage(id=str(uuid4()),sender_id=actor.id,recipient_id=recipient,project_id=p.id,
                            subject='Equipment loan update',body=message,created_at=datetime.now(timezone.utc).isoformat()))

    @app.get('/v1/equipment')
    def list_assets(request:Request,locality:str=Query('',max_length=100)):
        with SessionLocal() as db:
            user=current(request,db,optional=True)
            projects=db.scalars(select(Project).where(Project.state['equipment_asset']['title'].as_string().is_not(None))
                               .order_by(Project.id).limit(200)).all()
            result=[]
            for p in projects:
                value=p.state['equipment_asset'];own=user and user.id==p.owner_id
                organization=db.get(ResourceOrganization,p.owner_id)
                participant=bool(user and any(row['borrower_id']==user.id for row in value['reservations']))
                if not organization or not (own or participant or value['listed'] and organization.verified_at):continue
                if locality and locality.casefold() not in ' '.join(value['location'].get(k,'') for k in ('city','region','country')).casefold():continue
                result.append(asset_view(p,organization,user.id if user else None))
            return {'items':result,'can_list':bool(user and mission_organization_approved(db,user.id))}

    @app.post('/v1/equipment')
    def create_asset(body:AssetInput,request:Request):
        # The asset is a private canonical project. Its neutral inventory projection has its own permissions.
        from .community import CommunityCreate,initial_community_state,preferences
        with SessionLocal() as db:
            user=current(request,db);rate(('list-equipment',user.id),20,3600);org=approved(db,user.id)
            state=initial_community_state(CommunityCreate(title=body.title,goal=body.description,
                visibility='private',location=body.location),user,preferences(db,user.id))
            state['equipment_asset']={**body.model_dump(mode='json'),'listed':True,'reservations':[]}
            event(state,user,'listed organization equipment for lending')
            project=Project(id=str(uuid4()),owner_id=user.id,join_code=uuid4().hex[:14],revision=0,state=state)
            db.add(project);db.flush();db.add(Membership(project_id=project.id,user_id=user.id));db.commit()
            return asset_view(project,org,user.id,full=True)

    @app.get('/v1/equipment/{asset_id}')
    def get_asset(asset_id:UUID,request:Request):
        with SessionLocal() as db:
            user=current(request,db,optional=True)
            project=asset(db,asset_id,user)
            return asset_view(project,db.get(ResourceOrganization,project.owner_id),user.id if user else None,full=True)

    @app.get('/v1/equipment/{asset_id}/requests')
    def borrowing_needs(asset_id:UUID,request:Request):
        with SessionLocal() as db:
            user=current(request,db);project=asset(db,asset_id,user)
            options=[]
            if user.id!=project.owner_id and mission_organization_approved(db,user.id):
                for p in db.scalars(select(Project).where(Project.owner_id==user.id)):
                    stock=supply_quantities(p.state)
                    for line in p.state.get('supplies',[]):
                        if line['kind']=='lend' and stock[line['id']]['available']>0:
                            options.append({'project_id':p.id,'project_title':p.state['title'],'supply_id':line['id'],
                                            'title':line['title'],'available':stock[line['id']]['available']})
            return {'items':options}

    @app.post('/v1/equipment/{asset_id}/reservations')
    def request_loan(asset_id:UUID,body:ReservationInput,request:Request):
        with SessionLocal() as db:
            user=current(request,db);approved(db,user.id)
            rate(('borrow-equipment',user.id),20,3600)
            p=asset(db,asset_id,user,lock=True)
            if p.owner_id==user.id:raise HTTPException(403,'Request equipment from another organization.')
            if not p.state['equipment_asset']['listed']:raise HTTPException(409,'This equipment is currently hidden from new requests.')
            approved(db,p.owner_id)
            if p.revision!=body.revision:raise HTTPException(409,'This equipment listing changed. Refresh before requesting.')
            if body.ends_at<=datetime.now(timezone.utc):raise HTTPException(422,'Choose a future lending window.')
            target=db.get(Project,str(body.target_project))
            line=next((row for row in target.state.get('supplies',[]) if row['id']==body.supply_id and row['kind']=='lend'),None) if target else None
            if not target or target.owner_id!=user.id or not line:raise HTTPException(404,'Borrowing request not found.')
            if is_closed(target.state):raise HTTPException(409,'Reopen this effort from Mission Control before requesting another loan.')
            value=copy.deepcopy(p.state);inventory=value['equipment_asset']
            window={'starts_at':body.starts_at.astimezone(timezone.utc).isoformat(),'ends_at':body.ends_at.astimezone(timezone.utc).isoformat(),
                    'quantity':body.quantity}
            if body.quantity>inventory['quantity'] or body.quantity>supply_quantities(target.state)[body.supply_id]['available']:
                raise HTTPException(409,'The requested quantity exceeds the equipment or borrowing need.')
            if not fits(inventory,window):raise HTTPException(409,'Equipment is reserved or awaiting return for this window.')
            inventory['reservations'].append({**window,'id':str(uuid4()),'borrower_id':user.id,
                'borrower_name':db.get(ResourceOrganization,user.id).name,'target_project':target.id,'supply_id':body.supply_id,
                'status':'requested','terms':inventory['terms'],'history':[{'stage':'requested','at':datetime.now(timezone.utc).isoformat()}]})
            tell(db,p,user,p.owner_id,'An organization requested equipment. Review the loan in the Equipment library.')
            event(value,user,'requested an equipment loan');persist(db,p,value,body.revision)
            return asset_view(p,db.get(ResourceOrganization,p.owner_id),user.id,full=True)

    @app.post('/v1/equipment/{asset_id}/actions')
    def mutate_asset(asset_id:UUID,body:AssetAction,request:Request):
        with SessionLocal() as db:
            user=current(request,db);p=asset(db,asset_id,user,lock=True)
            rate(('equipment-action',user.id),40)
            if p.revision!=body.revision:raise HTTPException(409,'This equipment listing changed. Refresh and try again.')
            value=copy.deepcopy(p.state);inventory=value['equipment_asset'];owner=user.id==p.owner_id
            if body.action in {'hide','list'}:
                if not owner:raise HTTPException(403,'Only the equipment owner can change its listing.')
                if body.action=='list':approved(db,user.id)
                inventory['listed']=body.action=='list'
            else:
                row=next((row for row in inventory['reservations'] if row['id']==str(body.reservation_id)),None)
                if not row or not(owner or row['borrower_id']==user.id):raise HTTPException(404,'Loan reservation not found.')
                now=datetime.now(timezone.utc);stamp=now.isoformat()
                if body.action=='approve':
                    if not owner:raise HTTPException(403,'Only the lender can approve equipment.')
                    approved(db,user.id);approved(db,row['borrower_id'])
                    if row['status']!='requested' or datetime.fromisoformat(row['ends_at'])<=now or not fits(inventory,row,ignore=row['id']):
                        raise HTTPException(409,'This equipment is unavailable for the requested window.')
                    target=db.get(Project,row['target_project'],with_for_update=True)
                    target_state=copy.deepcopy(target.state)
                    line=next((s for s in target_state['supplies'] if s['id']==row['supply_id'] and s['kind']=='lend'),None)
                    if not line or row['quantity']>supply_quantities(target_state)[line['id']]['available']:
                        raise HTTPException(409,'The borrowing request changed or is already covered.')
                    pledge_id=str(uuid4())
                    target_state['supply_pledges'].append({'id':pledge_id,'user_id':p.owner_id,'name':user.name,'supply_id':line['id'],
                        'quantity':row['quantity'],'status':'approved','created_at':stamp,'asset_id':p.id,'asset_reservation':row['id']})
                    changed=db.execute(update(Project).where(Project.id==target.id,Project.revision==target.revision).values(
                        state=target_state,revision=target.revision+1))
                    if not changed.rowcount:raise HTTPException(409,'The borrowing request changed. Refresh before approving.')
                    if not db.get(Membership,(target.id,p.owner_id)):
                        db.add(Membership(project_id=target.id,user_id=p.owner_id))
                    if not any(member['id']==p.owner_id for member in target_state['members']):
                        # Persist both representations together, preserving the regular app's participant controls.
                        if len(target_state['members'])>=20:raise HTTPException(409,'The borrowing event has reached its membership limit.')
                        target_state['members'].append({'id':p.owner_id,'name':user.name,'role':'Equipment lender','skills':[],
                            'capacity':0,'available':True,'opted_in':True,'color':0})
                        db.execute(update(Project).where(Project.id==target.id,Project.revision==target.revision+1).values(state=target_state))
                    row.update(status='approved',pledge_id=pledge_id)
                elif body.action=='cancel':
                    if row['status']!='requested':raise HTTPException(409,'An approved loan must be released by the lender.')
                    row['status']='canceled'
                elif body.action=='release':
                    if not owner or row['status']!='approved':raise HTTPException(409,'Only the lender can release an approved loan before checkout.')
                    row['status']='canceled'
                    update_pledge(db,row,'canceled')
                elif body.action in {'borrower_checkout','checkout','borrower_return','confirm_return','dispute'}:
                    if not body.acknowledged or len(body.condition.strip())<5:
                        raise HTTPException(422,'Confirm the condition and describe the equipment.')
                    if body.action=='borrower_checkout':
                        if owner or row['status']!='approved' or not datetime.fromisoformat(row['starts_at'])<=now<datetime.fromisoformat(row['ends_at']):raise HTTPException(409,'Checkout is not ready.')
                        row['checkout_ack']=body.condition
                    elif body.action=='checkout':
                        if not owner or row['status']!='approved' or not row.get('checkout_ack') or not datetime.fromisoformat(row['starts_at'])<=now<datetime.fromisoformat(row['ends_at']):raise HTTPException(409,'Wait for the borrower’s checkout acknowledgment.')
                        row['status']='checked_out';update_pledge(db,row,'fulfilled')
                    elif body.action=='borrower_return':
                        if owner or row['status'] not in {'checked_out','disputed'}:raise HTTPException(409,'This loan cannot be marked returned.')
                        row['status']='return_pending'
                    elif body.action=='confirm_return':
                        if not owner or row['status']!='return_pending':raise HTTPException(409,'Wait for the borrower to report the return.')
                        row['status']='returned';update_pledge(db,row,'returned')
                    else:
                        if row['status'] not in {'checked_out','return_pending'}:raise HTTPException(409,'Open a condition review after checkout.')
                        row['status']='disputed'
                else:raise HTTPException(422,'Unknown equipment action.')
                row['history'].append({'stage':body.action,'at':stamp,**({'condition':body.condition} if body.condition else {})})
                recipient=row['borrower_id'] if owner else p.owner_id
                tell(db,p,user,recipient,'The equipment loan changed. Review its status and condition notes in the Equipment library.')
            event(value,user,'updated an equipment loan');persist(db,p,value,body.revision)
            return asset_view(p,db.get(ResourceOrganization,p.owner_id),user.id,full=True)

    return create_asset,request_loan,mutate_asset


def update_pledge(db,reservation,status):
    target=db.get(Project,reservation['target_project'],with_for_update=True)
    state=copy.deepcopy(target.state)
    pledge=next((row for row in state['supply_pledges'] if row['id']==reservation.get('pledge_id')),None)
    if not pledge:raise HTTPException(409,'The linked equipment request needs review.')
    if status=='returned':pledge['returned_at']=datetime.now(timezone.utc).isoformat()
    else:pledge['status']=status
    changed=db.execute(update(Project).where(Project.id==target.id,Project.revision==target.revision).values(state=state,revision=target.revision+1))
    if not changed.rowcount:raise HTTPException(409,'The linked request changed. Refresh and try again.')
