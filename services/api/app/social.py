"""Public member cards, consent-based connections, and private messages."""
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Query, Request
from pydantic import ConfigDict, Field
from sqlalchemy import delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from .community import fail, now, preferences
from .community_domain import CleanModel, badges, normalize, opportunity_ended
from .db import DirectMessage, Friendship, MemberReport, MemberShowcase, Membership, Project, SessionLocal, SocialNotice, User, UserProfile, public_opportunity
from .recognition import community_points, rankings, totals
from .notifications import enqueue_message


class FriendAction(CleanModel):
    action: Literal['request','accept','decline','unfriend','block','unblock']


class NewMessage(CleanModel):
    body: str = Field(min_length=1,max_length=2000)


class Invite(CleanModel):
    project_id: str


class Report(CleanModel):
    kind: Literal['profile','message','listing']
    target_id: str = Field(max_length=80)
    reason: str = Field(min_length=5,max_length=500)


class ShowcaseEdit(CleanModel):
    model_config=ConfigDict(extra='forbid')
    about: str = Field(max_length=280)
    featured_badge_ids: list[Annotated[str, Field(max_length=40)]] = Field(max_length=3)


def earned_badges(contributions):
    return [{key: badge[key] for key in ('id','title','description')}
            for badge in badges(**contributions) if badge['earned']]


def real(user):
    return user and not user.email.endswith('@example.invalid')


def pair(first, second):
    return tuple(sorted((first, second)))


def relation(db, a, b, lock=False):
    return db.get(Friendship,pair(a,b),with_for_update=lock)


def visible_status(row, viewer_id):
    if not row:return 'none'
    if viewer_id in row.blocked_by:return 'blocked'
    if row.blocked_by:return 'none'
    if row.status=='accepted':return 'friends'
    if row.status=='pending':return 'sent' if row.requester_id==viewer_id else 'received'
    if row.status=='declined' and row.requester_id==viewer_id and (
        datetime.now(timezone.utc)-datetime.fromisoformat(row.changed_at)<timedelta(days=7)
    ):return 'sent'
    return 'none'


def participating(project, user_id):
    return any(signup['user_id']==user_id and signup['status'] in {'confirmed','attended'}
               for signup in project.state.get('role_signups', []))


def shared_event(db, a, b):
    other = aliased(Membership)
    projects = db.scalars(select(Project).join(Membership, Membership.project_id==Project.id)
                          .join(other, other.project_id==Project.id)
                          .where(Membership.user_id==a, other.user_id==b))
    return max((p for p in projects if p.state.get('starts_at') and not p.state.get('help_request')
                and not p.state['demo'] and participating(p,a) and participating(p,b)),
               key=lambda p:p.state['starts_at'],default=None)


def notify(db, recipient, actor, kind, project_id=None):
    db.add(SocialNotice(id=str(uuid4()),recipient_id=recipient,actor_id=actor,kind=kind,project_id=project_id,created_at=now()))


def install(app, current, rate):
    def member(request, db):
        user=current(request,db)
        if not real(user):fail('Use a full account to connect with people.',403)
        return user

    def target(db, user_id):
        user=db.get(User,user_id)
        if not real(user):fail('Member not found.',404)
        return user

    def shared_visible(db, viewer, other, prefs):
        return viewer and prefs['event_discoverable'] and preferences(db,viewer.id)['event_discoverable'] and shared_event(db,viewer.id,other.id)

    @app.get('/v1/members')
    def search_members(request:Request,q:str=Query(min_length=2,max_length=80)):
        query=q.strip()
        if len(query)<2:return []
        with SessionLocal() as db:
            user=member(request,db);rate(('people-search',user.id),60)
            blocked={r.high_id if r.low_id==user.id else r.low_id for r in db.scalars(select(Friendship).where(
                or_(Friendship.low_id==user.id,Friendship.high_id==user.id))) if r.blocked_by}
            rows=db.execute(select(User.id,User.name).join(UserProfile, UserProfile.user_id==User.id).where(
                User.id!=user.id,~User.email.endswith('@example.invalid'),
                UserProfile.preferences['public_profile'].as_boolean().is_(True),
                User.name.icontains(query,autoescape=True),
                User.id.not_in(blocked),
            ).order_by(User.name,User.id).limit(20))
            return [{'id':uid,'name':name} for uid,name in rows]

    @app.get('/v1/members/{user_id}')
    def profile(user_id:str,request:Request):
        with SessionLocal() as db:
            user=target(db,user_id);viewer=current(request,db,optional=True)
            viewer=viewer if real(viewer) else None
            own=bool(viewer and viewer.id==user.id)
            relationship=relation(db,viewer.id,user.id) if viewer and not own else None
            p=preferences(db,user.id)
            if relationship and relationship.blocked_by and viewer.id not in relationship.blocked_by:
                fail('Member not found.',404)
            if not (own or p['public_profile'] or relationship or shared_visible(db,viewer,user,p)):
                fail('Member not found.',404)
            show_progress=own or p['public_profile']
            locality=', '.join(p[field] for field in ('city','region','country') if p[field])
            global_rank=local_rank=None
            if show_progress and p['leaderboard_opt_in']:
                global_rank=next((r['rank'] for r in rankings(db) if r['user_id']==user.id),None)
                if locality and (own or p['show_profile_locality']):
                    local_rank=next((r['rank'] for r in rankings(db,p['city'] or p['region'] or p['country']) if r['user_id']==user.id),None)
            contributions=totals(db,user.id) if show_progress else None
            public_badges=earned_badges(contributions) if contributions is not None else []
            showcase=None
            if show_progress:
                row=db.get(MemberShowcase,user.id)
                earned_ids={badge['id'] for badge in public_badges}
                showcase={'about':row.about if row else '',
                          'featured_badge_ids':[badge_id for badge_id in row.featured_badge_ids if badge_id in earned_ids] if row else []}
            balance=community_points(contributions['events'],contributions['minutes'],contributions['helps']) if contributions and (
                own or p['leaderboard_opt_in']) else None
            return dict(id=user.id,name=user.name,public=p['public_profile'],
                        locality=locality if own or (p['public_profile'] and p['show_profile_locality']) else '',
                        badges=public_badges,showcase=showcase,global_rank=global_rank,local_rank=local_rank,community_points=balance,
                        impact={key:contributions[key] for key in ('events','minutes','helps','organizes')}
                        if contributions is not None else None,
                        connection=visible_status(relationship,viewer.id) if viewer and not own else 'none')

    @app.post('/v1/members/me/showcase')
    def edit_showcase(body: ShowcaseEdit, request: Request):
        with SessionLocal() as db:
            user=member(request,db)
            earned={badge['id'] for badge in earned_badges(totals(db,user.id))}
            choices=body.featured_badge_ids
            if len(set(choices))!=len(choices) or not earned.issuperset(choices):
                fail('Choose up to three different badges you have already earned.')
            values=body.model_dump()
            insert=sqlite_insert if db.bind.dialect.name=='sqlite' else pg_insert
            db.execute(insert(MemberShowcase).values(user_id=user.id,**values).on_conflict_do_update(
                index_elements=[MemberShowcase.user_id],set_=values,
            ))
            db.commit()
            return values

    @app.get('/v1/projects/{project_id}/neighbors')
    def neighbors(project_id:str,request:Request):
        with SessionLocal() as db:
            user=member(request,db)
            project=db.get(Project,project_id)
            if not project or project.state['demo'] or not project.state.get('starts_at') or project.state.get('help_request') or not participating(project,user.id):
                return []
            if not preferences(db,user.id)['event_discoverable']:return []
            rows=[]
            for signup in project.state.get('role_signups', []):
                uid=signup['user_id']
                if uid==user.id or signup['status'] not in {'confirmed','attended'}:continue
                rel=relation(db,user.id,uid)
                if not (rel and rel.blocked_by) and preferences(db,uid)['event_discoverable'] and real(db.get(User,uid)):
                    rows.append({'id':uid,'name':signup['name']})
            return rows

    @app.post('/v1/members/{user_id}/connection')
    def connection(user_id:str,body:FriendAction,request:Request):
        with SessionLocal() as db:
            actor=member(request,db);other=target(db,user_id)
            if actor.id==other.id:fail('Choose another member.')
            action=body.action
            row=relation(db,actor.id,other.id,lock=True)
            if action=='request':
                p=preferences(db,other.id)
                common=shared_visible(db,actor,other,p)
                if not (p['public_profile'] or common):
                    fail('Member not found.',404)
                if row and row.blocked_by:fail('This member is unavailable.',403)
                if visible_status(row,actor.id)!='none':
                    return {'connection':visible_status(row,actor.id)}
                rate(('friend-requests',actor.id),15,3600)
                if not row:
                    low,high=pair(actor.id,other.id)
                    row=Friendship(low_id=low,high_id=high,blocked_by=[])
                else:
                    db.execute(delete(SocialNotice).where(SocialNotice.kind=='friend_request',or_(
                        (SocialNotice.actor_id==actor.id)&(SocialNotice.recipient_id==other.id),
                        (SocialNotice.actor_id==other.id)&(SocialNotice.recipient_id==actor.id))))
                row.requester_id,row.status=actor.id,'pending'
                db.add(row)
                notify(db,other.id,actor.id,'friend_request',common.id if common else None)
            elif action in {'accept','decline'}:
                if not row or row.blocked_by or row.status!='pending' or row.requester_id!=other.id:
                    fail('This friend request is no longer pending.',409)
                row.status='accepted' if action=='accept' else 'declined'
                if action=='accept':notify(db,other.id,actor.id,'friend_accepted')
            elif action=='unfriend':
                if not row or row.status!='accepted':fail('You are already disconnected.',409)
                row.status='removed'
            elif action=='block':
                if not row:
                    low,high=pair(actor.id,other.id)
                    row=Friendship(low_id=low,high_id=high,requester_id=actor.id,blocked_by=[])
                    db.add(row)
                row.blocked_by=sorted(set(row.blocked_by)|{actor.id})
                row.status='removed'
            elif action=='unblock':
                if not row or actor.id not in row.blocked_by:fail('This member is already unblocked.',409)
                row.blocked_by=[uid for uid in row.blocked_by if uid!=actor.id]
            row.changed_at=now()
            try:db.commit()
            except IntegrityError:
                db.rollback()
                fail('The connection changed. Refresh and try again.',409)
            return {'connection':visible_status(row,actor.id)}

    @app.get('/v1/social')
    def updates(request:Request):
        with SessionLocal() as db:
            user=member(request,db)
            connections=db.scalars(select(Friendship).where(or_(Friendship.low_id==user.id,Friendship.high_id==user.id))).all()
            by_id={row.high_id if row.low_id==user.id else row.low_id:row for row in connections}
            threads={uid:dict(id=uid,name=db.get(User,uid).name,connection=visible_status(row,user.id),unread=0)
                     for uid,row in by_id.items() if row.status=='accepted' or user.id in row.blocked_by}
            messages=db.scalars(select(DirectMessage).where(or_(
                DirectMessage.sender_id==user.id,DirectMessage.recipient_id==user.id,
            )).order_by(DirectMessage.created_at.desc()).limit(500))
            for msg in messages:
                other=msg.recipient_id if msg.sender_id==user.id else msg.sender_id
                if other not in threads:
                    threads[other]=dict(id=other,name=db.get(User,other).name,connection=visible_status(by_id.get(other),user.id),unread=0)
                if msg.recipient_id==user.id and not msg.read_at and threads[other]['connection']=='friends':threads[other]['unread']+=1
            rows=db.scalars(select(SocialNotice).where(SocialNotice.recipient_id==user.id).order_by(
                SocialNotice.created_at.desc()).limit(100))
            notices=[]
            for row in rows:
                rel=by_id.get(row.actor_id)
                if rel and rel.blocked_by:continue
                if row.kind=='friend_request' and visible_status(rel,user.id)!='received':continue
                project=db.get(Project,row.project_id) if row.project_id else None
                actor=db.get(User,row.actor_id)
                if row.kind=='friend_request' and project:
                    if not (preferences(db,user.id)['event_discoverable'] and preferences(db,actor.id)['event_discoverable']
                            and participating(project,user.id) and participating(project,actor.id)):
                        project=None
                if row.kind in {'friend_invite','priority_opened'} and not public_opportunity(db,project):
                    continue
                notices.append(dict(id=row.id,actor_id=row.actor_id,name=actor.name,kind=row.kind,
                                    project_id=project.id if project and row.kind!='friend_request' else None,
                                    project_title=project.state['title'] if project else None,read_at=row.read_at))
            return {'threads':list(threads.values()),'notices':notices}

    @app.post('/v1/social/{notice_id}/read')
    def read_notice(notice_id:str,request:Request):
        with SessionLocal() as db:
            user=member(request,db);row=db.get(SocialNotice,notice_id)
            if not row or row.recipient_id!=user.id:fail('Update not found.',404)
            row.read_at=row.read_at or now();db.commit()
            return {'ok':True}

    def conversation_filter(a,b):
        return or_((DirectMessage.sender_id==a)&(DirectMessage.recipient_id==b),
                   (DirectMessage.sender_id==b)&(DirectMessage.recipient_id==a))

    @app.get('/v1/messages/{user_id}')
    def conversation(user_id:str,request:Request):
        with SessionLocal() as db:
            user=member(request,db);other=target(db,user_id)
            if user.id==other.id:fail('Choose another member.')
            rel=relation(db,user.id,other.id)
            rows=db.scalars(select(DirectMessage).where(conversation_filter(user.id,other.id)).order_by(
                DirectMessage.created_at.desc(),DirectMessage.id.desc()).limit(100)).all()
            if not rows and visible_status(rel,user.id) not in {'friends','blocked'}:fail('Conversation not found.',404)
            return dict(name=other.name,connection=visible_status(rel,user.id),
                        messages=[dict(id=m.id,body=m.body,mine=m.sender_id==user.id,created_at=m.created_at) for m in reversed(rows)])

    @app.post('/v1/messages/{user_id}/read')
    def read_conversation(user_id:str,request:Request):
        with SessionLocal() as db:
            user=member(request,db)
            db.execute(update(DirectMessage).where(DirectMessage.sender_id==user_id,
                       DirectMessage.recipient_id==user.id,DirectMessage.read_at.is_(None)).values(read_at=now()))
            db.commit()
            return {'ok':True}

    @app.post('/v1/messages/{user_id}')
    def send_message(user_id:str,body:NewMessage,request:Request):
        with SessionLocal() as db:
            user=member(request,db);other=target(db,user_id)
            if visible_status(relation(db,user.id,other.id,lock=True),user.id)!='friends':
                fail('Messages are available to accepted friends.',403)
            rate(('direct-message',user.id),40)
            row=DirectMessage(id=str(uuid4()),sender_id=user.id,recipient_id=other.id,body=body.body,created_at=now())
            db.add(row);enqueue_message(db,row);db.commit()
            return {'id':row.id,'body':row.body,'mine':True,'created_at':row.created_at}

    @app.post('/v1/members/{user_id}/invite')
    def invite(user_id:str,body:Invite,request:Request):
        with SessionLocal() as db:
            user=member(request,db);other=target(db,user_id)
            if visible_status(relation(db,user.id,other.id,lock=True),user.id)!='friends':
                fail('Only accepted friends can be invited.',403)
            project=db.get(Project,body.project_id)
            if (not public_opportunity(db,project)
                or project.state.get('help_status','open')!='open'
                or opportunity_ended(normalize(project.state),datetime.now(timezone.utc))):
                fail('Choose an open, public opportunity.',404)
            if not db.scalar(select(SocialNotice.id).where(SocialNotice.recipient_id==other.id,SocialNotice.actor_id==user.id,
                             SocialNotice.project_id==project.id,SocialNotice.kind=='friend_invite')):
                rate(('friend-invite',user.id),20,3600)
                notify(db,other.id,user.id,'friend_invite',project.id)
                db.commit()
            return {'ok':True}

    @app.post('/v1/reports')
    def report(body:Report,request:Request):
        with SessionLocal() as db:
            user=member(request,db)
            if body.kind=='message':
                message=db.get(DirectMessage,body.target_id)
                if not message or message.recipient_id!=user.id:fail('Message not found.',404)
            elif body.kind=='listing':
                project=db.get(Project,body.target_id)
                if not project or project.state['demo'] or (not public_opportunity(db,project) and not db.get(Membership,(project.id,user.id))):
                    fail('Listing not found.',404)
            else:
                target(db,body.target_id)
            rate(('report',user.id),10,3600)
            db.add(MemberReport(id=str(uuid4()),reporter_id=user.id,kind=body.kind,target_id=body.target_id,
                                reason=body.reason,created_at=now()))
            db.commit()
            return {'ok':True}
