"""Consented, privacy-preserving pilot feedback for active or completed efforts."""
import copy
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from pydantic import Field
from sqlalchemy import select, update

from .community_domain import CleanModel
from .db import Membership, Project, SessionLocal, public_opportunity


class PilotFeedbackInput(CleanModel):
    clarity_rating: int = Field(ge=1, le=5)
    admin_minutes_spent: int | None = Field(default=None, ge=0, le=1440)
    friction_point: str = Field(default='', max_length=500)
    improvement_suggestion: str = Field(default='', max_length=500)
    consent_to_share_with_organizer: bool
    allow_anonymized_summary: bool = False


def _participant_role(project: Project, user_id: str) -> str | None:
    if project.owner_id == user_id:
        return 'organizer'
    state = project.state or {}
    if any(s.get('user_id') == user_id and s.get('status') in {'confirmed', 'attended'}
           for s in state.get('role_signups', [])):
        return 'volunteer'
    if any(p.get('user_id') == user_id and p.get('status') in {'pledged', 'approved', 'fulfilled'}
           for p in state.get('supply_pledges', [])):
        return 'volunteer'
    return None


def _view(project: Project, user_id: str, role: str) -> dict:
    entries = dict((project.state or {}).get('pilot_feedback') or {})
    own = entries.get(user_id)
    own_view = None
    if own:
        own_view = {k: own[k] for k in (
            'role_perspective', 'clarity_rating', 'admin_minutes_spent',
            'friction_point', 'improvement_suggestion',
            'consent_to_share_with_organizer', 'allow_anonymized_summary', 'updated_at',
        )}
    aggregate = None
    if project.owner_id == user_id:
        all_rows = list(entries.values())
        count = len(all_rows)
        avg_clarity = round(sum(r['clarity_rating'] for r in all_rows) / count, 2) if count else None
        admin_rows = [r['admin_minutes_spent'] for r in all_rows if r.get('admin_minutes_spent') is not None]
        avg_admin = round(sum(admin_rows) / len(admin_rows), 1) if admin_rows else None
        aggregate = {
            'response_count': count,
            'avg_clarity_rating': avg_clarity,
            'avg_admin_minutes': avg_admin,
            'friction_points': [r['friction_point'] for r in all_rows if r.get('friction_point') and r.get('allow_anonymized_summary')],
            'suggestions': [r['improvement_suggestion'] for r in all_rows if r.get('improvement_suggestion') and r.get('allow_anonymized_summary')],
            'anonymized_note': 'Organizer aggregate only; volunteer names, emails, and user IDs are stripped.',
        }
    return {
        'project_id': project.id,
        'eligible': True,
        'role_perspective': role,
        'own_submission': own_view,
        'aggregate': aggregate,
    }


def install(app, current):
    def load_for_participant(db, pid: str, user_id: str, *, lock: bool = False):
        stmt = select(Project).where(Project.id == pid)
        if lock:
            stmt = stmt.with_for_update()
        project = db.scalar(stmt)
        if not project or project.state.get('equipment_asset'):
            raise HTTPException(404, 'Community effort not found.')
        is_member = bool(db.get(Membership, (pid, user_id)))
        if not (public_opportunity(db, project) or is_member):
            raise HTTPException(404, 'Community effort not found.')
        role = _participant_role(project, user_id)
        if not role:
            raise HTTPException(403, 'Only organizers and confirmed participants can submit pilot feedback.')
        return project, role

    @app.get('/v1/projects/{pid}/pilot-feedback')
    def get_feedback(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            if user.email.endswith(('@example.invalid', '@sandbox.localhands.test')):
                raise HTTPException(403, 'Use a full account for real pilot feedback.')
            project, role = load_for_participant(db, pid, user.id)
            return _view(project, user.id, role)

    @app.post('/v1/projects/{pid}/pilot-feedback')
    def submit_feedback(pid: str, body: PilotFeedbackInput, request: Request):
        if not body.consent_to_share_with_organizer:
            raise HTTPException(422, 'Confirm explicit consent before submitting pilot feedback.')
        with SessionLocal() as db:
            user = current(request, db)
            if user.email.endswith(('@example.invalid', '@sandbox.localhands.test')):
                raise HTTPException(403, 'Use a full account to submit pilot feedback.')
            project, role = load_for_participant(db, pid, user.id, lock=True)
            if project.state.get('demo'):
                raise HTTPException(409, 'Fictional sandboxes stay separate from real pilot feedback.')
            state = copy.deepcopy(project.state)
            bucket = state.setdefault('pilot_feedback', {})
            bucket[user.id] = {
                'role_perspective': role,
                'clarity_rating': body.clarity_rating,
                'admin_minutes_spent': body.admin_minutes_spent,
                'friction_point': body.friction_point.strip(),
                'improvement_suggestion': body.improvement_suggestion.strip(),
                'consent_to_share_with_organizer': True,
                'allow_anonymized_summary': bool(body.allow_anonymized_summary),
                'updated_at': datetime.now(timezone.utc).isoformat(),
            }
            # Preserve project.revision so optional feedback never invalidates active matching proposals.
            db.execute(update(Project).where(Project.id == pid).values(state=state))
            db.commit()
            db.refresh(project)
            return _view(project, user.id, role)
