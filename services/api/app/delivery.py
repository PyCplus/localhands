"""Organization-approved donation trips stored alongside their canonical supply pledges."""
from datetime import datetime, timedelta, timezone
from contextvars import ContextVar
from hashlib import sha256
import json
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import Field, ValidationError, model_validator
from sqlalchemy import select

from .community_domain import CleanModel, LOCALITIES
from .db import ResourcePublication, RoleInvitation, mission_organization_approved, resource_map_available, sandbox_engine
from .inventory import FRESHNESS, RESERVED_STATUSES, check_offer

CATEGORIES={'School supplies','Books','Hygiene'}
ACTIONS={'propose_delivery','approve_delivery','cancel_delivery','donor_pickup','driver_pickup',
         'driver_dropoff','recipient_receipt','resolve_delivery_return'}
TERMINAL={'delivered','returned','canceled'}
fixture_clock=ContextVar('delivery_fixture_clock',default=None)


class DeliveryProposal(CleanModel):
    pledge_id:str=Field(min_length=1,max_length=50)
    pickup_city:str
    pickup_site:str=Field(min_length=6,max_length=300)
    pickup_start:datetime
    pickup_end:datetime
    dropoff_start:datetime
    dropoff_end:datetime
    planning_minutes:int=Field(ge=5,le=240,strict=True)
    kilograms:int=Field(ge=1,le=250,strict=True)
    liters:int=Field(ge=1,le=1000,strict=True)
    lift_kilograms:int=Field(ge=1,le=40,strict=True)
    public_staffed_pickup:bool
    lawful_packaged_goods:bool

    @model_validator(mode='after')
    def check(self):
        times=(self.pickup_start,self.pickup_end,self.dropoff_start,self.dropoff_end)
        if not all(time.utcoffset() is not None for time in times):
            raise ValueError('Use timezone-aware pickup and delivery windows.')
        if not (self.pickup_start<self.pickup_end and self.dropoff_start<self.dropoff_end
                and self.pickup_end+timedelta(minutes=self.planning_minutes)<=self.dropoff_start):
            raise ValueError('Leave enough time between pickup and drop-off for travel and handling.')
        if not timedelta(minutes=15)<=self.dropoff_end-self.pickup_start<=timedelta(hours=8):
            raise ValueError('Choose a single trip of up to eight hours.')
        if self.pickup_city not in {row['city'] for row in LOCALITIES}:
            raise ValueError('Choose a supported pickup city.')
        if not (self.public_staffed_pickup and self.lawful_packaged_goods) or self.lift_kilograms>self.kilograms:
            raise ValueError('Confirm a staffed public pickup site and safely packaged eligible goods.')
        return self


def fail(message,status=409):
    raise HTTPException(status,message)


def actions_for(state):
    return state.get('delivery_jobs',[])


def job_for_role(state,role_id):
    return next((job for job in actions_for(state) if job['role_id']==role_id),None)


def active_pledge(state,pledge_id):
    return any(job['pledge_id']==pledge_id and job['status'] not in TERMINAL for job in actions_for(state))


def role_window(state,role=None):
    trip=(role or {}).get('delivery')
    return {'starts_at':trip['pickup_start'],'ends_at':trip['dropoff_end'],'transport_window':True} if trip else state


def safe_views(state,owner_id,viewer_id):
    result=[]
    for job in actions_for(state):
        caller='recipient' if viewer_id==owner_id else 'donor' if viewer_id==job['donor_id'] else 'driver' if viewer_id==job.get('driver_id') else None
        if caller is None:
            continue
        view={name:job[name] for name in ('id','role_id','pledge_id','title','category','status','quantity',
            'pickup_city','pickup_start','pickup_end','dropoff_start','dropoff_end','kilograms','liters','lift_kilograms',
            'planning_minutes','events','accepted_quantity')}
        view['caller']=caller
        if job.get('pickup_site') and (caller!='driver' or job['status'] in {'scheduled','in_transit','exception'}):
            view['pickup_site']=job['pickup_site']
        result.append(view)
    return result


def remember_key(state,actor_id,name,data):
    key=data.get('request_id')
    if not isinstance(key,str) or not 8<=len(key)<=80:
        fail('Include a request identifier to safely retry this transport action.',422)
    identity=f'{actor_id}:{key}'
    digest=sha256(json.dumps({'action':name,'data':data},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    known=state.get('delivery_requests',{}).get(identity)
    if known and known!=digest:
        fail('This request identifier was already used for different transport details.')
    return identity,digest,known is not None


def entry(job,stage,actor,instant,**values):
    job['events'].append({'stage':stage,'actor':actor,'at':instant.isoformat(),**values})


def stage_value(job,stage):
    return next((event for event in job['events'] if event['stage']==stage),None)


def refresh_role(state,job):
    role=next((row for row in state['roles'] if row['id']==job['role_id']),None)
    if role:
        role['delivery']['status']=job['status']


def open_role(state,job,city):
    times={field:job[field] for field in ('pickup_start','pickup_end','dropoff_start','dropoff_end')}
    role={'id':job['role_id'],'title':f"Deliver {job['title']}"[:100],'description':'Collect approved boxes from a staffed public pickup site and deliver them to the receiving organization.',
          'slots':1,'minutes':int((datetime.fromisoformat(times['dropoff_end'])-datetime.fromisoformat(times['pickup_start'])).total_seconds()//60),
          'skills':['Transportation'],'delivery':{'id':job['id'],'category':job['category'],'status':'open','pickup_area':city,
          'kilograms':job['kilograms'],'liters':job['liters'],'lift_kilograms':job['lift_kilograms'],**times}}
    state['roles'].append(role)


def verify_open(db,project,state,job,instant):
    if not job or job['status']!='open' or datetime.fromisoformat(job['pickup_start'])<=instant:
        fail('This donation transport trip is no longer open.')
    if state['visibility']!='public' or not host_approved(db,project,state,instant) or not mission_organization_approved(db,job['donor_id']):
        fail('Both organizations and the current donation request must be approved.')


def host_approved(db,project,state,instant):
    if (state['visibility']!='public' or not state['location'].get('venue') or state['demo'] or
        not resource_map_available(db) or not mission_organization_approved(db,project.owner_id,lock=True)):
        return False
    publication=db.get(ResourcePublication,project.id)
    return bool(publication and instant<datetime.fromisoformat(publication.expires_at) and
                instant-datetime.fromisoformat(publication.confirmed_at)<=FRESHNESS)


def assigned(state,job,driver_id,instant):
    job['driver_id']=driver_id
    job['status']='scheduled'
    entry(job,'driver_accepted','driver',instant)
    refresh_role(state,job)


def driver_withdraws(state,job,instant):
    if job['status']=='exception':fail('This trip already has a custody exception awaiting review.')
    if job['status']!='scheduled' or stage_value(job,'donor_pickup') or stage_value(job,'driver_pickup'):
        job['status']='exception'
        entry(job,'driver_needs_help','driver',instant)
        refresh_role(state,job)
        return False
    job['driver_id']=None
    job['status']='open' if instant<datetime.fromisoformat(job['pickup_start']) else 'exception'
    entry(job,'driver_withdrew','driver',instant)
    refresh_role(state,job)
    return True


def apply(db,project,state,user,name,data,instant,receipt,credit,tell):
    if sandbox_engine.get() is not None and fixture_clock.get() is not None:
        instant=fixture_clock.get()
    if name=='propose_delivery':
        try:body=DeliveryProposal.model_validate(data)
        except ValidationError as exc:fail(exc.errors()[0]['msg'],422)
        pledge=next((item for item in state['supply_pledges'] if item['id']==body.pledge_id and item['user_id']==user.id),None)
        if not pledge:fail('Donation pledge not found.',404)
        if not host_approved(db,project,state,instant) or not mission_organization_approved(db,user.id):
            fail('A reviewed donating organization and a current receiving site are required.')
        supply=next(item for item in state['supplies'] if item['id']==pledge['supply_id'])
        if (supply['kind']!='donate' or supply.get('item_category') not in CATEGORIES or pledge['status'] not in RESERVED_STATUSES
            or active_pledge(state,pledge['id'])):
            fail('Choose an open pledge of eligible, boxed supplies that does not already have a trip.')
        if not instant+timedelta(minutes=10)<=body.pickup_start<body.dropoff_end<=instant+timedelta(days=30):
            fail('Choose a trip within the next 30 days and allow time for driver acceptance.')
        if state['ends_at'] and body.dropoff_end>datetime.fromisoformat(state['ends_at']):
            fail('The trip must finish before the receiving event closes.')
        if pledge.get('acceptance_policy'):
            check_offer(pledge['acceptance_policy'],pledge['item_offer'],body.dropoff_end.astimezone(ZoneInfo(state['timezone'])).date())
        if len(actions_for(state))>=40:fail('This request reached its transport limit.')
        job_id=str(uuid4())
        job={**body.model_dump(mode='json',exclude={'public_staffed_pickup','lawful_packaged_goods'}),'id':job_id,
             'role_id':f'delivery-{job_id}','donor_id':user.id,'driver_id':None,'status':'proposed','title':supply['title'],
             'category':supply['item_category'],'quantity':pledge['quantity'],'events':[],'accepted_quantity':0}
        entry(job,'proposed','donor',instant)
        state.setdefault('delivery_jobs',[]).append(job)
        tell(project.owner_id,'A donation transport proposal is ready','Review the pledged goods, pickup site, and proposed schedule.')
        return

    job=next((item for item in actions_for(state) if item['id']==data.get('job_id')),None)
    if not job:fail('Donation transport trip not found.',404)
    caller='recipient' if user.id==project.owner_id else 'donor' if user.id==job['donor_id'] else 'driver' if user.id==job['driver_id'] else None
    expected={'approve_delivery':{'recipient'},'cancel_delivery':{'recipient','donor'},'donor_pickup':{'donor'},'driver_pickup':{'driver'},
              'driver_dropoff':{'driver'},'recipient_receipt':{'recipient'},'resolve_delivery_return':{'recipient'}}
    if caller not in expected[name]:fail('Only the authorized trip participant can confirm this step.',403)
    pledge=next(item for item in state['supply_pledges'] if item['id']==job['pledge_id'])
    if name=='approve_delivery':
        if job['status']!='proposed' or pledge['status'] not in RESERVED_STATUSES or data.get('verified_site_and_goods') is not True:
            fail('Review the pickup site, cargo, and schedule before approving the trip.')
        expiry=db.get(ResourcePublication,project.id) if host_approved(db,project,state,instant) else None
        if (not expiry or not mission_organization_approved(db,job['donor_id']) or
            datetime.fromisoformat(expiry.expires_at)<datetime.fromisoformat(job['dropoff_end']) or
            datetime.fromisoformat(job['pickup_start'])<instant+timedelta(minutes=5)):
            fail('Reconfirm the giving request through the delivery window before approving the trip.')
        job['status']='open'
        city=next(row for row in LOCALITIES if row['city']==job['pickup_city'])
        open_role(state,job,city)
        entry(job,'approved','recipient',instant)
        tell(job['donor_id'],'Your donation trip was approved','The receiving organization will find a driver.')
    elif name=='cancel_delivery':
        if job['status'] not in {'proposed','open','scheduled'} or stage_value(job,'donor_pickup') or stage_value(job,'driver_pickup'):
            fail('Resolve physical custody before canceling this trip.')
        if caller=='donor' and job['status']=='scheduled':fail('Ask the receiving organization to cancel the scheduled trip.')
        job['status']='canceled'
        for invitation in db.scalars(select(RoleInvitation).where(RoleInvitation.project_id==project.id,
            RoleInvitation.role_id==job['role_id'],RoleInvitation.status=='invited')):
            invitation.status='canceled'
        state['role_invite_reservations']=[hold for hold in state.get('role_invite_reservations',[]) if hold['role_id']!=job['role_id']]
        for row in state['role_signups']:
            if row['role_id']==job['role_id'] and row['status']=='confirmed':row['status']='canceled'
        if job.get('driver_id'):tell(job['driver_id'],'Donation trip canceled','The receiving organization canceled the trip before pickup.')
        entry(job,'canceled',caller,instant)
    elif name in {'donor_pickup','driver_pickup'}:
        if job['status']!='scheduled' or stage_value(job,name):fail('This pickup step is already recorded or unavailable.')
        if instant<datetime.fromisoformat(job['pickup_start']):fail('The pickup window has not opened.')
        count=data.get('quantity')
        if type(count) is not int or not 1<=count<=job['quantity']:fail('Report the actual quantity handed over.',422)
        entry(job,name,caller,instant,quantity=count)
        donor,driver=(stage_value(job,stage) for stage in ('donor_pickup','driver_pickup'))
        if donor and driver:
            job['status']='in_transit' if donor['quantity']==driver['quantity'] else 'exception'
    elif name in {'driver_dropoff','recipient_receipt'}:
        if job['status']!='in_transit' or stage_value(job,name):fail('Complete both pickup confirmations first.')
        if instant<datetime.fromisoformat(job['dropoff_start']):fail('The drop-off window has not opened.')
        picked=stage_value(job,'driver_pickup')['quantity']
        count,rejected=data.get('quantity'),data.get('rejected',0)
        if (type(count) is not int or type(rejected) is not int or not 0<=count<=picked or
            (name=='recipient_receipt' and (rejected<0 or rejected+count>picked))):
            fail('Count only the goods confirmed at pickup.',422)
        entry(job,name,caller,instant,quantity=count,rejected=rejected)
        driver,receiver=(stage_value(job,stage) for stage in ('driver_dropoff','recipient_receipt'))
        if driver and receiver:
            if driver['quantity']!=picked or driver['quantity']!=receiver['quantity']+receiver['rejected']:
                job['status']='exception'
            else:
                accepted=receiver['quantity']
                signup=next(row for row in state['role_signups'] if row['role_id']==job['role_id'] and row['status']=='confirmed')
                role=next(row for row in state['roles'] if row['id']==job['role_id'])
                receipt(pledge,accepted,receiver['rejected'])
                if accepted:
                    credit(job['driver_id'],f"delivery:{job['id']}",role['minutes'])
                    signup.update(status='attended',verified_minutes=role['minutes'])
                else:
                    signup['status']='canceled'
                job['accepted_quantity']=accepted
                job['status']='delivered'
                entry(job,'receipt_verified','recipient',instant,quantity=accepted)
                tell(job['driver_id'],'Donation delivery recorded',f'The receiving organization accepted {accepted} units.')
    else:
        if job['status']!='exception' or data.get('custody_resolved') is not True:
            fail('Confirm that custody has been resolved before closing the exception.')
        note=data.get('reason','')
        if not isinstance(note,str) or not 10<=len(note.strip())<=400:fail('Explain the documented return or resolution.',422)
        job['status']='returned'
        pledge['status']='canceled'
        for row in state['role_signups']:
            if row['role_id']==job['role_id'] and row['status']=='confirmed':row['status']='canceled'
        entry(job,'return_confirmed',caller,instant,reason=note.strip())
    refresh_role(state,job)
    if job['status'] in TERMINAL:
        job.pop('pickup_site',None)
    if job['status']=='exception':
        tell(project.owner_id,'Donation transport needs review','Custody could not be verified from the handoff reports.')
