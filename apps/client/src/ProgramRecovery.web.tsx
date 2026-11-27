import React, {useEffect, useState} from 'react';
import {AlertTriangle, ArrowRight, CheckCircle2, Cpu, RefreshCw, Send, ShieldCheck} from 'lucide-react';
import {api} from './api';
import './service.css';

type RecoverableProject = {
  id: string;
  revision: number;
  title: string;
  starts_at: string | null;
  ends_at: string | null;
  timezone: string;
  venue: string;
  open_places: number;
  withdrawn_count: number;
  roles: {id: string; title: string; slots: number; confirmed: number; open_places: number; skills: string[]; minutes: number}[];
};

type PlanProposal = {
  project_id: string;
  project_title: string;
  role_id: string;
  role_title: string;
  user_id: string;
  user_name: string;
  locality: string;
  minutes: number;
  waitlisted: boolean;
  reason: string;
};

type PlanCard = {
  id: string;
  strategy: string;
  label: string;
  description: string;
  solve_status: string;
  solve_ms: number;
  time_limit_ms: number;
  critical_covered: number;
  total_covered: number;
  open_places_total: number;
  invitation_count: number;
  waitlist_matches: number;
  disruption_score: number;
  plan_summary: string;
  proposals: PlanProposal[];
  uncovered: {project_id: string; project_title: string; role_id: string; role_title: string; open_places: number; reason: string}[];
};

type PreviewResult = {
  run_id: string;
  anchor_project_id: string;
  revisions: Record<string, number>;
  expires_at: string;
  travel_buffer_minutes: number;
  max_contacts_per_volunteer: number;
  plans: PlanCard[];
};

export default function ProgramRecovery({
  version,
  onApplied,
}: {
  version: number;
  onApplied: () => void;
}) {
  const [projects, setProjects] = useState<RecoverableProject[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [travelBuffer, setTravelBuffer] = useState(30);
  const [maxContacts, setMaxContacts] = useState(1);
  const [preview, setPreview] = useState<PreviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function loadProjects() {
    const res = await api<{items: RecoverableProject[]}>('/organizer/program-recovery/projects');
    setProjects(res.items);
    setSelected(cur => {
      const valid = cur.filter(id => res.items.some(p => p.id === id));
      if (valid.length >= 2) return valid;
      const withOpen = res.items.filter(p => p.open_places > 0).map(p => p.id);
      if (withOpen.length >= 2) return withOpen.slice(0, 4);
      return res.items.slice(0, 2).map(p => p.id);
    });
  }

  useEffect(() => {
    loadProjects().catch(e => setError((e as Error).message));
  }, [version]);

  async function runPreview() {
    if (selected.length < 2) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const res = await api<PreviewResult>('/organizer/program-recovery/preview', {
        project_ids: selected,
        travel_buffer_minutes: travelBuffer,
        max_contacts_per_volunteer: maxContacts,
      });
      setPreview(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function approvePlan(planId: string) {
    if (!preview) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const res = await api<{ok: boolean; sent_count: number}>('/organizer/program-recovery/approve', {
        anchor_project_id: preview.anchor_project_id,
        run_id: preview.run_id,
        plan_id: planId,
        expected_revisions: preview.revisions,
      });
      setPreview(null);
      setNotice(`Approved and sent ${res.sent_count} recovery invitation(s) across participating programs. Existing commitments stayed untouched.`);
      await loadProjects();
      onApplied();
    } catch (err) {
      setError((err as Error).message);
      await loadProjects().catch(() => {});
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="lh-program-recovery">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">FILL OPENINGS ACROSS EVENTS</span>
          <h3>Compare volunteers for openings across your events</h3>
          <p>
            Select two or more shifts. OR-Tools compares branch coverage, waitlist precedence, and volunteer spread while freezing all accepted roles.
          </p>
        </div>
        <button type="button" className="rg-button rg-primary" disabled={busy || selected.length < 2} onClick={() => void runPreview()}>
          <Cpu size={15} /> {busy ? 'Comparing…' : 'Compare recovery plans'}
        </button>
      </div>

      {error && (
        <div className="rg-error" role="alert">
          <AlertTriangle size={15} /> {error}
        </div>
      )}
      {notice && (
        <div className="rg-info" role="status">
          <CheckCircle2 size={16} /> {notice}
        </div>
      )}

      {projects.length < 2 ? (
        <p className="rg-hint">Create or open at least two active events or goals you host. Then select them here to compare replacement volunteers across their open roles.</p>
      ) : (
        <>
          <div className="lh-recovery-picker">
            {projects.map(p => {
              const checked = selected.includes(p.id);
              return (
                <label key={p.id} className={`lh-recovery-proj-chip ${checked ? 'selected' : ''}`}>
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!checked && selected.length >= 6}
                    onChange={e =>
                      setSelected(cur => (e.target.checked ? [...cur, p.id] : cur.filter(id => id !== p.id)))
                    }
                  />
                  <span>
                    <strong>{p.title}</strong>
                    <small>
                      {p.open_places} open · {p.withdrawn_count} withdrawn
                      {p.venue ? ` · ${p.venue}` : ''}
                    </small>
                  </span>
                </label>
              );
            })}
          </div>

          <div className="lh-service-filters">
            <label className="rg-field">
              Travel buffer between different venues (minutes)
              <input
                type="number"
                min={0}
                max={120}
                step={5}
                value={travelBuffer}
                onChange={e => setTravelBuffer(Math.max(0, Math.min(120, Number(e.target.value) || 0)))}
              />
            </label>
            <label className="rg-field">
              Max invitations per volunteer
              <select value={maxContacts} onChange={e => setMaxContacts(Number(e.target.value))}>
                <option value={1}>At most 1 invitation per volunteer</option>
                <option value={2}>At most 2 invitations per volunteer</option>
                <option value={3}>At most 3 invitations per volunteer</option>
              </select>
            </label>
          </div>
        </>
      )}

      {preview && (
        <div className="lh-recovery-results">
          <div className="lh-recovery-meta">
            <span>
              <ShieldCheck size={14} style={{verticalAlign: 'middle', marginRight: 5}} />
              Revisions checked: {Object.entries(preview.revisions).map(([k, v]) => `${k.slice(0, 6)}:r${v}`).join(' · ')}
            </span>
            <button type="button" className="rg-text-button" onClick={() => void runPreview()} disabled={busy}>
              <RefreshCw size={13} /> Refresh preview
            </button>
          </div>
          <div className="lh-plan-grid">
            {preview.plans.map(plan => (
              <article key={plan.id} className="lh-plan-card">
                <header>
                  <div className="rg-tags">
                    <span className="rg-tag accent">{plan.solve_status}</span>
                    <span className="rg-tag">{plan.solve_ms}ms / {plan.time_limit_ms}ms cap</span>
                  </div>
                  <h4>{plan.label}</h4>
                  <p>{plan.description}</p>
                </header>

                <div className="lh-plan-metrics">
                  <span><strong>{plan.critical_covered}</strong>Critical covered</span>
                  <span><strong>{plan.total_covered}/{plan.open_places_total}</strong>Total covered</span>
                  <span><strong>{plan.invitation_count}</strong>Invitations</span>
                  <span><strong>{plan.waitlist_matches}</strong>Waitlist</span>
                </div>

                <p className="lh-plan-summary">{plan.plan_summary}</p>

                {plan.proposals.length > 0 && (
                  <ul className="lh-plan-list">
                    {plan.proposals.map(pr => (
                      <li key={`${pr.project_id}:${pr.role_id}:${pr.user_id}`}>
                        <strong>{pr.user_name} → {pr.role_title}</strong>
                        <small>{pr.project_title} · {pr.minutes}m{pr.waitlisted ? ' · Waitlist priority' : ''}</small>
                        <small>{pr.reason}</small>
                      </li>
                    ))}
                  </ul>
                )}

                {plan.uncovered.length > 0 && (
                  <div className="lh-plan-uncovered">
                    <strong>Still uncovered:</strong>
                    {plan.uncovered.map(u => (
                      <p key={`${u.project_id}:${u.role_id}`}>
                        <span>{u.project_title} — {u.role_title} ({u.open_places}):</span> {u.reason}
                      </p>
                    ))}
                  </div>
                )}

                <button
                  type="button"
                  className="rg-button rg-primary full"
                  disabled={busy || plan.proposals.length === 0}
                  onClick={() => void approvePlan(plan.id)}>
                  <Send size={14} /> Approve & send {plan.proposals.length} invitation(s)
                </button>
              </article>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
