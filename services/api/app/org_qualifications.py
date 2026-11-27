"""Organization-scoped versioned role intake templates, orientation reuse, and revocation."""
import copy
import re
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, update

from .community_domain import CleanModel, normalize
from .db import (
    InboxMessage,
    Membership,
    OrganizationSkillEvidence,
    Project,
    ResourceOrganization,
    SessionLocal,
    User,
    mission_organization_approved,
    skill_evidence_available,
)
from .domain import canonical_skills
from .skill_evidence import release_dependent_offers


def _now():
    return datetime.now(timezone.utc)


def _stamp():
    return _now().isoformat()


def _normalize_scope(value: str) -> str:
    slug = re.sub(r'[^a-z0-9]+', '-', value.strip().casefold()).strip('-')
    if len(slug) < 2:
        raise ValueError('Choose a clear role scope name (at least 2 letters or numbers).')
    return slug[:60]


class IntakeQuestion(CleanModel):
    id: str = Field(default='', max_length=64)
    prompt: str = Field(min_length=5, max_length=240)
    required: bool = True


class IntakeTemplateInput(CleanModel):
    template_id: str | None = Field(default=None, max_length=64)
    title: str = Field(min_length=3, max_length=100)
    role_scope: str = Field(min_length=2, max_length=60)
    orientation_material: str = Field(min_length=10, max_length=2500)
    questions: list[IntakeQuestion] = Field(min_length=1, max_length=5)
    completion_check: str = Field(min_length=10, max_length=300)
    linked_skills: list[str] = Field(default_factory=list, max_length=10)
    renewal_days: int | None = Field(default=180, ge=30, le=730)
    material_revision: bool = True

    @model_validator(mode='after')
    def validate_fields(self):
        self.role_scope = _normalize_scope(self.role_scope)
        self.linked_skills = canonical_skills(self.linked_skills)
        seen_ids = set()
        seen_prompts = set()
        cleaned = []
        for idx, q in enumerate(self.questions):
            qid = (q.id or f'q-{idx + 1}').strip()
            if qid in seen_ids:
                qid = f'q-{idx + 1}-{uuid4().hex[:6]}'
            seen_ids.add(qid)
            pnorm = q.prompt.strip().casefold()
            if pnorm in seen_prompts:
                raise ValueError('Each intake question must be distinct.')
            seen_prompts.add(pnorm)
            cleaned.append(IntakeQuestion(id=qid, prompt=q.prompt.strip(), required=q.required))
        self.questions = cleaned
        return self


class QualificationSubmission(CleanModel):
    answers: dict[str, str] = Field(default_factory=dict)
    completion_checked: bool
    consent_to_reuse: bool = True
    consent_skill_evidence: bool = False


class IntakeReviewInput(CleanModel):
    decision: Literal['approve', 'decline']
    valid_days: int | None = Field(default=None, ge=30, le=730)
    note: str = Field(default='', max_length=300)


def find_catalog_project(db, organization_id: str, *, create: bool = False, lock: bool = False):
    query = select(Project).where(
        Project.owner_id == organization_id,
        Project.state['org_intake_catalog'].as_string().is_not(None),
    )
    if lock:
        query = query.with_for_update()
    project = db.scalar(query)
    if project or not create:
        return project
    if not mission_organization_approved(db, organization_id, lock=lock):
        raise HTTPException(409, 'Organization review is required to manage role intake templates.')
    org = db.get(ResourceOrganization, organization_id)
    state = {
        'title': f'{org.name} intake catalog',
        'goal': 'Internal organization-scoped intake templates and qualification records.',
        'demo': False,
        'visibility': 'private',
        'org_intake_catalog': 'v1',
        'templates': [],
        'records': [],
        'members': [{'id': organization_id, 'name': org.name, 'role': 'Host', 'skills': [], 'capacity': 480, 'available': True, 'opted_in': True, 'color': 0}],
        'roles': [],
        'supplies': [],
        'role_signups': [],
        'supply_pledges': [],
        'announcements': [],
        'tasks': [],
        'assignments': [],
        'declines': [],
        'activity': [],
        'created_at': _stamp(),
    }
    project = Project(
        id=str(uuid4()),
        owner_id=organization_id,
        join_code=f'intake-{uuid4().hex[:14]}',
        revision=0,
        state=state,
    )
    db.add(project)
    db.flush()
    db.add(Membership(project_id=project.id, user_id=organization_id))
    db.flush()
    return project


def get_template(db, organization_id: str, template_id: str):
    catalog = find_catalog_project(db, organization_id)
    if not catalog:
        return None, None
    template = next((t for t in catalog.state.get('templates', []) if t['id'] == template_id), None)
    return catalog, template


def template_meta_by_id(db, organization_id: str, template_ids: set[str]) -> dict:
    if not template_ids:
        return {}
    catalog = find_catalog_project(db, organization_id)
    if not catalog:
        return {}
    return {
        t['id']: {'id': t['id'], 'title': t['title'], 'version': t['version'], 'role_scope': t['role_scope']}
        for t in catalog.state.get('templates', [])
        if t['id'] in template_ids
    }


def qualification_status(template: dict, record: dict | None, instant: datetime | None = None) -> tuple[str, str]:
    now_dt = instant or _now()
    if not record:
        return 'not_started', 'Complete this organization’s short orientation to apply.'
    status = record.get('status')
    if status == 'revoked':
        return 'revoked', 'Access was revoked. Submit a fresh orientation request if you want to qualify again.'
    if status == 'declined':
        return 'declined', record.get('review_note') or 'Previous orientation submission was declined.'
    if status == 'pending':
        if record.get('template_version', 1) < template['version']:
            return 'needs_renewal', f"Updated to version {template['version']}. Please review and resubmit."
        return 'pending', 'Your orientation answers are awaiting organization review.'
    if status == 'approved':
        valid_until = record.get('valid_until')
        if valid_until and datetime.fromisoformat(valid_until) <= now_dt:
            return 'expired', 'Your previous qualification reached its renewal date. Please renew to continue.'
        if record.get('template_version', 1) < template['version']:
            return 'needs_renewal', f"This role orientation was updated to v{template['version']}. Review changes to renew."
        return 'valid', f"Qualified for {template['role_scope']} · reused for this role without repeating orientation."
    return 'not_started', ''


def best_record_for_volunteer(catalog_state: dict, template: dict, user_id: str, instant: datetime | None = None) -> dict | None:
    """Return latest reusable record matching the template or org+scope, respecting consent_to_reuse."""
    now_dt = instant or _now()
    matching = []
    for rec in catalog_state.get('records', []):
        if rec.get('user_id') != user_id:
            continue
        same_tpl = rec.get('template_id') == template['id']
        same_scope = rec.get('role_scope') == template['role_scope'] and rec.get('consent_to_reuse', False)
        if not (same_tpl or same_scope):
            continue
        matching.append(rec)
    if not matching:
        return None
    priority = {'valid': 0, 'pending': 1, 'needs_renewal': 2, 'expired': 3, 'declined': 4, 'revoked': 5, 'not_started': 6}
    matching.sort(
        key=lambda r: (
            priority.get(qualification_status(template, r, now_dt)[0], 9),
            -(r.get('template_version') or 0),
        ),
    )
    # Reverse-chronological preference among equal statuses is handled by iterating reversed list or created_at:
    best_status = qualification_status(template, matching[0], now_dt)[0]
    same_tier = [r for r in matching if qualification_status(template, r, now_dt)[0] == best_status]
    same_tier.sort(key=lambda r: r.get('updated_at') or r.get('submitted_at') or '', reverse=True)
    return same_tier[0]


def _approve_record(db, catalog, state: dict, record: dict, template: dict, reviewer: User, review: IntakeReviewInput, instant: datetime):
    stamp = instant.isoformat()
    if review.decision == 'decline':
        record['status'] = 'declined'
        record['reviewed_by'] = reviewer.id
        record['reviewed_at'] = stamp
        record['review_note'] = review.note.strip()
        record['updated_at'] = stamp
        return
    org = db.get(ResourceOrganization, catalog.owner_id, with_for_update=True)
    if not org or not org.verified_at:
        raise HTTPException(409, 'An approved organization is required to approve intake records.')
    days = review.valid_days or template.get('renewal_days') or 180
    until = (instant + timedelta(days=days)).isoformat()
    record['status'] = 'approved'
    record['reviewed_by'] = reviewer.id
    record['reviewed_at'] = stamp
    record['review_note'] = review.note.strip()
    record['valid_until'] = until
    record['updated_at'] = stamp
    record.setdefault('skill_evidence_ids', [])
    if template.get('linked_skills') and record.get('consent_skill_evidence') and skill_evidence_available(db):
        needed = set(template['linked_skills'])
        prev = db.scalars(select(OrganizationSkillEvidence).where(
            OrganizationSkillEvidence.organization_id == catalog.owner_id,
            OrganizationSkillEvidence.user_id == record['user_id'],
            OrganizationSkillEvidence.skill.in_(needed),
            OrganizationSkillEvidence.revoked_at.is_(None),
        ).with_for_update()).all()
        for row in prev:
            row.revoked_at = stamp
            row.revoked_by = reviewer.id
        if prev:
            db.flush()
        created_ids = []
        for sk in sorted(needed):
            ev_id = str(uuid4())
            db.add(OrganizationSkillEvidence(
                id=ev_id,
                organization_id=catalog.owner_id,
                user_id=record['user_id'],
                skill=sk,
                organization_verified_at=org.verified_at,
                reviewed_at=stamp,
                valid_until=until,
            ))
            created_ids.append(ev_id)
        record['skill_evidence_ids'] = created_ids


def ensure_confirmed_role_qualified(db, project: Project, role: dict, volunteer_id: str, action_data: dict, reviewer: User):
    tpl_id = role.get('intake_template_id')
    if not tpl_id:
        return
    catalog = find_catalog_project(db, project.owner_id, lock=True)
    if not catalog:
        raise HTTPException(409, 'Role orientation template not found for this organization.')
    template = next((t for t in catalog.state.get('templates', []) if t['id'] == tpl_id), None)
    if not template:
        raise HTTPException(409, 'Role orientation template not found for this organization.')
    instant = _now()
    rec = best_record_for_volunteer(catalog.state, template, volunteer_id, instant)
    st, msg = qualification_status(template, rec, instant)
    if st == 'valid':
        return
    inline_id = action_data.get('approve_intake_record_id')
    if st == 'pending' and rec and inline_id == rec['id']:
        new_state = copy.deepcopy(catalog.state)
        mut_rec = next(r for r in new_state['records'] if r['id'] == rec['id'])
        review_days = action_data.get('intake_valid_days')
        _approve_record(
            db, catalog, new_state, mut_rec, template, reviewer,
            IntakeReviewInput(decision='approve', valid_days=review_days if isinstance(review_days, int) else None),
            instant,
        )
        res = db.execute(
            update(Project)
            .where(Project.id == catalog.id, Project.revision == catalog.revision)
            .values(state=new_state, revision=catalog.revision + 1)
        )
        if not res.rowcount:
            raise HTTPException(409, 'Organization qualification catalog changed. Refresh and try again.')
        return
    raise HTTPException(409, msg or 'Volunteer must complete and pass this role’s orientation before confirmation.')


def _volunteer_intake_view(db, catalog_state: dict, template: dict, user_id: str, instant: datetime) -> dict:
    org = db.get(ResourceOrganization, catalog_state.get('members', [{}])[0].get('id', ''))
    rec = best_record_for_volunteer(catalog_state, template, user_id, instant)
    st, msg = qualification_status(template, rec, instant)
    return {
        'template': {
            'id': template['id'],
            'organization_id': template['organization_id'],
            'organization_name': org.name if org else template.get('organization_name', 'Organization'),
            'title': template['title'],
            'role_scope': template['role_scope'],
            'version': template['version'],
            'orientation_material': template['orientation_material'],
            'questions': template['questions'],
            'completion_check': template['completion_check'],
            'linked_skills': template.get('linked_skills', []),
            'renewal_days': template.get('renewal_days'),
        },
        'qualification_status': st,
        'status_message': msg,
        'reused': st == 'valid' and rec is not None and bool(rec.get('consent_to_reuse', False)),
        'record': (
            {
                'id': rec['id'],
                'template_version': rec['template_version'],
                'status': rec['status'],
                'submitted_at': rec.get('submitted_at'),
                'valid_until': rec.get('valid_until'),
                'consent_to_reuse': rec.get('consent_to_reuse', False),
                'consent_skill_evidence': rec.get('consent_skill_evidence', False),
                'review_note': rec.get('review_note', ''),
                'answers': rec.get('answers', {}) if rec.get('status') != 'revoked' else {},
            }
            if rec
            else None
        ),
    }


def _revoke_record(db, catalog: Project, state: dict, record: dict, actor: User, instant: datetime):
    if record.get('status') == 'revoked':
        return
    stamp = instant.isoformat()
    record['status'] = 'revoked'
    record['revoked_at'] = stamp
    record['revoked_by'] = actor.id
    record['updated_at'] = stamp
    record['answers'] = {}
    evidence_ids = set(record.get('skill_evidence_ids', []))
    if evidence_ids and skill_evidence_available(db):
        rows = db.scalars(
            select(OrganizationSkillEvidence).where(
                OrganizationSkillEvidence.id.in_(evidence_ids),
                OrganizationSkillEvidence.revoked_at.is_(None),
            ).with_for_update()
        ).all()
        for row in rows:
            row.revoked_at = stamp
            row.revoked_by = actor.id
            release_dependent_offers(db, row, actor.id, instant)


def install(app, current, persist, rate):
    from . import event_staff

    @app.get('/v1/organizations/me/intake-templates')
    def list_my_templates(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            approved = mission_organization_approved(db, user.id)
            catalog = find_catalog_project(db, user.id)
            if not catalog:
                return {'eligible': approved, 'templates': [], 'records': []}
            instant = _now()
            templates = catalog.state.get('templates', [])
            tmap = {t['id']: t for t in templates}
            safe_records = []
            for r in catalog.state.get('records', []):
                if r.get('status') == 'revoked':
                    continue
                tpl = tmap.get(r['template_id'])
                st = qualification_status(tpl, r, instant)[0] if tpl else r.get('status')
                safe_records.append({
                    'id': r['id'],
                    'template_id': r['template_id'],
                    'template_version': r['template_version'],
                    'role_scope': r['role_scope'],
                    'user_id': r['user_id'],
                    'user_name': r.get('user_name', 'Volunteer'),
                    'status': st,
                    'valid_until': r.get('valid_until'),
                    'submitted_at': r.get('submitted_at'),
                })
            return {'eligible': approved, 'templates': templates, 'records': safe_records}

    @app.post('/v1/organizations/me/intake-templates')
    def save_template(body: IntakeTemplateInput, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('intake-template', user.id), 25, 3600)
            catalog = find_catalog_project(db, user.id, create=True, lock=True)
            org = db.get(ResourceOrganization, user.id)
            state = copy.deepcopy(catalog.state)
            templates = state.setdefault('templates', [])
            stamp = _stamp()
            if body.template_id:
                existing = next((t for t in templates if t['id'] == body.template_id), None)
                if not existing:
                    raise HTTPException(404, 'Intake template not found.')
                new_version = existing['version'] + (1 if body.material_revision else 0)
                existing.update({
                    'title': body.title.strip(),
                    'role_scope': body.role_scope,
                    'version': new_version,
                    'orientation_material': body.orientation_material.strip(),
                    'questions': [q.model_dump() for q in body.questions],
                    'completion_check': body.completion_check.strip(),
                    'linked_skills': body.linked_skills,
                    'renewal_days': body.renewal_days,
                    'updated_at': stamp,
                })
                saved = existing
            else:
                saved = {
                    'id': str(uuid4()),
                    'organization_id': user.id,
                    'organization_name': org.name if org else user.name,
                    'title': body.title.strip(),
                    'role_scope': body.role_scope,
                    'version': 1,
                    'orientation_material': body.orientation_material.strip(),
                    'questions': [q.model_dump() for q in body.questions],
                    'completion_check': body.completion_check.strip(),
                    'linked_skills': body.linked_skills,
                    'renewal_days': body.renewal_days,
                    'created_at': stamp,
                    'updated_at': stamp,
                }
                templates.append(saved)
            persist(db, catalog, state, catalog.revision)
            return {'template': saved}

    @app.get('/v1/projects/{pid}/roles/{role_id}/intake')
    def get_role_intake(pid: str, role_id: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community opportunity not found.')
            s = normalize(project.state)
            role = next((r for r in s['roles'] if r['id'] == role_id), None)
            if not role or not role.get('intake_template_id'):
                raise HTTPException(404, 'This role does not use an organization orientation template.')
            catalog, template = get_template(db, project.owner_id, role['intake_template_id'])
            if not catalog or not template:
                raise HTTPException(404, 'Orientation template is unavailable.')
            return _volunteer_intake_view(db, catalog.state, template, user.id, _now())

    @app.post('/v1/projects/{pid}/roles/{role_id}/intake')
    def submit_role_intake(pid: str, role_id: str, body: QualificationSubmission, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('intake-submit', user.id), 25, 3600)
            if user.email.endswith('@example.invalid'):
                raise HTTPException(403, 'Create an account to complete organization orientation.')
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community opportunity not found.')
            s = normalize(project.state)
            role = next((r for r in s['roles'] if r['id'] == role_id), None)
            if not role or not role.get('intake_template_id'):
                raise HTTPException(404, 'This role does not use an organization orientation template.')
            if not body.completion_checked:
                raise HTTPException(422, 'Confirm the orientation acknowledgment check before submitting.')
            catalog = find_catalog_project(db, project.owner_id, lock=True)
            template = next((t for t in (catalog.state.get('templates', []) if catalog else []) if t['id'] == role['intake_template_id']), None)
            if not catalog or not template:
                raise HTTPException(404, 'Orientation template is unavailable.')
            cleaned_answers = {}
            for q in template['questions']:
                ans = str(body.answers.get(q['id'], '')).strip()
                if q.get('required', True) and len(ans) < 2:
                    raise HTTPException(422, f'Answer required question: {q["prompt"]}')
                cleaned_answers[q['id']] = ans[:600]
            instant = _now()
            existing = best_record_for_volunteer(catalog.state, template, user.id, instant)
            if existing and qualification_status(template, existing, instant)[0] == 'valid':
                return _volunteer_intake_view(db, catalog.state, template, user.id, instant)
            state = copy.deepcopy(catalog.state)
            stamp = instant.isoformat()
            new_rec = {
                'id': str(uuid4()),
                'template_id': template['id'],
                'template_version': template['version'],
                'role_scope': template['role_scope'],
                'organization_id': project.owner_id,
                'user_id': user.id,
                'user_name': user.name,
                'answers': cleaned_answers,
                'completion_checked': True,
                'consent_to_reuse': bool(body.consent_to_reuse),
                'consent_skill_evidence': bool(body.consent_skill_evidence),
                'status': 'pending',
                'submitted_at': stamp,
                'updated_at': stamp,
                'reviewed_by': None,
                'reviewed_at': None,
                'review_note': '',
                'valid_until': None,
                'revoked_at': None,
                'revoked_by': None,
                'skill_evidence_ids': [],
            }
            state['records'] = [
                r for r in state.get('records', [])
                if not (r['user_id'] == user.id and r['template_id'] == template['id'] and r['status'] == 'pending')
            ]
            state['records'].append(new_rec)
            if project.owner_id != user.id:
                db.add(InboxMessage(
                    id=str(uuid4()),
                    recipient_id=project.owner_id,
                    sender_id=user.id,
                    project_id=project.id,
                    subject=f'Orientation submitted for {template["title"]}',
                    body=f'{user.name} completed orientation for {role["title"]}. Review in the hosting panel.',
                    created_at=stamp,
                ))
            persist(db, catalog, state, catalog.revision)
            return _volunteer_intake_view(db, state, template, user.id, instant)

    @app.get('/v1/projects/{pid}/intake-queue')
    def intake_queue(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community effort not found.')
            event_staff.require(db, project, user.id, 'confirm')
            s = normalize(project.state)
            intake_roles = {r['id']: r for r in s['roles'] if r.get('intake_template_id')}
            if not intake_roles:
                return {'items': []}
            catalog = find_catalog_project(db, project.owner_id)
            if not catalog:
                return {'items': []}
            tmap = {t['id']: t for t in catalog.state.get('templates', [])}
            instant = _now()
            items = []
            for signup in s['role_signups']:
                role = intake_roles.get(signup['role_id'])
                if not role or signup['status'] not in {'requested', 'confirmed'}:
                    continue
                template = tmap.get(role['intake_template_id'])
                if not template:
                    continue
                rec = best_record_for_volunteer(catalog.state, template, signup['user_id'], instant)
                st, _ = qualification_status(template, rec, instant)
                remaining = []
                if st in {'not_started', 'revoked', 'declined'}:
                    remaining = ['Applicant still needs to submit orientation']
                elif st in {'expired', 'needs_renewal'}:
                    remaining = ['Applicant needs to renew orientation for current version']
                elif st == 'pending':
                    remaining = ['Organization review needed before confirming']
                # Never expose answers after revocation!
                answers = rec.get('answers', {}) if (rec and st != 'revoked') else {}
                items.append({
                    'signup_id': signup['id'],
                    'user_id': signup['user_id'],
                    'user_name': signup['name'],
                    'role_id': role['id'],
                    'role_title': role['title'],
                    'template_id': template['id'],
                    'template_title': template['title'],
                    'template_version': template['version'],
                    'role_scope': template['role_scope'],
                    'qualification_status': st,
                    'record_id': rec['id'] if (rec and st != 'revoked') else None,
                    'valid_until': rec.get('valid_until') if (rec and st != 'revoked') else None,
                    'answers': [
                        {'id': q['id'], 'prompt': q['prompt'], 'answer': answers.get(q['id'], '')}
                        for q in template['questions']
                    ] if answers else [],
                    'remaining_steps': remaining,
                })
            return {'items': items}

    def _find_record_catalog(db, record_id: str, *, lock: bool = False):
        query = select(Project).where(Project.state['org_intake_catalog'].as_string().is_not(None))
        if lock:
            query = query.with_for_update()
        for proj in db.scalars(query).all():
            rec = next((r for r in proj.state.get('records', []) if r['id'] == record_id), None)
            if rec:
                return proj, rec
        return None, None

    @app.post('/v1/organizations/intake-records/{record_id}/review')
    def review_record(record_id: str, body: IntakeReviewInput, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('intake-review', user.id), 40, 3600)
            catalog, rec = _find_record_catalog(db, record_id, lock=True)
            if not catalog or catalog.owner_id != user.id:
                raise HTTPException(404, 'Qualification record not found.')
            if rec['user_id'] == user.id:
                raise HTTPException(403, 'Reviewers cannot approve their own orientation.')
            if rec.get('status') == 'revoked':
                raise HTTPException(409, 'This qualification access was revoked by the participant.')
            state = copy.deepcopy(catalog.state)
            mut_rec = next(r for r in state['records'] if r['id'] == record_id)
            template = next((t for t in state['templates'] if t['id'] == mut_rec['template_id']), None)
            if not template:
                raise HTTPException(404, 'Template not found.')
            instant = _now()
            _approve_record(db, catalog, state, mut_rec, template, user, body, instant)
            persist(db, catalog, state, catalog.revision)
            return {'ok': True, 'status': mut_rec['status'], 'valid_until': mut_rec.get('valid_until')}

    @app.post('/v1/organizations/intake-records/{record_id}/revoke')
    def revoke_record(record_id: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('intake-revoke', user.id), 30, 3600)
            catalog, rec = _find_record_catalog(db, record_id, lock=True)
            if not catalog or user.id not in {catalog.owner_id, rec['user_id']}:
                raise HTTPException(404, 'Qualification record not found.')
            state = copy.deepcopy(catalog.state)
            mut_rec = next(r for r in state['records'] if r['id'] == record_id)
            _revoke_record(db, catalog, state, mut_rec, user, _now())
            persist(db, catalog, state, catalog.revision)
            return {'ok': True, 'status': 'revoked'}

    @app.get('/v1/me/qualifications')
    def my_qualifications(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            instant = _now()
            results = []
            for catalog in db.scalars(select(Project).where(Project.state['org_intake_catalog'].as_string().is_not(None))).all():
                org = db.get(ResourceOrganization, catalog.owner_id)
                tmap = {t['id']: t for t in catalog.state.get('templates', [])}
                for rec in catalog.state.get('records', []):
                    if rec['user_id'] != user.id:
                        continue
                    tpl = tmap.get(rec['template_id'])
                    st, msg = qualification_status(tpl, rec, instant) if tpl else (rec.get('status'), '')
                    results.append({
                        'id': rec['id'],
                        'organization_id': catalog.owner_id,
                        'organization_name': org.name if org else 'Organization',
                        'template_id': rec['template_id'],
                        'template_title': tpl['title'] if tpl else 'Role orientation',
                        'template_version': rec['template_version'],
                        'current_version': tpl['version'] if tpl else rec['template_version'],
                        'role_scope': rec['role_scope'],
                        'status': st,
                        'status_message': msg,
                        'valid_until': rec.get('valid_until'),
                        'consent_to_reuse': rec.get('consent_to_reuse', False),
                        'submitted_at': rec.get('submitted_at'),
                        'revoked_at': rec.get('revoked_at'),
                    })
            results.sort(key=lambda r: r.get('submitted_at') or '', reverse=True)
            return {'items': results}
