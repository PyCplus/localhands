"""Ranked neighborhood ballots. Normalized titles and explicit reuse group answers."""
import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .community_domain import CleanModel, Location
from .db import CommunityPriority, PollAnswer, PollIdea, SessionLocal, User, UserProfile
from .priorities import get_priority


class Answer(CleanModel):
    idea_id:str|None=Field(default=None,max_length=64)
    title:str=Field(default='',max_length=100)
    note:str=Field(default='',max_length=500)


class Ballot(CleanModel):
    location:Location
    answers:list[Answer]=Field(min_length=3,max_length=3)


def key(text):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',text).casefold()))


def area_key(city,region,country):
    return hashlib.sha256('|'.join(map(key,(city,region,country))).encode()).hexdigest()


def tokens(text):
    return set(key(text).split())


def similarity_score(query_text, idea_title):
    q_norm = key(query_text)
    t_norm = key(idea_title)
    if not q_norm or not t_norm:
        return 0.0
    if q_norm == t_norm:
        return 1.0
    if q_norm in t_norm or t_norm in q_norm:
        return 0.85
    q_tokens = tokens(query_text)
    t_tokens = tokens(idea_title)
    overlap = len(q_tokens & t_tokens)
    if not overlap:
        return 0.0
    return overlap / len(q_tokens | t_tokens)


def install(app,current,rate):
    def member(request,db):
        user=current(request,db)
        if user.email.endswith('@example.invalid'):
            raise HTTPException(403,'Use a full account to submit ideas.')
        return user

    def scope_label(city, region, country):
        return ', '.join(part for part in (city, region, country) if part)

    @app.get('/v1/ideas/similar')
    def similar_ideas(city:str=Query('',max_length=100),region:str=Query('',max_length=100),
                      country:str=Query('',max_length=100),q:str=Query('',max_length=100)):
        with SessionLocal() as db:
            if not city or len(key(q)) < 3:
                return {'matches': [], 'scope': scope_label(city, region, country)}
            area=area_key(city,region,country)
            aggregates=(select(PollAnswer.idea_id,
                               func.count(func.distinct(PollAnswer.user_id)).label('distinct_participants'),
                               func.count().label('mentions'))
                        .where(PollAnswer.area==area).group_by(PollAnswer.idea_id).subquery())
            rows=db.execute(select(PollIdea,aggregates.c.distinct_participants,aggregates.c.mentions,CommunityPriority.status)
                .join(aggregates,PollIdea.id==aggregates.c.idea_id)
                .outerjoin(CommunityPriority,CommunityPriority.id==PollIdea.priority_id)).all()
            scored=[]
            for idea,participants,mentions,status in rows:
                score=similarity_score(q,idea.title)
                if score>=0.25:
                    scored.append((score,participants,dict(
                        id=idea.id,title=idea.title,distinct_participants=participants,
                        mentions=mentions,scope=scope_label(idea.city,idea.region,idea.country),
                        priority_id=idea.priority_id,priority_status=status,
                        similarity=round(score,2),
                    )))
            scored.sort(key=lambda row:(-row[0],-row[1],row[2]['title']))
            return {'matches':[item[2] for item in scored[:5]],'scope':scope_label(city,region,country)}

    @app.get('/v1/ideas')
    def board(request:Request,city:str=Query('',max_length=100),region:str=Query('',max_length=100),
              country:str=Query('',max_length=100)):
        with SessionLocal() as db:
            user=current(request,db,optional=True)
            if not city:return {'ideas':[],'ballot':[],'recurring_themes':[],'scope':''}
            area=area_key(city,region,country)
            aggregates=(select(PollAnswer.idea_id,
                               func.count().label('mentions'),
                               func.count(func.distinct(PollAnswer.user_id)).label('distinct_participants'),
                               func.sum(4-PollAnswer.rank).label('points'))
                        .where(PollAnswer.area==area).group_by(PollAnswer.idea_id).subquery())
            rows=db.execute(select(PollIdea,aggregates.c.mentions,aggregates.c.distinct_participants,
                                   aggregates.c.points,CommunityPriority.status)
                .join(aggregates,PollIdea.id==aggregates.c.idea_id).outerjoin(CommunityPriority,CommunityPriority.id==PollIdea.priority_id)
                .order_by(aggregates.c.distinct_participants.desc(),aggregates.c.mentions.desc(),aggregates.c.points.desc(),PollIdea.title,PollIdea.id).limit(100)).all()
            own=db.execute(select(PollAnswer,PollIdea).join(PollIdea,PollIdea.id==PollAnswer.idea_id)
                           .where(PollAnswer.area==area,PollAnswer.user_id==user.id).order_by(PollAnswer.rank)).all() if user else []
            ideas_list=[dict(id=idea.id,title=idea.title,mentions=mentions,distinct_participants=distinct_participants,
                             points=points,scope=scope_label(idea.city,idea.region,idea.country),
                             priority_id=idea.priority_id,priority_status=status)
                        for idea,mentions,distinct_participants,points,status in rows]
            recurring=[{key_name:item[key_name] for key_name in ('id','title','distinct_participants','scope','priority_id','priority_status')}
                       for item in ideas_list if item['distinct_participants']>=2 or item['priority_id']][:5]
            return {'ideas':ideas_list,
                    'ballot':[dict(idea_id=idea.id,title=idea.title,note=answer.note) for answer,idea in own],
                    'recurring_themes':recurring,
                    'scope':scope_label(city,region,country)}

    @app.get('/v1/ideas/{idea_id}/answers')
    def notes(idea_id:str):
        with SessionLocal() as db:
            if not db.get(PollIdea,idea_id):raise HTTPException(404,'Idea not found.')
            return [{'note':note} for note in db.scalars(select(PollAnswer.note).where(
                PollAnswer.idea_id==idea_id,PollAnswer.note!='').order_by(PollAnswer.rank,PollAnswer.user_id).limit(100))]

    @app.post('/v1/ideas/ballot')
    def save_ballot(body:Ballot,request:Request):
        with SessionLocal() as db:
            user=member(request,db);rate(('ideas-ballot',user.id),30,3600)
            city,region,country=(body.location.city,body.location.region,body.location.country)
            if not key(city) or not key(country):raise HTTPException(422,'Add a city and country for your ideas.')
            area=area_key(city,region,country)
            existing=db.execute(select(UserProfile.user_id).where(UserProfile.user_id==user.id).with_for_update()).scalar_one()
            answers={}
            for answer in body.answers:
                if answer.idea_id:
                    idea=db.get(PollIdea,answer.idea_id)
                    if not idea or idea.area!=area:raise HTTPException(422,'Choose an idea from this community.')
                    idea_id=idea.id
                else:
                    normalized=key(answer.title)
                    if len(normalized)<3:raise HTTPException(422,'Give each idea a title of at least three characters.')
                    idea_id=hashlib.sha256(f'{area}:{normalized}'.encode()).hexdigest()
                if idea_id in answers:raise HTTPException(422,'Choose three different ideas.')
                answers[idea_id]=answer
            insert=postgres_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
            # A write before reading mutable ballot rows also serializes SQLite saves.
            for idea_id,answer in sorted(answers.items()):
                if not answer.idea_id:
                    db.execute(insert(PollIdea).values(id=idea_id,area=area,city=city,region=region,country=country,
                                                       title=answer.title).on_conflict_do_nothing(index_elements=['id']))
            db.execute(delete(PollAnswer).where(PollAnswer.user_id==existing,PollAnswer.area==area))
            db.add_all(PollAnswer(user_id=existing,area=area,rank=rank,idea_id=idea_id,note=answer.note)
                       for rank,(idea_id,answer) in enumerate(answers.items(),1))
            db.commit()
            return {'ok':True}

    @app.post('/v1/ideas/{idea_id}/organize')
    def organize(idea_id:str,request:Request):
        with SessionLocal() as db:
            user=member(request,db);rate(('idea-organize',user.id),12,3600)
            idea=db.get(PollIdea,idea_id)
            if not idea or not db.scalar(select(PollAnswer.idea_id).where(PollAnswer.idea_id==idea_id).limit(1)):
                raise HTTPException(404,'Idea not found.')
            if idea.priority_id:return {'priority_id':get_priority(db,idea.priority_id).id}
            location=db.get(UserProfile,user.id)
            pref=location.preferences if location else {}
            if area_key(pref.get('city',''),pref.get('region',''),pref.get('country',''))!=idea.area:
                raise HTTPException(409,'Set your community to this city in Profile & preferences to organize this idea.')
            priority_id=str(uuid4())
            db.add(CommunityPriority(id=priority_id,author_id=user.id,title=idea.title,
                    description=f'Neighbors in {idea.city} suggested: {idea.title}. Organize an event and report back on what changed.',
                    city=idea.city,region=idea.region,country=idea.country,status='gathering',
                    created_at=datetime.now(timezone.utc).isoformat()))
            db.flush()
            result=db.execute(update(PollIdea).where(PollIdea.id==idea_id,PollIdea.priority_id.is_(None)).values(priority_id=priority_id))
            if result.rowcount:
                db.commit()
                return {'priority_id':priority_id}
            db.rollback()
            return {'priority_id':db.get(PollIdea,idea_id).priority_id}

    return save_ballot
