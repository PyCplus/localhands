import os, secrets, hashlib, hmac, time, uuid, copy, re
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, text, update, delete
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from .db import SessionLocal, User, Session, Project, Membership, UserProfile, AuthIdentity, NotificationEmail, resource_map_available, skill_evidence_available
from .domain import SKILLS, ACTIVE, eligible, validate_tasks, match, starter_tasks, role_minutes
from .community_domain import normalize, Preferences, is_internal_container
from .mail_transport import configured_transport
from .managed_auth import Supabase, mode as auth_mode

app=FastAPI(title='LocalHands API',version='0.1.0')
app.add_middleware(GZipMiddleware,minimum_size=1024,compresslevel=4)
ORIGINS=os.getenv('ALLOWED_ORIGINS','http://localhost:8081,http://127.0.0.1:8081,http://localhost:8000,http://127.0.0.1:8000').split(',')
app.add_middleware(CORSMiddleware,allow_origins=ORIGINS,allow_credentials=True,allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['Content-Type'])
HACKATHON_DEMO=os.getenv('LOCALHANDS_HACKATHON_DEMO')=='1'
SHARED_DEMO = os.getenv('LOCALHANDS_SHARED_DEMO') == '1'
HOSTED_SITE = SHARED_DEMO or os.getenv('LOCALHANDS_PUBLIC_RELEASE') == '1'
SESSION_PATH = '/demo/v1' if SHARED_DEMO and HACKATHON_DEMO else '/'
COOKIE='localhands_demo_session' if HACKATHON_DEMO else 'relaygraph_session'
SAMPLE_DOMAIN='@example.invalid'
HASHED_ASSET=re.compile(r'[.-][a-f0-9]{16,64}\.[a-z0-9]+$')
limits=defaultdict(deque)
def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc).isoformat()
def fail(message,code=422): raise HTTPException(code,message)
def rate(key,maximum,window=60):
    q=limits[key]; ts=time.monotonic()
    while q and q[0]<ts-window: q.popleft()
    if len(q)>=maximum: fail('Please wait a moment before trying again.',429)
    q.append(ts)

@app.middleware('http')
async def security(request,call_next):
    if int(request.headers.get('content-length','0') or 0)>524288:
        return JSONResponse({'detail':'This request is too large.'},status_code=413)
    if request.method in {'POST','PATCH','DELETE'}:
        origin=request.headers.get('origin')
        if origin and origin not in ORIGINS and origin != str(request.base_url).rstrip('/'): return JSONResponse({'detail':'This origin is not allowed.'},status_code=403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='same-origin'
    path=request.url.path
    if path.startswith('/v1'):
        response.headers['Cache-Control']='no-store'
    elif response.status_code in {200,304} and path.startswith(('/_expo/static/','/assets/')) and HASHED_ASSET.search(path):
        response.headers['Cache-Control']='public, max-age=31536000, immutable'
    else:
        response.headers['Cache-Control']='no-cache'
    return response

def current(request,db,optional=False):
    token=request.cookies.get(COOKIE,'')
    def signed_out():
        if optional:
            return None
        fail('Please sign in to continue.',401)
    if not token:
        return signed_out()
    if HOSTED_SITE and token.startswith('sample.'):
        return signed_out()
    if not token.startswith('sample.'):
        mode=auth_mode()
        if mode=='supabase' and not token.startswith(Supabase().session_prefix):
            return signed_out()
        if mode=='local' and token.startswith('sb.'):
            return signed_out()
        if mode not in {'local','supabase'}:
            fail('Account sign-in is not configured.',503)
    session=db.get(Session,hashlib.sha256(token.encode()).hexdigest())
    if not session or session.expires<time.time(): return signed_out()
    user=db.get(User,session.user_id)
    if not user or (HOSTED_SITE and user.email.endswith(SAMPLE_DOMAIN)): return signed_out()
    return user
def public_user(u): return {'id':u.id,'name':u.name,'email':u.email}
def password_hash(password,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
def get_project(db,pid,user):
    project=db.get(Project,pid)
    if not project or not db.get(Membership,(pid,user.id)): fail('Project not found.',404)
    return project
def organizer(p,u):
    if p.owner_id!=u.id: fail('Only the organizer can do that.',403)
def output(p,u):
    state=normalize(p.state)
    state.pop('creation_digest',None)
    state.pop('meeting_instructions',None)
    state.pop('mission_work',None)
    state.pop('mission_credential_reviews',None)
    state.pop('mission_skill_reviews',None)
    state.pop('mission_batch',None)
    state.pop('shift_rescue',None)
    state.pop('delivery_jobs',None)
    state.pop('delivery_requests',None)
    state.pop('supply_policy_history',None)
    state.pop('kit_program',None)
    state.pop('pantry_campaign',None)
    state.pop('equipment_asset',None)
    state.pop('org_intake_catalog',None)
    state.pop('outside_service_ledger',None)
    state.pop('outside_claims',None)
    state.pop('program_recovery',None)
    state.pop('arrival_station',None)
    state.pop('result_card',None)
    state.pop('service_tracking',None)
    state.pop('outcome_reviews',None)
    state.pop('event_crews',None)
    state.pop('event_staff',None)
    state.pop('preparation_links',None)
    state.pop('contribution_requests',None)
    state['role_signups']=[row if row.get('user_id')==u.id else {k:v for k,v in row.items() if k!='private_code'}
                           for row in state['role_signups']]
    if p.owner_id!=u.id:
        state['supply_pledges']=[{key:value for key,value in row.items()
                                 if key not in {'item_offer','acceptance_policy','rejection_reason'} or row['user_id']==u.id}
                                 for row in state['supply_pledges']]
    if p.owner_id!=u.id and state.get('microtask'):
        state['role_signups']=[{key:value for key,value in row.items() if key!='reuse_organization_skill_review' or row['user_id']==u.id}
                               for row in state['role_signups']]
    if p.owner_id!=u.id:
        state={key:value for key,value in state.items() if key not in {'recruitment','recruitment_exclusions','role_invite_reservations'}}
    return {'id':p.id,'revision':p.revision,'join_code':p.join_code if p.owner_id==u.id else None,'is_organizer':p.owner_id==u.id,**state}
def event(s,user,text):
    s['activity'].insert(0,{'id':uid(),'actor':user.name,'text':text,'at':now()})
def persist(db,p,s,expected):
    result=db.execute(update(Project).where(Project.id==p.id,Project.revision==expected).values(state=s,revision=expected+1))
    if not result.rowcount: db.rollback();fail('This project changed. Refresh and try again.',409)
    db.commit();db.refresh(p)
def issue_session(db,u,response,prefix=''):
    token=prefix+secrets.token_urlsafe(40)
    db.add(Session(token_hash=hashlib.sha256(token.encode()).hexdigest(),user_id=u.id,expires=int(time.time())+60*60*24*7));db.commit()
    response.set_cookie(COOKIE,token,httponly=True,samesite='lax',secure=os.getenv('COOKIE_SECURE','false')=='true',max_age=604800,path=SESSION_PATH)

@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    if request.url.path.startswith('/v1/auth/'):
        # Pydantic includes rejected input by default. Never echo a password or token.
        detail=[{key:error[key] for key in ('type','loc','msg')} for error in exc.errors()]
        return JSONResponse({'detail':detail},status_code=422)
    return await request_validation_exception_handler(request,exc)

class EmailAddress(BaseModel):
    email:str=Field(min_length=3,max_length=200)
    @field_validator('email')
    @classmethod
    def valid_email(cls,value):
        value=value.strip().lower()
        local=r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
        domain=r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
        if not re.fullmatch(local+r'(?:\.'+local+r')*@'+domain+r'(?:\.'+domain+r')*\.[A-Za-z]{2,63}',value):
            raise ValueError('Enter a valid email address, such as name@example.com.')
        return value

class Credentials(EmailAddress):
    password:str=Field(min_length=10,max_length=128)
    name:str=Field(default='',max_length=80)
    confirmation_password:str|None=Field(default=None,max_length=128)

class VerifyLink(BaseModel):
    token_hash:str=Field(min_length=16,max_length=512,pattern=r'^[A-Za-z0-9_-]+$')

class ResetPassword(VerifyLink):
    password:str=Field(min_length=10,max_length=128)
    confirmation_password:str=Field(max_length=128)

def managed_provider(required=False):
    mode=auth_mode()
    if mode=='supabase':return Supabase()
    if mode!='local':fail('Account sign-in is not configured.',503)
    if required:fail('Email confirmation and recovery are not enabled here.',404)

def managed_sign_in(provider,identity,response):
    with SessionLocal() as db:
        key=(provider.issuer,identity.subject)
        link=db.get(AuthIdentity,key)
        if link:
            user=db.get(User,link.user_id)
            if not user or user.email!=identity.email:
                fail('This account has changed. Contact support to restore access to your profile.',409)
        else:
            if db.scalar(select(User).where(User.email==identity.email)):
                fail('This email is already attached to a LocalHands profile. Contact support to keep your existing work.',409)
            user=User(id=uid(),email=identity.email,name=identity.name,password='!supabase')
            db.add(user)
            try:
                db.flush()
                db.add(AuthIdentity(issuer=provider.issuer,subject=identity.subject,user_id=user.id))
                db.add(UserProfile(user_id=user.id,preferences=Preferences(leaderboard_opt_in=False).model_dump()))
                issue_session(db,user,response,provider.session_prefix)
                return public_user(user)
            except IntegrityError:
                db.rollback()
                link=db.get(AuthIdentity,key)
                user=db.get(User,link.user_id) if link else None
                if not user or user.email!=identity.email:
                    fail('Could not connect this account to a profile. Contact support if this continues.',409)
        issue_session(db,user,response,provider.session_prefix)
        return public_user(user)

@app.get('/v1/auth/config')
def auth_config():
    if HACKATHON_DEMO and HOSTED_SITE:
        return {'mode':'sandbox','email_password':False,'email_confirmation':False,'password_recovery':False,
                'message':'Start a practice workspace, or return to LocalHands to create an account.'}
    managed=managed_provider() is not None
    return {'mode':auth_mode(),'email_password':True,'email_confirmation':managed,'password_recovery':managed,
            'message':'Confirm your email to keep your account secure.' if managed else 'Email-based password reset is currently unavailable. Keep your password safe.'}
@app.get('/v1/health')
def health(response:Response):
    from .db import engine
    email_enabled=configured_transport() is not None
    base={'product':'LocalHands','planner_configured':bool(os.getenv('AI_PLANNER_URL')),
          'solver':'OR-Tools CP-SAT','auth':'Supabase Auth' if auth_mode()=='supabase' else 'local accounts',
          'storage':engine.dialect.name,'hackathon_demo':HACKATHON_DEMO,
          'demo_url':'/demo' if SHARED_DEMO and not HACKATHON_DEMO else '',
          'cookie_secure':os.getenv('COOKIE_SECURE','false')=='true'}
    try:
        with SessionLocal() as db:
            db.execute(text('SELECT 1'))
            now_ts=int(time.time())
            queued=int(db.scalar(select(func.count()).select_from(NotificationEmail).where(NotificationEmail.state=='queued')) or 0)
            due=int(db.scalar(select(func.count()).select_from(NotificationEmail).where(NotificationEmail.state=='queued',NotificationEmail.next_attempt_at<=now_ts)) or 0)
            failed=int(db.scalar(select(func.count()).select_from(NotificationEmail).where(NotificationEmail.state=='failed')) or 0)
            resource_ready=bool(resource_map_available(db))
            skill_ready=bool(skill_evidence_available(db))
        return {**base,'status':'ok','database':'ok','schema_ready':resource_ready and skill_ready,
                'resource_map_ready':resource_ready,'skill_evidence_ready':skill_ready,
                'email_delivery':{'configured':email_enabled,'mode':'smtp' if email_enabled else 'in_app_only',
                                  'queue_status':'disabled' if not email_enabled else 'attention' if failed>0 else 'backlog' if due>20 else 'ok',
                                  'queued':queued,'due':due,'failed':failed}}
    except SQLAlchemyError:
        response.status_code=503
        return {**base,'status':'degraded','database':'error','schema_ready':False,
                'resource_map_ready':False,'skill_evidence_ready':False,
                'email_delivery':{'configured':email_enabled,'mode':'smtp' if email_enabled else 'in_app_only',
                                  'queue_status':'unavailable','queued':0,'due':0,'failed':0}}
@app.post('/v1/auth/register')
def register(body:Credentials,request:Request,response:Response):
    if HACKATHON_DEMO and HOSTED_SITE:
        fail('Create your account on the main LocalHands site.',403)
    rate(('auth',request.client.host),15,300)
    email=body.email.strip().lower()
    if '@' not in email or not body.name.strip(): fail('Enter your name and a valid email address.')
    if not body.password.strip(): fail('Choose a password containing more than spaces.')
    if body.confirmation_password is not None and body.confirmation_password!=body.password:fail('The passwords do not match.')
    if email.endswith(SAMPLE_DOMAIN):fail('Use an email address you can access.')
    provider=managed_provider()
    if provider:
        provider.signup(email,body.password,body.name.strip())
        return {'status':'confirmation_required','email':email}
    with SessionLocal() as db:
        user=User(id=uid(),email=email,name=body.name.strip(),password=password_hash(body.password));db.add(user)
        try:
            db.flush()
            db.add(UserProfile(user_id=user.id,preferences=Preferences(leaderboard_opt_in=False).model_dump()))
            issue_session(db,user,response)
        except IntegrityError: db.rollback();fail('An account with that email already exists.',409)
        return public_user(user)
@app.post('/v1/auth/login')
def login(body:Credentials,request:Request,response:Response):
    if HACKATHON_DEMO and HOSTED_SITE:
        fail('Sign in on the main LocalHands site.',403)
    rate(('auth',request.client.host),15,300)
    provider=managed_provider()
    if provider:
        return managed_sign_in(provider,provider.login(body.email,body.password),response)
    with SessionLocal() as db:
        user=db.scalar(select(User).where(User.email==body.email.strip().lower()))
        salt=user.password.split(':')[0] if user else 'not-a-user'
        candidate=password_hash(body.password,salt)
        if not user or not hmac.compare_digest(candidate,user.password): fail('Email or password is incorrect.',401)
        issue_session(db,user,response);return public_user(user)

@app.post('/v1/auth/sample')
def sample_account(request:Request,response:Response):
    if HOSTED_SITE:
        fail('Open the LocalHands demo for a private practice workspace.',403)
    rate(('auth-sample',request.client.host),12,300)
    with SessionLocal() as db:
        user=User(id=uid(),email='demo-'+uid()+SAMPLE_DOMAIN,name='Alex Morgan',password='!sample')
        db.add(user);db.flush()
        db.add(UserProfile(user_id=user.id,preferences=Preferences(leaderboard_opt_in=False).model_dump()))
        issue_session(db,user,response,'sample.')
        return public_user(user)

@app.post('/v1/auth/resend')
@app.post('/v1/auth/recover')
def request_account_email(body:EmailAddress,request:Request):
    rate(('auth-email',request.client.host),6,300)
    provider=managed_provider(required=True)
    if not body.email.endswith(SAMPLE_DOMAIN):
        provider.request_email(body.email,recovery=request.url.path.endswith('/recover'))
    return {'ok':True}

@app.post('/v1/auth/confirm')
def confirm_account(body:VerifyLink,request:Request,response:Response):
    rate(('auth',request.client.host),15,300)
    provider=managed_provider(required=True)
    return managed_sign_in(provider,provider.verify(body.token_hash),response)

@app.post('/v1/auth/reset')
def reset_password(body:ResetPassword,request:Request,response:Response):
    rate(('auth',request.client.host),15,300)
    if body.password!=body.confirmation_password:fail('The passwords do not match.')
    if not body.password.strip():fail('Choose a password containing more than spaces.')
    provider=managed_provider(required=True)
    identity=provider.verify(body.token_hash,recovery=True)
    provider.set_password(identity,body.password)
    with SessionLocal() as db:
        link=db.get(AuthIdentity,(provider.issuer,identity.subject))
        if link:
            db.execute(delete(Session).where(Session.user_id==link.user_id));db.commit()
    return {'ok':True}
@app.post('/v1/auth/logout')
def logout(request:Request,response:Response):
    with SessionLocal() as db:
        db.execute(delete(Session).where(Session.token_hash==hashlib.sha256(request.cookies.get(COOKIE,'').encode()).hexdigest()));db.commit()
    response.delete_cookie(COOKIE,path=SESSION_PATH);return {'ok':True}
@app.get('/v1/me')
def me(request:Request):
    with SessionLocal() as db:
        user=current(request,db,optional=True)
        if user:
            return public_user(user)
    response=JSONResponse({'detail':'Please sign in to continue.'},status_code=401)
    if HOSTED_SITE and request.cookies.get(COOKIE,'').startswith('sample.'):
        response.delete_cookie(COOKIE,path=SESSION_PATH)
    return response

class NewProject(BaseModel):
    title:str=Field(min_length=3,max_length=100)
    goal:str=Field(min_length=10,max_length=2000)
    demo:bool=False
    starter:bool=False
@app.get('/v1/projects')
def projects(request:Request):
    with SessionLocal() as db:
        user=current(request,db)
        found=db.scalars(select(Project).join(Membership,Membership.project_id==Project.id).where(Membership.user_id==user.id)).all()
        return [output(p,user) for p in found if not is_internal_container(p.state)]
@app.post('/v1/projects')
def create_project(body:NewProject,request:Request):
    with SessionLocal() as db:
        user=current(request,db);rate(('project',user.id),20,3600)
        if user.email.endswith(SAMPLE_DOMAIN) and not body.demo:fail('Sign in to a full account to create a real community goal.',403)
        member={'id':user.id,'name':user.name,'role':'Organizer','skills':['Coordination'],'capacity':480,'available':True,'opted_in':True,'color':0}
        state={'title':body.title.strip(),'goal':body.goal.strip(),'demo':body.demo,'plan_status':'draft','plan_source':'fixture' if body.starter or body.demo else 'manual','plan_version':1,'tasks':starter_tasks() if body.starter or body.demo else [],'members':[member],'assignments':[],'declines':[],'match':None,'activity':[],'created_at':now(),'plan_history':[]}
        if body.demo:
            for i,(name,skills,capacity) in enumerate([('Maya Chen',['Programming','Teaching'],600),('Jordan Ellis',['Coordination','Outreach'],480),('Sam Rivera',['Design','Outreach'],360),('Aisha Patel',['Programming','Teaching'],480),('Leo Thompson',['Logistics','Coordination'],360),('Olivia Brooks',['Teaching','Logistics'],480)]):
                state['members'].append({'id':'sample-'+uid(),'name':name,'role':'Sample volunteer','skills':skills,'capacity':capacity,'available':True,'opted_in':True,'color':i+1})
        event(state,user,'created this project'+(' with sample data' if body.demo else ''))
        project=Project(id=uid(),owner_id=user.id,join_code=secrets.token_urlsafe(9),revision=0,state=state)
        db.add(project);db.flush();db.add(Membership(project_id=project.id,user_id=user.id));db.commit();return output(project,user)
class Join(BaseModel):
    code:str=Field(min_length=4,max_length=80)
@app.post('/v1/join')
def join(body:Join,request:Request):
    with SessionLocal() as db:
        user=current(request,db);rate(('join',user.id),15)
        if user.email.endswith(SAMPLE_DOMAIN):fail('Sign in to a full account to join a real community.',403)
        p=db.scalar(select(Project).where(Project.join_code==body.code.strip()))
        if not p: fail('That project code was not found.',404)
        if p.state['demo']: fail('Sample workspaces are private sandboxes. Create a real project to invite people.')
        if db.get(Membership,(p.id,user.id)): return output(p,user)
        s=copy.deepcopy(p.state)
        if len(s['members'])>=20: fail('This version supports up to 20 project members.')
        s['members'].append({'id':user.id,'name':user.name,'role':'Volunteer','skills':[],'capacity':0,'available':True,'opted_in':True,'color':len(s['members'])%7})
        s['match']=None;event(s,user,'joined the team');db.add(Membership(project_id=p.id,user_id=user.id));persist(db,p,s,p.revision);return output(p,user)
@app.get('/v1/projects/{pid}')
def project(pid:str,request:Request):
    with SessionLocal() as db:
        user=current(request,db);return output(get_project(db,pid,user),user)

class Mutation(BaseModel):
    revision:int=Field(ge=0)
    action:str
    data:dict=Field(default_factory=dict)
@app.post('/v1/projects/{pid}/actions')
def mutate(pid:str,body:Mutation,request:Request):
    with SessionLocal() as db:
        user=current(request,db);p=get_project(db,pid,user)
        if p.revision!=body.revision: fail('This project changed. Refresh and try again.',409)
        s=copy.deepcopy(p.state);d=body.data;a=body.action
        from .campaign_status import is_closed
        if is_closed(s) and a in {'save_plan','approve_plan','optimize','invite','accept'}:
            fail('The host has closed this effort to new work. Reopen it from Mission Control first.',409)
        if a in {'save_plan','approve_plan','optimize','invite','cancel','regenerate_code'}: organizer(p,user)
        if a=='save_plan':
            if any(a['status'] in ACTIVE for a in s['assignments']): fail('Release active work before changing the approved plan.',409)
            tasks=d.get('tasks',[])
            try: validate_tasks(tasks)
            except (ValueError,KeyError,TypeError) as exc: fail(str(exc))
            s['plan_history'].append({'version':s['plan_version'],'tasks':s['tasks'],'status':s['plan_status']})
            s['plan_version']+=1;s['tasks']=[{**t,'done':False} for t in tasks];s['plan_status']='draft';s['plan_source']='manual';s['match']=None
            event(s,user,'saved a new plan draft')
        elif a=='approve_plan':
            try: validate_tasks(s['tasks'])
            except ValueError as exc: fail(str(exc))
            if s['plan_status']=='approved': fail('This plan is already approved.',409)
            s['plan_status']='approved';s['match']=None;event(s,user,'approved the project plan')
        elif a=='participation':
            m=next(m for m in s['members'] if m['id']==user.id)
            capacity=d.get('capacity',m['capacity']);skills=d.get('skills',m['skills']);available=d.get('available',m['available'])
            if type(capacity) is not int or not 0<=capacity<=24000 or any(sk not in SKILLS for sk in skills): fail('Choose supported skills and a capacity between 0 and 400 hours.')
            reserved=sum(t['minutes'] for t in s['tasks'] if any(a['task_id']==t['id'] and a['member_id']==user.id and a['status'] in ACTIVE for a in s['assignments']))
            reserved+=role_minutes(s,user.id)
            if capacity<reserved: fail('Your invitations and completed or accepted work exceed that capacity. Withdraw or decline affected work first.',409)
            affected=[t for t in s['tasks'] if any(a['task_id']==t['id'] and a['member_id']==user.id and a['status'] in {'invited','accepted'} for a in s['assignments'])]
            if affected and (not available or any(not all(sk in skills for sk in t['skills']) for t in affected)): fail('Withdraw or decline affected work before changing availability or required skills.',409)
            m.update(capacity=capacity,skills=skills,available=available);s['match']=None;event(s,user,'updated their skills and project capacity')
        elif a=='optimize':
            if s['plan_status']!='approved': fail('Review and approve your plan before finding matches.')
            rate(('solver',user.id),12)
            try: s['match']={**match(s),'revision':p.revision+1,'created_at':now()}
            except ValueError as exc: fail(str(exc),409)
            event(s,user,'generated an assignment proposal')
        elif a=='invite':
            run=s.get('match')
            if not run or run['revision']!=p.revision: fail('This proposal is stale. Find fresh matches first.',409)
            selected=d.get('task_ids',[])
            if not selected: fail('Select at least one proposed invitation.')
            for task_id in selected:
                proposal=next((x for x in run['proposals'] if x['task_id']==task_id and not x['preserved']),None)
                if not proposal: fail('That task is not an available proposal.',409)
                if any(a['task_id']==task_id and a['status'] in ACTIVE for a in s['assignments']): fail('That task already has an invitation or commitment.',409)
                s['assignments'].append({'id':uid(),'task_id':task_id,'member_id':proposal['member_id'],'status':'invited','created_at':now()})
            s['match']=None;event(s,user,f"approved {len(selected)} invitation(s)")
        elif a in {'accept','decline','withdraw','cancel','complete'}:
            assignment=next((x for x in s['assignments'] if x['id']==d.get('assignment_id')),None)
            if not assignment: fail('Assignment not found.',404)
            simulated=s['demo'] and p.owner_id==user.id and assignment['member_id'].startswith('sample-')
            if a!='cancel' and assignment['member_id']!=user.id and not simulated: fail('Only the invited person can respond.',403)
            valid={'accept':['invited'],'decline':['invited'],'withdraw':['accepted'],'cancel':['invited','accepted'],'complete':['accepted']}
            if assignment['status'] not in valid[a]: fail('That assignment already changed. Refresh and try again.',409)
            task=next(t for t in s['tasks'] if t['id']==assignment['task_id'])
            if a=='complete':
                if any(not next(t for t in s['tasks'] if t['id']==dep)['done'] for dep in task['deps']): fail('Complete this task’s prerequisites first.',409)
                task['done']=True
            assignment['status']={'accept':'accepted','decline':'declined','withdraw':'withdrawn','cancel':'released','complete':'completed'}[a]
            if a in {'decline','withdraw'}: s['declines'].append([task['id'],assignment['member_id']])
            s['match']=None;event(s,user,('simulated a sample volunteer response: ' if simulated else '')+f"{assignment['status']} “{task['title']}”")
            if a in {'decline','withdraw'} and s['plan_status']=='approved':
                try:
                    s['match']={**match(s),'revision':p.revision+1,'created_at':now(),'trigger':'cancellation'}
                    event(s,user,'automatically repaired the task assignment proposal')
                except ValueError:
                    # The cancellation is still valid when other fixed work conflicts.
                    event(s,user,'left a capacity conflict for the organizer to review')
        elif a=='regenerate_code':
            p.join_code=secrets.token_urlsafe(9);event(s,user,'replaced the project join code')
        else: fail('Unknown project action.')
        persist(db,p,s,body.revision);return output(p,user)

@app.post('/v1/projects/{pid}/generate-plan')
def generate(pid:str,body:Mutation,request:Request):
    with SessionLocal() as db:
        user=current(request,db);p=get_project(db,pid,user);organizer(p,user)
        if body.revision!=p.revision: fail('Project changed. Refresh first.',409)
        if any(a['status'] in ACTIVE for a in p.state['assignments']): fail('Release active work before generating a replacement plan.',409)
        endpoint=os.getenv('AI_PLANNER_URL')
        if not endpoint: fail('Live AI planning is not connected yet. Start with a template or build your own plan.',503)
        rate(('planner',user.id),5,300)
        try:
            result=httpx.post(endpoint,json={'goal':p.state['goal'],'allowed_skills':SKILLS,'max_tasks':20},headers={'Authorization':'Bearer '+os.getenv('AI_PLANNER_KEY','')},timeout=40)
            result.raise_for_status();tasks=result.json()['tasks'];validate_tasks(tasks)
        except (httpx.HTTPError,ValueError,KeyError,TypeError): fail('The planning service did not return a valid plan. Your current plan is safe. Try manual planning.',502)
        s=copy.deepcopy(p.state);s['plan_history'].append({'version':s['plan_version'],'tasks':s['tasks'],'status':s['plan_status']});s.update(tasks=[{**t,'done':False} for t in tasks],plan_status='draft',plan_source='ai',plan_version=s['plan_version']+1,match=None);event(s,user,'generated an AI plan draft');persist(db,p,s,body.revision);return output(p,user)

web=Path(os.getenv('WEB_DIST',str(Path(__file__).resolve().parents[3]/'apps/client/dist')))
from .community import install
community_create,community_action=install(app,current,get_project,persist,event,output,organizer,rate)
from .recommendations_api import install as install_recommendations
install_recommendations(app,current)
from .walkthrough import install as install_walkthrough
install_walkthrough(app,rate)
from .priorities import install as install_priorities
from .social import install as install_social
install_priorities(app,current,rate)
install_social(app,current,rate)
from .ideas import install as install_ideas
save_idea_ballot=install_ideas(app,current,rate)
from .settings import install as install_settings
install_settings(app,current)
from .notification_email_verification import install as install_notification_email_verification
install_notification_email_verification(app,current,rate)
from .saved_opportunities import install as install_saved_opportunities
install_saved_opportunities(app,current)
from .resource_map import install as install_resource_map
resource_publish=install_resource_map(app,current,persist,event,rate)
from .skill_evidence import install as install_skill_evidence
install_skill_evidence(app,current,rate)
from .mission_batch import install as install_mission_batches
install_mission_batches(app,current,rate,organizer,persist,event)
from .equipment import install as install_equipment
equipment_create,equipment_reserve,equipment_action=install_equipment(app,current,persist,event,rate)
from .service_records import install as install_service_records
install_service_records(app,current,get_project,persist,event,organizer,rate)
from .schedule import install as install_schedule
install_schedule(app,current)
from .mission_control import install as install_mission_control
install_mission_control(app,current)
from .mission_control import readiness
from .outcomes import install as install_outcomes
install_outcomes(app,current,persist,event,organizer,rate,readiness,hackathon_demo=HACKATHON_DEMO)
from .crews import install as install_crews
crew_action=install_crews(app,current,persist,event,rate)
from .event_staff import install as install_event_staff
staff_action=install_event_staff(app,current,persist,rate)
from .preparation import install as install_preparation
preparation_action=install_preparation(app,current,persist,event,organizer,rate)
from .contribution_plans import install as install_contribution_plans
install_contribution_plans(app,current)
from .recovery_view import install as install_recovery_view
install_recovery_view(app,current,organizer)
from .pilot_feedback import install as install_pilot_feedback
install_pilot_feedback(app,current)
from .partner_coordination import install as install_partner_coordination
partner_action=install_partner_coordination(app,current)
from .recurrence_waitlist import install as install_recurrence_waitlist
series_create,waitlist_action=install_recurrence_waitlist(app,current)
from .org_qualifications import install as install_org_qualifications
install_org_qualifications(app,current,persist,rate)
from .outside_service import install as install_outside_service
install_outside_service(app,current,persist,rate)
from .program_recovery import install as install_program_recovery
install_program_recovery(app,current,persist,event,rate)
if HACKATHON_DEMO:
    from .db import engine
    if engine.dialect.name!='sqlite':raise RuntimeError('The hackathon demo requires an isolated SQLite database.')
    from .sandbox import install as install_sandbox
    install_sandbox(app,current,rate,COOKIE,issue_session,community_create,community_action,save_idea_ballot,resource_publish,
                    equipment_create,equipment_reserve,equipment_action,crew_action,staff_action,preparation_action,
                    partner_action,series_create,waitlist_action)
if web.exists():
    @app.get('/')
    def index(): return FileResponse(web/'index.html')
    @app.get('/localhands.svg', include_in_schema=False)
    def brand_mark(): return FileResponse(web/'localhands.svg', media_type='image/svg+xml')
    @app.get('/landing-map.jpg', include_in_schema=False)
    def landing_map():
        target=web/'landing-map.jpg'
        if not target.exists(): fail('Asset not found.',404)
        return FileResponse(target, media_type='image/jpeg')
    app.mount('/assets',StaticFiles(directory=web/'assets',check_dir=False),name='assets')
    app.mount('/map-assets',StaticFiles(directory=web/'map-assets',check_dir=False),name='map-assets')
    app.mount('/_expo',StaticFiles(directory=web/'_expo',check_dir=False),name='expo')
