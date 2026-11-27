"""Personal opportunity recommendations and a recipient-only invitation inbox."""
import heapq
from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy import select

from .community_domain import Preferences, has_published_area, normalize, summary
from .db import Project, RoleInvitation, SessionLocal, UserProfile, public_opportunity
from .recruitment import contexts, pending_invitations, person_input, vacancies
from .recruitment_engine import fit
from .role_offers import expired, invitation_deadlines
from .skill_evidence import requirements, reviewed_skills, valid_evidence
from .campaign_status import is_closed


def install(app, current):
    @app.get('/v1/recommendations')
    def recommendations(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            row = db.get(UserProfile, user.id)
            profile = Preferences(**(row.preferences if row else {})).model_dump()
            schedules = contexts(db, [user.id])
            projects = db.scalars(select(Project).where(
                Project.state['visibility'].as_string() == 'public',
            ).order_by(Project.state['created_at'].as_string().desc(),Project.id).limit(201)).all()
            evidence=valid_evidence(db,{project.owner_id for project in projects[:200] if requirements(project.state)},[user.id])
            candidates = []
            for project in projects[:200]:
                state = normalize(project.state)
                if not public_opportunity(db,project) or state.get('help_status','open')!='open' or is_closed(state):
                    continue
                invitations = pending_invitations(db, project)
                state['_pending_invitations'] = [{'user_id': item.user_id} for item in invitations]
                interested = state['category'] in profile['interests']
                remote = (state.get('microtask') or {}).get('work_mode')=='remote'
                unlocated = not remote and not has_published_area(state['location'])
                for role in vacancies(state, invitations):
                    if not role['vacancies']:
                        continue
                    person=person_input(project,state,user,profile,schedules,role)
                    if not person:continue
                    if requirements(state):person['reviewed_skills']=reviewed_skills(state,evidence[(project.owner_id,user.id)])
                    match = fit(state, role, person, allow_unlocated=unlocated and bool(role['skills'] or interested))
                    if match:
                        reason = match['reason']
                        if interested:
                            reason += f" Matches your interest in {state['category']}."
                        candidates.append({
                            'opportunity': summary(project, user.id, invitations), 'role_id': role['id'],
                            'role_title': role['title'], 'reason': reason,
                            'score': match['score'] + (120 if interested else 0) - (150 if unlocated else 0),
                        })
            recency={p.id:p.state.get('created_at','') for p in projects}
            items = heapq.nlargest(10, candidates, key=lambda item: (item['score'],recency[item['opportunity']['id']],item['opportunity']['id']))
            return {'items': items, 'matching_opt_in': profile['matching_opt_in'],
                    'project_limit': 200, 'pool_truncated': len(projects) > 200}

    @app.get('/v1/role-invitations')
    def invitations(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rows = db.execute(select(RoleInvitation, Project).join(
                Project, Project.id == RoleInvitation.project_id,
            ).where(RoleInvitation.user_id == user.id, RoleInvitation.status == 'invited').order_by(
                RoleInvitation.created_at.desc(),
            ))
            items = []
            instant=datetime.now(timezone.utc)
            for invitation, project in rows:
                state = normalize(project.state)
                expires_at=invitation_deadlines(state).get(invitation.id)
                if expired(expires_at,instant):
                    continue
                role = next((item for item in state['roles'] if item['id'] == invitation.role_id), None)
                if role:
                    items.append({
                        'id': invitation.id, 'project_id': project.id, 'revision': project.revision,
                        'role': role, 'opportunity': summary(project, user.id),
                        'created_at': invitation.created_at, 'expires_at':expires_at,
                        'rescue':any(hold['id']==invitation.id and hold.get('rescue_id') for hold in state.get('role_invite_reservations',[])),
                    })
                    if len(items)==100:
                        break
            return items
