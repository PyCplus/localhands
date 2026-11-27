"""Community needs, expressions of interest, and links to real opportunities."""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from .campaign_status import is_closed
from .community_domain import CleanModel, Location
from .db import CommunityPriority, Contribution, PollAnswer, PollIdea, PriorityProject, PrioritySupport, Project, SessionLocal, SocialNotice, User, public_opportunity
from .recognition import record_contribution


def fail(message, status=422):
    raise HTTPException(status, message)


class NewPriority(CleanModel):
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=20, max_length=2000)
    location: Location
    source_project_id: str | None = None


class Support(CleanModel):
    kinds: list[Literal['time', 'supplies', 'organizing']] = Field(max_length=3)
    notify: bool = False


class Outcome(CleanModel):
    revision: int = Field(ge=0)
    project_id: str
    outcome: str = Field(min_length=10, max_length=2000)


def get_priority(db, priority_id):
    priority = db.get(CommunityPriority, priority_id)
    if not priority:
        fail('Community priority not found.', 404)
    return priority


def save_revision(db, priority, expected, **values):
    result = db.execute(update(CommunityPriority).where(
        CommunityPriority.id == priority.id, CommunityPriority.revision == expected,
    ).values(revision=expected+1, **values))
    if not result.rowcount:
        fail('This priority changed. Refresh and try again.', 409)


def link_priority(db, project, author, priority_id, revision):
    priority = get_priority(db, priority_id)
    if priority.status not in {'gathering', 'completed'}:
        fail('An opportunity is already open for this priority.', 409)
    if not public_opportunity(db,project) or project.state.get('help_request'):
        fail('Publish a community goal or event to link it to this priority.')
    save_revision(db, priority, revision, status='scheduled' if project.state['starts_at'] else 'organizing')
    db.add(PriorityProject(project_id=project.id, priority_id=priority.id))
    for supporter in db.scalars(select(PrioritySupport).where(
        PrioritySupport.priority_id == priority.id, PrioritySupport.notify.is_(True),
        PrioritySupport.user_id != author.id,
    )):
        db.add(SocialNotice(id=str(uuid4()), recipient_id=supporter.user_id, actor_id=author.id,
                            kind='priority_opened', project_id=project.id,
                            created_at=datetime.now(timezone.utc).isoformat()))


def install(app, current, rate):
    def member(request, db):
        user = current(request, db)
        if user.email.endswith('@example.invalid'):
            fail('Use a full account to take part.', 403)
        return user

    def display(db, priority, user, full=False):
        support = db.scalars(select(PrioritySupport).where(PrioritySupport.priority_id == priority.id)).all()
        own = next((row for row in support if user and row.user_id == user.id), None)
        active_support = [row for row in support if row.kinds]
        followers = sum(bool(row.notify) for row in support)
        result = dict(id=priority.id, title=priority.title, description=priority.description,
                      location=dict(city=priority.city, region=priority.region, country=priority.country,
                                    lat=None, lng=None), status=priority.status, created_at=priority.created_at,
                      revision=priority.revision, outcome=priority.outcome, supporters=len(active_support),
                      followers=followers,
                      offers={kind:sum(kind in row.kinds for row in active_support) for kind in ('time', 'supplies', 'organizing')},
                      my_support=own.kinds if own else [], my_notify=bool(own and own.notify))
        if full:
            links = db.execute(select(Project,PriorityProject).join(PriorityProject, PriorityProject.project_id == Project.id)
                               .where(PriorityProject.priority_id == priority.id)).all()
            links.sort(key=lambda pair: pair[0].state.get('created_at', ''), reverse=True)
            public_links = [(p, link) for p, link in links if public_opportunity(db, p)]
            result['projects'] = [dict(id=p.id, title=p.state['title'], outcome=link.outcome,
                                       kind='event' if p.state.get('starts_at') else 'goal',
                                       closed=is_closed(p.state),
                                       open=priority.status != 'completed' and i == 0 and not is_closed(p.state),
                                       can_finish=bool(i == 0 and user and user.id == p.owner_id and priority.status != 'completed'))
                                  for i,(p,link) in enumerate(public_links)]
            source = db.get(Project, priority.source_project_id) if priority.source_project_id else None
            if source and source.state.get('visibility') == 'public':
                result['source'] = dict(id=source.id, title=source.state['title'])

            poll_idea = db.scalar(select(PollIdea).where(PollIdea.priority_id == priority.id))
            idea_participants = (db.scalar(select(func.count(func.distinct(PollAnswer.user_id)))
                                           .where(PollAnswer.idea_id == poll_idea.id)) or 0) if poll_idea else len(active_support)
            scope = ', '.join(part for part in (priority.city, priority.region, priority.country) if part)

            public_ids = [p.id for p, _ in public_links]
            owners = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_({p.owner_id for p, _ in public_links})))} if public_links else {}
            contribs = list(db.scalars(select(Contribution).where(Contribution.project_id.in_(public_ids)))) if public_ids else []
            real_contribs = [c for c in contribs if c.minutes > 0 or c.points > 0 or c.attendance > 0]

            latest_project = public_links[0][0] if public_links else None
            open_roles = 0
            open_supplies = 0
            total_slots = 0
            total_supply_qty = 0
            closed_count = 0
            reopened_count = 0
            latest_review = None
            for p, _ in public_links:
                st = p.state or {}
                closed = is_closed(st)
                if closed:
                    closed_count += 1
                history = (st.get('outcome_reviews') or {}).get('history') or []
                if any(h.get('decision') == 'reopen' for h in history):
                    reopened_count += 1
                if history and latest_review is None:
                    last = history[-1]
                    latest_review = {
                        'project_id': p.id,
                        'project_title': st.get('title', ''),
                        'decision': last.get('decision'),
                        'at': last.get('at'),
                        'explanation': last.get('explanation', '') if last.get('publish_explanation') else '',
                        'shared': bool(last.get('publish_explanation')),
                    }
                for role in st.get('roles', []):
                    slots = role.get('slots', 0)
                    total_slots += slots
                    if not closed:
                        taken = sum(1 for r in st.get('role_signups', []) if r.get('role_id') == role.get('id') and r.get('status') in {'confirmed', 'attended'})
                        open_roles += max(0, slots - taken)
                for sup in st.get('supplies', []):
                    qty = sup.get('quantity', 0)
                    total_supply_qty += qty
                    if not closed:
                        got = sum(x.get('quantity', 0) for x in st.get('supply_pledges', []) if x.get('supply_id') == sup.get('id') and x.get('status') == 'fulfilled')
                        open_supplies += max(0, qty - got)

            result['trail'] = {
                'idea': {
                    'source_kind': 'poll_idea' if poll_idea else ('completed_help' if result.get('source') else 'priority'),
                    'title': poll_idea.title if poll_idea else priority.title,
                    'distinct_participants': idea_participants,
                    'followers': followers,
                    'scope': scope,
                    'created_at': priority.created_at,
                },
                'organizer_response': {
                    'responded': bool(latest_project),
                    'organizer_name': owners.get(latest_project.owner_id, '') if latest_project else '',
                    'project_id': latest_project.id if latest_project else None,
                    'project_title': latest_project.state.get('title', '') if latest_project else '',
                    'created_at': latest_project.state.get('created_at', '') if latest_project else '',
                    'status': priority.status,
                },
                'planned_action': {
                    'linked_count': len(public_links),
                    'open_count': len(public_links) - closed_count,
                    'closed_count': closed_count,
                    'reopened_count': reopened_count,
                    'total_role_places': total_slots,
                    'total_supply_units': total_supply_qty,
                },
                'verified_activity': {
                    'label': 'Canonical verified contributions',
                    'verified_participants': len({c.user_id for c in real_contribs}),
                    'verified_minutes': sum(c.minutes for c in real_contribs),
                    'verified_supply_points': sum(c.points for c in real_contribs),
                    'verified_attendances': sum(c.attendance for c in real_contribs),
                },
                'host_outcome': {
                    'label': 'Organizer-reported outcome (separate from verified ledger)',
                    'outcome': priority.outcome,
                    'completed': priority.status == 'completed',
                    'latest_review': latest_review,
                },
                'unresolved_needs': {
                    'open_role_places': open_roles,
                    'open_supply_units': open_supplies,
                    'has_reopened': reopened_count > 0,
                    'awaiting_completion': bool(public_links) and priority.status != 'completed',
                },
            }
        return result

    @app.get('/v1/priorities')
    def list_priorities(request: Request, locality: str = Query('', max_length=200),
                        sort: Literal['supported','newest'] = 'supported'):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            rows = db.scalars(select(CommunityPriority).order_by(CommunityPriority.created_at.desc())).all()
            result = [display(db, row, user) for row in rows if not locality or locality.casefold() in
                      ', '.join((row.city, row.region, row.country)).casefold()]
            if sort == 'supported':
                result.sort(key=lambda x: (x['status'] == 'completed', -x['supporters']))
            return result[:100]

    @app.post('/v1/priorities')
    def create_priority(body: NewPriority, request: Request):
        with SessionLocal() as db:
            user = member(request, db)
            rate(('priority-create', user.id), 10, 3600)
            if not body.location.city or not body.location.country:
                fail('Add a city and country so neighbors can find this priority.')
            if body.source_project_id:
                source = db.get(Project, body.source_project_id)
                if not source or source.owner_id != user.id or not source.state.get('help_request') or (
                    source.state.get('help_status') != 'completed' or source.state.get('visibility') != 'public'
                ):
                    fail('Choose one of your completed public help requests.', 403)
            row = CommunityPriority(id=str(uuid4()), author_id=user.id, title=body.title, description=body.description,
                                    **body.location.model_dump(include={'city','region','country'}),
                                    status='gathering', created_at=datetime.now(timezone.utc).isoformat(),
                                    source_project_id=body.source_project_id)
            db.add(row)
            db.commit()
            return display(db, row, user, full=True)

    @app.get('/v1/priorities/{priority_id}')
    def read_priority(priority_id: str, request: Request):
        with SessionLocal() as db:
            return display(db, get_priority(db, priority_id), current(request, db, optional=True), full=True)

    @app.post('/v1/priorities/{priority_id}/support')
    def support_priority(priority_id: str, body: Support, request: Request):
        with SessionLocal() as db:
            user = member(request, db)
            priority = get_priority(db, priority_id)
            row = db.get(PrioritySupport, (priority_id,user.id))
            if not body.kinds and not body.notify:
                if row:db.delete(row)
            else:
                if not row:
                    row = PrioritySupport(priority_id=priority_id, user_id=user.id)
                    db.add(row)
                row.kinds, row.notify = sorted(set(body.kinds)), body.notify
            try:db.commit()
            except IntegrityError:
                db.rollback()
                fail('Your offer changed. Refresh and try again.', 409)
            return display(db, priority, user, full=True)

    @app.post('/v1/priorities/{priority_id}/outcome')
    def close_priority(priority_id: str, body: Outcome, request: Request):
        with SessionLocal() as db:
            user = member(request, db)
            priority = get_priority(db, priority_id)
            link = db.get(PriorityProject, body.project_id)
            project = db.get(Project, body.project_id)
            if not link or link.priority_id != priority.id or project.owner_id != user.id:
                fail('Only the linked organizer can post this outcome.', 403)
            linked = display(db, priority, user, full=True)['projects']
            if not linked or linked[0]['id'] != project.id or priority.status == 'completed':
                fail('This opportunity is no longer active on this priority.', 409)
            if project.state.get('starts_at') and datetime.fromisoformat(project.state['starts_at']) > datetime.now(timezone.utc):
                fail('Post the outcome after the event takes place.')
            from_poll=project.state.get('starts_at') and db.scalar(select(PollIdea.id).where(PollIdea.priority_id==priority.id))
            if from_poll and not any(s['status']=='attended' for s in project.state.get('role_signups',[])):
                fail('Verify at least one volunteer’s attendance in the hosting panel before publishing this event outcome.',409)
            save_revision(db, priority, body.revision, status='completed', outcome=body.outcome)
            link.outcome=body.outcome
            if from_poll:
                record_contribution(db,Contribution(id=str(uuid4()),user_id=user.id,project_id=project.id,
                    source_key=f'idea-outcome:{project.id}',recorded_by=user.id,minutes=0,points=0,attendance=0,
                    created_at=datetime.now(timezone.utc).isoformat()))
            db.commit()
            db.refresh(priority)
            return display(db, priority, user, full=True)
