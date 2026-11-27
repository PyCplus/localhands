"""Community metadata, privacy-safe discovery, location math, and recognition."""
import math
import secrets
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .domain import canonical_skills
from .inventory import policy_for, supply_quantities
from .kits import projection as kit_projection
from .pantry_campaign import project_campaign

# Offline, coarse city centers. No user's address is sent to a geocoder.
LOCALITIES=[
 {'city':'New York','region':'New York','country':'United States','lat':40.7128,'lng':-74.0060},
 {'city':'Los Angeles','region':'California','country':'United States','lat':34.0522,'lng':-118.2437},
 {'city':'Claremont','region':'California','country':'United States','lat':34.0967,'lng':-117.7198},
 {'city':'San Francisco','region':'California','country':'United States','lat':37.7749,'lng':-122.4194},
 {'city':'Chicago','region':'Illinois','country':'United States','lat':41.8781,'lng':-87.6298},
 {'city':'Boston','region':'Massachusetts','country':'United States','lat':42.3601,'lng':-71.0589},
 {'city':'Seattle','region':'Washington','country':'United States','lat':47.6062,'lng':-122.3321},
 {'city':'Austin','region':'Texas','country':'United States','lat':30.2672,'lng':-97.7431},
 {'city':'Toronto','region':'Ontario','country':'Canada','lat':43.6532,'lng':-79.3832},
 {'city':'London','region':'England','country':'United Kingdom','lat':51.5074,'lng':-.1278},
]
CATEGORIES=['Environment','Education','Food & essentials','Neighborhood','Animals','Arts & culture']
ITEM_CATEGORIES=['Pantry food','Hygiene','Clothing','School supplies','Books','Equipment','Tools and materials','Household goods','Other']

class CleanModel(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)

class Location(CleanModel):
    venue:str=Field(default='',max_length=160)
    city:str=Field(default='',max_length=100)
    region:str=Field(default='',max_length=100)
    country:str=Field(default='',max_length=100)
    lat:float|None=Field(default=None,ge=-90,le=90)
    lng:float|None=Field(default=None,ge=-180,le=180)
    @model_validator(mode='after')
    def coordinates(self):
        if (self.lat is None)!=(self.lng is None):raise ValueError('Provide both latitude and longitude, or leave both blank.')
        return self

class ShortNoticePreferences(CleanModel):
    enabled:bool=False
    categories:list[str]=Field(default_factory=list,max_length=len(CATEGORIES))
    notice_minutes:int=Field(default=30,ge=15,le=720)
    travel_minutes:int=Field(default=30,ge=0,le=180)
    daily_limit:int=Field(default=1,ge=1,le=5)
    weekly_limit:int=Field(default=3,ge=1,le=15)
    timezone:str='America/New_York'
    quiet_start:int|None=Field(default=None,ge=0,le=23)
    quiet_end:int|None=Field(default=None,ge=0,le=23)

    @model_validator(mode='after')
    def valid(self):
        if any(value not in CATEGORIES for value in self.categories):raise ValueError('Choose supported short-notice categories.')
        if (self.quiet_start is None)!=(self.quiet_end is None) or (self.quiet_start is not None and self.quiet_start==self.quiet_end):
            raise ValueError('Set two different quiet-hour times or leave quiet hours off.')
        try:ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError,ValueError):raise ValueError('Choose a valid short-notice timezone.')
        return self

class DeliveryPreferences(CleanModel):
    enabled:bool=False
    kilograms:int=Field(default=20,ge=1,le=250)
    liters:int=Field(default=60,ge=1,le=1000)
    lift_kilograms:int=Field(default=10,ge=1,le=40)

class Preferences(CleanModel):
    address:str=Field(default='',max_length=240)
    city:str=Field(default='',max_length=100)
    region:str=Field(default='',max_length=100)
    country:str=Field(default='',max_length=100)
    lat:float|None=Field(default=None,ge=-90,le=90)
    lng:float|None=Field(default=None,ge=-180,le=180)
    radius_km:int=Field(default=25,ge=1,le=1000)
    use_radius:bool=False
    discovery_locality:str=Field(default='',max_length=200)
    onboarding_completed:bool=False
    onboarding_step:int=Field(default=1,ge=1,le=3)
    skills:list[str]=Field(default_factory=list,max_length=20)
    interests:list[str]=Field(default_factory=list,max_length=len(CATEGORIES))
    leaderboard_opt_in:bool=True
    public_profile:bool=False
    show_profile_locality:bool=False
    event_discoverable:bool=True
    matching_opt_in:bool=False
    matching_available:bool=True
    matching_remote:bool=False
    matching_capacity_minutes:int=Field(default=480,ge=0,le=24000)
    matching_batch_capacity_minutes:int|None=Field(default=None,ge=0,le=24000)
    short_notice:ShortNoticePreferences=Field(default_factory=ShortNoticePreferences)
    delivery:DeliveryPreferences=Field(default_factory=DeliveryPreferences)
    @model_validator(mode='after')
    def valid(self):
        self.skills=canonical_skills(self.skills)
        if any(category not in CATEGORIES for category in self.interests):raise ValueError('Select supported interests.')
        if (self.lat is None)!=(self.lng is None):raise ValueError('Provide both coordinates.')
        return self

class Role(CleanModel):
    id:str=Field(min_length=1,max_length=100)
    title:str=Field(min_length=3,max_length=100)
    description:str=Field(min_length=5,max_length=1000)
    slots:int=Field(default=1,ge=1,le=100)
    minutes:int=Field(default=120,ge=15,le=1440)
    skills:list[str]=Field(default_factory=list,max_length=10)
    credential:str=Field(default='',max_length=120,exclude_if=lambda value:not value)
    checklist:list[Annotated[str,Field(min_length=2,max_length=120)]]=Field(default_factory=list,max_length=5,exclude_if=lambda value:not value)
    commitment_type:Literal['one_off','recurring','unknown']=Field(default='unknown',exclude_if=lambda value:value=='unknown')
    participation_mode:Literal['onsite','remote','hybrid','unknown']=Field(default='unknown',exclude_if=lambda value:value=='unknown')
    physical_tasks:str=Field(default='',max_length=240,exclude_if=lambda value:not value)
    venue_access:str=Field(default='',max_length=240,exclude_if=lambda value:not value)
    transit_notes:str=Field(default='',max_length=240,exclude_if=lambda value:not value)
    equipment_provided:str=Field(default='',max_length=240,exclude_if=lambda value:not value)
    expense_policy:Literal['no_cost','reimbursed','self_funded','unknown']=Field(default='unknown',exclude_if=lambda value:value=='unknown')
    expense_note:str=Field(default='',max_length=200,exclude_if=lambda value:not value)
    intake_template_id:str=Field(default='',max_length=64,exclude_if=lambda value:not value)
    @model_validator(mode='after')
    def valid(self):
        if self.id.startswith('delivery-'):raise ValueError('Delivery roles are created from approved donation trips.')
        self.skills=canonical_skills(self.skills)
        seen=set();cleaned=[]
        for item in self.checklist:
            text=item.strip()
            if text and text.casefold() not in seen:
                seen.add(text.casefold());cleaned.append(text)
        self.checklist=cleaned
        return self


class Microtask(CleanModel):
    deliverable:str=Field(min_length=10,max_length=1000)
    checklist:list[Annotated[str,Field(min_length=3,max_length=240)]]=Field(min_length=1,max_length=8)
    work_mode:Literal['remote','onsite','hybrid']
    earliest_start:datetime|None=None
    due_at:datetime
    min_minutes:int=Field(ge=15,le=240)
    preferred_skills:list[str]=Field(default_factory=list,max_length=10)
    organization_reviewed_skills:list[str]=Field(default_factory=list,max_length=10,
                                              exclude_if=lambda value:not value)

    @model_validator(mode='after')
    def requirements(self):
        if self.due_at.utcoffset() is None or (self.earliest_start and (
            self.earliest_start.utcoffset() is None or self.earliest_start >= self.due_at
        )):
            raise ValueError('Choose a deadline with a timezone after the earliest start.')
        if len({item.casefold() for item in self.checklist}) != len(self.checklist):
            raise ValueError('Use a distinct checklist item for each review criterion.')
        self.preferred_skills=canonical_skills(self.preferred_skills)
        self.organization_reviewed_skills=canonical_skills(self.organization_reviewed_skills)
        return self

class Supply(CleanModel):
    id:str=Field(min_length=1,max_length=100)
    title:str=Field(min_length=2,max_length=100)
    description:str=Field(default='',max_length=500)
    kind:str='donate'
    quantity:int=Field(default=1,ge=1,le=1000)
    unit:str=Field(default='items',min_length=1,max_length=30)
    item_category:str=Field(default='Other',exclude_if=lambda value:value=='Other')
    @model_validator(mode='after')
    def valid(self):
        if self.kind not in {'lend','donate'}:raise ValueError('Choose lend or donate.')
        if self.item_category not in ITEM_CATEGORIES:raise ValueError('Choose a supported item category.')
        return self

class CommunityDetails(CleanModel):
    title:str=Field(min_length=3,max_length=100)
    goal:str=Field(min_length=20,max_length=2000)
    category:str='Neighborhood'
    starts_at:datetime|None=None
    ends_at:datetime|None=None
    timezone:str='America/New_York'
    location:Location=Field(default_factory=Location)
    visibility:str='private'
    roles:list[Role]=Field(default_factory=list,max_length=20)
    supplies:list[Supply]=Field(default_factory=list,max_length=30)
    microtask:Microtask|None=Field(default=None,exclude_if=lambda value:value is None)
    @model_validator(mode='after')
    def valid(self):
        if self.category not in CATEGORIES:raise ValueError('Choose a supported category.')
        if self.visibility not in {'private','public'}:raise ValueError('Choose private or public visibility.')
        if (self.starts_at is None)!=(self.ends_at is None):raise ValueError('Set both start and end, or leave both blank for a community goal.')
        if self.starts_at and (not self.starts_at.tzinfo or not self.ends_at.tzinfo or self.ends_at<=self.starts_at):raise ValueError('Use timezone-aware dates with the end after the start.')
        try:ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError,ValueError):raise ValueError('Choose a valid IANA timezone.')
        for collection in [self.roles,self.supplies]:
            if len({x.id for x in collection})!=len(collection):raise ValueError('Role and supply IDs must be unique.')
        if self.visibility=='public' and not (self.roles or self.supplies):raise ValueError('Public opportunities need at least one role or supply request.')
        if self.microtask:
            mission=self.microtask
            if len(self.roles)!=1 or self.supplies:
                raise ValueError('A Skill Mission needs one role and a single deliverable. Post supplies separately.')
            role=self.roles[0]
            if not mission.min_minutes<=role.minutes<=240 or role.slots>19:
                raise ValueError('Set a Skill Mission to 15–240 minutes and up to 19 volunteer places.')
            if set(role.skills) & set(mission.preferred_skills):
                raise ValueError('A skill can be required or preferred. Choose one.')
            if set(mission.organization_reviewed_skills)-set(role.skills):
                raise ValueError('Only required skills can need organization review.')
            if self.starts_at and (self.ends_at>mission.due_at or (mission.earliest_start and self.starts_at<mission.earliest_start)):
                raise ValueError('Keep the fixed work time within the Skill Mission’s work window.')
            if mission.work_mode=='remote':
                self.location=Location()
            elif self.visibility=='public' and not (self.location.venue and self.location.city):
                raise ValueError('Add the city and approved public venue before publishing an on-site or hybrid Skill Mission.')
        return self


def opportunity_kind(state):
    if state.get('microtask'):
        return 'microtask'
    if state.get('help_request'):
        return 'help'
    return 'event' if state['starts_at'] else 'goal'


def opportunity_ended(state, now):
    from .campaign_status import is_closed
    if is_closed(state):return True
    return any(value and datetime.fromisoformat(value)<=now for value in (
        state['ends_at'], (state.get('microtask') or {}).get('due_at'),
    ))

def normalize(state):
    return {'starts_at':None,'ends_at':None,'timezone':'America/New_York','location':{},'visibility':'private','category':'Neighborhood','roles':[],'supplies':[],'role_signups':[],'supply_pledges':[],'announcements':[],**state}

def is_internal_container(state):
    return bool(state.get('equipment_asset') or state.get('org_intake_catalog') or state.get('outside_service_ledger'))

def generate_private_code():
    alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return 'V-'+''.join(secrets.choice(alphabet) for _ in range(4))

def clone_role_config(role, new_id):
    copied = {
        'id': new_id,
        'title': role['title'],
        'description': role['description'],
        'slots': role['slots'],
        'minutes': role['minutes'],
        'skills': list(role.get('skills', [])),
    }
    for opt in ('credential', 'physical_tasks', 'venue_access', 'transit_notes', 'equipment_provided', 'expense_note', 'intake_template_id'):
        if role.get(opt):
            copied[opt] = role[opt]
    if role.get('checklist'):
        copied['checklist'] = list(role['checklist'])
    if role.get('commitment_type', 'unknown') != 'unknown':
        copied['commitment_type'] = role['commitment_type']
    if role.get('participation_mode', 'unknown') != 'unknown':
        copied['participation_mode'] = role['participation_mode']
    if role.get('expense_policy', 'unknown') != 'unknown':
        copied['expense_policy'] = role['expense_policy']
    return copied

def has_published_area(location):
    return location.get('lat') is not None or any(location.get(key,'').strip() for key in ('city','region','country'))

def distance_km(lat,lng,other_lat,other_lng):
    a,b=map(math.radians,[lat,other_lat]);dl=math.radians(other_lat-lat);dg=math.radians(other_lng-lng)
    h=math.sin(dl/2)**2+math.cos(a)*math.cos(b)*math.sin(dg/2)**2
    return round(6371*2*math.asin(min(1,math.sqrt(h))),1)

def role_with_practical_defaults(role):
    return {
        **role,
        'commitment_type':role.get('commitment_type','unknown'),
        'participation_mode':role.get('participation_mode','unknown'),
        'physical_tasks':role.get('physical_tasks',''),
        'venue_access':role.get('venue_access',''),
        'transit_notes':role.get('transit_notes',''),
        'equipment_provided':role.get('equipment_provided',''),
        'expense_policy':role.get('expense_policy','unknown'),
        'expense_note':role.get('expense_note',''),
    }

def evaluate_practical_fit(state,role_counts=None,*,max_minutes=None,commitment='',mode='',transit_accessible=False,no_cost=False,step_free=False):
    roles=state.get('roles',[])
    counts=role_counts if role_counts is not None else {}
    open_roles=[r for r in roles if not r.get('delivery') and r.get('slots',0)>counts.get(r['id'],0)]
    filtering=any([max_minutes is not None,bool(commitment),bool(mode),transit_accessible,no_cost,step_free])
    mission_mode=(state.get('microtask') or {}).get('work_mode','')

    def role_fit(role):
        eff_mode=role.get('participation_mode','unknown')
        if eff_mode=='unknown' and mission_mode in {'remote','onsite','hybrid'}:
            eff_mode=mission_mode
        eff_commitment=role.get('commitment_type','unknown')
        eff_expense=role.get('expense_policy','unknown')
        transit=role.get('transit_notes','').strip()
        access=role.get('venue_access','').strip()
        supplied=role.get('equipment_provided','').strip()

        if max_minutes is not None and role.get('minutes',120)>max_minutes:
            return False,[],[]
        if commitment and eff_commitment!=commitment:
            return False,[],[]
        if mode and eff_mode!=mode:
            return False,[],[]
        if transit_accessible and not (transit or eff_mode=='remote'):
            return False,[],[]
        if no_cost and eff_expense!='no_cost':
            return False,[],[]
        if step_free and not (access or eff_mode=='remote'):
            return False,[],[]

        reasons=[]
        mins=role.get('minutes',120)
        if max_minutes is not None:
            reasons.append(f'{mins} min')
        elif mins<=60:
            reasons.append(f'{mins} min shift')
        if eff_commitment=='one_off':
            reasons.append('One-off')
        elif eff_commitment=='recurring':
            reasons.append('Recurring')
        if eff_mode=='remote':
            reasons.append('Remote')
        elif eff_mode=='hybrid':
            reasons.append('Hybrid')
        if transit:
            reasons.append('Transit notes listed')
        if eff_expense=='no_cost':
            reasons.append('No cost')
        elif eff_expense=='reimbursed':
            reasons.append('Expenses reimbursed')
        if access:
            reasons.append('Access info listed')
        if supplied:
            reasons.append('Supplies provided')

        unknown=[]
        if eff_commitment=='unknown':
            unknown.append('commitment type')
        if eff_mode!='remote' and not transit:
            unknown.append('transit options')
        if eff_mode!='remote' and not access:
            unknown.append('venue access')
        if eff_expense=='unknown':
            unknown.append('expense policy')
        return True,reasons[:4],unknown

    matched=[]
    candidates=open_roles if (filtering or open_roles) else [r for r in roles if not r.get('delivery')]
    for r in candidates:
        ok,reasons,unknown=role_fit(r)
        if ok:
            matched.append((r,reasons,unknown))
    if filtering:
        if not matched:
            return False,None,[],[]
        matched.sort(key=lambda item:(len(item[2]),item[0].get('minutes',120),-len(item[1])))
        best,reasons,unknown=matched[0]
        return True,best['id'],reasons,unknown
    if not matched:
        return True,None,[],[]
    matched.sort(key=lambda item:(len(item[2]),item[0].get('minutes',120),-len(item[1])))
    best,reasons,unknown=matched[0]
    return True,best['id'],reasons,unknown

def summary(p,user_id=None,invitations=(),intake_templates=None):
    from .campaign_status import is_closed
    from .recurrence_waitlist import active_waitlist_holds
    s=normalize(p.state)
    # Never include members, private messages, user addresses, or join codes.
    progress=supply_quantities(s)
    reserved={item_id:item['pledged']+item['received'] for item_id,item in progress.items()}
    confirmed_roles={x['role_id'] for x in s['role_signups'] if user_id and x['user_id']==user_id and x['status'] in {'confirmed','attended'}}
    tmap=intake_templates or {}
    visible_roles=[]
    for r in s['roles']:
        row=role_with_practical_defaults(r if (p.owner_id==user_id or r['id'] in confirmed_roles) else {k:v for k,v in r.items() if k!='checklist'})
        if r.get('intake_template_id') and r['intake_template_id'] in tmap:
            row['intake_template']=tmap[r['intake_template_id']]
        visible_roles.append(row)
    role_counts={r['id']:sum(x['role_id']==r['id'] and x['status'] in {'confirmed','attended'} for x in s['role_signups'])+sum(invitation.role_id==r['id'] for invitation in invitations)+active_waitlist_holds(s,r['id']) for r in s['roles']}
    _,best_fit_role_id,fit_reasons,unknown_details=evaluate_practical_fit(s,role_counts)
    return {'id':p.id,'title':s['title'],'goal':s['goal'],'kind':opportunity_kind(s),'microtask':s.get('microtask'),'help_status':s.get('help_status'),'starts_at':s['starts_at'],'ends_at':s['ends_at'],'timezone':s['timezone'],'location':s['location'],'category':s['category'],'demo':s['demo'],'closed':is_closed(s),'series':s.get('series'),'inspired_by':s.get('inspired_by'),'roles':visible_roles,'supplies':[{**item,**({'acceptance':policy} if (policy:=policy_for(s,item['id'])) else {})} for item in s['supplies']],'visibility':s['visibility'],'host_name':s['members'][0]['name'],'is_organizer':p.owner_id==user_id,'roles_filled':sum(x['status'] in {'confirmed','attended'} for x in s['role_signups'])+len(invitations)+active_waitlist_holds(s),'roles_requested':sum(x['status']=='requested' for x in s['role_signups']),'supply_progress':progress,'kits':kit_projection(s,progress),'pantry_campaign':project_campaign(s,progress),'supply_pledged':sum(reserved.values()),'role_counts':role_counts,'supply_counts':reserved,'fit_reasons':fit_reasons,'unknown_details':unknown_details,'best_fit_role_id':best_fit_role_id}

def badges(events,minutes,points,helps=0,organizes=0):
    return [dict(id=id,title=title,description=description,current=current,target=target,earned=current>=target,percent=min(100,round(current/target*100))) for id,title,description,current,target in [
        ('first-step','First good step','Attend your first community event or goal',events,1),
        ('regular','Community regular','Show up for 5 different community efforts',events,5),
        ('time-giver','Time well given','Contribute 10 verified volunteer hours',minutes/60,10),
        ('helping-hands','Helping hands','Earn 50 confirmed supply points',points,50),
        ('changemaker','Changemaker','Contribute 50 verified volunteer hours',minutes/60,50),
        ('community-pillar','Community pillar','Attend 20 different community efforts',events,20),
        ('first-help','First helping hand','Complete a verified help request',helps,1),
        ('idea-to-action','Idea into action','Organize an event for a community idea and publish the result',organizes,1),
        ('neighbor-you-can-count-on','Neighbor you can count on','Complete 3 verified help requests',helps,3),
        ('community-builder','Community builder','Publish outcomes for 3 events organized around community ideas',organizes,3)]]
