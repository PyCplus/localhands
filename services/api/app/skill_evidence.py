"""Organization-scoped skill reviews. Only the organization and volunteer can manage a record."""
from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from sqlalchemy import or_, select, update

from .db import InboxMessage, OrganizationSkillEvidence, Project, ResourceOrganization, RoleInvitation, SessionLocal, User, skill_evidence_available
from .role_offers import expired, invitation_deadlines


def requirements(state):
    return (state.get('microtask') or {}).get('organization_reviewed_skills', [])


def review_horizon(state):
    return datetime.fromisoformat(state['ends_at'] or state['microtask']['due_at'])


def valid_evidence(db, organization_ids, user_ids, *, lock=False):
    result=defaultdict(list)
    if not organization_ids or not user_ids or not skill_evidence_available(db):
        return result
    rows=select(OrganizationSkillEvidence).join(ResourceOrganization).where(
        OrganizationSkillEvidence.organization_id.in_(organization_ids),
        OrganizationSkillEvidence.user_id.in_(user_ids),
        OrganizationSkillEvidence.revoked_at.is_(None),
        OrganizationSkillEvidence.organization_verified_at==ResourceOrganization.verified_at,
        OrganizationSkillEvidence.valid_until>datetime.now(timezone.utc).isoformat(),
    )
    if lock:
        rows=rows.with_for_update(of=OrganizationSkillEvidence)
    for evidence in db.scalars(rows):
        result[(evidence.organization_id,evidence.user_id)].append(evidence)
    return result


def reviewed_skills(state, rows):
    if not rows:
        return set()
    horizon=review_horizon(state)
    return {row.skill for row in rows if datetime.fromisoformat(row.valid_until)>=horizon}


def capture_skill_review(db, state, organization_id, signup, data):
    if not skill_evidence_available(db):
        raise HTTPException(503,'Organization skill review is unavailable on this deployment.')
    organization=db.get(ResourceOrganization,organization_id,with_for_update=True)
    if not organization or not organization.verified_at:
        raise HTTPException(409,'An approved organization must review these skills.')
    existing=valid_evidence(db,[organization_id],[signup['user_id']],lock=True)
    needed=set(requirements(state))-reviewed_skills(state,existing[(organization_id,signup['user_id'])])
    if not needed:
        return
    if data.get('reviewed_skills_confirmed') is not True:
        raise HTTPException(409,'Review the required skills before confirming this volunteer.')
    instant=datetime.now(timezone.utc)
    try:
        validity=datetime.fromisoformat(data.get('reviewed_skills_valid_through',''))
    except (ValueError,TypeError):
        raise HTTPException(422,'Enter when the skill review expires, with a timezone.') from None
    if validity.utcoffset() is None or validity<=instant or validity<review_horizon(state):
        raise HTTPException(409,'The skill review must be valid through the work window.')
    stamp=instant.isoformat()
    until=validity.astimezone(timezone.utc).isoformat()
    state.setdefault('mission_skill_reviews',{})[signup['id']]={
        'skills':sorted(needed),'reviewed_at':stamp,'valid_until':until,
    }
    if not signup.get('reuse_organization_skill_review'):
        return
    previous=db.scalars(select(OrganizationSkillEvidence).where(
        OrganizationSkillEvidence.organization_id==organization_id,
        OrganizationSkillEvidence.user_id==signup['user_id'],
        OrganizationSkillEvidence.skill.in_(needed),OrganizationSkillEvidence.revoked_at.is_(None),
    ).with_for_update()).all()
    for row in previous:
        row.revoked_at=stamp
        row.revoked_by=organization_id
    if previous:
        db.flush()
    for skill in sorted(needed):
        db.add(OrganizationSkillEvidence(id=str(uuid4()),organization_id=organization_id,user_id=signup['user_id'],
            skill=skill,organization_verified_at=organization.verified_at,reviewed_at=stamp,valid_until=until))


def release_dependent_offers(db, evidence, actor, instant):
    offers=db.execute(select(RoleInvitation,Project).join(Project,Project.id==RoleInvitation.project_id).where(
        RoleInvitation.user_id==evidence.user_id,RoleInvitation.status=='invited',
        Project.owner_id==evidence.organization_id,
    ).order_by(Project.id)).all()
    for offer,project in offers:
        state=project.state
        if evidence.skill not in requirements(state) or expired(invitation_deadlines(state).get(offer.id),instant):
            continue
        holds=[hold for hold in state.get('role_invite_reservations',[]) if hold['id']!=offer.id]
        result=db.execute(update(Project).where(Project.id==project.id,Project.revision==project.revision).values(
            state={**state,'role_invite_reservations':holds,'recruitment':None},revision=project.revision+1,
        ))
        if not result.rowcount:
            raise HTTPException(409,'An invitation changed. Refresh and try revoking the review again.')
        offer.status='canceled'
        recipient=evidence.user_id if actor==evidence.organization_id else evidence.organization_id
        db.add(InboxMessage(id=str(uuid4()),recipient_id=recipient,sender_id=actor,project_id=project.id,
            subject='An invitation was canceled after a skill review changed',
            body='A required organization review changed, so the pending invitation was canceled and its place reopened.',
            created_at=instant.isoformat()))


def install(app,current,rate):
    @app.get('/v1/skill-evidence')
    def list_evidence(request:Request):
        with SessionLocal() as db:
            actor=current(request,db)
            if not skill_evidence_available(db):
                return {'items':[]}
            rows=db.execute(select(OrganizationSkillEvidence,ResourceOrganization,User.name).join(
                ResourceOrganization,ResourceOrganization.owner_id==OrganizationSkillEvidence.organization_id,
            ).join(User,User.id==OrganizationSkillEvidence.user_id).where(
                or_(OrganizationSkillEvidence.organization_id==actor.id,OrganizationSkillEvidence.user_id==actor.id),
                OrganizationSkillEvidence.revoked_at.is_(None),
            ).order_by(OrganizationSkillEvidence.reviewed_at.desc()).limit(100)).all()
            now=datetime.now(timezone.utc).isoformat()
            return {'items':[{
                'id':row.id,'skill':row.skill,'organization':org.name,
                'volunteer':name if row.organization_id==actor.id else None,'valid_until':row.valid_until,
                'active':row.organization_verified_at==org.verified_at and row.valid_until>now,
            } for row,org,name in rows]}

    @app.post('/v1/skill-evidence/{evidence_id}/revoke')
    def revoke_evidence(evidence_id:UUID,request:Request):
        with SessionLocal() as db:
            actor=current(request,db)
            rate(('revoke-skill-evidence',actor.id),30)
            row=db.get(OrganizationSkillEvidence,str(evidence_id),with_for_update=True) if skill_evidence_available(db) else None
            if not row or actor.id not in {row.user_id,row.organization_id}:
                raise HTTPException(404,'Skill review not found.')
            if row.revoked_at is None:
                instant=datetime.now(timezone.utc)
                row.revoked_at=instant.isoformat()
                row.revoked_by=actor.id
                release_dependent_offers(db,row,actor.id,instant)
                db.commit()
            return {'ok':True}
