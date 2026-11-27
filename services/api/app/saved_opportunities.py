"""Personal bookmarks for public community listings."""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, StrictBool
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .community_domain import summary
from .db import Project, RoleInvitation, SavedOpportunity, SessionLocal, public_opportunity
from .role_offers import expired, invitation_deadlines


class SaveOpportunity(BaseModel):
    saved: StrictBool


def install(app, current):
    def account(request, db):
        user = current(request, db)
        if user.email.endswith('@example.invalid'):
            raise HTTPException(403, 'Sign in to save a community opportunity.')
        return user

    @app.get('/v1/saved-opportunities')
    def saved_opportunities(request: Request):
        with SessionLocal() as db:
            user = account(request,db)
            projects = db.scalars(select(Project).join(SavedOpportunity).where(
                SavedOpportunity.user_id == user.id,
            ).order_by(SavedOpportunity.created_at.desc(), SavedOpportunity.project_id)).all()
            public = [project for project in projects if public_opportunity(db,project)]
            deadlines={project.id:invitation_deadlines(project.state) for project in public}
            instant=datetime.now(timezone.utc)
            invitations = {}
            for invitation in db.scalars(select(RoleInvitation).where(
                RoleInvitation.project_id.in_([project.id for project in public]), RoleInvitation.status == 'invited',
            )):
                if not expired(deadlines[invitation.project_id].get(invitation.id),instant):
                    invitations.setdefault(invitation.project_id,[]).append(invitation)
            return [summary(project,user.id,invitations.get(project.id,())) for project in public]

    @app.post('/v1/saved-opportunities/{project_id}')
    def save_opportunity(project_id: UUID, body: SaveOpportunity, request: Request):
        pid = str(project_id)
        with SessionLocal() as db:
            user = account(request,db)
            if body.saved:
                if not public_opportunity(db,db.get(Project,pid)):
                    raise HTTPException(404, 'Community opportunity not found.')
                insert = sqlite_insert if db.bind.dialect.name == 'sqlite' else pg_insert
                statement = insert(SavedOpportunity).values(
                    user_id=user.id, project_id=pid, created_at=datetime.now(timezone.utc).isoformat(),
                ).on_conflict_do_nothing(index_elements=[SavedOpportunity.user_id,SavedOpportunity.project_id])
            else:
                statement = delete(SavedOpportunity).where(SavedOpportunity.user_id==user.id, SavedOpportunity.project_id==pid)
            db.execute(statement)
            db.commit()
            return {'saved':body.saved}
