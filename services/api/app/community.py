import copy, hashlib, uuid, re, secrets
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException, Request, Query
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .db import SessionLocal, User, Project, Membership, UserProfile, InboxMessage, Contribution, RoleInvitation, BadgeAward, PriorityProject, ResourceOrganization, ResourcePublication, resource_map_available, mission_organization_approved, public_opportunity
from .community_domain import Preferences, CommunityDetails, LOCALITIES, normalize, summary, distance_km, badges, has_published_area, opportunity_ended, is_internal_container, evaluate_practical_fit, clone_role_config, generate_private_code
from .domain import role_minutes, ACTIVE
from .recruitment import build_recruitment, contexts, expire_invitations, pending_invitations, recovery, role_window, save_search_profile, verify_candidate
from .recruitment_engine import overlaps, role_signature
from .role_offers import expired, invitation_deadlines, response_deadline
from .skill_evidence import capture_skill_review, requirements, reviewed_skills, valid_evidence
from .mission_batch import check_batch_capacity, saved_proposal
from . import delivery, inventory, kits, pantry_campaign, shift_rescue, org_qualifications
from .recurrence_waitlist import active_waitlist_holds, on_role_vacancy
from .recognition import MIN_VERIFIED_MINUTES, activity_breakdown, community_points, totals, rankings, record_contribution
from .priorities import link_priority
from .settings import account_settings
from .event_reminders import REMINDER_WINDOW, reminder_key, reminder_recipients, upcoming_start
from .service_records import verify_time, csv_response, host_view as service_host_view, service_date as record_service_date, stamp as service_stamp
from .campaign_status import is_closed
from . import contribution_plans

def fail(text,code=422):raise HTTPException(code,text)
def now():return datetime.now(timezone.utc).isoformat()
def uid():return str(uuid.uuid4())
def preferences(db,user_id):
    row=db.get(UserProfile,user_id)
    return Preferences(**(row.preferences if row else {})).model_dump()


class Action(BaseModel):
    revision:int=Field(ge=0)
    action:str
    data:dict=Field(default_factory=dict)
class RoleQuestion(BaseModel):
    role_id:str|None=Field(default=None,max_length=100)
    question:str=Field(min_length=10,max_length=600)

class CommunityCreate(CommunityDetails):
    demo:bool=False
    help_request:bool=False
    meeting_instructions:str=Field(default='',max_length=500)
    priority_id:str|None=None
    priority_revision:int|None=Field(default=None,ge=0)
    request_key:str|None=Field(default=None,min_length=8,max_length=100)


def initial_community_state(body,user,profile):
    details=body.model_dump(mode='json',exclude={'demo','help_request','meeting_instructions','priority_id','priority_revision','request_key'})
    if body.demo:details['visibility']='private'
    return normalize({'title':body.title,'goal':body.goal,'demo':body.demo,'plan_status':'draft','plan_source':'manual',
        'plan_version':1,'tasks':[],'members':[{'id':user.id,'name':user.name,'role':'Host','skills':profile['skills'],
        'capacity':480,'available':True,'opted_in':True,'color':0}],'assignments':[],'declines':[],'match':None,
        'activity':[],'created_at':now(),'plan_history':[],**details})

def install(app,current,get_project,persist,event,output,organizer,rate):
    from . import event_staff
    def access(db,pid,user,responding_to=None):
        p=db.get(Project,pid)
        if not p:
            fail('Community opportunity not found.',404)
        if not public_opportunity(db,p):
            member=bool(user and db.get(Membership,(pid,user.id)))
            invited=bool(user and any(item.user_id==user.id for item in pending_invitations(db,p)))
            if not invited and user and isinstance(responding_to,str):
                addressed=db.get(RoleInvitation,responding_to)
                invited=bool(addressed and addressed.project_id==pid and addressed.user_id==user.id)
            if not member and not invited and not (user and event_staff.can(db,p,user.id,'roster')):
                fail('Community opportunity not found.',404)
        return p
    def participate(db,p,s,user):
        if db.get(Membership,(p.id,user.id)):
            if not any(member['id']==user.id for member in s['members']):
                fail('This opportunity changed. Refresh and try again.',409)
            return
        if len(s['members'])>=20:fail('This version supports up to 20 members per opportunity.')
        pref=preferences(db,user.id)
        db.add(Membership(project_id=p.id,user_id=user.id))
        s['members'].append({'id':user.id,'name':user.name,'role':'Volunteer','skills':pref['skills'],'capacity':pref['matching_capacity_minutes'],'available':True,'opted_in':True,'color':len(s['members'])%7})
    def tell_volunteer(db,p,user,recipient,subject,body):
        if p.state['demo'] or recipient==user.id:return
        db.add(InboxMessage(id=uid(),recipient_id=recipient,sender_id=user.id,project_id=p.id,
                            subject=subject,body=body,created_at=now()))
    def credit(db,p,user,recipient,key,minutes=0,points=0,attendance=0):
        if p.state['demo']:return
        if recipient==p.owner_id:fail('Hosts cannot award themselves contribution credit.',403)
        if db.scalar(select(Contribution).where(Contribution.source_key==key)):fail('This contribution has already been confirmed.',409)
        try:
            record_contribution(db,Contribution(id=uid(),source_key=key,user_id=recipient,project_id=p.id,recorded_by=user.id,minutes=minutes,points=points,attendance=attendance,created_at=now()))
        except IntegrityError:
            db.rollback()
            fail('This contribution was already recorded.',409)
    def receive_supply(db,p,s,user,pledge,received,rejected=0,rejection_reason='',at=None):
        if received and pledge.get('acceptance_policy'):
            today=(at or datetime.now(timezone.utc)).astimezone(ZoneInfo(s['timezone'])).date()
            inventory.check_offer(pledge['acceptance_policy'],pledge['item_offer'],today)
        prior=sum(x.points for x in db.scalars(select(Contribution).where(Contribution.project_id==p.id,Contribution.user_id==pledge['user_id'])))
        points=max(0,min(100-prior,5*received))
        if received:credit(db,p,user,pledge['user_id'],'supply:'+pledge['id'],points=points)
        pledge.update(status='fulfilled' if received else 'declined',pledged_quantity=pledge['quantity'],
                      quantity=received,received_at=now(),rejected_quantity=rejected)
        if rejection_reason:pledge['rejection_reason']=rejection_reason
        tell_volunteer(db,p,user,pledge['user_id'],'Your supplies were received' if received else 'Your supply receipt was recorded',
                       f"The host recorded {received} accepted and {rejected} rejected units for {s['title']}."
                       + (f' Reason: {rejection_reason}' if rejection_reason else ''))

    def offer_supply(db,p,s,user,d):
        instant=datetime.now(timezone.utc)
        if s['ends_at'] and datetime.fromisoformat(s['ends_at'])<datetime.now(timezone.utc):fail('This event has already ended.',409)
        if p.owner_id==user.id and not s['demo']:fail('Hosts cannot pledge to their own request.',403)
        supply=next((r for r in s['supplies'] if r['id']==d.get('supply_id')),None)
        if not supply:fail('Supply request not found.',404)
        quantity=d.get('quantity')
        if type(quantity) is not int or quantity<1:fail('Pledge a whole quantity of at least one.')
        if quantity>supply['quantity']:fail('That exceeds the remaining supply request.',409)
        policy=inventory.policy_for(s,supply['id'])
        status='pledged'; check={}
        if policy:
            if not mission_organization_approved(db,p.owner_id,lock=True):fail('This organization must reconfirm its review.',409)
            offer=inventory.check_offer(policy,d.get('item_offer'),instant.astimezone(ZoneInfo(s['timezone'])).date())
            if offer['variant']!='requested':
                status='review_pending'
                if any(x['user_id']==user.id and x['supply_id']==supply['id'] and x['status']==status for x in s['supply_pledges']):
                    fail('An item offer is already awaiting review.',409)
            check={'acceptance_policy':policy,'item_offer':offer}
        if status=='pledged' and quantity>inventory.supply_quantities(s)[supply['id']]['available']:
            fail('That exceeds the remaining supply request.',409)
        participate(db,p,s,user)
        s['supply_pledges'].append({'id':uid(),'user_id':user.id,'name':user.name,'supply_id':supply['id'],'quantity':quantity,'status':status,'created_at':now(),**check})
        event(s,user,f"offered {quantity} {supply['unit']} of {supply['title']}")
        return s['supply_pledges'][-1]

    def check_capacity(s,member_id,extra):
        member=next(m for m in s['members'] if m['id']==member_id)
        if not member['available'] or not member['opted_in']:fail('This volunteer is unavailable. Ask them to update their availability before confirming a role.',409)
        tasks=sum(t['minutes'] for t in s['tasks'] if any(a['task_id']==t['id'] and a['member_id']==member_id and a['status'] in ACTIVE for a in s['assignments']))
        if tasks+role_minutes(s,member_id)+extra>member['capacity']:fail('This exceeds the volunteer’s contribution budget. They can update their availability in the coordination workspace before confirming more work.',409)

    def check_mission_signup(db,p,s,user_id,role):
        if p.owner_id==user_id:fail('Hosts cannot take a place on their own Skill Mission.',403)
        if opportunity_ended(s,datetime.now(timezone.utc)):fail('This Skill Mission is closed to new volunteers.',409)
        profile_row=db.get(UserProfile,user_id,with_for_update=True)
        profile=Preferences(**(profile_row.preferences if profile_row else {})).model_dump()
        if not profile['matching_available'] or profile['matching_capacity_minutes']<role['minutes']:
            fail('This mission exceeds the volunteer’s current availability or contribution budget.',409)
        if any(other_id!=p.id and overlaps(s,other) for other_id,other in contexts(db,[user_id])[user_id]):
            fail('A commitment overlaps this scheduled Skill Mission.',409)

    @app.get('/v1/localities')
    def localities():return LOCALITIES

    @app.get('/v1/profile')
    def profile(request:Request):
        with SessionLocal() as db:
            user=current(request,db);return preferences(db,user.id)
    @app.post('/v1/profile')
    def save_profile(body:Preferences,request:Request):
        with SessionLocal() as db:
            user=current(request,db);row=db.get(UserProfile,user.id)
            if not row:row=UserProfile(user_id=user.id);db.add(row)
            row.preferences=body.model_dump()
            db.flush()
            save_search_profile(db,user,body)
            db.commit()
            return row.preferences

    @app.get('/v1/discover')
    def discover(
        request:Request,
        q:str=Query(default='',max_length=200),
        locality:str=Query(default='',max_length=200),
        kind:str=Query(default='',max_length=32),
        category:str=Query(default='',max_length=64),
        lat:float|None=Query(default=None,ge=-90,le=90),
        lng:float|None=Query(default=None,ge=-180,le=180),
        radius_km:int=Query(default=25,ge=1,le=1000),
        max_minutes:int|None=Query(default=None,ge=15,le=1440),
        commitment:str=Query(default='',max_length=20),
        mode:str=Query(default='',max_length=20),
        transit_accessible:bool=Query(default=False),
        no_cost:bool=Query(default=False),
        step_free:bool=Query(default=False),
        quick:bool=Query(default=False),
        contribution:str=Query(default='any',pattern='^(any|remote|onsite|goods|skills)$'),
        same_host_as:str=Query(default='',max_length=64),
    ):
        with SessionLocal() as db:
            user=current(request,db,optional=True)
            host_id=None
            if same_host_as:
                source=access(db,same_host_as,user)
                host_id=source.owner_id
            profile=preferences(db,user.id) if quick and user else None
            viewer_skills=set(profile['skills']) if profile else set()
            schedule=contexts(db,[user.id])[user.id] if quick and user and contribution!='goods' else []
            if (lat is None)!=(lng is None):fail('Provide both search coordinates.')
            if commitment and commitment not in {'one_off','recurring'}:fail('Choose one_off or recurring commitment.')
            if mode and mode not in {'onsite','remote','hybrid'}:fail('Choose onsite, remote, or hybrid mode.')
            found=[]
            invitations={}
            for invitation in db.scalars(select(RoleInvitation).where(RoleInvitation.status=='invited')):
                invitations.setdefault(invitation.project_id,[]).append(invitation)
            instant=datetime.now(timezone.utc)
            for p in db.scalars(select(Project)).all():
                if host_id and (p.owner_id!=host_id or p.id==same_host_as):continue
                s=normalize(p.state)
                if not public_opportunity(db,p):continue
                if s.get('help_request') and s['help_status']!='open':continue
                mission=s.get('microtask') or {}
                if opportunity_ended(s,instant):continue
                if host_id and (not s['starts_at'] or datetime.fromisoformat(s['starts_at'])<=instant):continue
                if quick and (is_closed(s) or (user and p.owner_id==user.id)):continue
                deadlines=invitation_deadlines(s)
                tids={r.get('intake_template_id') for r in s['roles'] if r.get('intake_template_id')}
                tmeta=org_qualifications.template_meta_by_id(db,p.owner_id,tids) if tids else None
                item=summary(p,user.id if user else None,[row for row in invitations.get(p.id,[]) if not expired(deadlines.get(row.id),instant)],intake_templates=tmeta)
                searchable=' '.join([s['title'],s['goal'],s['category'],mission.get('deliverable',''),
                                     *[skill for role in s['roles'] for skill in role['skills']],*mission.get('preferred_skills',[])])
                if q and q.casefold() not in searchable.casefold():continue
                if kind and item['kind']!=kind:continue
                if category and s['category']!=category:continue
                if quick and contribution=='goods':
                    available=next((supply for supply in item['supplies']
                                    if supply['kind']=='donate' and item['supply_progress'][supply['id']]['available']>0),None)
                    if not available:continue
                    item['quick_supply_id']=available['id']
                    fits,best_role_id,fit_reasons,unknown_details=True,None,[],[]
                else:
                    search_state=s
                    if quick:
                        if user and (any(row['user_id']==user.id and row['status'] in {'requested','confirmed','attended'}
                                         for row in s['role_signups']) or any(project_id==p.id for project_id,_ in schedule)):continue
                        # A dated event can require its full window. A short effort estimate does not shorten it.
                        if max_minutes and s['starts_at'] and s['ends_at'] and (
                            datetime.fromisoformat(s['ends_at'])-datetime.fromisoformat(s['starts_at'])
                        ).total_seconds()>60*max_minutes:continue
                        if mission and profile and not profile['matching_available']:continue
                        eligible=[role for role in s['roles']
                                  if not role.get('delivery') and not role.get('credential') and not role.get('intake_template_id')
                                  and not requirements(s) and set(role['skills'])<=viewer_skills
                                  and (contribution!='skills' or role['skills'])
                                  and (not mission or not profile or role['minutes']<=profile['matching_capacity_minutes'])
                                  and role['slots']>item['role_counts'][role['id']]
                                  and not any(overlaps(role_window(s,role),other) for _,other in schedule)]
                        if not eligible:continue
                        search_state={**s,'roles':eligible}
                    fits,best_role_id,fit_reasons,unknown_details=evaluate_practical_fit(
                        search_state,item['role_counts'],max_minutes=max_minutes,commitment=commitment,
                        mode=contribution if quick and contribution in {'remote','onsite'} else mode,
                        transit_accessible=transit_accessible,no_cost=no_cost,step_free=step_free,
                    )
                    if quick and best_role_id:
                        role=next(role for role in search_state['roles'] if role['id']==best_role_id)
                        item['quick_role_minutes']=role['minutes']
                        if s['starts_at'] and s['ends_at']:
                            item['quick_event_minutes']=int((datetime.fromisoformat(s['ends_at'])-datetime.fromisoformat(s['starts_at'])).total_seconds()/60)
                if not fits:continue
                item['best_fit_role_id']=best_role_id
                item['fit_reasons']=fit_reasons
                item['unknown_details']=unknown_details
                location=s['location']
                item['area_unspecified']=not has_published_area(location)
                locality_text=' '.join(location.get(k,'') for k in ['city','region','country']).casefold()
                remote=mission.get('work_mode')=='remote' or (quick and contribution=='remote')
                if locality and not (quick and remote) and not item['area_unspecified'] and not all(word in locality_text for word in re.split(r'[\s,]+',locality.casefold().strip()) if word):continue
                if lat is not None and not remote:
                    loc=s['location']
                    if loc.get('lat') is None or loc.get('lng') is None:continue
                    item['distance_km']=distance_km(lat,lng,loc['lat'],loc['lng'])
                    if item['distance_km']>radius_km:continue
                found.append(item)
            found.sort(key=lambda x:(x['area_unspecified'],x.get('distance_km',0),x.get('quick_event_minutes',x.get('quick_role_minutes',0)),x['starts_at'] or '9999'))
            return found[:100]

    @app.post('/v1/community')
    def create(body:CommunityCreate,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            pid=uid()
            digest=None
            if body.request_key:
                pid=str(uuid.uuid5(uuid.NAMESPACE_URL,'localhands:community:'+user.id+':'+body.request_key))
                digest=hashlib.sha256(body.model_dump_json(exclude={'request_key'}).encode()).hexdigest()
                prior=db.get(Project,pid)
                if prior:
                    if prior.owner_id!=user.id or prior.state.get('creation_digest')!=digest:
                        fail('This request was already used for a different opportunity.',409)
                    return output(prior,user)
            rate(('community-create',user.id),20,3600)
            if user.email.endswith('@example.invalid') and not body.demo:fail('Sign in to a full account to create a real opportunity.',403)
            if body.microtask:
                if body.help_request or body.demo:fail('Create a Skill Mission from a full workspace.')
                if body.microtask.due_at<=datetime.now(timezone.utc):fail('Choose a future Skill Mission deadline.')
                if body.visibility=='public' and not mission_organization_approved(db,user.id,lock=True):
                    fail('Save a private draft and complete organization review before listing this Skill Mission.',409)
            if body.help_request and (body.demo or len(body.roles)!=1 or body.supplies or body.roles[0].slots>5
                                      or body.roles[0].minutes>240 or not body.starts_at or not body.location.city
                                      or body.ends_at<=datetime.now(timezone.utc)):
                fail('A help request needs one role, 1–5 helpers, 15–240 minutes, a time window and a city.')
            if bool(body.priority_id)!=(body.priority_revision is not None):
                fail('Include the priority and its current revision.')
            s=initial_community_state(body,user,preferences(db,user.id))
            if digest:s['creation_digest']=digest
            if body.help_request:
                s.update(help_request=True,help_status='open',meeting_instructions=body.meeting_instructions)
            event(s,user,'created this community '+('event' if s['starts_at'] else 'goal'))
            p=Project(id=pid,owner_id=user.id,join_code=uuid.uuid4().hex[:14],revision=0,state=s)
            db.add(p)
            try:db.flush()
            except IntegrityError:
                db.rollback()
                prior=db.get(Project,pid) if digest else None
                if prior and prior.owner_id==user.id and prior.state.get('creation_digest')==digest:
                    return output(prior,user)
                fail('The opportunity could not be created. Refresh and try again.',409)
            db.add(Membership(project_id=p.id,user_id=user.id))
            if body.priority_id:link_priority(db,p,user,body.priority_id,body.priority_revision)
            db.commit();return output(p,user)

    @app.get('/v1/projects/{pid}/community')
    def details(pid:str,request:Request):
        with SessionLocal() as db:
            user=current(request,db,optional=True)
            p=access(db,pid,user)
            s=normalize(p.state)
            pending=pending_invitations(db,p)
            priority=db.get(PriorityProject,p.id)
            tids={r.get('intake_template_id') for r in s['roles'] if r.get('intake_template_id')}
            tmeta=org_qualifications.template_meta_by_id(db,p.owner_id,tids) if tids else None
            public_data={**summary(p,user.id if user else None,pending,intake_templates=tmeta),'revision':p.revision,
                         'priority_id':priority.priority_id if priority and s['visibility']=='public' else None}
            publication=db.get(ResourcePublication,p.id) if s['supplies'] and resource_map_available(db) else None
            instant=datetime.now(timezone.utc)
            public_data['supply_intake_open']=not publication or (datetime.fromisoformat(publication.expires_at)>instant and
                instant-datetime.fromisoformat(publication.confirmed_at)<=inventory.FRESHNESS)
            if not user:
                return public_data
            own={'role_signups':[x for x in s['role_signups'] if x['user_id']==user.id],'supply_pledges':[x for x in s['supply_pledges'] if x['user_id']==user.id]}
            if s.get('microtask'):
                work=s.get('mission_work',{})
                allowed={row['id'] for row in (s['role_signups'] if p.owner_id==user.id else own['role_signups'])}
                own['mission_work']={k:value for k,value in work.items() if k in allowed}
            own['delivery_jobs']=delivery.safe_views(s,p.owner_id,user.id)
            own['can_propose_delivery']=bool(own['supply_pledges'] and mission_organization_approved(db,user.id))
            # Public detail exposes no participant roster. Host view is explicit.
            host={}
            if p.owner_id==user.id:
                from .preparation import source_evidence
                preparation_blockers=[r['title'] for r in source_evidence(db,p,user.id) if r['blocks_kits'] and not r['complete']]
                deadlines=invitation_deadlines(s)
                pending_review=[row for row in s['role_signups'] if row['status']=='requested'] if requirements(s) else []
                evidence=valid_evidence(db,[p.owner_id],[row['user_id'] for row in pending_review])
                org=db.get(ResourceOrganization,p.owner_id) if resource_map_available(db) else None
                host={'host':{'preparation_blockers':preparation_blockers,'owner_id':p.owner_id,'members':s['members'],
                              'role_signups':[{k:v for k,v in r.items() if k!='private_code'} for r in s['role_signups']],
                              'supply_pledges':s['supply_pledges'],'announcements':s['announcements'],
                              'recruitment':s.get('recruitment'),
                              'role_invitations':[{'id':item.id,'role_id':item.role_id,'name':db.get(User,item.user_id).name,'expires_at':deadlines.get(item.id)}
                                                  for item in pending],
                              'shift_rescue':shift_rescue.owner_view(db,p,s,datetime.now(timezone.utc)),
                              'can_manage_supply_rules':bool(s['supplies'] and org and org.verified_at),
                              'can_manage_pantry_campaign':bool(org and org.verified_at and org.kind=='Pantry' and s['category']=='Food & essentials' and s['visibility']=='public'),
                              'campaign_setup':s.get('pantry_campaign'),
                              'kits':kits.projection(s,public_data['supply_progress'],host=True),
                              'missing_skill_reviews':{row['id']:sorted(set(requirements(s))-
                                  reviewed_skills(s,evidence[(p.owner_id,row['user_id'])])) for row in pending_review}}}
            if s.get('help_request') and (p.owner_id==user.id or any(x['status'] in {'confirmed','attended'} for x in own['role_signups'])):
                own['meeting_instructions']=s.get('meeting_instructions','')
            return {**public_data,**own,**host}

    @app.post('/v1/projects/{pid}/question')
    def ask_question(pid:str,body:RoleQuestion,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            rate(('question',user.id),15,600)
            p=access(db,pid,user)
            s=normalize(p.state)
            if is_internal_container(s) or s.get('demo'):
                fail('Ask questions on community opportunities with a real account.',409)
            if user.email.endswith('@example.invalid'):
                fail('Sign in to a full account to message a host.',403)
            if p.owner_id==user.id:
                fail('Hosts manage details from their hosting panel.',409)
            role=next((r for r in s['roles'] if r['id']==body.role_id),None) if body.role_id else None
            if body.role_id and not role:
                fail('Role not found.',404)
            role_label=role['title'] if role else s['title']
            db.add(InboxMessage(
                id=uid(),
                recipient_id=p.owner_id,
                sender_id=user.id,
                project_id=p.id,
                subject=f'Question about {role_label[:90]}',
                body=f"{user.name} asked about {role_label} ({s['title']}):\n\n{body.question.strip()}",
                created_at=now(),
            ))
            db.commit()
            return {'ok':True}

    @app.post('/v1/projects/{pid}/community')
    def community_action(pid:str,body:Action,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            response_actions={'accept_role_invite','decline_role_invite'}
            responding_to=body.data.get('invitation_id') if body.action in response_actions else None
            p=access(db,pid,user,responding_to)
            if is_internal_container(p.state):fail('Manage internal resources through their own workspace.',409)
            if user.email.endswith('@example.invalid') and not p.state['demo']:fail('Sign in to a full account to help with this opportunity.',403)
            receipt_key=None
            if body.action in delivery.ACTIONS:
                rate(('delivery-action',user.id),35)
                key,digest,replayed=delivery.remember_key(p.state,user.id,body.action,body.data)
                if replayed:return {'id':p.id,'revision':p.revision,'ok':True}
                receipt_key=(key,digest)
            bundle_receipt=None
            if body.action=='pledge_bundle':
                rate(('contribution-plan',user.id),20)
                key,digest,saved=contribution_plans.request_receipt(p.state,user.id,body.data)
                if saved:return {'id':p.id,'revision':p.revision,'ok':True,'plan_id':saved['plan_id'],'replayed':True}
                bundle_receipt=(key,digest)
            if p.revision!=body.revision:fail('This opportunity changed. Refresh and try again.',409)
            s=normalize(copy.deepcopy(p.state));a=body.action;d=body.data
            instant=datetime.now(timezone.utc)
            if is_closed(s) and a in {'edit','request_role','confirm_role','pledge','pledge_bundle','find_volunteers','invite_volunteer','accept_role_invite','propose_delivery','approve_delivery','set_kit_recipe','reserve_kits','set_pantry_campaign'}:
                fail('The host has closed this effort to new work. Existing commitments can still be resolved. Reopen it from Mission Control first.',409)
            deadlines=invitation_deadlines(s)
            if a in {'confirm_role','attendance','announce'}:
                event_staff.require(db,p,user.id,{'confirm_role':'confirm','attendance':'hours','announce':'announce'}[a])
            if a in {'edit','verify_mission','revise_mission','fulfill','decline_pledge','return_loan','unpublish','finish_help','cancel_help',
                     'find_volunteers','invite_volunteer','cancel_role_invite','configure_shift_rescue','search_shift_rescue',
                     'set_supply_policy','approve_pledge','set_pantry_campaign','remove_pantry_campaign'}|kits.ACTIONS:organizer(p,user)
            if s.get('help_request') and s['help_status']!='open' and a not in {'announce'}:
                fail('This help request is closed.',409)
            if s.get('help_request') and a in {'edit','find_volunteers','invite_volunteer'}:
                fail('Manage this request through its help panel.')
            if db.get(PriorityProject,p.id) and (a=='unpublish' or (a=='edit' and d.get('visibility')!='public')):
                fail('Keep the linked opportunity public so supporters can follow it.')
            publication=db.get(ResourcePublication,p.id) if a in {'edit','unpublish','request_role','pledge','pledge_bundle','approve_pledge','accept_role_invite'} and resource_map_available(db) else None
            if publication and a in {'request_role','pledge','pledge_bundle','accept_role_invite'} and publication.expires_at<=now():
                fail('The published need has expired. Ask the host to confirm it again.',409)
            if publication and a in {'pledge','pledge_bundle','approve_pledge'} and (
                datetime.fromisoformat(publication.expires_at)<=instant or
                instant-datetime.fromisoformat(publication.confirmed_at)>inventory.FRESHNESS
            ):
                fail('This giving request needs the organization to reconfirm it before reserving more goods.',409)
            mission=s.get('microtask')
            if mission and s['visibility']=='public' and a in {'request_role','confirm_role','find_volunteers','invite_volunteer','accept_role_invite'}:
                if not mission_organization_approved(db,p.owner_id,lock=True):fail('This Skill Mission is waiting for organization review.',409)
            if a in response_actions and isinstance(responding_to,str):
                offer=db.get(RoleInvitation,responding_to)
                if offer and offer.user_id==user.id and offer.project_id==p.id and (
                    offer.status=='expired' or (offer.status=='invited' and expired(deadlines.get(offer.id),instant))
                ):
                    fail('This invitation expired. Ask the host to send a new invitation.',409)
            expire_invitations(db,p,s,instant)
            if receipt_key:
                receiver=db.get(User,p.owner_id)
                example=getattr(request.state,'sandbox',None)
                delivery_clock=example.delivery_receipt_time if example and example.delivery_id==p.id and a=='recipient_receipt' else None
                delivery.apply(db,p,s,user,a,d,delivery_clock or instant,
                    receipt=lambda pledge,amount,rejected:receive_supply(db,p,s,receiver,pledge,amount,rejected,at=delivery_clock or instant),
                    credit=lambda recipient,key,minutes:credit(db,p,receiver,recipient,key,minutes=minutes),
                    tell=lambda recipient,subject,body:tell_volunteer(db,p,user,recipient,subject,body))
                s.setdefault('delivery_requests',{})[receipt_key[0]]=receipt_key[1]
                event(s,user,'updated a donation transport trip')
            elif a in kits.ACTIONS:
                if not mission_organization_approved(db,p.owner_id,lock=True):
                    fail('A reviewed organization must manage school kit inventory.',409)
                if a in {'reserve_kits','verify_kit_build'}:
                    from .preparation import require_kit_preparation
                    require_kit_preparation(db,p,body.revision)
                kits.apply(s,a,d,instant)
                event(s,user,{'set_kit_recipe':'saved a school kit recipe','reserve_kits':'reserved kit components',
                    'verify_kit_build':'verified assembled school kits','release_kit_reservation':'released a kit reservation'}[a])
            elif a=='set_pantry_campaign':
                if not mission_organization_approved(db,p.owner_id,lock=True) or db.get(ResourceOrganization,p.owner_id).kind!='Pantry':
                    fail('A reviewed pantry must publish this campaign.',409)
                pantry_campaign.configure(s,d)
                event(s,user,'linked supplies and roles in a pantry campaign')
            elif a=='remove_pantry_campaign':
                s.pop('pantry_campaign',None)
                event(s,user,'removed the pantry campaign links')
            elif a=='edit':
                try:new=CommunityDetails.model_validate(d).model_dump(mode='json')
                except ValidationError as exc:fail('; '.join(e['msg'] for e in exc.errors()))
                if s['demo']:new['visibility']='private'
                if bool(new.get('microtask'))!=bool(mission):fail('Create a separate opportunity when changing to or from a Skill Mission.',409)
                if mission and new['visibility']=='public' and not mission_organization_approved(db,user.id,lock=True):
                    fail('Complete organization review before listing this Skill Mission.',409)
                transport_roles=[role for role in s['roles'] if role.get('delivery')]
                new['roles']=[*new['roles'],*transport_roles]
                kits.validate_edit(s,new)
                if campaign:=s.get('pantry_campaign'):
                    if new['category']!='Food & essentials':fail('Remove the pantry campaign before changing its category.',409)
                    pantry_campaign.validate_links(campaign,new)
                if any(job['status'] not in delivery.TERMINAL for job in delivery.actions_for(s)) and (
                    new['location']!=s['location'] or new['visibility']!='public'
                ):
                    fail('Resolve active donation trips before changing the receiving site or visibility.',409)
                if pending_invitations(db,p) or any(x['status'] in {'requested','confirmed','attended'} for x in s['role_signups']) or any(x['status'] in inventory.ACTIVE_STATUSES|{'fulfilled'} for x in s['supply_pledges']):
                    for key in ['roles','supplies','starts_at','ends_at','timezone','microtask']+(['location'] if mission else []):
                        if new.get(key)!=s.get(key):fail('Details that affect commitments are protected once people sign up. Resolve their commitments before changing these details.',409)
                if publication and any(new.get(key)!=s.get(key) for key in ('location','roles','supplies','starts_at','ends_at','visibility','microtask')):
                    db.delete(publication)
                if s.get('shift_rescue') and not shift_rescue.supported({**s,**new}):
                    shift_rescue.configure(db,p,s,shift_rescue.RescuePolicy(enabled=False),instant)
                kept_ids={item['id'] for item in new['supplies'] if item['kind']=='donate'}
                if s.get('supply_policies'):
                    s['supply_policies']={key:value for key,value in s['supply_policies'].items() if key in kept_ids}
                s.update(new);event(s,user,'updated community details')
            elif a in {'finish_help','cancel_help'}:
                if not s.get('help_request'):fail('This action is for help requests.')
                if a=='finish_help' and (any(x['status']=='confirmed' for x in s['role_signups']) or
                                         not any(x['status']=='attended' for x in s['role_signups'])):
                    fail('Verify completed help or have helpers withdraw before closing this request.',409)
                s['help_status']='completed' if a=='finish_help' else 'canceled'
                for signup in s['role_signups']:
                    if signup['status'] in {'requested','confirmed'}:
                        signup['status']='canceled'
                        tell_volunteer(db,p,user,signup['user_id'],'Help request '+s['help_status'],
                                       f"The request “{s['title']}” is closed. Thanks for offering to help.")
                event(s,user,'closed this help request')
            elif a=='unpublish':
                if any(job['status'] not in delivery.TERMINAL for job in delivery.actions_for(s)):
                    fail('Resolve active donation trips before unpublishing this request.',409)
                if publication:db.delete(publication)
                if s.get('shift_rescue'):
                    shift_rescue.configure(db,p,s,shift_rescue.RescuePolicy(enabled=False),instant)
                s['visibility']='private';event(s,user,'made this community opportunity private')
            elif a=='configure_shift_rescue':
                try:policy=shift_rescue.RescuePolicy.model_validate(d)
                except ValidationError as exc:fail(exc.errors()[0]['msg'])
                shift_rescue.configure(db,p,s,policy,instant)
                event(s,user,'enabled Shift Rescue' if policy.enabled else 'stopped Shift Rescue')
            elif a=='search_shift_rescue':
                rate(('shift-rescue-search',user.id),12)
                incident=shift_rescue.active_incident(db,p,s,d.get('rescue_id'),instant)
                shift_rescue.search(db,p,s,incident,p.revision+1,instant)
                event(s,user,'checked the short-notice volunteer pool')
            elif a=='find_volunteers':
                rate(('recruitment',user.id),12)
                s['recruitment']=build_recruitment(db,p,s,p.revision+1)
                event(s,user,'found nearby volunteers for the open roles')
            elif a=='invite_volunteer':
                from_batch='batch_id' in d
                incident=None
                if 'rescue_id' in d:
                    if from_batch:fail('Choose a single matching proposal.')
                    incident=shift_rescue.active_incident(db,p,s,d['rescue_id'],instant)
                    run=incident.get('search')
                    if not run or run['revision']!=p.revision:fail('Search for fresh backup volunteers before sending.',409)
                    proposal=next((item for item in run['candidates'] if item['id']==d.get('proposal_id')),None)
                    if len(incident['offers'])>=30:fail('This incident reached its invitation limit.',409)
                elif from_batch:
                    proposal=saved_proposal(db,p,user.id,d)
                else:
                    run=s.get('recruitment')
                    if not run or run['revision']!=p.revision:
                        fail('These suggestions have changed. Find fresh matches first.',409)
                    proposal=next((item for item in run.get('candidates',run['proposals']) if item['id']==d.get('proposal_id')),None)
                if not proposal:
                    fail('That suggestion is no longer available.',409)
                role=next((item for item in s['roles'] if item['id']==proposal['role_id']),None)
                if not role or role_signature(s,role)!=proposal['role_signature']:
                    fail('That role has changed. Find fresh matches first.',409)
                if role.get('delivery'):
                    delivery.verify_open(db,p,s,delivery.job_for_role(s,role['id']),instant)
                pending=pending_invitations(db,p)
                if incident:
                    active={item.id for item in pending}
                    pending_rescue=sum(hold['id'] in active for hold in s.get('role_invite_reservations',[]) if hold.get('rescue_id')==incident['id'])
                    if pending_rescue>=incident['target']-shift_rescue.accepted_count(s,role['id']):
                        fail('There is already a backup invitation for each released place.',409)
                occupied=sum(item['role_id']==role['id'] and item['status'] in {'requested','confirmed','attended'}
                             for item in s['role_signups'])+sum(item.role_id==role['id'] for item in pending)
                if occupied>=role['slots'] or any(item.user_id==proposal['user_id'] for item in pending):
                    fail('That volunteer or role already has an invitation or request.',409)
                members={member['id'] for member in s['members']}
                reserved={item.user_id for item in pending}-members
                if proposal['user_id'] not in members and len(members)+len(reserved)>=20:
                    fail('All project membership places are reserved. Choose an existing member or release an invitation.',409)
                recipient=verify_candidate(db,p,s,role,proposal['user_id'])
                if from_batch:check_batch_capacity(db,p.owner_id,recipient.id,role['minutes'],exclude_project=p.id)
                note=d.get('note','')
                if not isinstance(note,str) or len(note.strip())>1000:fail('Keep your invitation note under 1,000 characters.')
                if incident:
                    expires_at=shift_rescue.offer_deadline(db,s,recipient.id,datetime.now(timezone.utc),sending=True)
                else:
                    try:expires_at=response_deadline(delivery.role_window(s,role),datetime.now(timezone.utc),d.get('response_minutes'))
                    except ValueError as exc:fail(str(exc),409)
                invitation=RoleInvitation(id=uid(),project_id=p.id,user_id=recipient.id,role_id=role['id'],
                                          role_signature=proposal['role_signature'],status='invited',created_at=now())
                db.add(invitation)
                s.setdefault('role_invite_reservations',[]).append({
                    'id':invitation.id,'user_id':recipient.id,'role_id':role['id'],'minutes':role['minutes'],'expires_at':expires_at,
                    **({'batch_id':d['batch_id']} if from_batch else {}),
                    **({'rescue_id':incident['id']} if incident else {})})
                if incident:
                    incident['offers'].append({'id':invitation.id,'user_id':recipient.id,'expires_at':expires_at})
                db.add(InboxMessage(id=invitation.id if incident else uid(),recipient_id=recipient.id,sender_id=user.id,project_id=p.id,
                                    subject=shift_rescue.RESCUE_SUBJECT if incident else 'Invitation to help with '+role['title'][:100],
                                    body=(f"A confirmed place opened for {role['title']}. " if incident else 'Your skills may be a good fit. ')+
                                         'Open your LocalHands invitations to review the role and accept or decline.'+
                                         ' The response deadline is shown on your invitation.'+
                                         (f'\n\nA note from the host: {note.strip()}' if note.strip() else ''),
                                    created_at=now()))
                db.flush()
                s['recruitment']=build_recruitment(db,p,s,p.revision+1)
                event(s,user,'invited '+recipient.name+' to the '+role['title']+' role')
            elif a in {'accept_role_invite','decline_role_invite','cancel_role_invite'}:
                invitation=db.get(RoleInvitation,d.get('invitation_id'))
                if not invitation or invitation.project_id!=p.id:
                    fail('Invitation not found.',404)
                if a!='cancel_role_invite' and invitation.user_id!=user.id:
                    fail('Only the invited volunteer can respond.',403)
                if invitation.status!='invited':
                    fail('This invitation has already been answered.',409)
                role=next((item for item in s['roles'] if item['id']==invitation.role_id),None)
                hold=next((item for item in s.get('role_invite_reservations',[]) if item['id']==invitation.id),{})
                s['role_invite_reservations']=[
                    item for item in s.get('role_invite_reservations',[]) if item['id']!=invitation.id]
                if a=='accept_role_invite':
                    if not role or role_signature(s,role)!=invitation.role_signature:
                        fail('The role has changed. Ask the host for a new invitation.',409)
                    if s['starts_at'] and d.get('availability_confirmed') is not True:
                        fail('Confirm that you are available at the event date and time.')
                    trip=delivery.job_for_role(s,role['id'])
                    if trip:
                        delivery.verify_open(db,p,s,trip,datetime.now(timezone.utc))
                        if d.get('delivery_instructions_ack') is not True:
                            fail('Confirm the pickup and drop-off times and custody instructions.')
                    if hold.get('rescue_id'):shift_rescue.active_incident(db,p,s,hold['rescue_id'],datetime.now(timezone.utc))
                    verify_candidate(db,p,s,role,user.id,require_opt_in=False)
                    if hold.get('batch_id'):check_batch_capacity(db,p.owner_id,user.id,role['minutes'],exclude_project=p.id)
                    if hold.get('rescue_id'):shift_rescue.offer_deadline(db,s,user.id,datetime.now(timezone.utc),sending=False)
                    if expired(deadlines.get(invitation.id),datetime.now(timezone.utc)):
                        fail('This invitation expired. Ask the host to send a new invitation.',409)
                    occupied=sum(item['role_id']==role['id'] and item['status'] in {'confirmed','attended'}
                                 for item in s['role_signups'])
                    occupied+=sum(item.role_id==role['id'] and item.id!=invitation.id for item in pending_invitations(db,p))
                    occupied+=active_waitlist_holds(s,role['id'],datetime.now(timezone.utc))
                    if occupied>=role['slots']:
                        fail('This role is full.',409)
                    participate(db,p,s,user)
                    check_capacity(s,user.id,role['minutes'])
                    s['role_signups'].append({'id':uid(),'user_id':user.id,'name':user.name,'role_id':role['id'],
                                              'status':'confirmed','created_at':now(),'role_signature':invitation.role_signature,
                                              'private_code':generate_private_code()})
                    invitation.status='accepted'
                    if trip:delivery.assigned(s,trip,user.id,datetime.now(timezone.utc))
                    if hold.get('rescue_id'):
                        tell_volunteer(db,p,user,p.owner_id,'A Shift Rescue replacement accepted',
                                       f"The place for {role['title']} is confirmed. Review the updated hosting panel.")
                elif a=='decline_role_invite':
                    invitation.status='declined'
                    s.setdefault('recruitment_exclusions',[]).append(
                        {'user_id':user.id,'role_id':invitation.role_id,'signature':invitation.role_signature})
                else:
                    invitation.status='canceled'
                event(s,user,invitation.status+' a volunteer invitation')
                s['recruitment']=None
            elif a=='request_role':
                if s.get('help_request') and p.owner_id==user.id:fail('Only another member can offer help.')
                role=next((r for r in s['roles'] if r['id']==d.get('role_id')),None)
                if not role:fail('Role not found.',404)
                if role.get('delivery'):fail('Ask the recipient about an invitation to this delivery.',409)
                if mission:
                    if s['starts_at'] and d.get('availability_confirmed') is not True:
                        fail('Confirm that you can make the scheduled work time.')
                    check_mission_signup(db,p,s,user.id,role)
                if not all(sk in preferences(db,user.id)['skills'] for sk in role['skills']):fail('Add the required skills to your profile before requesting this role.')
                if s['ends_at'] and datetime.fromisoformat(s['ends_at'])<datetime.now(timezone.utc):fail('This event has already ended.',409)
                if any(x['user_id']==user.id and x['status'] in {'requested','confirmed','attended'} for x in s['role_signups']):fail('You already have an active role request or place here.',409)
                pending=pending_invitations(db,p)
                if any(item.user_id==user.id for item in pending):fail('Respond to your invitation before requesting a different role.',409)
                if sum(x['role_id']==role['id'] and x['status'] in {'confirmed','attended'} for x in s['role_signups'])+sum(item.role_id==role['id'] for item in pending)+active_waitlist_holds(s,role['id'])>=role['slots']:fail('This role is full or reserved by invitations.',409)
                participate(db,p,s,user)
                signup={'id':uid(),'user_id':user.id,'name':user.name,'role_id':role['id'],'status':'requested','created_at':now(),'role_signature':role_signature(s,role)}
                if requirements(s) and d.get('reuse_organization_skill_review') is True:
                    signup['reuse_organization_skill_review']=True
                s['role_signups'].append(signup)
                event(s,user,'requested the '+role['title']+' role')
            elif a in {'withdraw_role','confirm_role','attendance'}:
                signup=next((x for x in s['role_signups'] if x['id']==d.get('signup_id')),None)
                if not signup:fail('Role signup not found.',404)
                role=next(r for r in s['roles'] if r['id']==signup['role_id'])
                if a=='withdraw_role':
                    if signup['user_id']!=user.id:fail('Only the volunteer can withdraw their signup.',403)
                    if signup['status'] not in {'requested','confirmed'}:fail('This signup has already changed.',409)
                    was_confirmed=signup['status']=='confirmed'
                    reason=d.get('reason','')
                    note=reason.strip()[:240] if isinstance(reason,str) else ''
                    trip=delivery.job_for_role(s,role['id'])
                    can_release=not trip or delivery.driver_withdraws(s,trip,instant)
                    if can_release:
                        signup['status']='withdrawn'
                        if note:signup['withdrawal_reason']=note
                    if was_confirmed and not trip:
                        shift_rescue.on_withdrawal(s,signup,instant)
                        on_role_vacancy(db,p,s,role,user.id,instant)
                    if trip and not can_release:tell_volunteer(db,p,user,p.owner_id,'A driver needs help with custody','The trip is awaiting an authorized resolution.')
                elif a=='confirm_role':
                    if p.owner_id!=user.id and (mission or role.get('credential') or role.get('delivery')):
                        fail('The event owner must review specialist roles and credential evidence.',403)
                    if signup['status']!='requested':fail('Only a pending request can be confirmed.',409)
                    if mission:check_mission_signup(db,p,s,signup['user_id'],role)
                    elif s['starts_at']:
                        db.get(UserProfile,signup['user_id'],with_for_update=True)
                        if any(other_id!=p.id and other.get('transport_window') and overlaps(s,other)
                               for other_id,other in contexts(db,[signup['user_id']])[signup['user_id']]):
                            fail('This signup overlaps a donation transport commitment.',409)
                    if role.get('credential') and d.get('credential_checked') is not True:
                        fail('Review the required credential before confirming this role.',409)
                    credential_end=None
                    if mission and role.get('credential'):
                        if not mission_organization_approved(db,p.owner_id,lock=True):
                            fail('An approved organization must review this credential.',409)
                        try:
                            credential_end=datetime.fromisoformat(d.get('credential_valid_through',''))
                        except (ValueError,TypeError):
                            fail('Provide the credential’s verified expiration with a timezone.')
                        if credential_end.utcoffset() is None or credential_end<datetime.fromisoformat(s['ends_at'] or mission['due_at']):
                            fail('The credential must be valid through the scheduled work window.',409)
                    if sum(x['role_id']==role['id'] and x['status'] in {'confirmed','attended'} for x in s['role_signups'])+sum(item.role_id==role['id'] for item in pending_invitations(db,p))+active_waitlist_holds(s,role['id'])>=role['slots']:fail('This role is full or reserved by invitations.',409)
                    if not all(sk in preferences(db,signup['user_id'])['skills'] for sk in role['skills']):fail('The volunteer no longer meets the required skills.',409)
                    check_capacity(s,signup['user_id'],role['minutes'])
                    if requirements(s):capture_skill_review(db,s,p.owner_id,signup,d)
                    org_qualifications.ensure_confirmed_role_qualified(db,p,role,signup['user_id'],d,user)
                    signup['status']='confirmed'
                    signup.setdefault('private_code',generate_private_code())
                    if role.get('credential'):signup['credential_checked_at']=now()
                    if credential_end:
                        s.setdefault('mission_credential_reviews',{})[signup['id']]={
                            'organization_id':p.owner_id,'reviewed_at':signup['credential_checked_at'],
                            'valid_through':credential_end.astimezone(timezone.utc).isoformat(),
                        }
                    tell_volunteer(db,p,user,signup['user_id'],'Your volunteer place is confirmed',
                                   f"You’re confirmed as {role['title']} for {s['title']}. Check the listing for the meeting point and your inbox for host updates.")
                else:
                    if mission:fail('Review the submitted deliverable to verify Skill Mission credit.',409)
                    if role.get('delivery'):fail('Verify the donation handoffs to complete this trip.',409)
                    if signup['status']!='confirmed':fail('Confirm the volunteer’s place before recording attendance.',409)
                    if s['starts_at'] and datetime.fromisoformat(s['starts_at'])>datetime.now(timezone.utc):fail('Attendance can be confirmed after the event starts.')
                    minutes=d.get('minutes')
                    max_minutes=240 if s.get('help_request') else 1440
                    if type(minutes) is not int or not MIN_VERIFIED_MINUTES<=minutes<=max_minutes:fail(f'Confirm between {MIN_VERIFIED_MINUTES} and {max_minutes} whole minutes.')
                    check_capacity(s,signup['user_id'],minutes-role['minutes'])
                    prefix='help' if s.get('help_request') else 'attendance'
                    if s['demo']:
                        signup.update(status='attended',verified_minutes=minutes)
                    else:
                        verify_time(db,p,s,user,signup,minutes)
                    tell_volunteer(db,p,user,signup['user_id'],'Your attendance was verified',
                                   f"Thanks for helping with {s['title']}! I confirmed {minutes} minutes of volunteering. See your hours, Community Points, and badges in My impact.")
                event(s,user,f"{signup['status']} {signup['name']}’s role signup")
            elif a in {'submit_mission','revise_mission','verify_mission'}:
                if not mission:fail('This action is only available for a Skill Mission.',404)
                signup=next((row for row in s['role_signups'] if row['id']==d.get('signup_id')),None)
                if not signup or (a=='submit_mission' and signup['user_id']!=user.id):fail('Mission signup not found.',404)
                if signup['status']!='confirmed':fail('Only a confirmed volunteer can submit work for review.',409)
                work=s.setdefault('mission_work',{}).setdefault(signup['id'],{'updates':[]})
                previous=work.get('status')
                if a=='submit_mission':
                    start=s['starts_at'] or mission['earliest_start']
                    if start and datetime.fromisoformat(start)>datetime.now(timezone.utc):fail('The Skill Mission has not started.',409)
                    if previous not in {None,'revision_requested'}:fail('This work is already awaiting review.',409)
                    if len(work['updates'])>=15:fail('The mission has reached its revision limit.',409)
                    note=d.get('note')
                    if not isinstance(note,str) or not 5<=len(note.strip())<=2000:
                        fail('Describe what you delivered in 5–2,000 characters.')
                    status='submitted'
                    tell_volunteer(db,p,user,p.owner_id,'Skill Mission ready to review',f"A volunteer submitted work for {s['title']}.")
                elif a=='revise_mission':
                    if previous!='submitted':fail('Ask for a revision after a volunteer submits work.',409)
                    if len(work['updates'])>=15:fail('Review the current submission. The mission has reached its revision limit.',409)
                    note=d.get('note')
                    if not isinstance(note,str) or not 5<=len(note.strip())<=1000:
                        fail('Explain the requested changes in 5–1,000 characters.')
                    status='revision_requested'
                    tell_volunteer(db,p,user,signup['user_id'],'Skill Mission revision requested',f"Open {s['title']} to read the host’s feedback.")
                else:
                    if previous!='submitted' or d.get('checklist_confirmed') is not True:
                        fail('Confirm each acceptance criterion before verifying the work.',409)
                    minutes=d.get('minutes')
                    if type(minutes) is not int or not MIN_VERIFIED_MINUTES<=minutes<=240:
                        fail('Confirm 15–240 whole minutes of completed work.')
                    role=s['roles'][0]
                    check_capacity(s,signup['user_id'],minutes-role['minutes'])
                    credit(db,p,user,signup['user_id'],f"mission:{p.id}:{signup['id']}",minutes=minutes)
                    signup.update(status='attended',verified_minutes=minutes)
                    status='verified';note='Acceptance checklist confirmed.'
                    tell_volunteer(db,p,user,signup['user_id'],'Your Skill Mission work was verified',f"The host verified {minutes} minutes for {s['title']}. See My impact for your contribution.")
                work['status']=status
                work['updates'].append({'status':status,'note':note.strip(),'at':now()})
                event(s,user,{
                    'submitted':'submitted a Skill Mission deliverable for review',
                    'revision_requested':'requested a Skill Mission revision',
                    'verified':'verified a Skill Mission deliverable',
                }[status])
            elif a=='set_supply_policy':
                supply=next((item for item in s['supplies'] if item['id']==d.get('supply_id')),None)
                if not supply:fail('Supply request not found.',404)
                if not mission_organization_approved(db,p.owner_id,lock=True):
                    fail('Complete organization review before publishing item-specific acceptance rules.',409)
                inventory.set_policy(s,supply,d.get('policy'),instant)
                event(s,user,'updated donation acceptance rules for '+supply['title'])
            elif a=='pledge_bundle':
                if s['demo'] or s.get('microtask') or s.get('help_request'):
                    fail('Use contribution plans on regular kit campaigns.',409)
                if len(s.get('contribution_requests',{}))>=500:
                    fail('This effort reached its contribution-plan limit.',409)
                items=contribution_plans.validate_plan(s,d)
                plan_id=uid();pledge_ids=[]
                for item in items:
                    pledge=offer_supply(db,p,s,user,item)
                    pledge['contribution_plan_id']=plan_id
                    pledge_ids.append(pledge['id'])
                s.setdefault('contribution_requests',{})[bundle_receipt[0]]={'digest':bundle_receipt[1],'plan_id':plan_id,'pledge_ids':pledge_ids}
                event(s,user,'offered a reviewed contribution plan')
            elif a=='pledge':
                offer_supply(db,p,s,user,d)
            elif a=='return_loan':
                pledge=next((x for x in s['supply_pledges'] if x['id']==d.get('pledge_id')),None)
                if not pledge:fail('Supply pledge not found.',404)
                if pledge.get('asset_id'):fail('Confirm the return through the Equipment library.',409)
                supply=next((r for r in s['supplies'] if r['id']==pledge['supply_id']),None)
                if not supply or supply['kind']!='lend' or pledge['status']!='fulfilled' or pledge.get('returned_at'):
                    fail('Only a received loan can be marked returned once.',409)
                pledge['returned_at']=now()
                tell_volunteer(db,p,user,pledge['user_id'],'Your equipment was returned',
                               f"The host marked your loan for {s['title']} as returned. Thank you for lending it.")
                event(s,user,'confirmed an equipment return')
            elif a in {'cancel_pledge','decline_pledge','fulfill','approve_pledge'}:
                pledge=next((x for x in s['supply_pledges'] if x['id']==d.get('pledge_id')),None)
                if not pledge:fail('Supply pledge not found.',404)
                if pledge.get('asset_id'):fail('Manage this reserved loan through the Equipment library.',409)
                if delivery.active_pledge(s,pledge['id']):fail('Use the transport panel to resolve this pledge.',409)
                if pledge['status'] not in inventory.ACTIVE_STATUSES:fail('This pledge has already changed.',409)
                if a=='cancel_pledge':
                    if pledge['user_id']!=user.id:fail('Only the volunteer can cancel their pledge.',403)
                    pledge['status']='canceled'
                elif a=='decline_pledge':
                    pledge['status']='declined'
                    tell_volunteer(db,p,user,pledge['user_id'],'Supply pledge released',
                                   f"The host released your pledge for {s['title']}. Thank you for offering.")
                elif a=='approve_pledge':
                    if pledge['status']=='approved':fail('This pledge is already approved.',409)
                    if pledge['status']=='review_pending':
                        policy=inventory.policy_for(s,pledge['supply_id'])
                        if not policy or policy['version']!=pledge['acceptance_policy']['version']:
                            fail('The rules changed. Ask the donor to submit their offer again.',409)
                        if d.get('verified_compatibility') is not True or not mission_organization_approved(db,p.owner_id,lock=True):
                            fail('Confirm that your organization can use this substitute.',409)
                        inventory.check_offer(policy,pledge['item_offer'],instant.astimezone(ZoneInfo(s['timezone'])).date())
                        if pledge['quantity']>inventory.supply_quantities(s)[pledge['supply_id']]['available']:
                            fail('This request no longer has enough space for the offer.',409)
                    pledge.update(status='approved',approved_at=now())
                    tell_volunteer(db,p,user,pledge['user_id'],'Your donation offer was approved',
                                   'Review the organization’s drop-off hours before bringing your items.')
                else:
                    if pledge['status']=='review_pending':fail('Approve the item offer before recording a receipt.',409)
                    received=d.get('quantity',pledge['quantity'])
                    rejected=d.get('rejected',0);reason=d.get('rejection_reason','')
                    if type(received) is not int or type(rejected) is not int or min(received,rejected)<0 or not 1<=received+rejected<=pledge['quantity']:
                        fail('Record at least one accepted or rejected unit, within the pledged amount.')
                    if rejected and (not isinstance(reason,str) or not 5<=len(reason.strip())<=400):
                        fail('Add a brief reason for the rejected quantity.')
                    receive_supply(db,p,s,user,pledge,received,rejected,reason.strip() if rejected else '')
                event(s,user,pledge['status']+' a supply pledge')
            elif a=='announce':
                rate(('announcements',user.id),20,3600)
                subject=d.get('subject','');text=d.get('body','');audience=d.get('audience','all')
                if not isinstance(subject,str) or not isinstance(text,str) or not 3<=len(subject.strip())<=160 or not 5<=len(text.strip())<=4000:fail('Use a 3–160 character subject and a 5–4000 character message.')
                participants={m['id'] for m in s['members'] if m['id']!=user.id and db.get(User,m['id'])}
                if audience=='all':recipients=participants
                elif audience=='confirmed':
                    recipients={x['user_id'] for x in s['role_signups'] if x['status']=='confirmed'} & participants
                elif audience=='roles':
                    role_ids=d.get('role_ids',[])
                    if not isinstance(role_ids,list) or not role_ids or any(not isinstance(r,str) or r not in {x['id'] for x in s['roles']} for r in role_ids):fail('Select roles from this opportunity.')
                    recipients={x['user_id'] for x in s['role_signups'] if x['role_id'] in role_ids and x['status'] in {'requested','confirmed','attended'}} & participants
                elif audience=='people':
                    user_ids=d.get('user_ids',[])
                    if not isinstance(user_ids,list) or any(not isinstance(x,str) for x in user_ids):fail('Choose participants from this opportunity.')
                    recipients=set(user_ids)
                    if not recipients<=participants:fail('Announcements can only target actual participants in this opportunity.',403)
                elif audience=='waitlist':
                    wl=s.get('waitlist',{})
                    waitlist_uids={entry['user_id'] for bucket in wl.values() for entry in bucket.get('queue',[])
                                   if entry.get('status') in {'waiting','offered'} and isinstance(entry.get('user_id'),str)}
                    recipients={x for x in waitlist_uids if x!=user.id and db.get(User,x)}
                elif audience=='verified':
                    attended={x['user_id'] for x in s['role_signups'] if x['status']=='attended'}
                    credited={x.user_id for x in db.scalars(select(Contribution).where(
                        Contribution.project_id==p.id)).all() if x.minutes>0 or x.attendance>0 or x.points>0}
                    recipients={x for x in (attended|credited) if x!=user.id and db.get(User,x)}
                elif audience=='no_shows':
                    latest_att={}
                    for ev_row in (s.get('service_tracking') or {}).get('attendance',[]):
                        latest_att[ev_row['signup_id']]=ev_row.get('action')
                    ns_uids={x['user_id'] for x in s['role_signups']
                             if x['status']=='confirmed' and latest_att.get(x['id'])=='no_show'}
                    recipients={x for x in ns_uids if x!=user.id and db.get(User,x)}
                else:fail('Choose everyone, confirmed volunteers, roles, selected people, waitlist, verified volunteers, or marked no-shows.')
                if not recipients:fail('There are no real participants in the selected audience yet.')
                announcement_id=uid()
                for recipient in recipients:db.add(InboxMessage(id=uid(),recipient_id=recipient,sender_id=user.id,project_id=p.id,subject=subject.strip(),body=text.strip(),created_at=now()))
                s['announcements'].append({'id':announcement_id,'created_at':now(),'recipient_count':len(recipients)})
                event(s,user,f"sent an in-app announcement to {len(recipients)} participant(s)")
            else:fail('Unknown community action.')
            if s.get('shift_rescue'):shift_rescue.reconcile(db,p,s,datetime.now(timezone.utc))
            s['match']=None
            if a=='unpublish':
                s['recruitment']=None
            if a in {'withdraw_role','decline_role_invite','cancel_role_invite'} and not s['demo'] and not s.get('help_request'):
                recovery(db,p,s,p.revision+1,user)
            try:persist(db,p,s,body.revision)
            except IntegrityError:db.rollback();fail('This opportunity changed. Refresh before trying again.',409)
            result={'id':p.id,'revision':p.revision,'ok':True}
            if bundle_receipt:result['plan_id']=s['contribution_requests'][bundle_receipt[0]]['plan_id']
            return result

    def reminders(db,user):
        if not account_settings(db,user.id).event_reminders_in_app:return []
        current_time=datetime.now(timezone.utc)
        projects=db.scalars(select(Project).join(Membership, Membership.project_id==Project.id).where(
            Membership.user_id==user.id, Project.state['starts_at'].as_string().is_not(None),
        ))
        pending=[]
        for project in projects:
            state=project.state
            start=upcoming_start(state,current_time)
            if start is None or user.id not in reminder_recipients(project):continue
            hosting=project.owner_id==user.id
            key=reminder_key(project.id,user.id,start)
            when=start.astimezone(ZoneInfo(state['timezone'])).strftime('%A, %b %d at %I:%M %p %Z')
            where=state['location'].get('venue') or state['location'].get('city')
            prep='Review the confirmed roles, supplies and meeting instructions in your hosting panel.' if hosting else 'Check the listing and your inbox for meeting instructions from the host.'
            pending.append({'id':f'reminder-{key}','project_id':project.id,'project_title':state['title'],
                            'project_kind':'event','sender_name':'LocalHands','kind':'reminder',
                            'subject':'Your event starts within 24 hours',
                            'body':f"{state['title']} starts {when}{f' at {where}' if where else ''}. {prep}",
                            'created_at':(start.astimezone(timezone.utc)-REMINDER_WINDOW).isoformat(),'read_at':None})
        return pending

    @app.get('/v1/inbox')
    def inbox(request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            rows=db.execute(select(InboxMessage,Project,User).join(
                Project,Project.id==InboxMessage.project_id).join(User,User.id==InboxMessage.sender_id).where(
                InboxMessage.recipient_id==user.id, InboxMessage.id.not_like('reminder-%'),
            ).order_by(InboxMessage.created_at.desc()).limit(100))
            messages=[{'id':x.id,'subject':x.subject,'body':x.body,'project_id':x.project_id,
                       'project_title':p.state['title'],'equipment_id':p.id if p.state.get('equipment_asset') else None,'project_kind':'event' if p.state.get('starts_at') else 'goal',
                       'sender_name':sender.name,'kind':'host','created_at':x.created_at,'read_at':x.read_at}
                      for x,p,sender in rows]
            upcoming=reminders(db,user)
            if upcoming:
                receipts=dict(db.execute(select(InboxMessage.id,InboxMessage.read_at).where(
                    InboxMessage.recipient_id==user.id,InboxMessage.id.in_([m['id'] for m in upcoming]),
                )).all())
                messages.extend({**m,'read_at':receipts.get(m['id'])} for m in upcoming)
            return sorted(messages,key=lambda m:m['created_at'],reverse=True)[:100]
    @app.post('/v1/inbox/{message_id}/read')
    def read(message_id:str,request:Request):
        with SessionLocal() as db:
            user=current(request,db);row=db.get(InboxMessage,message_id)
            if not row and message_id.startswith('reminder-'):
                message=next((m for m in reminders(db,user) if m['id']==message_id),None)
                if not message:fail('Message not found.',404)
                db.add(InboxMessage(id=message_id,recipient_id=user.id,sender_id=user.id,
                                    project_id=message['project_id'],subject=message['subject'],
                                    body=message['body'],created_at=message['created_at'],read_at=now()))
                try:db.commit()
                except IntegrityError:
                    db.rollback()
                    if not db.get(InboxMessage,message_id):raise
                return {'ok':True}
            if not row or row.recipient_id!=user.id:fail('Message not found.',404)
            row.read_at=row.read_at or now();db.commit();return {'ok':True}

    @app.get('/v1/impact')
    def impact(request:Request):
        with SessionLocal() as db:
            user=current(request,db);t=totals(db,user.id)
            rows=db.scalars(select(Contribution).where(Contribution.user_id==user.id).order_by(Contribution.created_at.desc()).limit(30)).all()
            awards=db.execute(select(BadgeAward,Project).join(Project,Project.id==BadgeAward.project_id).where(
                BadgeAward.user_id==user.id,BadgeAward.seen_at.is_(None)).order_by(BadgeAward.earned_at,BadgeAward.badge_id))
            earned={b['id'] for b in badges(**t) if b['earned']}
            return {**t,'community_points':community_points(t['events'],t['minutes'],t['helps']),
                    'activity_breakdown':activity_breakdown(t['events'],t['minutes']),
                    'badges':badges(**t),'awards':[{'id':a.badge_id,'title':p.state['title'],'at':a.earned_at} for a,p in awards if a.badge_id in earned],
                    'history':[{'id':x.id,'title':db.get(Project,x.project_id).state['title'],'minutes':x.minutes,'points':x.points,'at':x.created_at,
                                'organized':x.source_key.startswith('idea-outcome:')} for x in rows]}
    @app.post('/v1/impact/awards/{badge_id}/seen')
    def see_award(badge_id:str,request:Request):
        with SessionLocal() as db:
            user=current(request,db);award=db.get(BadgeAward,(user.id,badge_id))
            if not award:fail('Badge award not found.',404)
            award.seen_at=award.seen_at or now();db.commit()
            return {'ok':True}
    @app.get('/v1/leaderboard')
    def leaderboard(request:Request,locality:str=''):
        with SessionLocal() as db:
            current(request,db);return rankings(db,locality)[:100]

    @app.get('/v1/organizer/overview')
    def organizer_overview(request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            instant=datetime.now(timezone.utc)
            hosted=[p for p in db.scalars(select(Project).where(Project.owner_id==user.id)).all()
                    if not is_internal_container(p.state)]
            pending_applications=0
            pending_hour_claims=0
            at_risk_roles=0
            waitlist_waiting=0
            upcoming_events=0
            actions=[]
            for p in hosted:
                st=normalize(p.state)
                closed=is_closed(st)
                reqs=sum(1 for r in st['role_signups'] if r.get('status')=='requested')
                claims=sum(1 for c in (st.get('service_tracking') or {}).get('claims',[]) if c.get('status')=='submitted')
                pending_hour_claims+=claims
                title=st.get('title','Community effort')
                if claims:
                    actions.append({'id':f'claim:{p.id}','project_id':p.id,'title':title,'kind':'claims','count':claims,
                                    'label':f'{claims} hour claim{"s" if claims!=1 else ""} to review','tab':'host','target':'service-roster'})
                if st.get('starts_at') and not closed and datetime.fromisoformat(st['starts_at'])>instant:
                    upcoming_events+=1
                if closed:
                    continue
                pending_applications+=reqs
                wl=sum(sum(1 for q in b.get('queue',[]) if q.get('status') in {'waiting','offered'})
                       for b in st.get('waitlist',{}).values())
                waitlist_waiting+=wl
                rescue_gap=sum(max(0,inc.get('target',0)-sum(1 for o in inc.get('offers',[]) if o.get('status')=='accepted'))
                               for inc in (st.get('shift_rescue') or {}).get('incidents',[]) if inc.get('status')=='open')
                open_slots=0
                if not st.get('help_request'):
                    for role in st['roles']:
                        taken=sum(1 for s in st['role_signups'] if s.get('role_id')==role['id'] and s.get('status') in {'confirmed','attended'})
                        open_slots+=max(0,role.get('slots',0)-taken)
                at_risk_roles+=(rescue_gap if rescue_gap else open_slots)
                if reqs:
                    actions.append({'id':f'req:{p.id}','project_id':p.id,'title':title,'kind':'applications','count':reqs,
                                    'label':f'{reqs} volunteer application{"s" if reqs!=1 else ""} waiting','tab':'host','target':'lh-host-people'})
                if rescue_gap or (st.get('starts_at') and open_slots and datetime.fromisoformat(st['starts_at'])>instant):
                    gap=rescue_gap or open_slots
                    actions.append({'id':f'risk:{p.id}','project_id':p.id,'title':title,'kind':'at_risk','count':gap,
                                    'label':f'{gap} open shift place{"s" if gap!=1 else ""} needed','tab':'host','target':'lh-host-recovery'})
            return {
                'hosted_count':len(hosted),
                'pending_applications':pending_applications,
                'pending_hour_claims':pending_hour_claims,
                'at_risk_roles':at_risk_roles,
                'waitlist_waiting':waitlist_waiting,
                'upcoming_events':upcoming_events,
                'action_items':actions[:8],
            }

    @app.post('/v1/projects/{pid}/duplicate')
    def duplicate_opportunity(pid:str,request:Request):
        with SessionLocal() as db:
            user=current(request,db);rate(('community-create',user.id),20,3600)
            p=db.get(Project,pid)
            if not p:fail('Community opportunity not found.',404)
            if p.owner_id!=user.id:
                if not public_opportunity(db,p) and not db.get(Membership,(pid,user.id)):
                    fail('Community opportunity not found.',404)
                fail('Only the organizer can duplicate this opportunity.',403)
            s=normalize(p.state)
            if is_internal_container(s) or s.get('help_request') or s.get('microtask'):
                fail('Only community events and goals can be duplicated as drafts.',409)
            if user.email.endswith('@example.invalid') and not s.get('demo'):
                fail('Sign in to a full account to duplicate a real opportunity.',403)
            clean_loc={k:v for k,v in (s.get('location') or {}).items()
                       if k in {'venue','city','region','country','lat','lng'}}
            cloned_roles=[]
            for r in s['roles']:
                if str(r.get('id','')).startswith('delivery-') or r.get('delivery'):
                    continue
                cloned_roles.append(clone_role_config(r,uid()))
            cloned_supplies=[]
            cloned_policies={}
            for sup in s['supplies']:
                new_sup_id=uid()
                cloned_supplies.append({
                    'id':new_sup_id,
                    'title':sup['title'],
                    'description':sup.get('description',''),
                    'kind':sup.get('kind','donate'),
                    'quantity':sup.get('quantity',1),
                    'unit':sup.get('unit','items'),
                    **({'item_category':sup['item_category']} if sup.get('item_category') else {}),
                })
                policy=inventory.policy_for(s,sup['id'])
                if policy:cloned_policies[new_sup_id]=copy.deepcopy(policy)
            draft_body=CommunityDetails(
                title=('Copy of '+s['title'])[:100],
                goal=s['goal'],
                category=s['category'],
                starts_at=None,
                ends_at=None,
                timezone=s['timezone'],
                location=clean_loc,
                visibility='private',
                roles=cloned_roles,
                supplies=cloned_supplies,
            )
            draft_state=initial_community_state(
                CommunityCreate(**draft_body.model_dump(),demo=bool(s.get('demo'))),
                user,
                preferences(db,user.id),
            )
            if cloned_policies:draft_state['supply_policies']=cloned_policies
            event(draft_state,user,'duplicated configuration into a private draft')
            dup=Project(id=uid(),owner_id=user.id,join_code=uuid.uuid4().hex[:14],revision=0,state=draft_state)
            db.add(dup);db.flush();db.add(Membership(project_id=dup.id,user_id=user.id))
            db.commit()
            return output(dup,user)

    @app.get('/v1/me/applications')
    def my_applications(request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            instant=datetime.now(timezone.utc)
            is_sample=user.email.endswith('@example.invalid')
            projects=db.scalars(select(Project)).all()
            by_pid={p.id:p for p in projects}
            role_requests=[];confirmed_roles=[];waitlist_entries=[];pending_invitations=[];supply_pledges=[]
            for p in projects:
                s=normalize(p.state)
                if is_internal_container(s) or is_closed(s):continue
                if bool(s.get('demo'))!=is_sample:
                    if not (is_sample and db.get(Membership,(p.id,user.id))):continue
                if p.owner_id!=user.id and not public_opportunity(db,p) and not db.get(Membership,(p.id,user.id)):
                    continue
                roles_by_id={r['id']:r for r in s['roles']}
                sup_by_id={sup['id']:sup for sup in s['supplies']}
                for row in s['role_signups']:
                    if row['user_id']!=user.id:continue
                    role=roles_by_id.get(row['role_id'],{})
                    if row['status']=='requested':
                        role_requests.append({'project_id':p.id,'title':s['title'],'starts_at':s['starts_at'],'timezone':s['timezone'],
                                              'signup_id':row['id'],'role_id':row['role_id'],'role_title':role.get('title','Volunteer'),
                                              'status':'requested','created_at':row.get('created_at','')})
                    elif row['status']=='confirmed':
                        confirmed_roles.append({'project_id':p.id,'title':s['title'],'starts_at':s['starts_at'],'timezone':s['timezone'],
                                                'signup_id':row['id'],'role_id':row['role_id'],'role_title':role.get('title','Volunteer'),
                                                'status':'confirmed','checklist':list(role.get('checklist',[])),'private_code':row.get('private_code','')})
                for rid,bucket in s.get('waitlist',{}).items():
                    waiting_pos=0
                    for entry in bucket.get('queue',[]):
                        if entry.get('status')=='waiting':waiting_pos+=1
                        if entry.get('user_id')==user.id and entry.get('status') in {'waiting','offered'}:
                            waitlist_entries.append({'project_id':p.id,'title':s['title'],'starts_at':s['starts_at'],'timezone':s['timezone'],
                                                     'role_id':rid,'role_title':roles_by_id.get(rid,{}).get('title','Volunteer'),
                                                     'status':entry['status'],'position':waiting_pos if entry['status']=='waiting' else None,
                                                     'offer_expires_at':entry.get('offer_expires_at')})
                for pledge in s['supply_pledges']:
                    if pledge['user_id']==user.id and pledge.get('status') in {'pledged','review_pending','approved'}:
                        sup=sup_by_id.get(pledge['supply_id'],{})
                        supply_pledges.append({'project_id':p.id,'title':s['title'],'pledge_id':pledge['id'],
                                               'supply_id':pledge['supply_id'],'supply_title':sup.get('title','Supply'),
                                               'quantity':pledge['quantity'],'unit':sup.get('unit','items'),'status':pledge['status']})
            for inv in db.scalars(select(RoleInvitation).where(RoleInvitation.user_id==user.id,RoleInvitation.status=='invited')).all():
                p=by_pid.get(inv.project_id)
                if not p:continue
                s=normalize(p.state)
                if is_internal_container(s) or is_closed(s):continue
                dl=invitation_deadlines(s).get(inv.id)
                if expired(dl,instant):continue
                role=next((r for r in s['roles'] if r['id']==inv.role_id),{})
                pending_invitations.append({'invitation_id':inv.id,'project_id':p.id,'title':s['title'],
                                            'role_id':inv.role_id,'role_title':role.get('title','Volunteer'),'expires_at':dl})
            return {'role_requests':role_requests,'confirmed_roles':confirmed_roles,'waitlist_entries':waitlist_entries,
                    'pending_invitations':pending_invitations,'supply_pledges':supply_pledges}

    def _organizer_report_data(db,user,from_date:str='',to_date:str=''):
        from_d=None;to_d=None
        try:
            if from_date:from_d=date.fromisoformat(from_date.strip())
            if to_date:to_d=date.fromisoformat(to_date.strip())
        except ValueError:
            fail('Use YYYY-MM-DD for report date filters.')
        if from_d and to_d and from_d>to_d:
            fail('Choose an end date on or after the start date.')
        is_sample=user.email.endswith('@example.invalid')
        hosted=[p for p in db.scalars(select(Project).where(Project.owner_id==user.id)).all()
                if not is_internal_container(p.state) and bool(p.state.get('demo'))==is_sample]
        by_event=[];month_buckets={};matching_pids=[]
        tot_reg=tot_conf=tot_att=tot_min=tot_goods=tot_kits=0
        for p in hosted:
            s=normalize(p.state)
            fallback_stamp=(s.get('activity') or [{}])[-1].get('at') or service_stamp()
            local_day_str=record_service_date(s,fallback_stamp)
            proj_d=date.fromisoformat(local_day_str)
            if from_d and proj_d<from_d:continue
            if to_d and proj_d>to_d:continue
            matching_pids.append(p.id)
            view=service_host_view(db,p)
            vt=view['totals']
            slots_total=sum(r.get('slots',0) for r in s['roles'] if not r.get('delivery'))
            fill_pct=min(100,round(vt['confirmed']/slots_total*100)) if slots_total else 0
            tot_reg+=vt['registered'];tot_conf+=vt['confirmed'];tot_att+=vt['attended']
            tot_min+=vt['verified_minutes'];tot_goods+=vt['goods_received'];tot_kits+=vt['kits_completed']
            by_event.append({
                'project_id':p.id,'title':s['title'],'starts_at':s['starts_at'],'service_date_local':local_day_str,
                'registered':vt['registered'],'confirmed':vt['confirmed'],'attended':vt['attended'],
                'slots_total':slots_total,'fill_rate_pct':fill_pct,'verified_minutes':vt['verified_minutes'],
                'goods_received':vt['goods_received'],'kits_completed':vt['kits_completed'],
            })
            ym=proj_d.strftime('%Y-%m')
            mb=month_buckets.setdefault(ym,{'month':ym,'verified_minutes':0,'events_count':0})
            mb['verified_minutes']+=vt['verified_minutes'];mb['events_count']+=1
        vol_map={}
        if matching_pids:
            for c in db.scalars(select(Contribution).where(Contribution.project_id.in_(matching_pids),Contribution.minutes>0)).all():
                u=db.get(User,c.user_id)
                entry=vol_map.setdefault(c.user_id,{'user_id':c.user_id,'name':u.name if u else 'Volunteer','projects':set(),'verified_minutes':0})
                entry['projects'].add(c.project_id);entry['verified_minutes']+=c.minutes
        by_volunteer=sorted([
            {'user_id':v['user_id'],'name':v['name'],'events_attended':len(v['projects']),'verified_minutes':v['verified_minutes']}
            for v in vol_map.values()
        ],key=lambda row:(-row['verified_minutes'],row['name'].casefold()))
        with_slots=[e['fill_rate_pct'] for e in by_event if e['slots_total']>0]
        avg_fill=round(sum(with_slots)/len(with_slots)) if with_slots else 0
        by_event.sort(key=lambda e:e['starts_at'] or e['service_date_local'],reverse=True)
        by_month=[month_buckets[k] for k in sorted(month_buckets)]
        return {
            'totals':{
                'registered':tot_reg,'confirmed':tot_conf,'attended':tot_att,
                'verified_minutes':tot_min,'goods_received':tot_goods,'kits_completed':tot_kits,
                'avg_fill_rate_pct':avg_fill,
            },
            'by_event':by_event,'by_volunteer':by_volunteer,'by_month':by_month,
        }

    @app.get('/v1/organizer/reports')
    def organizer_reports(request:Request,from_date:str=Query(default='',max_length=16),to_date:str=Query(default='',max_length=16)):
        with SessionLocal() as db:
            user=current(request,db)
            return _organizer_report_data(db,user,from_date,to_date)

    @app.get('/v1/organizer/reports.csv')
    def organizer_reports_csv(request:Request,from_date:str=Query(default='',max_length=16),to_date:str=Query(default='',max_length=16)):
        with SessionLocal() as db:
            user=current(request,db)
            report=_organizer_report_data(db,user,from_date,to_date)
            return csv_response(
                ['opportunity_title','service_date_local','registered','confirmed','attended','slots_total','fill_rate_pct','verified_minutes','goods_received','kits_completed'],
                [[e['title'],e['service_date_local'],e['registered'],e['confirmed'],e['attended'],e['slots_total'],e['fill_rate_pct'],e['verified_minutes'],e['goods_received'],e['kits_completed']] for e in report['by_event']],
                'localhands-organizer-report.csv',
            )

    return create,community_action
