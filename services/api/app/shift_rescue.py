"""Owner-approved short-notice coverage of a confirmed volunteer's released seat."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select

from .community_domain import CleanModel, Preferences
from .db import InboxMessage, RoleInvitation, UserProfile, mission_organization_approved
from .recruitment import pending_invitations, recruitment_input
from .role_offers import expired

RESCUE_SUBJECT='Shift Rescue invitation'


class RescuePolicy(CleanModel):
    enabled:bool
    window_hours:int=Field(default=24,ge=1,le=72)
    response_minutes:int=Field(default=30,ge=5,le=120)


def supported(state):
    return bool(state.get('starts_at') and not (state['demo'] or state.get('help_request') or state.get('microtask'))
                and state['visibility']=='public' and state['location'].get('city') and state['location'].get('venue'))


def start_time(state):
    return datetime.fromisoformat(state['starts_at'])


def accepted_count(state,role_id):
    return sum(row['role_id']==role_id and row['status'] in {'confirmed','attended'} for row in state['role_signups'])


def incidents(state):
    return (state.get('shift_rescue') or {}).get('incidents',[])


def on_withdrawal(state,signup,at):
    rescue=state.get('shift_rescue')
    if not rescue or not rescue['policy']['enabled'] or not supported(state):
        return
    start=start_time(state)
    if not timedelta(minutes=5)<=start-at<=timedelta(hours=rescue['policy']['window_hours']):
        return
    active=next((item for item in incidents(state) if item['role_id']==signup['role_id'] and item['status']=='open'),None)
    baseline=accepted_count(state,signup['role_id'])+1
    if active:
        active['target']=max(active['target'],baseline)
    else:
        # Closed incidents are retained as a bounded recent history for the hosting panel.
        old=[item for item in incidents(state) if item['status']!='open'][-30:]
        active_rows=[item for item in incidents(state) if item['status']=='open']
        rescue['incidents']=[*old,*active_rows,{'id':str(uuid4()),'role_id':signup['role_id'],'target':baseline,
            'status':'open','opened_at':at.isoformat(),'filled_at':None,'offers':[],'search':None}]


def cancel_incident_offers(db,project,state,incident):
    ids={row['id'] for row in state.get('role_invite_reservations',[]) if row.get('rescue_id')==incident['id']}
    if not ids:
        return
    for offer in db.scalars(select(RoleInvitation).where(RoleInvitation.project_id==project.id,
                    RoleInvitation.id.in_(ids),RoleInvitation.status=='invited')):
        offer.status='canceled'
    state['role_invite_reservations']=[row for row in state['role_invite_reservations'] if row['id'] not in ids]


def reconcile(db,project,state,at):
    for incident in incidents(state):
        if incident['status']!='open':
            continue
        if accepted_count(state,incident['role_id'])>=incident['target']:
            incident['status']='filled';incident['filled_at']=at.isoformat()
            cancel_incident_offers(db,project,state,incident)
        elif not state.get('starts_at') or start_time(state)<=at:
            incident['status']='unfilled'


def configure(db,project,state,policy,at):
    if policy.enabled and (not supported(state) or start_time(state)<=at or
                           not mission_organization_approved(db,project.owner_id,lock=True)):
        raise HTTPException(409,'Shift Rescue requires a future public event at an approved organization’s public venue.')
    rescue=state.setdefault('shift_rescue',{'incidents':[]})
    rescue['policy']=policy.model_dump()
    if not policy.enabled:
        for incident in incidents(state):
            if incident['status']=='open':
                incident['status']='stopped'
                cancel_incident_offers(db,project,state,incident)


def active_incident(db,project,state,incident_id,at):
    rescue=state.get('shift_rescue') or {}
    incident=next((row for row in incidents(state) if row['id']==incident_id),None)
    if (not incident or incident['status']!='open' or not rescue.get('policy',{}).get('enabled') or
        not supported(state) or start_time(state)<=at or accepted_count(state,incident['role_id'])>=incident['target'] or
        not mission_organization_approved(db,project.owner_id,lock=True)):
        raise HTTPException(409,'This Shift Rescue incident is closed or no longer eligible.')
    return incident


def usage(db,ids,at):
    day,week=Counter(),Counter()
    if ids:
        rows=db.execute(select(InboxMessage.recipient_id,InboxMessage.created_at).join(
            RoleInvitation,RoleInvitation.id==InboxMessage.id,
        ).where(
            InboxMessage.recipient_id.in_(ids),InboxMessage.subject==RESCUE_SUBJECT,
            InboxMessage.created_at>(at-timedelta(days=7)).isoformat(),
        ))
        for vid,stamp in rows:
            week[vid]+=1
            if datetime.fromisoformat(stamp)>at-timedelta(days=1):day[vid]+=1
    return day,week


def standby_deadline(state,profile,at,day=0,week=0,*,sending=True):
    prefs=profile['short_notice']
    if not profile['matching_opt_in'] or not prefs['enabled'] or state['category'] not in prefs['categories']:
        return None
    if sending:
        if day>=prefs['daily_limit'] or week>=prefs['weekly_limit']:return None
        hour=at.astimezone(ZoneInfo(prefs['timezone'])).hour
        lower,upper=prefs['quiet_start'],prefs['quiet_end']
        if lower is not None and (lower<=hour<upper if lower<upper else hour>=lower or hour<upper):return None
    last_response=start_time(state)-timedelta(minutes=prefs['notice_minutes']+prefs['travel_minutes'])
    maximum=at+timedelta(minutes=state['shift_rescue']['policy']['response_minutes'])
    if last_response<at+timedelta(minutes=5 if sending else 0):return None
    return min(last_response,maximum).astimezone(timezone.utc).isoformat()


def search(db,project,state,incident,revision,at):
    role=next(row for row in state['roles'] if row['id']==incident['role_id'])
    if role.get('credential') or 'First aid' in role['skills']:
        raise HTTPException(409,'This role needs a manual qualification review. Confirm a qualified applicant through People & roles.')
    already_asked={item['user_id'] for item in incident['offers']}
    def prepare(ids):
        days,weeks=usage(db,ids,at)
        def refine(candidate,profile):
            vid=candidate['user_id']
            expiry=standby_deadline(state,profile,at,days[vid],weeks[vid])
            if not expiry or vid in already_asked:
                return None
            return {**candidate,'score':candidate['score']+(20 if state['category'] in profile['interests'] else 0)-10*weeks[vid],
                    'reason':candidate['reason']+' Short-notice opt-in and the volunteer’s travel allowance fit this shift.',
                    'respond_by':expiry,'id':str(uuid4())}
        return refine
    _,edges,_,profiles,truncated=recruitment_input(db,project,state,role_id=incident['role_id'],refine=prepare)
    incident['search']={'revision':revision,'profiles_checked':profiles,'truncated':truncated,'candidates':edges}


def offer_deadline(db,state,user_id,at,*,sending):
    row=db.get(UserProfile,user_id)
    profile=Preferences(**(row.preferences if row else {})).model_dump()
    day,week=usage(db,[user_id],at) if sending else ({user_id:0},{user_id:0})
    deadline=standby_deadline(state,profile,at,day[user_id],week[user_id],sending=sending)
    if not deadline:
        raise HTTPException(409,'The volunteer’s short-notice preferences, available time, or invitation limit has changed.')
    return deadline


def owner_view(db,project,state,now):
    if not supported(state) and not state.get('shift_rescue'):
        return None
    rescue=state.get('shift_rescue',{})
    records=incidents(state)
    ids=[item['id'] for incident in records for item in incident['offers']]
    statuses={row.id:row.status for row in db.scalars(select(RoleInvitation).where(RoleInvitation.id.in_(ids)))} if ids else {}
    result=[]
    for incident in reversed(records):
        status=incident['status']
        if status=='open' and (not state.get('starts_at') or start_time(state)<=now):status='unfilled'
        counts=Counter('expired' if statuses.get(item['id'])=='invited' and expired(item['expires_at'],now)
                       else statuses.get(item['id'],'canceled') for item in incident['offers'])
        result.append({key:incident[key] for key in ('id','role_id','target','opened_at','filled_at','search')}|
            {'status':status,'accepted':accepted_count(state,incident['role_id']),'responses':dict(counts)})
    return {'configured':rescue.get('policy',{'enabled':False,'window_hours':24,'response_minutes':30}),
            'eligible':supported(state) and (start_time(state)>now) and mission_organization_approved(db,project.owner_id),
            'incidents':result}
