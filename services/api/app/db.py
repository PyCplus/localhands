import os, re
from contextvars import ContextVar
from datetime import datetime, timezone
from sqlalchemy import create_engine, inspect, String, Text, Integer, BigInteger, JSON, ForeignKey, Boolean, Float, Index, CheckConstraint, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./relaygraph.db')
DATABASE_SCHEMA=os.getenv('DATABASE_SCHEMA','')
if os.getenv('LOCALHANDS_PUBLIC_RELEASE') == '1':
    if not DATABASE_URL.startswith('postgresql+psycopg://') or DATABASE_SCHEMA != 'relaygraph':
        raise RuntimeError('Configure the production PostgreSQL connection and private relaygraph schema.')
if DATABASE_SCHEMA and (DATABASE_URL.startswith('sqlite') or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}',DATABASE_SCHEMA)):
    raise RuntimeError('DATABASE_SCHEMA must name a dedicated PostgreSQL schema.')
if os.getenv('AUTH_MODE')=='supabase' and not DATABASE_URL.startswith('sqlite') and DATABASE_SCHEMA in {'','public','auth','storage'}:
    raise RuntimeError('Supabase Auth with PostgreSQL requires a dedicated private DATABASE_SCHEMA.')
engine=create_engine(DATABASE_URL,connect_args={'check_same_thread':False,'timeout':15} if DATABASE_URL.startswith('sqlite') else {},pool_pre_ping=True)
if DATABASE_SCHEMA:
    engine=engine.execution_options(schema_translate_map={None:DATABASE_SCHEMA})
_sessions=sessionmaker(engine,expire_on_commit=False)
sandbox_engine=ContextVar('sandbox_engine',default=None)

def SessionLocal():
    override=sandbox_engine.get()
    return _sessions(bind=override) if override is not None else _sessions()
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    email:Mapped[str]=mapped_column(String,unique=True)
    name:Mapped[str]=mapped_column(String)
    password:Mapped[str]=mapped_column(Text)
class AuthIdentity(Base):
    __tablename__='auth_identities'
    issuer:Mapped[str]=mapped_column(String,primary_key=True)
    subject:Mapped[str]=mapped_column(String,primary_key=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),unique=True)
class Session(Base):
    __tablename__='sessions'
    token_hash:Mapped[str]=mapped_column(String,primary_key=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    expires:Mapped[int]=mapped_column(Integer)
class Project(Base):
    __tablename__='projects'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    owner_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    join_code:Mapped[str]=mapped_column(String,unique=True)
    revision:Mapped[int]=mapped_column(Integer,default=0)
    state:Mapped[dict]=mapped_column(JSON)
class Membership(Base):
    __tablename__='memberships'
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'),primary_key=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
class ResourceOrganization(Base):
    __tablename__='resource_organizations'
    owner_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    name:Mapped[str]=mapped_column(String(100))
    kind:Mapped[str]=mapped_column(String(32))
    website:Mapped[str]=mapped_column(String(300))
    verified_at:Mapped[str|None]=mapped_column(String)
class ResourcePublication(Base):
    __tablename__='resource_publications'
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id',ondelete='CASCADE'),primary_key=True)
    organization_id:Mapped[str]=mapped_column(ForeignKey('resource_organizations.owner_id',ondelete='CASCADE'),index=True)
    latitude:Mapped[float]=mapped_column(Float)
    longitude:Mapped[float]=mapped_column(Float)
    confirmed_at:Mapped[str]=mapped_column(String)
    expires_at:Mapped[str]=mapped_column(String)
    priority:Mapped[str]=mapped_column(String(10))
    logistics:Mapped[str]=mapped_column(String(500))
    __table_args__=(
        CheckConstraint('latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180',name='resource_coordinates'),
        CheckConstraint("priority IN ('low','normal','high')",name='resource_priority'),
    )
class OrganizationSkillEvidence(Base):
    __tablename__='organization_skill_evidence'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    organization_id:Mapped[str]=mapped_column(ForeignKey('resource_organizations.owner_id',ondelete='CASCADE'),index=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),index=True)
    skill:Mapped[str]=mapped_column(String(40))
    organization_verified_at:Mapped[str]=mapped_column(String)
    reviewed_at:Mapped[str]=mapped_column(String)
    valid_until:Mapped[str]=mapped_column(String)
    revoked_at:Mapped[str|None]=mapped_column(String)
    revoked_by:Mapped[str|None]=mapped_column(String)
    __table_args__=(Index('uq_organization_skill_evidence_active','organization_id','user_id','skill',unique=True,
                          postgresql_where=text('revoked_at IS NULL'),sqlite_where=text('revoked_at IS NULL')),)
class SavedOpportunity(Base):
    __tablename__='saved_opportunities'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id',ondelete='CASCADE'),primary_key=True,index=True)
    created_at:Mapped[str]=mapped_column(String)
class UserProfile(Base):
    __tablename__='user_profiles'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    preferences:Mapped[dict]=mapped_column(JSON,default=dict)
class MemberShowcase(Base):
    __tablename__='member_showcases'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    about:Mapped[str]=mapped_column(String(280))
    featured_badge_ids:Mapped[list]=mapped_column(JSON)
class UserSettings(Base):
    __tablename__='user_settings'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    preferences:Mapped[dict]=mapped_column(JSON)
class NotificationEmailVerification(Base):
    __tablename__='notification_email_verifications'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    email:Mapped[str]=mapped_column(String)
    code_hash:Mapped[str|None]=mapped_column(String(64),nullable=True)
    sent_at:Mapped[int]=mapped_column(BigInteger)
    expires_at:Mapped[int]=mapped_column(BigInteger)
    verified_at:Mapped[int|None]=mapped_column(BigInteger,nullable=True)
class NotificationEmail(Base):
    __tablename__='notification_emails'
    id:Mapped[str]=mapped_column(String(64),primary_key=True)
    recipient_id:Mapped[str]=mapped_column(ForeignKey('users.id',ondelete='CASCADE'),index=True)
    kind:Mapped[str]=mapped_column(String(20))
    source_id:Mapped[str]=mapped_column(String)
    state:Mapped[str]=mapped_column(String(12),default='queued')
    attempts:Mapped[int]=mapped_column(Integer,default=0)
    next_attempt_at:Mapped[int]=mapped_column(BigInteger)
    expires_at:Mapped[int]=mapped_column(BigInteger)
    claim_token:Mapped[str|None]=mapped_column(String(32),nullable=True)
    __table_args__=(Index('ix_notification_emails_due','state','next_attempt_at'),)
class InboxMessage(Base):
    __tablename__='inbox_messages'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    recipient_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    sender_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'))
    subject:Mapped[str]=mapped_column(String(160))
    body:Mapped[str]=mapped_column(Text)
    created_at:Mapped[str]=mapped_column(String)
    read_at:Mapped[str|None]=mapped_column(String,nullable=True)
class Contribution(Base):
    __tablename__='contributions'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    source_key:Mapped[str]=mapped_column(String,unique=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'))
    recorded_by:Mapped[str]=mapped_column(ForeignKey('users.id'))
    minutes:Mapped[int]=mapped_column(Integer,default=0)
    points:Mapped[int]=mapped_column(Integer,default=0)
    attendance:Mapped[int]=mapped_column(Integer,default=0)
    created_at:Mapped[str]=mapped_column(String)

class VolunteerSearch(Base):
    __tablename__='volunteer_search'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    available:Mapped[bool]=mapped_column(Boolean)
    capacity:Mapped[int]=mapped_column(Integer)
    city:Mapped[str]=mapped_column(String(100),index=True)
    region:Mapped[str]=mapped_column(String(100))
    country:Mapped[str]=mapped_column(String(100))
    lat:Mapped[float|None]=mapped_column(Float,nullable=True,index=True)
    lng:Mapped[float|None]=mapped_column(Float,nullable=True)
    radius_km:Mapped[int]=mapped_column(Integer)

class VolunteerSkill(Base):
    __tablename__='volunteer_search_skills'
    skill:Mapped[str]=mapped_column(String(40),primary_key=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('volunteer_search.user_id'),primary_key=True,index=True)

class RoleInvitation(Base):
    __tablename__='role_invitations'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'),index=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    role_id:Mapped[str]=mapped_column(String(100))
    role_signature:Mapped[str]=mapped_column(String(64))
    status:Mapped[str]=mapped_column(String(20),index=True)
    created_at:Mapped[str]=mapped_column(String)
    __table_args__=(
        Index('uq_role_invitation_pending', 'project_id', 'user_id', unique=True,
              sqlite_where=text("status = 'invited'"), postgresql_where=text("status = 'invited'")),
    )
class CommunityPriority(Base):
    __tablename__='community_priorities'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    author_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    title:Mapped[str]=mapped_column(String(100))
    description:Mapped[str]=mapped_column(Text)
    city:Mapped[str]=mapped_column(String(100))
    region:Mapped[str]=mapped_column(String(100))
    country:Mapped[str]=mapped_column(String(100))
    status:Mapped[str]=mapped_column(String(20))
    created_at:Mapped[str]=mapped_column(String)
    revision:Mapped[int]=mapped_column(Integer,default=0)
    outcome:Mapped[str]=mapped_column(Text,default='')
    source_project_id:Mapped[str|None]=mapped_column(ForeignKey('projects.id'),nullable=True)

class PrioritySupport(Base):
    __tablename__='priority_support'
    priority_id:Mapped[str]=mapped_column(ForeignKey('community_priorities.id'),primary_key=True)
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True,index=True)
    kinds:Mapped[list]=mapped_column(JSON)
    notify:Mapped[bool]=mapped_column(Boolean)

class PriorityProject(Base):
    __tablename__='priority_projects'
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'),primary_key=True)
    priority_id:Mapped[str]=mapped_column(ForeignKey('community_priorities.id'),index=True)
    outcome:Mapped[str]=mapped_column(Text,default='')

class Friendship(Base):
    __tablename__='friendships'
    low_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    high_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True,index=True)
    requester_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    status:Mapped[str]=mapped_column(String(20))
    changed_at:Mapped[str]=mapped_column(String)
    blocked_by:Mapped[list]=mapped_column(JSON,default=list)

class DirectMessage(Base):
    __tablename__='direct_messages'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    sender_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    recipient_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    body:Mapped[str]=mapped_column(Text)
    created_at:Mapped[str]=mapped_column(String)
    read_at:Mapped[str|None]=mapped_column(String,nullable=True)

class SocialNotice(Base):
    __tablename__='social_notices'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    recipient_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    actor_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    kind:Mapped[str]=mapped_column(String(24))
    project_id:Mapped[str|None]=mapped_column(ForeignKey('projects.id'),nullable=True)
    created_at:Mapped[str]=mapped_column(String)
    read_at:Mapped[str|None]=mapped_column(String,nullable=True)

class MemberReport(Base):
    __tablename__='member_reports'
    id:Mapped[str]=mapped_column(String,primary_key=True)
    reporter_id:Mapped[str]=mapped_column(ForeignKey('users.id'),index=True)
    kind:Mapped[str]=mapped_column(String(16))
    target_id:Mapped[str]=mapped_column(String)
    reason:Mapped[str]=mapped_column(Text)
    created_at:Mapped[str]=mapped_column(String)

class BadgeAward(Base):
    __tablename__='badge_awards'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    badge_id:Mapped[str]=mapped_column(String(40),primary_key=True)
    project_id:Mapped[str]=mapped_column(ForeignKey('projects.id'))
    earned_at:Mapped[str]=mapped_column(String)
    seen_at:Mapped[str|None]=mapped_column(String,nullable=True)

class PollIdea(Base):
    __tablename__='poll_ideas'
    id:Mapped[str]=mapped_column(String(64),primary_key=True)
    area:Mapped[str]=mapped_column(String(200),index=True)
    city:Mapped[str]=mapped_column(String(100))
    region:Mapped[str]=mapped_column(String(100))
    country:Mapped[str]=mapped_column(String(100))
    title:Mapped[str]=mapped_column(String(100))
    priority_id:Mapped[str|None]=mapped_column(ForeignKey('community_priorities.id'),nullable=True,unique=True)

class PollAnswer(Base):
    __tablename__='poll_answers'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    area:Mapped[str]=mapped_column(String(200),primary_key=True,index=True)
    rank:Mapped[int]=mapped_column(Integer,primary_key=True)
    idea_id:Mapped[str]=mapped_column(ForeignKey('poll_ideas.id'),index=True)
    note:Mapped[str]=mapped_column(Text)
    __table_args__=(CheckConstraint('rank BETWEEN 1 AND 3',name='poll_rank_range'),
                    UniqueConstraint('user_id','area','idea_id',name='poll_answer_unique_idea'))

RESOURCE_TABLES = {'resource_organizations', 'resource_publications'}
REVIEWED_MIGRATION_TABLES = RESOURCE_TABLES | {'organization_skill_evidence'}
if engine.dialect.name == 'postgresql':
    # Hosted resource tables require the reviewed PostGIS migration and runtime grants.
    Base.metadata.create_all(engine, tables=[table for table in Base.metadata.sorted_tables
                                            if table.name not in REVIEWED_MIGRATION_TABLES])
    inspector = inspect(engine)
    resource_tables_ready = all(inspector.has_table(name, schema=DATABASE_SCHEMA or None)
                                for name in RESOURCE_TABLES)
    skill_evidence_ready = inspector.has_table('organization_skill_evidence', schema=DATABASE_SCHEMA or None)
else:
    Base.metadata.create_all(engine)
    resource_tables_ready = True
    skill_evidence_ready = True


def resource_map_available(db):
    return db.bind.dialect.name == 'sqlite' or resource_tables_ready


def skill_evidence_available(db):
    return db.bind.dialect.name == 'sqlite' or skill_evidence_ready


def mission_organization_approved(db,owner_id,*,lock=False):
    if not resource_map_available(db):
        return False
    organization=db.get(ResourceOrganization,owner_id,with_for_update=lock)
    return bool(organization and organization.verified_at)


def public_opportunity(db,project):
    return bool(project and not (
        project.state.get('equipment_asset') or project.state.get('org_intake_catalog') or project.state.get('outside_service_ledger')
    ) and project.state.get('visibility')=='public' and not project.state['demo'] and (
        not project.state.get('microtask') or mission_organization_approved(db,project.owner_id)
    ))
