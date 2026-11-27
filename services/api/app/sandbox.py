"""Disposable demo accounts and scripted actors using the real application routes."""
import copy
from dataclasses import dataclass, field
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import Engine, URL

from .community import Action, CommunityCreate
from .community_domain import CleanModel, LOCALITIES, Preferences, normalize
from .db import Base, Contribution, Friendship, MemberShowcase, Membership, Project, ResourceOrganization, ResourcePublication, SessionLocal, User, UserProfile, sandbox_engine
from .ideas import Ballot, PollAnswer
from .delivery import fixture_clock
from .resource_map import Publish
from .equipment import AssetAction,AssetInput,ReservationInput
from .crews import CrewAction
from .event_staff import StaffAction
from .preparation import PreparationAction
from .partner_coordination import PartnerAction
from .recurrence_waitlist import SeriesCreate, WaitlistAction
from .recruitment import build_recruitment, pending_invitations, save_search_profile

COOKIE='localhands_sandbox'
COOKIE_PATH='/demo/v1' if os.getenv('LOCALHANDS_SHARED_DEMO')=='1' else '/'
TTL=4*3600
AREA=next(city for city in LOCALITIES if city['city']=='Claremont')
PEOPLE=(
    ('nora','Nora Reed',['Coordination','Logistics','Cooking']),
    ('maya','Maya Rivera',['Logistics','Outreach','Teaching']),
    ('alex','Alex Kim',['Programming','Design','Logistics','Transportation']),
    ('taylor','Taylor Morgan',['Carpentry','Gardening','Logistics']),
    ('priya','Priya Patel',['Carpentry','Gardening','Coordination']),
    ('jordan','Jordan Lee',['Programming','Teaching','Tutoring','3D printing']),
    ('sam','Sam Brooks',['Programming','Design','Transportation']),
    ('riley','Riley Chen',['Carpentry','Coordination']),
    ('jo','Jo Garcia',['Carpentry','Programming']),
)
IDEAS=('Make pantry pickup easier','Plant shade trees on the school walk','Repair the neighborhood garden beds','Run a free coding workshop')


class Start(CleanModel):
    name:str=Field(default='Demo Neighbor',min_length=2,max_length=60)


class Advance(CleanModel):
    project_id:str|None=Field(default=None,max_length=40)
    action:Literal['host_reply','verify_visit','send_signups','cancel_specialist','reply_to_invitation','wrap_hosted_event','confirm_map_receipt','review_map_organization','confirm_mission','verify_seeded_mission','setup_shift_rescue','setup_delivery','sandbox_delivery_pickup','sandbox_delivery_dropoff','setup_school_kit_drive','setup_equipment','equipment_lender_turn','setup_crew','crew_friend_reply','crew_host_review','crew_verify_visit','setup_outcome_review','setup_event_staff','staff_owner_upgrade','staff_owner_revoke','staff_invitee_reply','setup_connected_campaign','connected_prepare_submit','connected_prepare_withdraw','connected_prepare_replace','connected_offer_notebooks','setup_contribution_campaign','contribution_host_receive','contribution_host_pack','setup_recovery_rehearsal','recovery_cancel_specialist','recovery_invitee_decline','recovery_invitee_accept','setup_partner_coordination','partner_accept_link','partner_revoke_link','setup_recurring_waitlist','waitlist_cancel_confirmed','waitlist_expire_offer']


@dataclass
class Workspace:
    directory:TemporaryDirectory
    engine:Engine
    last_seen:float
    user_id:str=''
    user_token:str=''
    actors:dict=field(default_factory=dict)
    visit_id:str=''
    mission_id:str=''
    rescue_id:str=''
    delivery_id:str=''
    kit_drive_id:str=''
    equipment_id:str=''
    equipment_target_id:str=''
    crew_event_id:str=''
    outcome_project_id:str=''
    staff_event_id:str=''
    connected_campaign_id:str=''
    connected_preparation_id:str=''
    contribution_campaign_id:str=''
    recovery_event_id:str=''
    partner_campaign_id:str=''
    partner_target_id:str=''
    partner_link_id:str=''
    waitlist_event_id:str=''
    waitlist_series_id:str=''
    delivery_receipt_time:datetime|None=None
    inflight:int=0
    closed:bool=False
    lock:Lock=field(default_factory=Lock)


def install(app,current,rate,session_cookie,issue_session,community_create,community_action,save_ballot,resource_publish,
            equipment_create,equipment_reserve,equipment_action,crew_action,staff_action,preparation_action,
            partner_action=None,series_create=None,waitlist_action=None):
    entries={}
    guard=Lock()

    def close_entry(key):
        with guard:
            entry=entries.pop(key,None)
            if entry:entry.closed=True

    @app.middleware('http')
    async def select_sandbox(request,call_next):
        key=request.cookies.get(COOKIE)
        with guard:
            entry=entries.get(key)
            if entry:
                entry.last_seen=monotonic()
                entry.inflight+=1
        binding=sandbox_engine.set(entry.engine) if entry else None
        request.state.sandbox=entry
        try:
            response=await call_next(request)
            if key and request.method=='POST' and request.url.path=='/v1/auth/logout' and response.status_code==200:
                # The coordination workspace uses the shared sign-out route.
                close_entry(key)
                response.delete_cookie(COOKIE,path=COOKIE_PATH)
            return response
        finally:
            if binding is not None:
                sandbox_engine.reset(binding)
                with guard:
                    entry.inflight-=1
                    can_dispose=entry.closed and entry.inflight==0
                if can_dispose:
                    entry.engine.dispose()
                    entry.directory.cleanup()

    def actor_request(entry,actor_id):
        token=entry.user_token if actor_id==entry.user_id else entry.actors[actor_id][1]
        return Request({'type':'http','headers':[(b'cookie',f'{session_cookie}={token}'.encode())]})

    def perform(entry,project_id,actor_id,action,**data):
        with SessionLocal() as db:
            project=db.get(Project,project_id)
            if not project:raise HTTPException(404,'Opportunity not found in this sandbox.')
            revision=project.revision
        return community_action(project_id,Action(revision=revision,action=action,data=data),actor_request(entry,actor_id))

    def add_user(name,username,skills,response,searchable=False):
        with SessionLocal() as db:
            user=User(id=str(uuid4()),name=name,email=f'{username}@sandbox.localhands.test',password='disabled-sandbox-password')
            db.add(user);db.flush()
            prefs=Preferences(**AREA,skills=skills,discovery_locality=AREA['city'],onboarding_completed=True,
                              matching_opt_in=searchable,leaderboard_opt_in=True,public_profile=True,show_profile_locality=True)
            if username in {'riley','jo','alex'}:
                prefs.short_notice.enabled=True
                prefs.short_notice.categories=['Environment']
                prefs.short_notice.timezone='America/Los_Angeles'
            if username=='sam':
                prefs.delivery.enabled=True
                prefs.delivery.kilograms=40
                prefs.delivery.liters=100
            db.add(UserProfile(user_id=user.id,preferences=prefs.model_dump()))
            db.flush()
            save_search_profile(db,user,prefs)
            issue_session(db,user,response)
            return user.id

    def initialize(entry,body,response):
        entry.user_id=add_user(body.name,'guest',[],response)
        entry.user_token=response.headers['set-cookie'].split(';',1)[0].split('=',1)[1]
        for username,name,skills in PEOPLE:
            internal=Response()
            actor_id=add_user(name,username,skills,internal,searchable=True)
            # The session secret stays server-side. Only these seeded actors can respond to sandbox actions.
            header=internal.headers['set-cookie']
            entry.actors[actor_id]=(username,header.split(';',1)[0].split('=',1)[1])
        host=next(uid for uid,(name,_) in entry.actors.items() if name=='nora')
        now=datetime.now(timezone.utc)
        item=CommunityCreate(title='Pantry welcome shift',goal='Welcome neighbors, sort grocery bags and help keep the pantry pickup table moving.',
            category='Food & essentials',visibility='public',location={**AREA,'venue':'Claremont Community Pantry'},
            starts_at=now-timedelta(minutes=15),ends_at=now+timedelta(days=1),
            timezone='America/Los_Angeles',
            roles=[dict(id='welcome',title='Welcome table helper',minutes=60,slots=4,
                        description='Welcome visitors and prepare bags for pickup.'),
                   dict(id='driver',title='Pantry delivery driver',minutes=90,slots=1,skills=['Transportation'],
                        description='Move sealed food from the public collection point to the pantry with the host.')],
            supplies=[dict(id='milk',title='Shelf-stable milk',quantity=60,unit='boxes',item_category='Pantry food',
                           description='Sealed, unexpired shelf-stable boxes only. Drop off with the pantry team.')])
        entry.visit_id=community_create(item,actor_request(entry,host))['id']
        organizers={name:uid for uid,(name,_) in entry.actors.items()}
        map_entries=[(entry.visit_id,host,'Neighborhood Pantry','Pantry',34.10,-117.72,now+timedelta(hours=10),'normal',
                      'Use the staffed donation table during the pantry shift. The host will confirm receipt.')]
        for days,organizer,category,title,description,venue,skill in (
            (5,'priya','Environment','Maple Street garden workday',
             'Repair raised beds and clear the shared garden paths before the weekend.',
             'Maple Street Community Garden','Carpentry'),
            (7,'jordan','Education','Library coding lab',
             'Help students write their first program at a free beginner-friendly library workshop.',
             'Claremont Library','Programming'),
        ):
            start=now+timedelta(days=days)
            roles=[dict(id='specialist',title='Project mentor',description=description,minutes=90,slots=2,skills=[skill]),
                   dict(id='welcome',title='Welcome helper',description='Greet volunteers and help with check-in.',minutes=60,slots=3)]
            supplies=[]
            if organizer=='jordan':
                roles += [dict(id='maker',title='3D printing mentor',description='Help print classroom models at the library makerspace.',
                               minutes=75,slots=1,skills=['3D printing']),
                          dict(id='tutor',title='Beginner coding tutor',description='Help students debug their first small Python program.',
                               minutes=60,slots=1,skills=['Tutoring','Programming'])]
            else:
                roles.append(dict(id='first-aid',title='First aid station volunteer',description='Staff the scheduled event first aid table with the organizer.',
                                  minutes=90,slots=1,skills=['First aid'],credential='Current CPR and first aid certificate'))
                supplies.append(dict(id='tools',title='Hand trowels to lend',description='Clean hand tools with owner labels. Pick up at the end of the workday.',
                                     quantity=6,unit='tools',kind='lend',item_category='Tools and materials'))
            project=community_create(CommunityCreate(title=title,goal=description,category=category,visibility='public',
                location={**AREA,'venue':venue},starts_at=start,ends_at=start+timedelta(hours=2),
                timezone='America/Los_Angeles',
                roles=roles,supplies=supplies),
                actor_request(entry,organizers[organizer]))
            if organizer=='jordan':
                for helper in ('maya','sam'):
                    perform(entry,project['id'],organizers[helper],'request_role',role_id='welcome')
                    with SessionLocal() as db:
                        signup=db.get(Project,project['id']).state['role_signups'][-1]
                    perform(entry,project['id'],organizers[organizer],'confirm_role',signup_id=signup['id'])
            map_entries.append((project['id'],organizers[organizer],venue,'Library' if organizer=='jordan' else 'Community group',
                                34.10 if organizer=='jordan' else 34.09,-117.71 if organizer=='jordan' else -117.73,
                                start,'low','Check in with the host at the public venue during the scheduled session.'))
        for index,bot in enumerate(entry.actors):
            if bot!=host:
                ballot=[IDEAS[0],IDEAS[1],IDEAS[2+index%2]]
                save_ballot(Ballot(location=AREA,answers=[{'title':title,'note':f'I’d like to help with {title[0].lower()+title[1:]}.'}
                                                         for title in ballot]),actor_request(entry,bot))
        for index,bot in enumerate(uid for uid in entry.actors if uid!=host):
            if index>=2:break
            perform(entry,entry.visit_id,bot,'request_role',role_id='welcome')
            with SessionLocal() as db:
                signup=next(row for row in db.get(Project,entry.visit_id).state['role_signups'] if row['user_id']==bot)
            perform(entry,entry.visit_id,host,'confirm_role',signup_id=signup['id'])
            perform(entry,entry.visit_id,host,'attendance',signup_id=signup['id'],minutes=45+index*30)
        perform(entry,entry.visit_id,organizers['maya'],'pledge',supply_id='milk',quantity=18)
        with SessionLocal() as db:
            milk_pledge=db.get(Project,entry.visit_id).state['supply_pledges'][0]['id']
        perform(entry,entry.visit_id,host,'fulfill',pledge_id=milk_pledge)
        perform(entry,entry.visit_id,organizers['alex'],'pledge',supply_id='milk',quantity=12)
        with SessionLocal() as db:
            for project_id,owner,name,kind,lat,lng,expires,priority,logistics in map_entries:
                db.add(ResourceOrganization(owner_id=owner,name=name,kind=kind,website='',verified_at=now.isoformat()))
                db.flush()
                db.add(ResourcePublication(project_id=project_id,organization_id=owner,latitude=lat,longitude=lng,
                                           expires_at=expires.isoformat(),confirmed_at=now.isoformat(),
                                           priority=priority,logistics=logistics))
            db.add_all([
                MemberShowcase(user_id=host, about='I organize the Claremont pantry pickup and help new volunteers find a role.',
                               featured_badge_ids=[]),
                MemberShowcase(user_id=organizers['maya'], about='I like welcoming first-time volunteers and making busy pickup days easier for neighbors.',
                               featured_badge_ids=['first-step']),
                MemberShowcase(user_id=organizers['alex'], about='I help with pantry logistics and enjoy teaching beginner coding.',
                               featured_badge_ids=['first-step']),
            ])
            db.commit()
        perform(entry,entry.visit_id,host,'set_supply_policy',supply_id='milk',policy={
            'new_only':True,'unopened':True,'original_packaging':True,'minimum_days':7,
            'collection_hours':'Use the staffed pantry table during opening hours.',
            'substitutions':['Sealed shelf-stable oat milk'],
        })
        perform(entry,entry.visit_id,host,'set_pantry_campaign',title='Pantry pickup and restock',
                supply_ids=['milk'],role_ids=['welcome','driver'])
        mission=CommunityCreate(title='Proofread the pantry welcome flyer',
            goal='Make the pantry welcome flyer easier to read so neighbors can find the right hours and pickup information.',
            category='Food & essentials',visibility='public',timezone='America/Los_Angeles',
            roles=[dict(id='proofread',title='Flyer proofreader',description='Read the flyer for clarity and flag changes.',
                        minutes=45,slots=1)],
            microtask=dict(deliverable='A short list of edits for the pantry welcome flyer.',
                           checklist=['Use plain language','Preserve the pantry hours and contact details'],
                           due_at=now+timedelta(days=3),min_minutes=15,work_mode='remote',preferred_skills=['Design']))
        entry.mission_id=community_create(mission,actor_request(entry,host))['id']

        # Roadmap M2 & M3 seeds: 45-min no-cost transit-friendly Library Reading Buddies + shared orientation template
        jordan=organizers['jordan']
        tpl_id=str(uuid4())
        reading_tpl={
            'id':tpl_id,
            'organization_id':jordan,
            'organization_name':'Claremont Library',
            'title':'Reading-Helper Orientation',
            'role_scope':'reading-helper',
            'version':1,
            'orientation_material':'Review children-section check-in rules, calm read-aloud pacing, and where to store picture books after the session.',
            'questions':[{'id':'q1','prompt':'Briefly share why you enjoy helping young readers or tutoring.','required':True}],
            'completion_check':'I reviewed Claremont Library reading-helper safety and return procedures.',
            'linked_skills':['Tutoring'],
            'renewal_days':180,
            'created_at':now.isoformat(),
            'updated_at':now.isoformat(),
        }
        with SessionLocal() as db:
            cat_proj=Project(
                id=str(uuid4()),owner_id=jordan,join_code=f'intake-{uuid4().hex[:14]}',revision=0,
                state={'title':'Claremont Library intake catalog','goal':'Organization orientation catalog.','demo':False,'visibility':'private',
                       'org_intake_catalog':'v1','templates':[reading_tpl],'records':[],
                       'members':[{'id':jordan,'name':'Jordan Lee','role':'Host','skills':[],'capacity':480,'available':True,'opted_in':True,'color':0}],
                       'roles':[],'supplies':[],'role_signups':[],'supply_pledges':[],'announcements':[],'tasks':[],'assignments':[],'declines':[],'activity':[],'created_at':now.isoformat()},
            )
            db.add(cat_proj);db.flush();db.add(Membership(project_id=cat_proj.id,user_id=jordan));db.commit()

        for offset_days,suffix in ((4,'Session A'),(9,'Session B')):
            rb_start=now+timedelta(days=offset_days)
            community_create(CommunityCreate(
                title=f'Library after-school reading buddy ({suffix})',
                goal='Read picture books one-on-one with elementary students for 45 minutes in the children wing.',
                category='Education',visibility='public',timezone='America/Los_Angeles',
                starts_at=rb_start,ends_at=rb_start+timedelta(minutes=45),
                location={**AREA,'venue':'Claremont Library Children Wing'},
                roles=[dict(
                    id='buddy',title='Reading buddy helper',
                    description='Listen to young students read aloud and sign their reading bookmark.',
                    slots=2,minutes=45,skills=[],
                    commitment_type='one_off',participation_mode='onsite',
                    physical_tasks='Seated reading at library tables (no lifting)',
                    venue_access='Step-free main entrance, ground-floor reading tables',
                    transit_notes='Bus Route 12 stops across Harvard Ave (1-minute walk)',
                    equipment_provided='All picture books, timers, and bookmarks supplied at the desk',
                    expense_policy='no_cost',expense_note='No supplies or fees required',
                    intake_template_id=tpl_id,
                )],
                supplies=[],
            ),actor_request(entry,jordan))

        # Roadmap M5 seeds: Two simultaneous library branch events hosted by the sandbox user for multi-program recovery comparison
        branch_start=now+timedelta(days=12)
        branch_end=branch_start+timedelta(minutes=45)
        b1=community_create(CommunityCreate(
            title='North Branch Bookmobile Run',
            goal='Drive starter reading crates between the central hub and North Branch study tables.',
            category='Education',visibility='public',timezone='America/Los_Angeles',
            starts_at=branch_start,ends_at=branch_end,
            location={**AREA,'venue':'North Branch Library'},
            roles=[dict(id='driver',title='Bookmobile driver',description='Drive crate load safely before afternoon reading hour.',
                        slots=1,minutes=45,skills=['Transportation'],commitment_type='one_off',participation_mode='onsite',expense_policy='reimbursed')],
            supplies=[],
        ),actor_request(entry,entry.user_id))
        b2=community_create(CommunityCreate(
            title='South Branch Homework Kits',
            goal='Pack and sort library homework folders for South Branch afternoon pickup.',
            category='Education',visibility='public',timezone='America/Los_Angeles',
            starts_at=branch_start,ends_at=branch_end,
            location={**AREA,'venue':'South Branch Center'},
            roles=[dict(id='packer',title='Kit sorting packer',description='Organize labeled folders and pencil sets for pickup.',
                        slots=1,minutes=45,skills=['Logistics'],commitment_type='one_off',participation_mode='onsite',expense_policy='no_cost')],
            supplies=[],
        ),actor_request(entry,entry.user_id))
        with SessionLocal() as db:
            for bp_id in (b1['id'],b2['id']):
                bp=db.get(Project,bp_id)
                st=copy.deepcopy(bp.state)
                st['role_signups'].append({'id':str(uuid4()),'user_id':organizers['priya'],'name':'Priya Patel',
                                           'role_id':st['roles'][0]['id'],'status':'withdrawn','created_at':now.isoformat(),'withdrawal_reason':'Schedule changed'})
                bp.state=st;bp.revision+=1
            db.commit()

        # Roadmap M6 seed: Completed 5-kit library drive with host-reviewed Public Result Card ready for "Run this again"
        from .outcomes import build_result_card_payload
        from .mission_control import readiness
        drive_start=now-timedelta(days=2)
        drive=community_create(CommunityCreate(
            title='Completed 5-Kit Library Homework Drive',
            goal='Collect notebooks and pencil sets to assemble five verified take-home homework kits for students.',
            category='Education',visibility='public',timezone='America/Los_Angeles',
            starts_at=drive_start,ends_at=drive_start+timedelta(hours=2),
            location={**AREA,'venue':'Claremont Library'},
            roles=[dict(id='pack',title='Kit assembly team',description='Check completed homework packs at the desk.',
                        slots=1,minutes=60,skills=['Logistics'],commitment_type='one_off',participation_mode='onsite',expense_policy='no_cost')],
            supplies=[
                dict(id='nb',title='Notebooks',description='Wide-ruled notebooks',kind='donate',quantity=10,unit='notebooks',item_category='School supplies'),
                dict(id='pn',title='Pencils',description='Pack of 10 pencils',kind='donate',quantity=10,unit='packs',item_category='School supplies'),
            ],
        ),actor_request(entry,jordan))
        with SessionLocal() as db:
            dp=db.get(Project,drive['id'])
            ds=normalize(copy.deepcopy(dp.state))
            maya=organizers['maya']
            ds['members'].append({'id':maya,'name':'Maya Rivera','role':'Volunteer','skills':['Logistics'],'capacity':480,'available':True,'opted_in':True,'color':1})
            ds['role_signups']=[{'id':str(uuid4()),'user_id':maya,'name':'Maya Rivera','role_id':'pack','status':'attended','verified_minutes':60,'created_at':now.isoformat()}]
            ds['supply_pledges']=[
                {'id':str(uuid4()),'user_id':maya,'name':'Maya Rivera','supply_id':'nb','quantity':6,'pledged_quantity':6,'status':'fulfilled','created_at':now.isoformat(),'received_at':now.isoformat()},
                {'id':str(uuid4()),'user_id':organizers['sam'],'name':'Sam Brooks','supply_id':'pn','quantity':10,'pledged_quantity':10,'status':'fulfilled','created_at':now.isoformat(),'received_at':now.isoformat()},
            ]
            ds['kit_program']={
                'recipes':[{
                    'title':'Homework starter kits','target':5,'version':1,'packing_role_id':'pack',
                    'parts':[{'supply_id':'nb','per_kit':2},{'supply_id':'pn','per_kit':2}],
                    'at':now.isoformat(),
                }],
                'allocations':[{'id':str(uuid4()),'recipe_version':1,'status':'verified','quantity':3,'assembled':3,'at':now.isoformat(),'closed_at':now.isoformat()}],
            }
            db.add(Membership(project_id=dp.id,user_id=maya))
            db.add(Contribution(id=str(uuid4()),source_key=f'attendance:{dp.id}:{maya}',user_id=maya,project_id=dp.id,recorded_by=jordan,minutes=60,points=0,attendance=1,created_at=now.isoformat()))
            dp.state=ds
            db.flush()
            from .outcomes import evidence_snapshot
            _,snap_mc,ev_hash=evidence_snapshot(db,dp,readiness)
            ds=copy.deepcopy(dp.state)
            ds['outcome_reviews']={
                'history':[{'id':str(uuid4()),'decision':'partial','explanation':'Assembled 3 complete kits from 6 notebooks and 10 pencil packs; notebooks were the limiting item.',
                            'publish_explanation':True,'at':now.isoformat(),'reviewed_by':jordan,'revision':dp.revision,'evidence_hash':ev_hash,'snapshot':snap_mc}],
                'requests':{},
            }
            dp.state=ds
            db.flush()
            ds=copy.deepcopy(dp.state)
            ds['result_card']=build_result_card_payload(
                db,dp,readiness,
                '3 of 5 library homework kits checked & distributed',
                'Children desk confirmed students took home 3 full sets; next drive needs more notebooks per bundle.',
                True,
            )
            dp.state=ds
            dp.revision+=1
            db.commit()

    @app.post('/v1/sandbox/start')
    def start(body:Start,request:Request,response:Response):
        # A judging room can share one network address and open 30 demos together.
        rate(('sandbox-start',request.client.host),60,3600)
        directory=TemporaryDirectory(prefix='localhands-sandbox-')
        engine=create_engine(URL.create('sqlite',database=str(Path(directory.name)/'workspace.db')),
                             pool_size=1,connect_args={'timeout':10})
        entry=Workspace(directory,engine,monotonic(),inflight=1)
        with guard:
            for key,old in list(entries.items()):
                if not old.inflight and monotonic()-old.last_seen>TTL:
                    entries.pop(key);old.engine.dispose();old.directory.cleanup()
            if len(entries)>=48:
                directory.cleanup()
                raise HTTPException(503,'All practice spaces are in use. Try again later.')
            key=token_urlsafe(28)
            entries[key]=entry
        binding=sandbox_engine.set(engine)
        try:
            with engine.begin() as connection:
                # SQLite's driver does not implicitly begin a transaction for DDL.
                connection.exec_driver_sql('BEGIN')
                Base.metadata.create_all(connection,checkfirst=False)
            initialize(entry,body,response)
        except BaseException:
            with guard:entries.pop(key,None)
            engine.dispose();directory.cleanup()
            raise
        finally:
            sandbox_engine.reset(binding)
            with guard:entry.inflight-=1
        response.set_cookie(COOKIE,key,path=COOKIE_PATH,httponly=True,samesite='lax',max_age=TTL,secure=os.getenv('COOKIE_SECURE')=='true' or request.url.scheme=='https')
        return {'ok':True}

    @app.post('/v1/sandbox/exit')
    def exit_sandbox(request:Request,response:Response):
        close_entry(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE,path=COOKIE_PATH)
        response.delete_cookie(session_cookie,path=COOKIE_PATH)
        return {'ok':True}

    def active(request,db):
        entry=request.state.sandbox
        user=current(request,db,optional=True)
        if not entry or not user or user.id!=entry.user_id:raise HTTPException(404,'Open a sandbox to practice.')
        return entry

    def approve_fixture_org(entry,now,name):
        with SessionLocal() as db:
            org=db.get(ResourceOrganization,entry.user_id)
            if not org:
                org=ResourceOrganization(owner_id=entry.user_id,name=name,kind='Community group',website='')
                db.add(org)
            if not org.verified_at:
                org.verified_at=now.isoformat()
            db.commit()

    def create_rescue_example(entry,request):
        if entry.rescue_id:
            return entry.rescue_id
        now=datetime.now(timezone.utc)
        start=now+timedelta(hours=5)
        approve_fixture_org(entry,now,'Claremont Garden Neighbors')
        body=CommunityCreate(title='Repair the garden beds',goal='Replace loose boards on two raised beds so the garden is ready for the next planting day.',
            visibility='public',category='Environment',timezone='America/Los_Angeles',
            starts_at=start,ends_at=start+timedelta(hours=2),location={**AREA,'venue':'Maple Street Community Garden'},
            roles=[dict(id='repair',title='Raised bed repair crew',description='Use hand tools to refasten loose boards.',
                        minutes=90,slots=2,skills=['Carpentry'])])
        project=community_create(body,request)
        pid=project['id']
        team={name:vid for vid,(name,_) in entry.actors.items()}
        for name in ('taylor','priya'):
            volunteer=team[name]
            perform(entry,pid,volunteer,'request_role',role_id='repair')
            with SessionLocal() as db:
                p=db.get(Project,pid)
                revision=p.revision
                signup=next(row['id'] for row in p.state['role_signups'] if row['user_id']==volunteer)
            community_action(pid,Action(revision=revision,action='confirm_role',data={'signup_id':signup}),request)
        with SessionLocal() as db:
            revision=db.get(Project,pid).revision
        community_action(pid,Action(revision=revision,action='configure_shift_rescue',data={'enabled':True}),request)
        entry.rescue_id=pid
        return pid

    def create_delivery_example(entry,request):
        if entry.delivery_id:return entry.delivery_id
        now=datetime.now(timezone.utc)
        pickup=now+timedelta(hours=2)
        dropoff=pickup+timedelta(hours=1)
        approve_fixture_org(entry,now,'Claremont Library Neighbors')
        project=community_create(CommunityCreate(title='Boxed school kits for the library',
            goal='Collect unopened and complete boxed school supply kits for the library’s back-to-school table.',
            category='Education',visibility='public',timezone='America/Los_Angeles',
            location={**AREA,'venue':'Claremont Library service desk'},
            supplies=[dict(id='kits',title='Boxed school supply kits',description='Clean, complete kits in unopened boxes.',
                           quantity=30,unit='kits',item_category='School supplies')]),request)
        pid=project['id']
        resource_publish(pid,Publish(revision=project['revision'],expires_at=now+timedelta(days=2),priority='normal',
            logistics='The library service desk accepts approved donations.',public_location=True),request)
        donor=next(vid for vid,(name,_) in entry.actors.items() if name=='nora')
        perform(entry,pid,donor,'pledge',supply_id='kits',quantity=20)
        with SessionLocal() as db:
            pledge=db.get(Project,pid).state['supply_pledges'][0]['id']
        perform(entry,pid,donor,'propose_delivery',request_id=str(uuid4()),pledge_id=pledge,
            pickup_city='Claremont',pickup_site='Fictional pantry loading desk, 250 Cedar Street',
            pickup_start=pickup.isoformat(),pickup_end=(pickup+timedelta(minutes=15)).isoformat(),
            dropoff_start=dropoff.isoformat(),dropoff_end=(dropoff+timedelta(minutes=30)).isoformat(),
            planning_minutes=25,kilograms=30,liters=80,lift_kilograms=10,
            public_staffed_pickup=True,lawful_packaged_goods=True)
        entry.delivery_id=pid
        return pid

    def delivery_handoffs(entry,action):
        with SessionLocal() as db:
            project=db.get(Project,entry.delivery_id) if entry.delivery_id else None
            if not project:raise HTTPException(404,'Open the school kits delivery first.')
            job=project.state['delivery_jobs'][0]
            pid=project.id
        driver=job.get('driver_id')
        if driver not in entry.actors:raise HTTPException(409,'Invite a fictional driver and let them accept first.')
        pickup=action=='sandbox_delivery_pickup'
        expected='scheduled' if pickup else 'in_transit'
        if job['status']!=expected:raise HTTPException(409,'Complete the earlier delivery steps first.')
        token=fixture_clock.set(datetime.fromisoformat(job['pickup_start' if pickup else 'dropoff_start'])+timedelta(minutes=2))
        try:
            if pickup:
                perform(entry,pid,job['donor_id'],'donor_pickup',request_id=str(uuid4()),job_id=job['id'],quantity=18)
                perform(entry,pid,driver,'driver_pickup',request_id=str(uuid4()),job_id=job['id'],quantity=18)
            else:
                perform(entry,pid,driver,'driver_dropoff',request_id=str(uuid4()),job_id=job['id'],quantity=18)
                entry.delivery_receipt_time=fixture_clock.get()
        finally:
            fixture_clock.reset(token)

    def create_kit_example(entry,request):
        if entry.kit_drive_id:return entry.kit_drive_id
        now=datetime.now(timezone.utc)
        approve_fixture_org(entry,now,'Claremont Library Neighbors')
        project=community_create(CommunityCreate(title='School supply packing drive',
            goal='Collect pencils, folders, and notebooks, then pack complete starter kits at the library.',
            category='Education',visibility='public',timezone='America/Los_Angeles',
            location={**AREA,'venue':'Claremont Library service desk'},
            roles=[dict(id='pack',title='Kit packing helper',description='Assemble and check complete school kits.',minutes=60,slots=2)],
            supplies=[dict(id=sid,title=title,description=f'Clean, unused {title.lower()}.',quantity=quantity,
                           unit=title.lower(),item_category='School supplies') for sid,title,quantity in (
                               ('pencils','Pencils',100),('folders','Folders',40),('notebooks','Notebooks',40),
                           )]),request)
        pid=project['id']
        team={name:vid for vid,(name,_) in entry.actors.items()}
        for sid,quantity in [('pencils',100),('folders',40),('notebooks',8)]:
            perform(entry,pid,team['nora'],'pledge',supply_id=sid,quantity=quantity)
            with SessionLocal() as db:
                row=db.get(Project,pid);revision=row.revision
                pledge=row.state['supply_pledges'][-1]['id']
            community_action(pid,Action(revision=revision,action='fulfill',data={'pledge_id':pledge,'quantity':quantity}),request)
        perform(entry,pid,team['maya'],'pledge',supply_id='notebooks',quantity=16)
        with SessionLocal() as db:
            revision=db.get(Project,pid).revision
        configured=community_action(pid,Action(revision=revision,action='set_kit_recipe',data={
            'title':'Library starter kits','target':40,'packing_role_id':'pack',
            'parts':[{'supply_id':sid,'per_kit':count} for sid,count in [('pencils',2),('folders',1),('notebooks',1)]]}),request)
        resource_publish(pid,Publish(revision=configured['revision'],expires_at=now+timedelta(days=4),priority='normal',
            logistics='Bring unused goods to the library service desk.',public_location=True),request)
        entry.kit_drive_id=pid
        return pid

    def create_connected_example(entry,request):
        if entry.connected_campaign_id:return entry.connected_campaign_id
        instant=datetime.now(timezone.utc);approve_fixture_org(entry,instant,'Claremont Library Neighbors')
        people={name:vid for vid,(name,_) in entry.actors.items()}
        parent=community_create(CommunityCreate(title='Forty starter kits, one shared effort',
            goal='Prepare clear packing instructions and forty complete school starter kits for the library’s community table.',
            category='Education',visibility='public',timezone='America/Los_Angeles',location={**AREA,'venue':'Claremont Library public service desk'},
            roles=[dict(id='packing',title='Packing team guide',description='Help neighbors pack and check complete starter kits.',minutes=60,slots=1)],
            supplies=[dict(id=sid,title=title,description='New school supplies for complete starter kits.',quantity=qty,unit='sets',item_category='School supplies')
                for sid,title,qty in [('notebooks','Notebook sets',40),('pencils','Pencil sets',80),('folders','Folders',40)]]),request)
        pid=parent['id']
        for sid,amount in [('notebooks',8),('pencils',80),('folders',40)]:
            perform(entry,pid,people['nora'],'pledge',supply_id=sid,quantity=amount)
            with SessionLocal() as db:
                p=db.get(Project,pid);revision=p.revision;pledge=p.state['supply_pledges'][-1]['id']
            community_action(pid,Action(revision=revision,action='fulfill',data={'pledge_id':pledge}),request)
        perform(entry,pid,people['maya'],'pledge',supply_id='notebooks',quantity=16)
        perform(entry,pid,people['nora'],'request_role',role_id='packing')
        with SessionLocal() as db:
            p=db.get(Project,pid);revision=p.revision;signup=p.state['role_signups'][-1]['id']
        community_action(pid,Action(revision=revision,action='confirm_role',data={'signup_id':signup}),request)
        with SessionLocal() as db:revision=db.get(Project,pid).revision
        community_action(pid,Action(revision=revision,action='set_kit_recipe',data={'title':'Library starter kits','target':40,'packing_role_id':'packing',
            'parts':[{'supply_id':sid,'per_kit':per} for sid,per in [('notebooks',1),('pencils',2),('folders',1)]]}),request)
        child=community_create(CommunityCreate(title='Design the starter-kit packing guide',
            goal='Create a clear illustrated packing guide so library volunteers can assemble complete and consistent school kits.',
            category='Education',visibility='public',microtask={'work_mode':'remote','deliverable':'One accessible illustrated packing checklist.',
                'checklist':['Include one notebook set, two pencil sets and one folder','Use large readable labels and a final check step'],
                'due_at':instant+timedelta(days=2),'min_minutes':30},
            roles=[dict(id='guide',title='Packing guide designer',description='Create clear visual instructions for the school-kit team.',minutes=30,slots=1,skills=['Design'])]),request)
        perform(entry,child['id'],people['alex'],'request_role',role_id='guide')
        with SessionLocal() as db:
            revision=db.get(Project,pid).revision;source_revision=db.get(Project,child['id']).revision
        result=preparation_action(pid,PreparationAction(revision=revision,action='link',source_project_id=child['id'],source_revision=source_revision,
            reason='A clear illustrated guide helps every neighbor pack a complete kit.',blocks_kits=True,share_result=True,request_key=str(uuid4())),request)
        resource_publish(pid,Publish(revision=result['revision'],expires_at=instant+timedelta(days=4),priority='normal',
            logistics='Bring new supplies to the library service desk. The team confirms actual receipts.',public_location=True),request)
        entry.connected_campaign_id=pid;entry.connected_preparation_id=child['id']
        return pid

    def connected_actor_turn(entry,action):
        if not entry.connected_preparation_id:raise HTTPException(409,'Open the connected starter-kit campaign first.')
        with SessionLocal() as db:
            p=db.get(Project,entry.connected_preparation_id)
            signup=next((r for r in p.state['role_signups'] if r['status']=='confirmed' and r['user_id'] in entry.actors),None)
        if action=='connected_prepare_replace':
            sam=next(uid for uid,(name,_) in entry.actors.items() if name=='sam')
            perform(entry,p.id,sam,'request_role',role_id='guide')
        elif not signup:raise HTTPException(409,'Confirm the preparation volunteer’s place before letting them submit or withdraw.')
        elif action=='connected_prepare_submit':
            perform(entry,p.id,signup['user_id'],'submit_mission',signup_id=signup['id'],
                note='Completed a readable illustrated checklist: one notebook set, two pencil sets and one folder, plus the final packing check.')
        else:perform(entry,p.id,signup['user_id'],'withdraw_role',signup_id=signup['id'])

    def create_contribution_example(entry):
        if entry.contribution_campaign_id:return entry.contribution_campaign_id
        people={name:vid for vid,(name,_) in entry.actors.items()};owner=people['nora']
        p=community_create(CommunityCreate(title='Five welcome kits for new readers',
            goal='Combine notebook and pencil donations into five complete welcome kits at the library’s public service desk.',
            category='Education',visibility='public',location={**AREA,'venue':'Claremont Library public service desk'},
            roles=[dict(id='packing',title='Welcome kit packer',description='Pack and check five complete reader welcome kits.',minutes=30,slots=1)],
            supplies=[dict(id=sid,title=title,description='New, unopened school supplies for our reader welcome kits.',quantity=5,unit='sets',item_category='School supplies')
                for sid,title in [('notebooks','Notebook sets'),('pencils','Pencil sets')]]),actor_request(entry,owner))
        pid=p['id']
        for sid in ['notebooks','pencils']:
            perform(entry,pid,people['maya'],'pledge',supply_id=sid,quantity=2)
            with SessionLocal() as db:pledge=db.get(Project,pid).state['supply_pledges'][-1]['id']
            perform(entry,pid,owner,'fulfill',pledge_id=pledge)
            perform(entry,pid,owner,'set_supply_policy',supply_id=sid,policy={'new_only':True,'unopened':True,'original_packaging':False,
                'minimum_days':None,'collection_hours':'Bring requested supplies to the staffed library service desk.','substitutions':[]})
        perform(entry,pid,owner,'set_kit_recipe',title='Reader welcome kits',target=5,packing_role_id='packing',
            parts=[{'supply_id':sid,'per_kit':1} for sid in ['notebooks','pencils']])
        perform(entry,pid,people['sam'],'request_role',role_id='packing')
        with SessionLocal() as db:signup=db.get(Project,pid).state['role_signups'][-1]['id']
        perform(entry,pid,owner,'confirm_role',signup_id=signup)
        entry.contribution_campaign_id=pid
        return pid

    def contribution_host_turn(entry,packing):
        with SessionLocal() as db:
            p=db.get(Project,entry.contribution_campaign_id) if entry.contribution_campaign_id else None
            if not p:raise HTTPException(409,'Open the combined contribution scenario first.')
            pid,owner=p.id,p.owner_id
            offers=[r['id'] for r in p.state['supply_pledges'] if r['user_id']==entry.user_id and r['status']=='pledged']
            from .kits import projection
            kit=projection(p.state)
            signup=next((r for r in p.state['role_signups'] if r['status']=='confirmed'),None)
        if not packing:
            if not offers:raise HTTPException(409,'Review and offer the contribution plan before simulating receipt.')
            for pledge in offers:perform(entry,pid,owner,'fulfill',pledge_id=pledge)
        else:
            if not signup or kit['assembled'] or kit['can_reserve']<kit['target']:
                raise HTTPException(409,'Wait for all requested components to be received before packing the welcome kits.')
            perform(entry,pid,owner,'reserve_kits',quantity=kit['target'])
            with SessionLocal() as db:allocation=db.get(Project,pid).state['kit_program']['allocations'][-1]['id']
            perform(entry,pid,owner,'verify_kit_build',allocation_id=allocation,assembled=kit['target'],checked_complete=True)
            perform(entry,pid,owner,'attendance',signup_id=signup['id'],minutes=30)

    def create_equipment_example(entry,request):
        if entry.equipment_id:return entry.equipment_id
        instant=datetime.now(timezone.utc)
        approve_fixture_org(entry,instant,'Claremont Library Neighbors')
        lender=next(vid for vid,(name,_) in entry.actors.items() if name=='nora')
        item=equipment_create(AssetInput(title='Projector and screen',description='A working projector, tabletop screen, and labeled cables.',quantity=1,
            location={**AREA,'venue':'Claremont Pantry service desk'},
            terms='Keep the projector dry. Collect and return all cables at the staffed desk.'),actor_request(entry,lender))
        target=community_create(CommunityCreate(title='Projector for a neighborhood workshop',
            goal='Borrow a projector and screen for a free neighborhood skill-sharing workshop.',
            category='Education',visibility='public',location={**AREA,'venue':'Library workshop room'},
            supplies=[dict(id='projector',title='Projector and screen',kind='lend',quantity=1,unit='sets')]),request)
        equipment_reserve(item['id'],ReservationInput(target_project=target['id'],supply_id='projector',quantity=1,terms_accepted=True,
            starts_at=instant-timedelta(minutes=5),ends_at=instant+timedelta(hours=3),revision=item['revision']),request)
        entry.equipment_id=item['id'];entry.equipment_target_id=target['id']
        return entry.equipment_id

    def equipment_lender_turn(entry):
        with SessionLocal() as db:
            p=db.get(Project,entry.equipment_id) if entry.equipment_id else None
            if not p:raise HTTPException(409,'Open the equipment scenario first.')
            row=p.state['equipment_asset']['reservations'][0]
            status=row['status']
            action={'requested':'approve','approved':'checkout','return_pending':'confirm_return'}.get(status)
            if not action:raise HTTPException(409,'Wait for the borrower’s next equipment step.')
            body=AssetAction(revision=p.revision,action=action,reservation_id=row['id'],acknowledged=True,
                condition='The projector, screen, and labeled cables are present and working.')
            owner=p.owner_id
        equipment_action(entry.equipment_id,body,actor_request(entry,owner))

    def create_crew_example(entry):
        if entry.crew_event_id:return entry.crew_event_id
        people={name:vid for vid,(name,_) in entry.actors.items()}
        host=people['nora'];instant=datetime.now(timezone.utc)
        with SessionLocal() as db:
            for friend_id in (people['maya'],people['alex']):
                low,high=sorted((entry.user_id,friend_id))
                if not db.get(Friendship,(low,high)):
                    db.add(Friendship(low_id=low,high_id=high,requester_id=entry.user_id,status='accepted',changed_at=instant.isoformat(),blocked_by=[]))
            db.commit()
        project=community_create(CommunityCreate(title='Library kit-packing afternoon',
            goal='Pack school materials with a few friends at a supervised library volunteer table.',category='Education',visibility='public',
            timezone='America/Los_Angeles',starts_at=instant-timedelta(minutes=15),ends_at=instant+timedelta(hours=2),
            location={**AREA,'venue':'Claremont Library public volunteer table'},
            roles=[dict(id='pack',title='Kit packing team',description='Work alongside library staff to sort and pack school materials.',minutes=60,slots=5)]),actor_request(entry,host))
        entry.crew_event_id=project['id']
        return entry.crew_event_id

    def crew_actor_turn(entry,action):
        with SessionLocal() as db:
            project=db.get(Project,entry.crew_event_id) if entry.crew_event_id else None
            if not project:raise HTTPException(409,'Open the library crew scenario first.')
            pid=project.id;owner=project.owner_id
            if action=='crew_friend_reply':
                crew=next((c for c in project.state.get('event_crews',{}).get('crews',[]) if c['creator_id']==entry.user_id and c['status']=='open'),None)
                recipient=next((m for m in crew['members'] if m['status']=='invited' and m['user_id'] in entry.actors),None) if crew else None
                if not recipient:raise HTTPException(409,'Invite one of your fictional friends to your crew first.')
                crew_id=crew['id'];recipient_id=recipient['user_id'];revision=project.revision
            else:
                signup=next((r for r in project.state['role_signups'] if r['user_id']==entry.user_id and r['status']==('requested' if action=='crew_host_review' else 'confirmed')),None)
                if not signup:raise HTTPException(409,'Request a role, then have the host confirm it before verifying attendance.')
                signup_id=signup['id']
        if action=='crew_friend_reply':
            response=crew_action(pid,CrewAction(revision=revision,action='accept',crew_id=crew_id,consent=True,request_key=str(uuid4())),actor_request(entry,recipient_id))
            with SessionLocal() as db:revision=db.get(Project,pid).revision
            crew_action(pid,CrewAction(revision=revision,action='windows',crew_id=crew_id,windows=['first','middle'],request_key=str(uuid4())),actor_request(entry,recipient_id))
            return response
        perform(entry,pid,owner,'confirm_role' if action=='crew_host_review' else 'attendance',signup_id=signup_id,**({'minutes':60} if action=='crew_verify_visit' else {}))

    def create_outcome_example(entry,request):
        if entry.outcome_project_id:return entry.outcome_project_id
        instant=datetime.now(timezone.utc)
        approve_fixture_org(entry,instant,'Claremont Library Neighbors')
        project=community_create(CommunityCreate(title='Ten school starter packs',
            goal='Prepare ten notebook starter packs at the library and record the verified community result.',category='Education',visibility='public',
            timezone='America/Los_Angeles',location={**AREA,'venue':'Claremont Library service desk'},
            roles=[dict(id='pack',title='Pack checker',description='Check ten finished notebook packs at the library.',minutes=30,slots=1)],
            supplies=[dict(id='notebooks',title='Notebook packs',quantity=10,unit='packs',description='New notebook packs for students.',item_category='School supplies')]),request)
        people={name:vid for vid,(name,_) in entry.actors.items()};pid=project['id']
        perform(entry,pid,people['nora'],'request_role',role_id='pack')
        with SessionLocal() as db:
            row=db.get(Project,pid);signup_id=row.state['role_signups'][-1]['id'];revision=row.revision
        community_action(pid,Action(revision=revision,action='confirm_role',data={'signup_id':signup_id}),request)
        perform(entry,pid,people['maya'],'pledge',supply_id='notebooks',quantity=10)
        entry.outcome_project_id=pid
        return pid

    def create_staff_example(entry):
        if entry.staff_event_id:
            with SessionLocal() as db:
                p=db.get(Project,entry.staff_event_id)
                active_offer=any(r['user_id']==entry.user_id and r['status'] in {'invited','accepted'} for r in p.state.get('event_staff',{}).get('invitations',[]))
                owner,revision=p.owner_id,p.revision
            if not active_offer:
                staff_action(entry.staff_event_id,StaffAction(revision=revision,action='invite',user_id=entry.user_id,role='check_in',request_key=str(uuid4())),actor_request(entry,owner))
            return entry.staff_event_id
        people={name:vid for vid,(name,_) in entry.actors.items()}
        owner=people['nora'];instant=datetime.now(timezone.utc)
        with SessionLocal() as db:
            low,high=sorted((entry.user_id,owner))
            if not db.get(Friendship,(low,high)):
                db.add(Friendship(low_id=low,high_id=high,requester_id=owner,status='accepted',changed_at=instant.isoformat(),blocked_by=[]))
            db.commit()
        project=community_create(CommunityCreate(title='Library neighbors welcome afternoon',
            goal='Welcome neighbors at the library and coordinate a small school-supply packing team.',category='Education',visibility='public',
            timezone='America/Los_Angeles',starts_at=instant-timedelta(minutes=15),ends_at=instant+timedelta(hours=2),
            location={**AREA,'venue':'Claremont Library public volunteer desk'},
            roles=[dict(id='packing',title='Welcome and packing team',description='Welcome visitors and pack school materials alongside library staff.',minutes=60,slots=5)]),actor_request(entry,owner))
        pid=project['id'];perform(entry,pid,people['alex'],'request_role',role_id='packing')
        with SessionLocal() as db:signup_id=db.get(Project,pid).state['role_signups'][-1]['id']
        perform(entry,pid,owner,'confirm_role',signup_id=signup_id)
        perform(entry,pid,people['maya'],'request_role',role_id='packing')
        with SessionLocal() as db:revision=db.get(Project,pid).revision
        staff_action(pid,StaffAction(revision=revision,action='invite',user_id=entry.user_id,role='check_in',request_key=str(uuid4())),actor_request(entry,owner))
        entry.staff_event_id=pid
        return pid

    def staff_owner_turn(entry,upgrade):
        with SessionLocal() as db:
            p=db.get(Project,entry.staff_event_id) if entry.staff_event_id else None
            if not p:raise HTTPException(409,'Open the event staff scenario first.')
            offer=next((r for r in p.state.get('event_staff',{}).get('invitations',[]) if r['user_id']==entry.user_id and r['status'] in {'invited','accepted'}),None)
            if not offer:raise HTTPException(409,'There is no active staff offer or access.')
            if upgrade and (offer['role']!='check_in' or offer['status']!='accepted'):
                raise HTTPException(409,'Accept and try the check-in helper role before requesting a coordinator offer.')
            pid,owner,revision=p.id,p.owner_id,p.revision
        staff_action(pid,StaffAction(revision=revision,action='revoke',invitation_id=offer['id'],request_key=str(uuid4())),actor_request(entry,owner))
        if upgrade:
            with SessionLocal() as db:revision=db.get(Project,pid).revision
            staff_action(pid,StaffAction(revision=revision,action='invite',user_id=entry.user_id,role='coordinator',request_key=str(uuid4())),actor_request(entry,owner))

    def create_recovery_rehearsal(entry,request):
        if entry.recovery_event_id:
            return entry.recovery_event_id
        instant=datetime.now(timezone.utc)
        start=instant+timedelta(days=2)
        end=start+timedelta(hours=2)
        approve_fixture_org(entry,instant,'Claremont Neighborhood Guild')
        people={name:vid for vid,(name,_) in entry.actors.items()}
        # Book Jo on an overlapping event hosted by Jordan so Jo is unavailable by real schedule conflict.
        conflict=community_create(CommunityCreate(
            title='Community tool inventory check',
            goal='Inventory neighborhood carpentry tools and inspect safety handles at the tool shed.',
            category='Environment',visibility='public',timezone='America/Los_Angeles',
            starts_at=start,ends_at=end,location={**AREA,'venue':'Claremont Tool Shed'},
            roles=[dict(id='inventory',title='Tool inventory helper',description='Inspect and log shared tools.',minutes=90,slots=1,skills=['Carpentry'])]),
            actor_request(entry,people['jordan']))
        perform(entry,conflict['id'],people['jo'],'request_role',role_id='inventory')
        with SessionLocal() as db:
            c_signup=db.get(Project,conflict['id']).state['role_signups'][-1]['id']
        perform(entry,conflict['id'],people['jordan'],'confirm_role',signup_id=c_signup)

        project=community_create(CommunityCreate(
            title='Community repair & garden workday',
            goal='Repair raised garden beds, welcome neighbors, and share bilingual garden guides at the community garden.',
            category='Environment',visibility='public',timezone='America/Los_Angeles',
            starts_at=start,ends_at=end,location={**AREA,'venue':'Maple Street Community Garden'},
            roles=[
                dict(id='lead_carpenter',title='Lead carpentry coordinator',description='Lead raised bed repairs and check lumber safety.',minutes=90,slots=1,skills=['Carpentry']),
                dict(id='welcome',title='Welcome & tool check-in',description='Greet arriving neighbors and track shared tools.',minutes=60,slots=1),
                dict(id='translator',title='Bilingual neighborhood guide',description='Welcome bilingual families and share planting notes.',minutes=60,slots=1,skills=['Translation']),
            ],
            supplies=[dict(id='screws',title='Exterior wood screws',description='Unused boxes of exterior wood screws for raised beds.',kind='donate',quantity=4,unit='boxes',item_category='Tools and materials')]),
            request)
        pid=project['id']
        for actor_name,role_id in (('taylor','lead_carpenter'),('nora','welcome')):
            perform(entry,pid,people[actor_name],'request_role',role_id=role_id)
            with SessionLocal() as db:
                row=db.get(Project,pid);revision=row.revision;signup_id=row.state['role_signups'][-1]['id']
            community_action(pid,Action(revision=revision,action='confirm_role',data={'signup_id':signup_id}),request)
        perform(entry,pid,people['maya'],'pledge',supply_id='screws',quantity=2)
        with SessionLocal() as db:
            row=db.get(Project,pid);revision=row.revision;pledge_id=row.state['supply_pledges'][-1]['id']
        community_action(pid,Action(revision=revision,action='fulfill',data={'pledge_id':pledge_id}),request)
        entry.recovery_event_id=pid
        return pid

    def recovery_actor_turn(entry,action_name):
        if not entry.recovery_event_id:
            raise HTTPException(409,'Open the recovery rehearsal event first.')
        with SessionLocal() as db:
            project=db.get(Project,entry.recovery_event_id)
            if not project:
                raise HTTPException(404,'Recovery rehearsal event not found.')
            if action_name=='recovery_cancel_specialist':
                signup=next((s for s in project.state['role_signups'] if s['role_id']=='lead_carpenter' and s['status']=='confirmed' and s['user_id'] in entry.actors),None)
                if not signup:
                    raise HTTPException(409,'The specialist role is no longer confirmed.')
                actor_id,signup_id=signup['user_id'],signup['id']
            else:
                inv=next((row for row in pending_invitations(db,project) if row.user_id in entry.actors),None)
                if not inv:
                    raise HTTPException(409,'Send an invitation to a candidate backup first.')
                actor_id,inv_id=inv.user_id,inv.id
        if action_name=='recovery_cancel_specialist':
            perform(entry,entry.recovery_event_id,actor_id,'withdraw_role',signup_id=signup_id)
        elif action_name=='recovery_invitee_decline':
            perform(entry,entry.recovery_event_id,actor_id,'decline_role_invite',invitation_id=inv_id)
        else:
            perform(entry,entry.recovery_event_id,actor_id,'accept_role_invite',invitation_id=inv_id,availability_confirmed=True)

    def create_partner_rehearsal(entry, request):
        if entry.partner_campaign_id:
            return entry.partner_campaign_id
        instant = datetime.now(timezone.utc)
        approve_fixture_org(entry, instant, 'Claremont Library Friends')
        nora = next(uid for uid, (name, _) in entry.actors.items() if name == 'nora')
        maya = next(uid for uid, (name, _) in entry.actors.items() if name == 'maya')
        with SessionLocal() as db:
            org_b = db.get(ResourceOrganization, nora)
            if not org_b:
                db.add(ResourceOrganization(owner_id=nora, name='Claremont Bilingual Press', kind='Community group', website='https://example.invalid', verified_at=instant.isoformat()))
            elif not org_b.verified_at:
                org_b.verified_at = instant.isoformat()
            db.commit()
        start = instant + timedelta(days=3)
        end = start + timedelta(hours=2)
        parent = community_create(CommunityCreate(
            title='Neighborhood Literacy Fair',
            goal='Coordinate books, readers, and bilingual welcome guides with partner nonprofits.',
            category='Education', visibility='public', timezone='America/Los_Angeles',
            starts_at=start, ends_at=end, location={**AREA, 'venue': 'Claremont Library Lawn'},
            roles=[dict(id='table', title='Book table greeter', description='Welcome families at the lawn tent.', minutes=60, slots=2)],
        ), request)
        partner = community_create(CommunityCreate(
            title='Print 40 Bilingual Guides',
            goal='Partner print team prepares forty bilingual reading guides separately.',
            category='Education', visibility='public', timezone='America/Los_Angeles',
            starts_at=start, ends_at=end, location={**AREA, 'venue': 'Press Print Room'},
            roles=[dict(id='press', title='Print helper', description='Collate booklets.', minutes=60, slots=1)],
        ), actor_request(entry, nora))
        perform(entry, partner['id'], maya, 'request_role', role_id='press')
        with SessionLocal() as db:
            p_row = db.get(Project, partner['id'])
            sid = p_row.state['role_signups'][0]['id']
        perform(entry, partner['id'], nora, 'confirm_role', signup_id=sid)
        res = partner_action(parent['id'], PartnerAction(
            action='invite', partner_project_id=partner['id'],
            agreed_scope='Deliver 40 bilingual welcome guides cleanly via reciprocal consent.',
            agreed_quantity=1, blocks_kits=False, request_key=str(uuid4()),
        ), request)
        entry.partner_campaign_id = parent['id']
        entry.partner_target_id = partner['id']
        entry.partner_link_id = res['link_id']
        return parent['id']

    def create_waitlist_rehearsal(entry, request):
        if entry.waitlist_event_id:
            return entry.waitlist_event_id
        instant = datetime.now(timezone.utc)
        first = instant + timedelta(days=4)
        sres = series_create(SeriesCreate(
            title='Weekly Tool Shed Lending Shift',
            goal='Inspect returned neighborhood tools and check out weekend lending kits.',
            category='Neighborhood', visibility='public', timezone='America/Los_Angeles',
            first_start=first, duration_minutes=90, frequency='weekly', count=3,
            location={**AREA, 'venue': 'Claremont Tool Shed'},
            roles=[dict(id='steward', title='Tool steward', description='Log tool loans cleanly.', minutes=90, slots=1)],
        ), request)
        pid = sres['occurrences'][0]['id']
        entry.waitlist_series_id = sres['series_id']
        entry.waitlist_event_id = pid
        people = {name: vid for vid, (name, _) in entry.actors.items()}
        perform(entry, pid, people['taylor'], 'request_role', role_id='steward')
        with SessionLocal() as db:
            row = db.get(Project, pid)
            rev = row.revision
            sid = row.state['role_signups'][-1]['id']
        community_action(pid, Action(revision=rev, action='confirm_role', data={'signup_id': sid}), request)
        waitlist_action(pid, WaitlistAction(action='join', role_id='steward'), actor_request(entry, people['maya']))
        waitlist_action(pid, WaitlistAction(action='join', role_id='steward'), actor_request(entry, people['priya']))
        return pid

    @app.get('/v1/sandbox')
    def state(request:Request):
        with SessionLocal() as db:
            entry=active(request,db)
            visit=db.get(Project,entry.visit_id)
            signup=next((s['status'] for s in visit.state['role_signups'] if s['user_id']==entry.user_id and s['status']!='withdrawn'),None)
            hosted=[dict(id=p.id,title=p.state['title']) for p in db.scalars(select(Project).where(Project.owner_id==entry.user_id))
                    if p.state.get('starts_at') and p.state.get('roles') and not p.state.get('help_request') and not p.state['demo']]
            ballot=db.scalar(select(PollAnswer.rank).where(PollAnswer.user_id==entry.user_id).limit(1))
            neighbors=[{'id':uid,'name':name} for uid,name in db.execute(select(User.id,User.name)
                       .where(User.id.in_(entry.actors)).order_by(User.name))]
            organization=db.get(ResourceOrganization,entry.user_id)
            pantry_pledge_pending=any(p['user_id']==entry.user_id and p['status']=='pledged'
                                     for p in visit.state['supply_pledges'])
            mission=db.get(Project,entry.mission_id)
            mission_signup=next((row for row in mission.state['role_signups'] if row['user_id']==entry.user_id and row['status']!='withdrawn'),None)
            mission_status=(mission.state.get('mission_work',{}).get(mission_signup['id'],{}).get('status') or mission_signup['status']) if mission_signup else None
            delivery=db.get(Project,entry.delivery_id) if entry.delivery_id else None
            trip=delivery.state['delivery_jobs'][0] if delivery else None
            pending_driver=bool(delivery and pending_invitations(db,delivery))
            staff_event=db.get(Project,entry.staff_event_id) if entry.staff_event_id else None
            staff_offer=next((r for r in staff_event.state.get('event_staff',{}).get('invitations',[]) if r['user_id']==entry.user_id and r['status'] in {'invited','accepted'}),None) if staff_event else None
            preparation=db.get(Project,entry.connected_preparation_id) if entry.connected_preparation_id else None
            preparation_signup=next((r for r in preparation.state['role_signups'] if r['status'] in {'requested','confirmed','attended'}),None) if preparation else None
            from .inventory import supply_quantities
            connected=db.get(Project,entry.connected_campaign_id) if entry.connected_campaign_id else None
            notebook_gap=supply_quantities(connected.state)['notebooks']['available'] if connected else 0
            contribution=db.get(Project,entry.contribution_campaign_id) if entry.contribution_campaign_id else None
            contribution_pending=bool(contribution and any(r['user_id']==entry.user_id and r['status']=='pledged' for r in contribution.state['supply_pledges']))
            contribution_received=bool(contribution and any(r['user_id']==entry.user_id and r['status']=='fulfilled' for r in contribution.state['supply_pledges']))
            contribution_packed=sum(r.get('assembled',0) for r in contribution.state.get('kit_program',{}).get('allocations',[]) if r['status']=='verified') if contribution else 0
            preparation_status=(preparation.state.get('mission_work',{}).get(preparation_signup['id'],{}).get('status') or preparation_signup['status']) if preparation_signup else None
            equipment=db.get(Project,entry.equipment_id) if entry.equipment_id else None
            loan=equipment.state['equipment_asset']['reservations'][0] if equipment else None
            rec=db.get(Project,entry.recovery_event_id) if entry.recovery_event_id else None
            rec_lead_confirmed=bool(rec and any(r['role_id']=='lead_carpenter' and r['status'] in {'confirmed','attended'} for r in rec.state['role_signups']))
            rec_withdrawn=bool(rec and any(r['role_id']=='lead_carpenter' and r['status']=='withdrawn' for r in rec.state['role_signups']))
            rec_pending=bool(rec and any(inv.user_id in entry.actors for inv in pending_invitations(db,rec)))
            rec_stage=('replaced' if rec_lead_confirmed and rec_withdrawn else 'ready' if rec_lead_confirmed else 'invited' if rec_pending else 'canceled' if rec_withdrawn else 'unfilled') if rec else None
            partner_p=db.get(Project,entry.partner_campaign_id) if entry.partner_campaign_id else None
            partner_row=next((r for r in (partner_p.state.get('partner_links',{}).get('links',[])) if r.get('id')==entry.partner_link_id),None) if partner_p else None
            wl_p=db.get(Project,entry.waitlist_event_id) if entry.waitlist_event_id else None
            wl_q=(wl_p.state.get('waitlist',{}).get('steward',{}).get('queue',[])) if wl_p else []
            wl_stage='offered' if any(q.get('status')=='offered' for q in wl_q) else ('ready' if wl_p else None)
            return {'visit_id':entry.visit_id,'visit_status':signup,'ballot_saved':ballot is not None,
                    'hosted':hosted,'neighbors':neighbors,'pantry_pledge_pending':pantry_pledge_pending,
                    'mission_id':entry.mission_id,'mission_status':mission_status,
                    'delivery_id':entry.delivery_id or None,'delivery_status':trip['status'] if trip else None,
                    'delivery_driver_pending':pending_driver,'delivery_dropoff_recorded':bool(entry.delivery_receipt_time),
                    'equipment_id':entry.equipment_id or None,'equipment_status':loan['status'] if loan else None,
                    'equipment_checkout_ack':bool(loan and loan.get('checkout_ack')),
                    'crew_event_id':entry.crew_event_id or None,'outcome_project_id':entry.outcome_project_id or None,
                    'staff_event_id':entry.staff_event_id or None,'staff_status':staff_offer['status'] if staff_offer else None,'staff_role':staff_offer['role'] if staff_offer else None,
                    'connected_campaign_id':entry.connected_campaign_id or None,'connected_preparation_id':entry.connected_preparation_id or None,'connected_preparation_status':preparation_status,'connected_notebook_gap':notebook_gap,
                    'contribution_campaign_id':entry.contribution_campaign_id or None,'contribution_pending':contribution_pending,'contribution_received':contribution_received,'contribution_packed':contribution_packed,
                    'recovery_event_id':entry.recovery_event_id or None,'recovery_stage':rec_stage,'recovery_has_pending_invite':rec_pending,
                    'partner_campaign_id':entry.partner_campaign_id or None,'partner_link_status':partner_row['status'] if partner_row else None,
                    'waitlist_event_id':entry.waitlist_event_id or None,'waitlist_stage':wl_stage,
                    'organization_review_pending':bool(organization and not organization.verified_at)}

    @app.post('/v1/sandbox/advance')
    def advance(body:Advance,request:Request):
        with SessionLocal() as db:
            entry=active(request,db)
        with entry.lock:
            if body.action=='setup_partner_coordination':
                return {'ok':True,'project_id':create_partner_rehearsal(entry,request)}
            if body.action in {'partner_accept_link','partner_revoke_link'}:
                if not entry.partner_campaign_id or not entry.partner_link_id:
                    raise HTTPException(409,'Open the partner coordination rehearsal first.')
                nora=next(uid for uid,(name,_) in entry.actors.items() if name=='nora')
                partner_action(entry.partner_target_id,PartnerAction(
                    action='accept' if body.action=='partner_accept_link' else 'revoke',
                    link_id=entry.partner_link_id,parent_project_id=entry.partner_campaign_id,
                    reason='Printing schedule shifted; releasing link cleanly.',request_key=str(uuid4()),
                ),actor_request(entry,nora))
                return {'ok':True,'project_id':entry.partner_campaign_id}
            if body.action=='setup_recurring_waitlist':
                return {'ok':True,'project_id':create_waitlist_rehearsal(entry,request)}
            if body.action=='waitlist_cancel_confirmed':
                if not entry.waitlist_event_id:raise HTTPException(409,'Open the recurring waitlist rehearsal first.')
                with SessionLocal() as db:
                    row=db.get(Project,entry.waitlist_event_id)
                    confirmed=next((s for s in row.state['role_signups'] if s['status']=='confirmed'),None)
                    if not confirmed:raise HTTPException(409,'No confirmed shift helper to cancel.')
                perform(entry,entry.waitlist_event_id,confirmed['user_id'],'withdraw_role',signup_id=confirmed['id'])
                return {'ok':True,'project_id':entry.waitlist_event_id}
            if body.action=='waitlist_expire_offer':
                if not entry.waitlist_event_id:raise HTTPException(409,'Open the recurring waitlist rehearsal first.')
                with SessionLocal() as db:
                    row=db.get(Project,entry.waitlist_event_id)
                    st=normalize(row.state)
                    import copy as _cp
                    st2=_cp.deepcopy(st)
                    changed=False
                    for q in st2.get('waitlist',{}).get('steward',{}).get('queue',[]):
                        if q.get('status')=='offered':
                            q['expires_at']=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
                            changed=True
                    if not changed:raise HTTPException(409,'Cancel the confirmed helper first so an offer is active.')
                    row.state=st2
                    db.commit()
                waitlist_action(entry.waitlist_event_id,WaitlistAction(action='sweep'),request)
                return {'ok':True,'project_id':entry.waitlist_event_id}
            if body.action=='setup_recovery_rehearsal':
                return {'ok':True,'project_id':create_recovery_rehearsal(entry,request)}
            if body.action in {'recovery_cancel_specialist','recovery_invitee_decline','recovery_invitee_accept'}:
                recovery_actor_turn(entry,body.action)
                return {'ok':True,'project_id':entry.recovery_event_id}
            if body.action=='setup_contribution_campaign':
                return {'ok':True,'project_id':create_contribution_example(entry)}
            if body.action in {'contribution_host_receive','contribution_host_pack'}:
                contribution_host_turn(entry,body.action=='contribution_host_pack')
                return {'ok':True,'project_id':entry.contribution_campaign_id}
            if body.action=='setup_connected_campaign':
                return {'ok':True,'project_id':create_connected_example(entry,request)}
            if body.action=='connected_offer_notebooks':
                if not entry.connected_campaign_id:raise HTTPException(409,'Open the connected starter-kit campaign first.')
                nora=next(uid for uid,(name,_) in entry.actors.items() if name=='nora')
                perform(entry,entry.connected_campaign_id,nora,'pledge',supply_id='notebooks',quantity=16)
                return {'ok':True,'project_id':entry.connected_campaign_id}
            if body.action in {'connected_prepare_submit','connected_prepare_withdraw','connected_prepare_replace'}:
                connected_actor_turn(entry,body.action)
                return {'ok':True,'project_id':entry.connected_preparation_id,'campaign_id':entry.connected_campaign_id}
            if body.action=='staff_invitee_reply':
                with SessionLocal() as db:
                    p=db.get(Project,body.project_id) if body.project_id else None
                    if not p or p.owner_id!=entry.user_id:
                        raise HTTPException(403,'Choose an event you host in this sandbox.')
                    offer=next((r for r in p.state.get('event_staff',{}).get('invitations',[]) if r['status']=='invited' and r['user_id'] in entry.actors),None)
                    if not offer:raise HTTPException(409,'Invite a fictional participant or friend to help staff this event first.')
                    pid,revision=p.id,p.revision
                staff_action(pid,StaffAction(revision=revision,action='accept',invitation_id=offer['id'],consent=True,request_key=str(uuid4())),actor_request(entry,offer['user_id']))
                return {'ok':True,'project_id':pid}
            if body.action=='setup_event_staff':
                return {'ok':True,'project_id':create_staff_example(entry)}
            if body.action in {'staff_owner_upgrade','staff_owner_revoke'}:
                staff_owner_turn(entry,body.action=='staff_owner_upgrade')
                return {'ok':True,'project_id':entry.staff_event_id}
            if body.action=='setup_crew':
                return {'ok':True,'project_id':create_crew_example(entry)}
            if body.action=='setup_outcome_review':
                return {'ok':True,'project_id':create_outcome_example(entry,request)}
            if body.action in {'crew_friend_reply','crew_host_review','crew_verify_visit'}:
                crew_actor_turn(entry,body.action)
                return {'ok':True,'project_id':entry.crew_event_id}
            if body.action=='setup_shift_rescue':
                return {'ok':True,'project_id':create_rescue_example(entry,request)}
            if body.action=='setup_delivery':
                return {'ok':True,'project_id':create_delivery_example(entry,request)}
            if body.action=='setup_school_kit_drive':
                return {'ok':True,'project_id':create_kit_example(entry,request)}
            if body.action=='setup_equipment':
                return {'ok':True,'equipment_id':create_equipment_example(entry,request)}
            if body.action=='equipment_lender_turn':
                equipment_lender_turn(entry)
                return {'ok':True,'equipment_id':entry.equipment_id}
            if body.action in {'sandbox_delivery_pickup','sandbox_delivery_dropoff'}:
                delivery_handoffs(entry,body.action)
                return {'ok':True}
            if body.action in {'confirm_mission','verify_seeded_mission'}:
                with SessionLocal() as db:
                    mission=db.get(Project,entry.mission_id)
                    host=mission.owner_id
                    status='requested' if body.action=='confirm_mission' else 'confirmed'
                    signup=next((row for row in mission.state['role_signups'] if row['user_id']==entry.user_id and row['status']==status),None)
                    if not signup:raise HTTPException(409,'Request a place or submit your work before asking the host to review.')
                if body.action=='confirm_mission':
                    perform(entry,entry.mission_id,host,'confirm_role',signup_id=signup['id'])
                else:
                    perform(entry,entry.mission_id,host,'verify_mission',signup_id=signup['id'],minutes=30,checklist_confirmed=True)
                return {'ok':True}
            if body.action=='review_map_organization':
                with SessionLocal() as db:
                    org=db.get(ResourceOrganization,entry.user_id)
                    if not org:raise HTTPException(409,'Submit a practice organization first.')
                    org.verified_at=datetime.now(timezone.utc).isoformat()
                    db.commit()
                return {'ok':True}
            if body.action=='confirm_map_receipt':
                with SessionLocal() as db:
                    project=db.get(Project,entry.visit_id)
                    pledges=[p['id'] for p in project.state['supply_pledges'] if p['user_id']==entry.user_id and p['status']=='pledged']
                    owner=project.owner_id
                if not pledges:raise HTTPException(409,'Pledge supplies for the pantry first.')
                perform(entry,entry.visit_id,owner,'fulfill',pledge_id=pledges[0])
                return {'ok':True}
            if body.action in {'host_reply','verify_visit'}:
                with SessionLocal() as db:
                    visit=db.get(Project,entry.visit_id)
                    signup=next((s for s in visit.state['role_signups'] if s['user_id']==entry.user_id and
                                 s['status'] in {'requested','confirmed','attended'}),None)
                    owner=visit.owner_id
                if body.action=='host_reply' and signup and signup['status']=='requested':
                    perform(entry,entry.visit_id,owner,'confirm_role',signup_id=signup['id'])
                    perform(entry,entry.visit_id,owner,'announce',subject='Meet at the pantry check-in table',
                            body='Enter through the front doors and look for the green sign. Please bring a reusable water bottle.',
                            audience='people',user_ids=[entry.user_id])
                elif body.action=='verify_visit' and signup and signup['status']=='confirmed':
                    perform(entry,entry.visit_id,owner,'attendance',signup_id=signup['id'],minutes=60)
                else:raise HTTPException(409,'Request a place and get it confirmed first.')
                return {'ok':True}
            with SessionLocal() as db:
                project=db.get(Project,body.project_id) if body.project_id else None
                delivery_reply=body.action=='reply_to_invitation' and body.project_id==entry.delivery_id
                if not project or project.owner_id!=entry.user_id or (not project.state.get('starts_at') and not delivery_reply) or project.state.get('help_request'):
                    raise HTTPException(404,'Choose a dated event you created.')
                p=normalize(project.state)
                pid=project.id
                if body.action=='send_signups':
                    if p['role_signups']:raise HTTPException(409,'Open your existing signups in the hosting panel.')
                    run=build_recruitment(db,project,p,project.revision)
                    matches=[row for row in run['candidates'] if row['user_id'] in entry.actors]
                    roles=sorted(p['roles'],key=lambda r:not r['skills'])
                    used=set()
                    choices=[]
                    for role in roles[:2]:
                        best=next((m for m in matches if m['role_id']==role['id'] and m['user_id'] not in used),None)
                        if best:
                            used.add(best['user_id'])
                            choices.append(best)
                    if not choices:raise HTTPException(409,'Use a Claremont template with one of the sandbox skills.')
                elif body.action=='cancel_specialist':
                    skilled={r['id'] for r in p['roles'] if r['skills']}
                    cancelled=next((s for s in p['role_signups'] if s['role_id'] in skilled and
                                    s['status']=='confirmed' and s['user_id'] in entry.actors),None)
                    if not cancelled:raise HTTPException(409,'Confirm a fictional volunteer in a skilled role first.')
                elif body.action=='reply_to_invitation':
                    invitation=next((row for row in pending_invitations(db,project) if row.user_id in entry.actors),None)
                    if not invitation:raise HTTPException(409,'Send an invitation to an eligible neighbor first.')
                    invited_id,invitation_id=invitation.user_id,invitation.id
                else:
                    attendees=[s for s in p['role_signups'] if s['status']=='confirmed' and s['user_id'] in entry.actors]
                    if attendees and datetime.fromisoformat(p['starts_at'])>datetime.now(timezone.utc):
                        p['starts_at']=(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()
                        p['ends_at']=(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()
                        result=db.execute(update(Project).where(Project.id==pid,Project.revision==project.revision)
                                          .values(state=p,revision=project.revision+1))
                        if not result.rowcount:raise HTTPException(409,'The event changed. Refresh and try again.')
                        db.commit()
                    elif not attendees and not any(s['status']=='attended' for s in p['role_signups']):
                        raise HTTPException(409,'Confirm at least one participant before finishing the event.')
            if body.action=='send_signups':
                for choice in choices:perform(entry,pid,choice['user_id'],'request_role',role_id=choice['role_id'])
            elif body.action=='cancel_specialist':
                perform(entry,pid,cancelled['user_id'],'withdraw_role',signup_id=cancelled['id'])
            elif body.action=='reply_to_invitation':
                perform(entry,pid,invited_id,'accept_role_invite',invitation_id=invitation_id,availability_confirmed=True,delivery_instructions_ack=delivery_reply)
            return {'ok':True}
