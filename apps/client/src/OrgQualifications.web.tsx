import React, {useCallback, useEffect, useState} from 'react';
import {AlertCircle, BookOpen, CheckCircle2, ClipboardCheck, LockKeyhole, Plus, RefreshCw, ShieldCheck, Trash2} from 'lucide-react';
import {api, skills} from './api';
import type {Opportunity, Role} from './community-api';
import './service.css';

export type OrgIntakeTemplate = {
  id: string;
  organization_id: string;
  organization_name: string;
  title: string;
  role_scope: string;
  version: number;
  orientation_material: string;
  questions: {id: string; prompt: string; required: boolean}[];
  completion_check: string;
  linked_skills: string[];
  renewal_days: number | null;
};

type RoleIntakeView = {
  template: OrgIntakeTemplate;
  qualification_status: 'not_started' | 'pending' | 'valid' | 'needs_renewal' | 'expired' | 'declined' | 'revoked';
  status_message: string;
  reused: boolean;
  record: {
    id: string;
    template_version: number;
    status: string;
    submitted_at: string | null;
    valid_until: string | null;
    consent_to_reuse: boolean;
    consent_skill_evidence: boolean;
    review_note: string;
    answers: Record<string, string>;
  } | null;
};

type QueueItem = {
  signup_id: string;
  user_id: string;
  user_name: string;
  role_id: string;
  role_title: string;
  template_id: string;
  template_title: string;
  template_version: number;
  role_scope: string;
  qualification_status: string;
  record_id: string | null;
  valid_until: string | null;
  answers: {id: string; prompt: string; answer: string}[];
  remaining_steps: string[];
};

type MyQualificationItem = {
  id: string;
  organization_id: string;
  organization_name: string;
  template_id: string;
  template_title: string;
  template_version: number;
  current_version: number;
  role_scope: string;
  status: string;
  status_message: string;
  valid_until: string | null;
  consent_to_reuse: boolean;
  submitted_at: string | null;
  revoked_at: string | null;
};

const statusBadges: Record<string, {label: string; cls: string}> = {
  valid: {label: 'Qualified · Reusable', cls: 'verified'},
  pending: {label: 'Awaiting review', cls: 'submitted'},
  needs_renewal: {label: 'Renewal needed', cls: 'disputed'},
  expired: {label: 'Expired · Renew', cls: 'disputed'},
  declined: {label: 'Needs update', cls: 'disputed'},
  revoked: {label: 'Access revoked', cls: 'disputed'},
  not_started: {label: 'Orientation needed', cls: ''},
};

export function RoleOrientationPanel({
  opportunity,
  role,
  signedIn,
  onSignIn,
}: {
  opportunity: Opportunity;
  role: Role;
  signedIn: boolean;
  onSignIn: () => void;
}) {
  const [view, setView] = useState<RoleIntakeView | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [checkOk, setCheckOk] = useState(false);
  const [consentReuse, setConsentReuse] = useState(true);
  const [consentSkill, setConsentSkill] = useState(true);
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    if (!signedIn || !role.intake_template_id) return;
    const res = await api<RoleIntakeView>(`/projects/${opportunity.id}/roles/${role.id}/intake`);
    setView(res);
    setAnswers(res.record?.answers || {});
    setError('');
  }, [opportunity.id, role.id, role.intake_template_id, signedIn]);

  useEffect(() => {
    if (!signedIn || !role.intake_template_id) return;
    load().catch(e => setError((e as Error).message));
  }, [load, signedIn, role.intake_template_id]);

  if (!role.intake_template_id) return null;

  if (!signedIn) {
    return (
      <div className="lh-orientation-panel">
        <div className="lh-orientation-head">
          <BookOpen size={15} />
          <strong>{role.intake_template?.title || 'Organization orientation required'}</strong>
        </div>
        <p className="rg-hint">Complete this organization’s short orientation once to qualify across matching sessions.</p>
        <button type="button" className="rg-button" onClick={onSignIn}>
          Sign in to review orientation
        </button>
      </div>
    );
  }

  if (error) {
    return (
      <div className="lh-orientation-panel">
        <p className="rg-error" role="alert">{error}</p>
      </div>
    );
  }
  if (!view) return null;

  const st = view.qualification_status;
  const badge = statusBadges[st] || statusBadges.not_started;
  const needsSubmission = ['not_started', 'needs_renewal', 'expired', 'declined', 'revoked'].includes(st);

  return (
    <div className={`lh-orientation-panel ${st === 'valid' ? 'lh-qualified' : ''}`}>
      <div className="lh-orientation-head">
        <span>
          <BookOpen size={15} style={{verticalAlign: 'middle', marginRight: 6}} />
          <strong>
            {view.template.organization_name} · {view.template.title} (v{view.template.version})
          </strong>
        </span>
        <span className={`lh-state ${badge.cls}`}>{badge.label}</span>
      </div>
      <p className="rg-hint">{view.status_message}</p>
      {view.reused && st === 'valid' && (
        <div className="lh-reuse-pill">
          <ShieldCheck size={14} />
          <span>No repeat orientation needed for `{view.template.role_scope}` roles{view.record?.valid_until ? ` · valid through ${new Date(view.record.valid_until).toLocaleDateString()}` : ''}.</span>
        </div>
      )}
      {notice && (
        <p className="rg-info" role="status">
          <CheckCircle2 size={15} /> {notice}
        </p>
      )}
      {needsSubmission && (
        <div className="lh-orientation-actions">
          <button
            type="button"
            className="rg-button"
            aria-expanded={expanded}
            onClick={() => setExpanded(v => !v)}>
            {expanded ? 'Hide orientation form' : st === 'needs_renewal' || st === 'expired' ? 'Renew orientation' : 'Start orientation & intake'}
          </button>
          {expanded && (
            <form
              className="lh-orientation-form"
              onSubmit={async e => {
                e.preventDefault();
                setBusy(true);
                setError('');
                setNotice('');
                try {
                  const saved = await api<RoleIntakeView>(`/projects/${opportunity.id}/roles/${role.id}/intake`, {
                    answers,
                    completion_checked: checkOk,
                    consent_to_reuse: consentReuse,
                    consent_skill_evidence: consentSkill,
                  });
                  setView(saved);
                  setExpanded(false);
                  setNotice('Orientation answers submitted to this organization for review.');
                } catch (err) {
                  setError((err as Error).message);
                } finally {
                  setBusy(false);
                }
              }}>
              <div className="lh-orientation-material">
                <strong>Orientation reading</strong>
                <p>{view.template.orientation_material}</p>
              </div>
              {view.template.questions.map(q => (
                <label key={q.id} className="rg-field">
                  {q.prompt}
                  <input
                    required={q.required}
                    maxLength={600}
                    value={answers[q.id] || ''}
                    onChange={e => setAnswers(cur => ({...cur, [q.id]: e.target.value}))}
                  />
                </label>
              ))}
              <label className="rg-checkbox">
                <input type="checkbox" required checked={checkOk} onChange={e => setCheckOk(e.target.checked)} />
                {view.template.completion_check}
              </label>
              <label className="rg-checkbox">
                <input type="checkbox" checked={consentReuse} onChange={e => setConsentReuse(e.target.checked)} />
                Allow {view.template.organization_name} to reuse this qualification across future `{view.template.role_scope}` shifts (you can revoke any time)
              </label>
              {view.template.linked_skills.length > 0 && (
                <label className="rg-checkbox">
                  <input type="checkbox" checked={consentSkill} onChange={e => setConsentSkill(e.target.checked)} />
                  Also link approved organization review to skills: {view.template.linked_skills.join(', ')}
                </label>
              )}
              <button type="submit" className="rg-button rg-primary" disabled={busy || !checkOk}>
                Submit orientation
              </button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}

export function OrgQualificationsHost({
  opportunity,
  busy,
  onChanged,
}: {
  opportunity: Opportunity;
  busy: boolean;
  onChanged: () => void;
}) {
  const [templates, setTemplates] = useState<OrgIntakeTemplate[]>([]);
  const [eligible, setEligible] = useState(false);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [editingTpl, setEditingTpl] = useState<OrgIntakeTemplate | null>(null);
  const [title, setTitle] = useState('');
  const [scope, setScope] = useState('');
  const [material, setMaterial] = useState('');
  const [question1, setQuestion1] = useState('');
  const [checkPrompt, setCheckPrompt] = useState('');
  const [renewalDays, setRenewalDays] = useState('180');
  const [linkedSkills, setLinkedSkills] = useState<string[]>([]);
  const [materialRev, setMaterialRev] = useState(true);
  const [localBusy, setLocalBusy] = useState(false);
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');

  const loadAll = useCallback(async () => {
    const [tplRes, qRes] = await Promise.all([
      api<{eligible: boolean; templates: OrgIntakeTemplate[]}>('/organizations/me/intake-templates'),
      api<{items: QueueItem[]}>(`/projects/${opportunity.id}/intake-queue`).catch(() => ({items: []})),
    ]);
    setEligible(tplRes.eligible);
    setTemplates(tplRes.templates);
    setQueue(qRes.items);
  }, [opportunity.id, opportunity.revision]);

  useEffect(() => {
    loadAll().catch(() => {});
  }, [loadAll]);

  if (!opportunity.is_organizer) return null;

  function openNew() {
    setEditingTpl(null);
    setTitle('');
    setScope('');
    setMaterial('');
    setQuestion1('');
    setCheckPrompt('I read the organization orientation notes and agree to follow onsite safety steps.');
    setRenewalDays('180');
    setLinkedSkills([]);
    setMaterialRev(true);
    setShowCreate(true);
  }

  function openEdit(t: OrgIntakeTemplate) {
    setEditingTpl(t);
    setTitle(t.title);
    setScope(t.role_scope);
    setMaterial(t.orientation_material);
    setQuestion1(t.questions[0]?.prompt || '');
    setCheckPrompt(t.completion_check);
    setRenewalDays(String(t.renewal_days || 180));
    setLinkedSkills(t.linked_skills || []);
    setMaterialRev(true);
    setShowCreate(true);
  }

  return (
    <section className="rg-panel lh-orientation-host">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">REUSABLE QUALIFICATION</span>
          <h2>
            <ClipboardCheck size={19} style={{verticalAlign: 'middle', marginRight: 6}} />
            Orientation & applicant intake
          </h2>
          <p>Create an orientation volunteers can complete for matching roles at your organization. Changing its version requires volunteers to qualify again. Revoking an approval immediately removes that qualification.</p>
        </div>
        {eligible && (
          <button type="button" className="rg-button" onClick={openNew}>
            <Plus size={14} /> New intake template
          </button>
        )}
      </div>

      {!eligible && (
        <p className="rg-hint">
          <LockKeyhole size={14} style={{verticalAlign: 'middle', marginRight: 5}} />
          Complete reviewed organization verification above to create reusable role intake templates.
        </p>
      )}

      {error && <p className="rg-error" role="alert">{error}</p>}
      {feedback && <p className="rg-info" role="status"><CheckCircle2 size={15} /> {feedback}</p>}

      {templates.length > 0 && (
        <div className="lh-tpl-list">
          {templates.map(t => (
            <div key={t.id} className="lh-tpl-row">
              <div>
                <strong>{t.title}</strong>
                <small>Scope: `{t.role_scope}` · v{t.version} · {t.renewal_days ? `Renews every ${t.renewal_days}d` : 'No auto expiry'}</small>
              </div>
              <button type="button" className="rg-button" onClick={() => openEdit(t)}>
                <RefreshCw size={13} /> Revise
              </button>
            </div>
          ))}
        </div>
      )}

      {showCreate && (
        <form
          className="lh-orientation-form"
          onSubmit={async e => {
            e.preventDefault();
            setLocalBusy(true);
            setError('');
            setFeedback('');
            try {
              await api('/organizations/me/intake-templates', {
                template_id: editingTpl?.id || null,
                title,
                role_scope: scope,
                orientation_material: material,
                questions: [{id: editingTpl?.questions[0]?.id || 'q1', prompt: question1, required: true}],
                completion_check: checkPrompt,
                linked_skills: linkedSkills,
                renewal_days: Number(renewalDays) || 180,
                material_revision: materialRev,
              });
              setShowCreate(false);
              await loadAll();
              onChanged();
              setFeedback(editingTpl ? 'Intake template revised.' : 'Intake template created.');
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setLocalBusy(false);
            }
          }}>
          <div className="rg-form-grid">
            <label className="rg-field">Template title<input required minLength={3} maxLength={100} value={title} onChange={e => setTitle(e.target.value)} placeholder="Reading-Helper Orientation" /></label>
            <label className="rg-field">Role scope<input required minLength={2} maxLength={60} value={scope} onChange={e => setScope(e.target.value)} placeholder="reading-helper" /></label>
          </div>
          <label className="rg-field">Orientation guide<textarea required minLength={10} maxLength={2500} rows={3} value={material} onChange={e => setMaterial(e.target.value)} placeholder="Explain key steps, safety notes, and arrival procedures..." /></label>
          <label className="rg-field">Short intake question<input required minLength={5} maxLength={240} value={question1} onChange={e => setQuestion1(e.target.value)} placeholder="Have you worked with elementary readers before, or would you like a quick intro?" /></label>
          <label className="rg-field">Completion check statement<input required minLength={10} maxLength={300} value={checkPrompt} onChange={e => setCheckPrompt(e.target.value)} /></label>
          <div className="rg-form-grid">
            <label className="rg-field">Renewal period (days)<input type="number" min={30} max={730} value={renewalDays} onChange={e => setRenewalDays(e.target.value)} /></label>
            {editingTpl && (
              <label className="rg-checkbox" style={{alignSelf: 'end', paddingBottom: 10}}>
                <input type="checkbox" checked={materialRev} onChange={e => setMaterialRev(e.target.checked)} />
                Material revision (bump to v{editingTpl.version + 1} & require renewal)
              </label>
            )}
          </div>
          <span className="rg-field-label">Linked skills (optional)</span>
          <div className="rg-skill-choices">
            {skills.slice(0, 10).map(sk => (
              <button
                type="button"
                key={sk}
                className={linkedSkills.includes(sk) ? 'selected' : ''}
                onClick={() => setLinkedSkills(cur => (cur.includes(sk) ? cur.filter(s => s !== sk) : [...cur, sk]))}>
                {sk}
              </button>
            ))}
          </div>
          <div className="lh-actions">
            <button type="submit" className="rg-button rg-primary" disabled={localBusy || busy}>
              {editingTpl ? 'Save revision' : 'Save template'}
            </button>
            <button type="button" className="rg-button" onClick={() => setShowCreate(false)}>Cancel</button>
          </div>
        </form>
      )}

      {queue.length > 0 && (
        <div className="lh-intake-queue">
          <h3>Orientation submissions awaiting review</h3>
          {queue.map(item => (
            <div key={item.signup_id} className="lh-intake-queue-row">
              <div>
                <strong>{item.user_name} · {item.role_title}</strong>
                <small>{item.template_title} (v{item.template_version}) · {item.qualification_status.replaceAll('_', ' ')}</small>
                {item.remaining_steps.length > 0 && <p className="rg-hint">{item.remaining_steps.join(' · ')}</p>}
                {item.answers.map(ans => (
                  <p key={ans.id} className="lh-intake-ans">
                    <strong>{ans.prompt}:</strong> {ans.answer || '—'}
                  </p>
                ))}
              </div>
              {item.qualification_status === 'pending' && item.record_id && (
                <div className="lh-actions">
                  <button
                    type="button"
                    className="rg-button rg-primary"
                    disabled={localBusy || busy}
                    onClick={async () => {
                      setLocalBusy(true);
                      try {
                        await api(`/organizations/intake-records/${item.record_id}/review`, {decision: 'approve'});
                        await loadAll();
                        onChanged();
                        setFeedback(`${item.user_name}’s orientation was approved.`);
                      } catch (err) {
                        setError((err as Error).message);
                      } finally {
                        setLocalBusy(false);
                      }
                    }}>
                    Approve intake
                  </button>
                  <button
                    type="button"
                    className="rg-button"
                    disabled={localBusy || busy}
                    onClick={async () => {
                      setLocalBusy(true);
                      try {
                        await api(`/organizations/intake-records/${item.record_id}/review`, {decision: 'decline', note: 'Please update answers and resubmit.'});
                        await loadAll();
                        setFeedback(`${item.user_name}’s orientation was returned for updates.`);
                      } catch (err) {
                        setError((err as Error).message);
                      } finally {
                        setLocalBusy(false);
                      }
                    }}>
                    Decline
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function VolunteerQualifications() {
  const [items, setItems] = useState<MyQualificationItem[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    api<{items: MyQualificationItem[]}>('/me/qualifications', undefined, controller.signal)
      .then(res => {
        if (!controller.signal.aborted) setItems(res.items);
      })
      .catch(e => {
        if (!controller.signal.aborted) setError((e as Error).message);
      });
    return () => controller.abort();
  }, []);

  if (!items.length && !error) return null;

  return (
    <section className="rg-panel lh-qual-settings">
      <h2>Reusable organization qualifications</h2>
      <p className="rg-body-copy">
        Qualifications stay scoped to the named organization and role type. Revoking access immediately closes staff visibility.
      </p>
      {error && <p className="rg-error" role="alert">{error}</p>}
      {items.map(item => (
        <div key={item.id} className="lh-mission-work">
          <div>
            <strong>{item.template_title} · {item.organization_name}</strong>
            <small style={{display: 'block'}}>
              Scope: `{item.role_scope}` · Submitted v{item.template_version} (current v{item.current_version}) · Status: {item.status.replaceAll('_', ' ')}
              {item.valid_until && item.status !== 'revoked' ? ` · Valid through ${new Date(item.valid_until).toLocaleDateString()}` : ''}
            </small>
            {item.status_message && <p>{item.status_message}</p>}
          </div>
          {item.status !== 'revoked' && (
            <button
              type="button"
              className="rg-button"
              disabled={busyId !== null}
              onClick={async () => {
                setBusyId(item.id);
                setError('');
                try {
                  await api(`/organizations/intake-records/${item.id}/revoke`, {});
                  setItems(cur => cur.map(row => (row.id === item.id ? {...row, status: 'revoked', status_message: 'Access revoked.'} : row)));
                } catch (e) {
                  setError((e as Error).message);
                } finally {
                  setBusyId(null);
                }
              }}>
              <Trash2 size={14} /> Revoke access
            </button>
          )}
        </div>
      ))}
    </section>
  );
}
