import React, {useEffect, useState} from 'react';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Cpu,
  Package,
  RefreshCw,
  ShieldCheck,
  Truck,
  UserCheck,
  UserPlus,
  UserX,
  Users,
} from 'lucide-react';
import {api, ApiError} from './api';
import type {Opportunity} from './community-api';
import './recovery.css';

type DisruptionBuckets = {
  missing_volunteers: {
    label: string;
    items: {
      role_id: string;
      title: string;
      slots: number;
      confirmed: number;
      pending_invites: number;
      open_places: number;
      withdrawn_count: number;
      declined_count: number;
      tab: string;
    }[];
  };
  missing_stock: {
    label: string;
    items: {
      supply_id: string;
      title: string;
      unit: string;
      requested: number;
      received: number;
      missing_receipts: number;
      blocked_reason: string;
      tab: string;
    }[];
  };
  blocked_preparation: {
    label: string;
    items: {
      id: string;
      title: string;
      source_project_id: string | null;
      blocks_kits: boolean;
      detail: string;
      tab: string;
    }[];
  };
  missing_transport: {
    label: string;
    items: {
      id: string;
      title: string;
      status: string;
      accepted_quantity: number;
      tab: string;
    }[];
  };
};

type CandidateProposal = {
  id: string;
  user_id: string;
  name: string;
  role_id: string;
  role_title: string;
  locality: string;
  score: number;
  reason: string;
  proposed: boolean;
  constraints_checked: string[];
  tradeoff_note?: string;
};

type RecoveryData = {
  id: string;
  revision: number;
  closed: boolean;
  demo: boolean;
  disruptions: DisruptionBuckets;
  before_after: {
    before_confirmed_count: number;
    after_confirmed_count: number;
    open_places_count: number;
    if_proposals_accepted_count: number;
    remaining_gaps_after_proposals: number;
    preserved_commitments: {
      signup_id: string;
      user_id: string;
      name: string;
      role_id: string;
      role_title: string;
      status: string;
    }[];
    disrupted_places: {
      kind: string;
      user_id: string;
      name: string;
      role_id: string;
      role_title: string;
      at: string;
    }[];
    pending_invitations: {
      id: string;
      name: string;
      role_id: string;
      role_title: string;
      expires_at: string | null;
      rescue: boolean;
    }[];
    conditional_note: string;
  };
  solver_analysis: {
    has_run: boolean;
    solver: string;
    status: string | null;
    optimality_proven: boolean;
    input_revision: number | null;
    current_revision: number;
    is_stale: boolean;
    live_drift: boolean;
    stale_reason: string;
    trigger: string | null;
    created_at: string | null;
    seconds: number | null;
    open_places_targeted: number;
    proposed_count: number;
    remaining_unfilled_count: number;
    candidate_count: number;
    pool_limit: number;
    pool_truncated: boolean;
    scope: string;
  };
  proposals: CandidateProposal[];
  alternates: CandidateProposal[];
  excluded_for_role: {
    user_id: string;
    name: string;
    role_id: string;
    role_title: string;
    reason: string;
  }[];
  pool_diagnostics: {
    opted_in_checked: number;
    filtered_already_committed: number;
    filtered_declined_or_withdrawn: number;
    filtered_schedule_conflict: number;
    filtered_unavailable_or_capacity: number;
    filtered_skill_or_area: number;
    filtered_contact_or_quiet_limit: number;
    privacy_note: string;
  };
  unfilled: {
    role_id: string;
    title: string;
    places: number;
    reason: string;
    honest_next_steps: string[];
  }[];
};

export default function RecoveryView({
  opportunity: o,
  busy,
  onAction,
  onOpen,
  version,
}: {
  opportunity: Opportunity;
  busy: boolean;
  onAction: (action: string, data: unknown, message: string) => Promise<void> | void;
  onOpen: (tab: string, target?: string) => void;
  version: number;
}) {
  const [saved, setSaved] = useState<RecoveryData | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [responseMinutes, setResponseMinutes] = useState(2880);
  const [reloadSeq, setReloadSeq] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    api<RecoveryData>(`/projects/${o.id}/recovery`, undefined, controller.signal)
      .then(value => {
        setSaved(value);
        setError('');
      })
      .catch(e => {
        if (!controller.signal.aborted) {
          setError((e as Error).message);
          if (e instanceof ApiError && [401, 403, 404].includes(e.status)) {
            setSaved(null);
          }
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [o.id, o.revision, version, reloadSeq]);

  const data = saved?.id === o.id ? saved : null;

  if (!o.is_organizer) return null;

  const inviteBlocked =
    busy ||
    loading ||
    Boolean(data?.closed || o.closed) ||
    Boolean(data?.solver_analysis.is_stale);

  const allCandidates = data ? [...data.proposals, ...data.alternates] : [];

  return (
    <section className="rg-panel lh-recovery-view" aria-label="Explainable recovery">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">REPLACE CANCELED VOLUNTEERS</span>
          <h2>
            <ShieldCheck size={22} style={{verticalAlign: 'middle', marginRight: 8}} />
            See what changed — and who stays safe.
          </h2>
          <p>
            Staffing gaps, missing supplies, preparation blockers, and delivery trips stay separate.
            Accepted commitments are protected while CP-SAT proposes eligible replacements.
          </p>
        </div>
        <button
          type="button"
          className="rg-button rg-primary"
          disabled={busy || o.demo || o.closed}
          onClick={() =>
            void onAction(
              'find_volunteers',
              {},
              'Recovery matches recalculated from current availability and commitments.',
            )
          }>
          <RefreshCw size={15} />
          Recalculate recovery matches
        </button>
      </div>

      {error && (
        <p className="lh-service-error" role="alert">
          {error}
          <button
            type="button"
            className="rg-button"
            onClick={() => {
              setError('');
              setReloadSeq(v => v + 1);
            }}>
            Try again
          </button>
        </p>
      )}

      {!data ? (
        !error && (
          <p role="status" className="rg-hint">
            Checking commitments, disruptions, and eligible backups…
          </p>
        )
      ) : (
        <div aria-busy={loading}>
          <div className="lh-recovery-buckets" role="region" aria-label="Disruption categories">
            <article
              className={`lh-recovery-bucket ${
                data.disruptions.missing_volunteers.items.some(i => i.open_places > 0) ? 'has-gap' : ''
              }`}>
              <Users size={18} />
              <span>Missing volunteers</span>
              <strong>
                {data.disruptions.missing_volunteers.items.reduce((n, i) => n + i.open_places, 0)}
              </strong>
              <small>{data.disruptions.missing_volunteers.label}</small>
              {data.disruptions.missing_volunteers.items.length > 0 && (
                <ul>
                  {data.disruptions.missing_volunteers.items.slice(0, 3).map(item => (
                    <li key={item.role_id}>
                      {item.title}: {item.open_places} open
                    </li>
                  ))}
                </ul>
              )}
              <button type="button" className="rg-text-button" onClick={() => onOpen('roles')}>
                Review roles <ArrowRight size={13} />
              </button>
            </article>

            <article
              className={`lh-recovery-bucket ${
                data.disruptions.missing_stock.items.length ? 'has-gap' : ''
              }`}>
              <Package size={18} />
              <span>Missing stock</span>
              <strong>{data.disruptions.missing_stock.items.length}</strong>
              <small>{data.disruptions.missing_stock.label}</small>
              {data.disruptions.missing_stock.items.length > 0 && (
                <ul>
                  {data.disruptions.missing_stock.items.slice(0, 3).map(item => (
                    <li key={item.supply_id}>
                      {item.title}: {item.blocked_reason}
                    </li>
                  ))}
                </ul>
              )}
              <button type="button" className="rg-text-button" onClick={() => onOpen('supplies')}>
                Review supplies <ArrowRight size={13} />
              </button>
            </article>

            <article
              className={`lh-recovery-bucket ${
                data.disruptions.blocked_preparation.items.length ? 'has-gap' : ''
              }`}>
              <BookOpen size={18} />
              <span>Blocked preparation</span>
              <strong>{data.disruptions.blocked_preparation.items.length}</strong>
              <small>{data.disruptions.blocked_preparation.label}</small>
              {data.disruptions.blocked_preparation.items.length > 0 && (
                <ul>
                  {data.disruptions.blocked_preparation.items.slice(0, 3).map(item => (
                    <li key={item.id}>
                      {item.title}: {item.detail}
                    </li>
                  ))}
                </ul>
              )}
              {data.disruptions.blocked_preparation.items[0]?.source_project_id && (
                <button
                  type="button"
                  className="rg-text-button"
                  onClick={() =>
                    onOpen(
                      'opportunity',
                      data.disruptions.blocked_preparation.items[0].source_project_id!,
                    )
                  }>
                  Open preparation <ArrowRight size={13} />
                </button>
              )}
            </article>

            <article
              className={`lh-recovery-bucket ${
                data.disruptions.missing_transport.items.length ? 'has-gap' : ''
              }`}>
              <Truck size={18} />
              <span>Missing transport</span>
              <strong>{data.disruptions.missing_transport.items.length}</strong>
              <small>{data.disruptions.missing_transport.label}</small>
              {data.disruptions.missing_transport.items.length > 0 && (
                <ul>
                  {data.disruptions.missing_transport.items.slice(0, 3).map(item => (
                    <li key={item.id}>
                      {item.title}: {item.status.replace('_', ' ')}
                    </li>
                  ))}
                </ul>
              )}
              {data.disruptions.missing_transport.items[0] && (
                <button
                  type="button"
                  className="rg-text-button"
                  onClick={() => onOpen(data.disruptions.missing_transport.items[0].tab)}>
                  Review transport <ArrowRight size={13} />
                </button>
              )}
            </article>
          </div>

          <div
            className="lh-before-after"
            role="region"
            aria-label="Commitment preservation comparison">
            <article className="lh-ba-card preserved">
              <div className="lh-ba-header">
                <span>Preserved commitments</span>
                <strong>{data.before_after.after_confirmed_count}</strong>
              </div>
              <small>
                Protected — unchanged by cancellations or new matching runs.
              </small>
              {data.before_after.preserved_commitments.length > 0 ? (
                <ul className="lh-ba-list">
                  {data.before_after.preserved_commitments.map(c => (
                    <li key={c.signup_id}>
                      <div>
                        <strong>{c.name}</strong>
                        <small>{c.role_title}</small>
                      </div>
                      <span className="lh-state verified">Protected · {c.status}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="rg-hint">No confirmed volunteers yet.</p>
              )}
            </article>

            <article className="lh-ba-card disrupted">
              <div className="lh-ba-header">
                <span>Canceled and unfilled places</span>
                <strong>{data.before_after.open_places_count}</strong>
              </div>
              <small>
                Confirmed before changes: {data.before_after.before_confirmed_count}. Withdrawals
                and declines stay recorded separately.
              </small>
              <ul className="lh-ba-list">
                {data.before_after.disrupted_places.map((d, idx) => (
                  <li key={`${d.user_id}-${d.role_id}-${idx}`}>
                    <div>
                      <strong>{d.name}</strong>
                      <small>
                        {d.role_title} ·{' '}
                        {d.kind === 'withdrawn' ? 'Withdrew commitment' : 'Declined invitation'}
                      </small>
                    </div>
                    <span className="lh-state disputed">Not reinvited</span>
                  </li>
                ))}
                {data.before_after.pending_invitations.map(inv => (
                  <li key={inv.id}>
                    <div>
                      <strong>{inv.name}</strong>
                      <small>
                        Invited to {inv.role_title}
                        {inv.expires_at
                          ? ` · By ${new Date(inv.expires_at).toLocaleString()}`
                          : ''}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="rg-text-button"
                      disabled={busy}
                      onClick={() =>
                        void onAction(
                          'cancel_role_invite',
                          {invitation_id: inv.id},
                          'Invitation canceled and recovery suggestions refreshed.',
                        )
                      }>
                      Cancel invitation
                    </button>
                  </li>
                ))}
              </ul>
            </article>

            <article className="lh-ba-card projected">
              <div className="lh-ba-header">
                <span>Coverage if every suggested volunteer accepts</span>
                <strong>{data.before_after.if_proposals_accepted_count}</strong>
              </div>
              <small>{data.before_after.conditional_note}</small>
              <div className="lh-diag-grid">
                <span>Proposed replacements</span>
                <strong>
                  {data.solver_analysis.is_stale ? 0 : data.solver_analysis.proposed_count}
                </strong>
                <span>Remaining unfilled places</span>
                <strong>{data.before_after.remaining_gaps_after_proposals}</strong>
              </div>
            </article>
          </div>

          <div
            className={`lh-solver-bar ${data.solver_analysis.is_stale ? 'stale' : ''}`}
            role="status">
            <div className="lh-solver-meta">
              <Cpu size={16} />
              <strong>{data.solver_analysis.solver}</strong>
              {data.solver_analysis.has_run ? (
                <>
                  <span>
                    {data.solver_analysis.optimality_proven
                      ? 'OPTIMAL (optimality proven)'
                      : `${data.solver_analysis.status} (optimality unproven)`}
                  </span>
                  <span>
                    Input v{data.solver_analysis.input_revision} / Current v
                    {data.solver_analysis.current_revision}
                  </span>
                  <span>
                    {data.solver_analysis.proposed_count} proposed ·{' '}
                    {data.solver_analysis.candidate_count} eligible checked in{' '}
                    {data.solver_analysis.seconds}s
                  </span>
                </>
              ) : (
                <span>Run Find volunteers in the hosting panel to search for replacements for these openings.</span>
              )}
            </div>
            {data.solver_analysis.is_stale && (
              <div className="lh-availability-prompt">
                <AlertTriangle size={16} />
                <span>
                  <strong>Stale proposal:</strong> {data.solver_analysis.stale_reason}
                </span>
              </div>
            )}
          </div>

          {allCandidates.length > 0 && (
            <div className="lh-recovery-candidates" aria-label="Replacement candidates">
              {allCandidates.map(cand => (
                <article
                  key={cand.id}
                  className={`lh-recovery-candidate ${cand.proposed ? 'proposed' : ''}`}>
                  <div className="lh-recovery-cand-head">
                    <div>
                      <div className="rg-tags" style={{marginBottom: 6}}>
                        <span className={`rg-tag ${cand.proposed ? 'accent' : ''}`}>
                          {cand.proposed ? 'Proposed by CP-SAT' : 'Alternate choice'}
                        </span>
                        <span className="rg-tag">{cand.role_title}</span>
                      </div>
                      <h4>{cand.name}</h4>
                      <small>
                        {cand.locality || 'Area matched'} · Fit score {cand.score}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="rg-button"
                      disabled={inviteBlocked}
                      onClick={() => {
                        setSelected(cand.id);
                        setNote('');
                        setResponseMinutes(2880);
                      }}>
                      <UserPlus size={14} />
                      Ask {cand.name.split(' ')[0]} to help
                    </button>
                  </div>
                  <p className="lh-way-copy">{cand.reason}</p>
                  {cand.tradeoff_note && <small className="rg-hint">{cand.tradeoff_note}</small>}
                  <div className="lh-constraint-chips">
                    {cand.constraints_checked.map((label, idx) => (
                      <span className="lh-constraint-chip" key={idx}>
                        <CheckCircle2 size={12} />
                        {label}
                      </span>
                    ))}
                  </div>
                  {selected === cand.id && (
                    <div className="lh-recruitment-note">
                      <label className="rg-field">
                        Message to {cand.name}
                        <textarea
                          rows={2}
                          maxLength={1000}
                          value={note}
                          onChange={e => setNote(e.target.value)}
                          placeholder="Can you step in to cover this role?"
                        />
                      </label>
                      <label className="rg-field">
                        Time to respond
                        <select
                          value={responseMinutes}
                          onChange={e => setResponseMinutes(Number(e.target.value))}>
                          <option value={30}>30 minutes</option>
                          <option value={120}>2 hours</option>
                          <option value={720}>12 hours</option>
                          <option value={1440}>1 day</option>
                          <option value={2880}>2 days</option>
                          <option value={10080}>7 days</option>
                        </select>
                      </label>
                      <button
                        type="button"
                        className="rg-button rg-primary"
                        disabled={inviteBlocked}
                        onClick={() => {
                          void onAction(
                            'invite_volunteer',
                            {proposal_id: cand.id, note, response_minutes: responseMinutes},
                            'Recovery invitation delivered to the volunteer’s inbox.',
                          );
                          setSelected(null);
                        }}>
                        Send invitation
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}

          {data.unfilled.map(gap => (
            <article className="lh-unfilled-card" key={gap.role_id}>
              <h4>
                {gap.title} · {gap.places} {gap.places === 1 ? 'place' : 'places'} still unfilled
              </h4>
              <p>{gap.reason}</p>
              <ul>
                {gap.honest_next_steps.map((step, idx) => (
                  <li key={idx}>{step}</li>
                ))}
              </ul>
            </article>
          ))}

          <div className="lh-recovery-lower">
            <section className="lh-recovery-subpanel">
              <h4>
                <UserX size={15} style={{verticalAlign: 'middle', marginRight: 6}} />
                Excluded from automatic reinvitation
              </h4>
              {data.excluded_for_role.length > 0 ? (
                <ul>
                  {data.excluded_for_role.map((item, idx) => (
                    <li key={`${item.user_id}-${item.role_id}-${idx}`}>
                      <strong>{item.name}</strong> ({item.role_title}): {item.reason}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="rg-hint">
                  No withdrawals or declined invitations for current open roles.
                </p>
              )}
            </section>

            <section className="lh-recovery-subpanel">
              <h4>
                <UserCheck size={15} style={{verticalAlign: 'middle', marginRight: 6}} />
                Privacy-safe pool filter counts
              </h4>
              <dl className="lh-diag-grid">
                <dt>Volunteers who allowed matching and were checked</dt>
                <dd>{data.pool_diagnostics.opted_in_checked}</dd>
                <dt>Already active or invited here</dt>
                <dd>{data.pool_diagnostics.filtered_already_committed}</dd>
                <dt>Previously declined or withdrew from this role</dt>
                <dd>{data.pool_diagnostics.filtered_declined_or_withdrawn}</dd>
                <dt>Overlapping LocalHands commitment</dt>
                <dd>{data.pool_diagnostics.filtered_schedule_conflict}</dd>
                <dt>Unavailable or without enough time for this role</dt>
                <dd>{data.pool_diagnostics.filtered_unavailable_or_capacity}</dd>
                <dt>Missing a required skill or outside the matching area</dt>
                <dd>{data.pool_diagnostics.filtered_skill_or_area}</dd>
              </dl>
              <p className="rg-hint">{data.pool_diagnostics.privacy_note}</p>
            </section>
          </div>
          <p className="rg-hint">
            Coordinating overlapping shifts across multiple branches? Compare side-by-side multi-program plans in{' '}
            <strong>My work → Host overview → Program recovery</strong>.
          </p>
        </div>
      )}
    </section>
  );
}
