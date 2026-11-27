"""Organizer-owned mission batch snapshots and invitation capacity rechecks."""
import copy
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from itertools import combinations
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from .community_domain import Preferences, normalize
from .db import Membership, Project, RoleInvitation, SessionLocal, UserProfile, public_opportunity
from .domain import role_minutes
from .mission_batch_engine import Batch, Mission, Pair, Volunteer, MODEL_VERSION, solve
from .recruitment import recruitment_input
from .recruitment_engine import ended, overlaps

MAX_MISSIONS=8
HORIZON=timedelta(days=30)
RUN_TTL=timedelta(hours=1)


class Selection(BaseModel):
    other_projects:list[UUID]=Field(min_length=1,max_length=MAX_MISSIONS-1)
    revision:int=Field(ge=0)


def in_horizon(state, at):
    task=state.get('microtask')
    if not task or state.get('demo'):
        return False
    due=datetime.fromisoformat(task['due_at'])
    end=datetime.fromisoformat(state['ends_at']) if state.get('ends_at') else due
    return at<min(end,due)<=at+HORIZON


def remaining(profile,used_minutes,used_missions):
    cap=profile.matching_batch_capacity_minutes
    if cap is None:
        return profile.matching_capacity_minutes,max(0,1-used_missions)
    return max(0,cap-used_minutes),MAX_MISSIONS


def committed_minutes(projects, volunteer_ids, at):
    used_minutes,used_missions=Counter(),Counter()
    for project in projects:
        if not in_horizon(project.state,at):
            continue
        for vid in volunteer_ids:
            minutes=role_minutes(project.state,vid,at)
            if minutes:
                used_minutes[vid]+=minutes
                used_missions[vid]+=1
    return used_minutes,used_missions


def check_batch_capacity(db, owner_id, volunteer_id, role_minutes_needed, *, exclude_project=None):
    # This runs under the existing volunteer-profile lock used at invitation and acceptance.
    row=db.get(UserProfile,volunteer_id)
    profile=Preferences(**(row.preferences if row else {}))
    participant=select(Membership.project_id).where(Membership.user_id==volunteer_id)
    invited=select(RoleInvitation.project_id).where(RoleInvitation.user_id==volunteer_id,RoleInvitation.status=='invited')
    rows=db.scalars(select(Project).where(Project.owner_id==owner_id,Project.id!=exclude_project,
        (Project.id.in_(participant)|Project.id.in_(invited)))).all()
    mins,missions=committed_minutes(rows,[volunteer_id],datetime.now(timezone.utc))
    available,count=remaining(profile,mins[volunteer_id],missions[volunteer_id])
    if not count or available<role_minutes_needed:
        raise HTTPException(409,'The volunteer’s remaining capacity across these missions has changed. Run matching again.')


def saved_proposal(db,target,owner_id,data):
    anchor_id=data.get('batch_project_id')
    if not isinstance(anchor_id,str) or len(anchor_id)>40:
        raise HTTPException(404,'Mission batch not found.')
    anchor=db.get(Project,anchor_id)
    if not anchor or anchor.owner_id!=owner_id:
        raise HTTPException(404,'Mission batch not found.')
    run=anchor.state.get('mission_batch')
    if (not run or run['id']!=data.get('batch_id') or run['model_version']!=MODEL_VERSION or
        datetime.fromisoformat(run['expires_at'])<=datetime.now(timezone.utc)):
        raise HTTPException(409,'This mission batch has expired or changed. Run matching again.')
    proposal=next((p for p in run['proposals'] if p['id']==data.get('proposal_id') and p['project_id']==target.id),None)
    if not proposal or not target.state.get('microtask'):
        raise HTTPException(404,'Mission batch proposal not found.')
    return proposal


def make_snapshot(db,projects,related,at):
    missions,by_pair=[],{}
    pool_truncated=False
    for project in projects:
        state=normalize(project.state)
        roles,edges,member_places,_,truncated=recruitment_input(db,project,state)
        role=roles[0]
        task=state['microtask']
        due=datetime.fromisoformat(state['starts_at'] or task['due_at'])
        until=due-at
        priority=3 if until<=timedelta(days=1) else 2 if until<=timedelta(days=3) else 1
        missions.append(Mission(project.id,role['minutes'],role['vacancies'],priority,member_places))
        pool_truncated |= truncated
        for edge in edges:
            pair=Pair(project.id,edge['user_id'],edge['score'],edge['new_member'])
            by_pair[pair]=edge
    candidates=sorted({pair.volunteer_id for pair in by_pair})
    mins,counts=committed_minutes(related,candidates,at)
    profiles=db.scalars(select(UserProfile).where(UserProfile.user_id.in_(candidates))).all() if candidates else []
    volunteers=tuple(sorted((Volunteer(row.user_id,*remaining(Preferences(**row.preferences),
                       mins[row.user_id],counts[row.user_id])) for row in profiles),key=lambda item:item.id))
    capacity={v.id:v for v in volunteers}
    effort={m.id:m.minutes for m in missions}
    pairs=tuple(sorted(pair for pair in by_pair if pair.volunteer_id in capacity and
        capacity[pair.volunteer_id].max_missions and capacity[pair.volunteer_id].remaining_minutes>=effort[pair.mission_id]))
    conflicts=tuple(sorted(tuple(sorted((a.id,b.id))) for a,b in combinations(projects,2) if overlaps(a.state,b.state)))
    return Batch(tuple(missions),volunteers,pairs,conflicts),by_pair,pool_truncated


def restore_snapshot(value):
    return Batch(tuple(Mission(**row) for row in value['missions']),
                 tuple(Volunteer(**row) for row in value['volunteers']),tuple(Pair(**row) for row in value['pairs']),
                 tuple(tuple(pair) for pair in value['conflicts']))


def install(app,current,rate,organizer,persist,event):
    def own(db,project_id,user):
        p=db.get(Project,str(project_id))
        if not p or not p.state.get('microtask') or p.owner_id!=user.id:
            raise HTTPException(404,'Skill Mission not found.')
        organizer(p,user)
        return p

    def available(db, owner_id, at):
        return [p for p in owned_missions(db,owner_id) if in_horizon(p.state,at) and
                (public_opportunity(db,p) or p.state['visibility']=='private')]

    def owned_missions(db,owner_id):
        return db.scalars(select(Project).where(Project.owner_id==owner_id,
            Project.state['microtask']['due_at'].as_string().is_not(None)).order_by(Project.id)).all()

    @app.get('/v1/projects/{anchor_id}/mission-batch')
    def list_missions(anchor_id:UUID,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            anchor=own(db,anchor_id,user)
            instant=datetime.now(timezone.utc)
            run=anchor.state.get('mission_batch')
            return {'projects':[{'id':p.id,'title':p.state['title'],'due_at':p.state['microtask']['due_at']}
                       for p in available(db,user.id,instant) if p.id!=anchor.id],
                    'can_run':in_horizon(anchor.state,instant),
                    'latest':{key:value for key,value in run.items() if key!='snapshot'} if run else None}

    @app.post('/v1/projects/{anchor_id}/mission-batch')
    def create_batch(anchor_id:UUID,body:Selection,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            rate(('mission-batch',user.id),8)
            anchor=own(db,anchor_id,user)
            if anchor.revision!=body.revision:
                raise HTTPException(409,'The Skill Mission changed. Refresh and run matching again.')
            ids={anchor.id,*map(str,body.other_projects)}
            if len(ids)!=len(body.other_projects)+1:
                raise HTTPException(422,'Select distinct Skill Missions.')
            instant=datetime.now(timezone.utc)
            related=owned_missions(db,user.id)
            projects=[p for p in related if p.id in ids and in_horizon(p.state,instant)
                      and (p.state['visibility']=='private' or public_opportunity(db,p))]
            if len(projects)!=len(ids):
                raise HTTPException(409,'Use your own Skill Missions with open work in the next 30 days.')
            batch,details,truncated=make_snapshot(db,projects,related,instant)
            revisions={p.id:p.revision for p in projects}
            names={p.id:p.state['title'] for p in projects}
            owner_id=user.id
        selected,stats=solve(batch)
        coverage=Counter(pair.mission_id for pair in selected)
        run={'id':str(uuid4()),'model_version':MODEL_VERSION,'snapshot_hash':batch.digest,'snapshot':asdict(batch),
             'created_at':instant.isoformat(),'expires_at':(instant+RUN_TTL).isoformat(),'pool_truncated':truncated,
             **stats,'revisions':revisions,
             'proposals':[{**details[pair],'id':str(uuid4()),'project_id':pair.mission_id,'project_title':names[pair.mission_id]}
                          for pair in selected],
             'missions':[{'id':m.id,'title':names[m.id],'covered':coverage[m.id],'open':m.places} for m in batch.missions]}
        with SessionLocal() as db:
            user=current(request,db)
            anchor=own(db,anchor_id,user)
            checks=dict(db.execute(select(Project.id,Project.revision).where(Project.owner_id==owner_id,Project.id.in_(ids))).all())
            if checks!=revisions:
                raise HTTPException(409,'A selected mission changed during matching. Run it again.')
            state=copy.deepcopy(anchor.state)
            state['mission_batch']=run
            event(state,user,'created a Skill Mission matching proposal')
            persist(db,anchor,state,body.revision)
        return {key:value for key,value in run.items() if key!='snapshot'}

    @app.get('/v1/projects/{anchor_id}/mission-batch/replay')
    def replay(anchor_id:UUID,request:Request):
        with SessionLocal() as db:
            user=current(request,db)
            rate(('mission-replay',user.id),8)
            run=own(db,anchor_id,user).state.get('mission_batch')
            if not run or run['model_version']!=MODEL_VERSION:
                raise HTTPException(404,'No current matching snapshot to replay.')
            snapshot=restore_snapshot(run['snapshot'])
        if snapshot.digest!=run['snapshot_hash']:
            raise HTTPException(409,'The matching snapshot could not be verified.')
        selected,stats=solve(snapshot)
        return {'id':run['id'],'snapshot_hash':snapshot.digest,**stats,
                'pairs':[[pair.mission_id,pair.volunteer_id] for pair in selected]}
