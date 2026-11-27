import React, {useCallback, useEffect, useRef, useState} from 'react';
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  LockKeyhole,
  MapPin,
  PanelsTopLeft,
  Settings2,
  ShieldCheck,
  Sparkles,
  Target,
  Users,
  X,
} from 'lucide-react';
import {api, ApiError} from './api';
import {
  dateLabel,
  type KitProgress,
  type Opportunity,
} from './community-api';
import type {Preparation} from './CampaignJourney.web';
import './campaign-experience.css';

export type Requirement = {
  id: string;
  kind: string;
  title: string;
  needed: number;
  committed: number;
  fulfilled: number;
  pending: number;
  gap: number;
  status: string;
  tab: string;
  detail: string;
  target: string;
};

export type BriefOrganization = {
  name: string;
  kind: string;
  verified: boolean;
};

export type LocationPolicy = {
  mode: 'remote' | 'public_venue' | 'approximate_area';
  public_label: string;
  privacy_note: string;
};

export type PrimaryBlocker = {
  id: string;
  kind: string;
  title: string;
  detail: string;
  tab: string;
  target: string;
  blocks_assembly: boolean;
};

export type CampaignBriefData = {
  organizer_name: string;
  organization: BriefOrganization | null;
  kind: string;
  starts_at: string | null;
  ends_at: string | null;
  deadline: string | null;
  timezone: string;
  location_policy: LocationPolicy;
  readiness_summary: {
    verified_count: number;
    accepted_count: number;
    missing_count: number;
    total_count: number;
    primary_blocker: PrimaryBlocker | null;
  };
};

export type ViewerStatus = {
  is_organizer: boolean;
  role_signups: {
    id: string;
    role_id: string;
    role_title: string;
    status: string;
    verified_minutes?: number | null;
  }[];
  pending_invitations: {
    id: string;
    role_id: string;
    role_title: string;
    expires_at?: string | null;
  }[];
  supply_pledges: {
    id: string;
    supply_id: string;
    title: string;
    unit: string;
    quantity: number;
    status: string;
    rejected_quantity: number;
    contribution_plan_id?: string | null;
  }[];
  has_profile_skills: boolean;
  has_profile_locality: boolean;
  matching_available: boolean;
  matching_capacity_minutes: number;
};

export type WayToHelp = {
  id: string;
  kind: string;
  title: string;
  helps: string;
  why: string;
  eligibility: string;
  availability_prompt: string;
  cta: string;
  tab: string;
  target: string;
  is_primary_blocker: boolean;
};

export type AvailabilityConflict = {
  role_id: string;
  role_title: string;
  reason: string;
};

export type Readiness = {
  closed: boolean;
  kits: KitProgress | null;
  checked_at: string;
  revision: number;
  preparation: Preparation[];
  preparation_blocks_assembly: boolean;
  id: string;
  title: string;
  goal: string;
  is_organizer: boolean;
  deadline: string | null;
  timezone: string;
  status: string;
  stale: boolean;
  overdue: boolean;
  blocker_count: number;
  coverage_percent: number;
  evidence_percent: number;
  requirements: Requirement[];
  actions: {id: string; title: string; label: string; tab: string; target: string}[];
  proof: {
    verified_minutes: number;
    received_units: number;
    kits_completed: number;
    deliveries_confirmed: number;
  };
  explanation: string;
  brief?: CampaignBriefData;
  viewer_status?: ViewerStatus | null;
  ways_to_help?: WayToHelp[];
  ways_to_help_note?: string;
  ways_to_help_disclaimer?: string;
  availability_conflicts?: AvailabilityConflict[];
};

export type CampaignReceipt = {
  title: string;
  detail: string;
  nextStep?: string;
  tab?: string;
  target?: string;
  cta?: string;
};

export type ReadinessHookState = {
  data: Readiness | null;
  error: string;
  refreshing: boolean;
  revisionTick: number;
  refresh: () => void;
  clearErrorAndRefresh: () => void;
};

export function useCampaignReadiness(
  opportunity: Opportunity | null,
  onRevisionChanged?: () => void,
): ReadinessHookState {
  const [saved, setSaved] = useState<Readiness | null>(null);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [requestSeq, setRequestSeq] = useState(0);
  const [revisionTick, setRevisionTick] = useState(0);

  const changedRef = useRef(onRevisionChanged);
  changedRef.current = onRevisionChanged;
  const manualPendingRef = useRef(false);
  const lastVersionRef = useRef<{id: string; revision: number} | null>(null);

  const oppId = opportunity?.id || '';
  const oppRev = opportunity?.revision ?? -1;

  useEffect(() => {
    if (!oppId) {
      setSaved(null);
      setError('');
      setRefreshing(false);
      return;
    }
    const controller = new AbortController();
    setRefreshing(true);
    api<Readiness>(`/projects/${oppId}/mission-control`, undefined, controller.signal)
      .then(value => {
        const previous = lastVersionRef.current;
        const versionChanged =
          !previous || previous.id !== value.id || previous.revision !== value.revision;
        if (versionChanged || manualPendingRef.current) {
          lastVersionRef.current = {id: value.id, revision: value.revision};
          manualPendingRef.current = false;
          setRevisionTick(v => v + 1);
        }
        setSaved(value);
        setError('');
      })
      .catch(e => {
        if (!controller.signal.aborted) {
          manualPendingRef.current = false;
          setError((e as Error).message);
          if (e instanceof ApiError && [401, 403, 404].includes(e.status)) {
            setSaved(null);
          }
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setRefreshing(false);
      });
    return () => controller.abort();
  }, [oppId, oppRev, requestSeq]);

  const data = saved && saved.id === oppId ? saved : null;

  useEffect(() => {
    if (data && data.revision !== oppRev) {
      changedRef.current?.();
    }
  }, [data?.revision, oppId, oppRev]);

  useEffect(() => {
    if (!oppId) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        setRequestSeq(v => v + 1);
      }
    }, 20000);
    return () => window.clearInterval(timer);
  }, [oppId]);

  const refresh = useCallback(() => {
    manualPendingRef.current = true;
    setRequestSeq(v => v + 1);
  }, []);

  const clearErrorAndRefresh = useCallback(() => {
    setError('');
    manualPendingRef.current = true;
    setRequestSeq(v => v + 1);
  }, []);

  return {
    data,
    error,
    refreshing,
    revisionTick,
    refresh,
    clearErrorAndRefresh,
  };
}

export function CampaignReceiptBanner({
  receipt,
  onDismiss,
  onAction,
}: {
  receipt: CampaignReceipt;
  onDismiss: () => void;
  onAction: (tab: string, target?: string) => void;
}) {
  return (
    <div className="lh-receipt-banner" role="status" aria-live="polite">
      <CheckCircle2 size={20} aria-hidden="true" />
      <div>
        <strong>{receipt.title}</strong>
        <p>{receipt.detail}</p>
        {receipt.nextStep && <small>Next step: {receipt.nextStep}</small>}
      </div>
      <div className="lh-receipt-actions">
        {receipt.tab && receipt.cta && (
          <button
            type="button"
            className="rg-button"
            onClick={() => onAction(receipt.tab!, receipt.target)}>
            {receipt.cta}
            <ArrowRight size={14} />
          </button>
        )}
        <button
          type="button"
          className="rg-icon-button"
          aria-label="Dismiss receipt"
          onClick={onDismiss}>
          <X size={16} />
        </button>
      </div>
    </div>
  );
}

const wayKindLabels: Record<string, string> = {
  preparation: 'Preparation mission',
  role: 'Volunteer role',
  contribution_plan: 'Combined plan',
  goods: 'Supply request',
  equipment: 'Equipment loan',
  transport: 'Donation transport',
  profile: 'Profile setup',
  host: 'Organizer action',
  recovery: 'Recovery review',
  kits: 'Kit assembly',
  outcome: 'Outcome review',
};

const signupStatusLabels: Record<string, string> = {
  requested: 'Request sent · awaiting host confirmation',
  confirmed: 'Confirmed place · see Inbox for host instructions',
  attended: 'Participation verified',
  withdrawn: 'Withdrawn',
};

const pledgeStatusLabels: Record<string, string> = {
  pledged: 'Promise recorded · awaiting host receipt',
  approved: 'Approved promise · ready for drop-off receipt',
  review_pending: 'Alternative awaiting host review',
  fulfilled: 'Received and verified by host',
  declined: 'Released or declined',
};

export function CampaignBrief({
  opportunity: o,
  readiness,
  isMember,
  onOpen,
  onOpenPlanner,
}: {
  opportunity: Opportunity;
  readiness: ReadinessHookState;
  isMember: boolean;
  onOpen: (tab: string, target?: string) => void;
  onOpenPlanner: () => void;
}) {
  const {data, error, refreshing, clearErrorAndRefresh} = readiness;
  const brief = data?.brief;
  const summary = brief?.readiness_summary;
  const blocker = summary?.primary_blocker || null;
  const viewer = data?.viewer_status;
  const ways = data?.ways_to_help || [];
  const conflicts = data?.availability_conflicts || [];

  return (
    <div className="rg-detail-grid">
      <div className="lh-brief-stack">
        <section className="rg-panel" aria-label="Campaign readiness summary">
          <div className="lh-service-heading">
            <div>
              <span className="rg-kicker">CAMPAIGN BRIEF &amp; READINESS</span>
              <h2>What is needed and what is confirmed</h2>
              <p>{o.goal}</p>
            </div>
            <button
              type="button"
              className="rg-button rg-primary"
              onClick={() => onOpen('mission')}>
              <Target size={15} />
              Open Mission Control
            </button>
          </div>

          {error && (
            <p className="lh-service-error" role="alert">
              {error}
              <button type="button" className="rg-button" onClick={clearErrorAndRefresh}>
                Try again
              </button>
            </p>
          )}

          {data && summary ? (
            <>
              <div className="lh-readiness-strip">
                <div className="lh-readiness-tile verified">
                  <span>Verified</span>
                  <strong>{summary.verified_count}</strong>
                  <small>Completed work and goods the host has recorded as received</small>
                </div>
                <div className="lh-readiness-tile accepted">
                  <span>Accepted</span>
                  <strong>{summary.accepted_count}</strong>
                  <small>Confirmed volunteers and approved supply offers</small>
                </div>
                <div className="lh-readiness-tile missing">
                  <span>Still missing</span>
                  <strong>{summary.missing_count}</strong>
                  <small>Unfilled roles and supplies still needed</small>
                </div>
                <div className={`lh-readiness-tile blocker ${blocker ? '' : 'clear'}`}>
                  <span>Current blocker</span>
                  <strong>{blocker ? blocker.title : 'Clear'}</strong>
                  <small>
                    {blocker
                      ? blocker.blocks_assembly
                        ? 'Blocks kit assembly until verified'
                        : blocker.detail
                      : summary.total_count
                      ? 'Every requirement has coverage or receipts'
                      : 'Add roles or supplies to track readiness'}
                  </small>
                  {blocker && (
                    <button
                      type="button"
                      className="lh-blocker-link"
                      onClick={() => onOpen(blocker.tab, blocker.target)}>
                      Open blocker
                      <ArrowRight size={13} />
                    </button>
                  )}
                </div>
              </div>

              <div className="lh-brief-bars">
                <div>
                  <span>
                    Accepted resource coverage <strong>{data.coverage_percent}%</strong>
                  </span>
                  <progress max={100} value={data.coverage_percent} />
                  <small>Confirmed people and approved or received stock</small>
                </div>
                <div>
                  <span>
                    Verified progress <strong>{data.evidence_percent}%</strong>
                  </span>
                  <progress max={100} value={data.evidence_percent} />
                  <small>Verified participation and actual host receipts</small>
                </div>
              </div>

              {(data.stale || data.overdue) && (
                <p className="lh-service-warning">
                  <LockKeyhole size={16} />
                  {data.stale
                    ? 'This public listing needs its organization to reconfirm that the need is current.'
                    : 'The target time has passed with unverified requirements remaining.'}
                </p>
              )}
            </>
          ) : (
            !error && (
              <p role="status" className="rg-hint">
                {refreshing ? 'Checking campaign readiness…' : 'Loading campaign brief…'}
              </p>
            )
          )}
        </section>

        {data?.kits && !error && !data.closed && data.kits.assembled < data.kits.target && (
          <section className="rg-panel" aria-label="What your help could unlock">
            <h2>What your help could unlock</h2>
            <p>{data.kits.materials_buildable} additional kits can be made from received, unreserved materials.
              {' '}The host has checked {data.kits.assembled} of {data.kits.target} kits so far.</p>
            <button type="button" className="rg-button rg-primary" onClick={() => onOpen('mission','lh-what-your-help-unlocks')}>
              Preview a supply contribution <ArrowRight size={14}/>
            </button>
          </section>
        )}

        {viewer &&
          (viewer.role_signups.length > 0 ||
            viewer.pending_invitations.length > 0 ||
            viewer.supply_pledges.length > 0) && (
            <section className="rg-panel" aria-label="Your contribution status">
              <span className="rg-kicker">YOUR CONTRIBUTION STATUS</span>
              <h2>Your requests, offers, and commitments</h2>
              <div className="lh-viewer-status-list">
                {viewer.pending_invitations.map(inv => (
                  <div className="lh-viewer-status-item" key={inv.id}>
                    <div>
                      <strong>Invitation: {inv.role_title}</strong>
                      <small>
                        Waiting for your decision
                        {inv.expires_at
                          ? ` · Respond by ${new Date(inv.expires_at).toLocaleString()}`
                          : ''}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="rg-button rg-primary"
                      onClick={() => onOpen('inbox')}>
                      Review invitation
                      <ArrowRight size={14} />
                    </button>
                  </div>
                ))}
                {viewer.role_signups.map(s => (
                  <div className="lh-viewer-status-item" key={s.id}>
                    <div>
                      <strong>{s.role_title}</strong>
                      <small>
                        {signupStatusLabels[s.status] || s.status}
                        {s.verified_minutes ? ` · ${s.verified_minutes} minutes verified` : ''}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="rg-button"
                      onClick={() => onOpen('roles', s.role_id)}>
                      View role
                    </button>
                  </div>
                ))}
                {viewer.supply_pledges.map(p => (
                  <div className="lh-viewer-status-item" key={p.id}>
                    <div>
                      <strong>
                        {p.quantity} {p.unit} · {p.title}
                      </strong>
                      <small>{pledgeStatusLabels[p.status] || p.status}</small>
                    </div>
                    <button
                      type="button"
                      className="rg-button"
                      onClick={() => onOpen('supplies', p.supply_id)}>
                      View supply
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}

        <section className="rg-panel" aria-label="Ways you can help">
          <div className="lh-service-heading">
            <div>
              <span className="rg-kicker">WHAT TO DO NEXT</span>
              <h2>
                <Sparkles size={19} style={{verticalAlign: 'middle', marginRight: 6}} />
                Ways you can help
              </h2>
              <p>
                {data?.ways_to_help_note ||
                  'Choose a specific role, preparation step, or supply contribution below.'}
              </p>
            </div>
            <span className="rg-tag">{ways.length} suggested</span>
          </div>

          {ways.length > 0 ? (
            <div className="lh-ways-grid">
              {ways.map(item => {
                const role = !error && item.kind === 'role' ? data?.requirements.find(row => row.id === item.id) : undefined;
                return (
                <article
                  key={item.id}
                  className={`lh-way-card ${item.is_primary_blocker ? 'primary-blocker' : ''}`}>
                  <div className="lh-way-top">
                    <span className="rg-tag accent">
                      {wayKindLabels[item.kind] || item.kind}
                    </span>
                    {item.is_primary_blocker && (
                      <span className="rg-tag">Primary blocker</span>
                    )}
                  </div>
                  <h3>{item.title}</h3>
                  <p className="lh-way-copy">
                    <strong>What it helps:</strong> {item.helps}
                  </p>
                  {role && role.gap > 0 && <p className="lh-way-copy">
                    {role.committed} of {role.needed} places confirmed. With host approval, one more volunteer
                    could {role.gap === 1 ? 'fill the final place for this role' : 'cover one more place'}.
                  </p>}
                  <p className="lh-way-copy">
                    <strong>Why it fits:</strong> {item.why}
                  </p>
                  {item.availability_prompt && (
                    <div className="lh-availability-prompt">
                      <Clock3 size={15} />
                      <span>{item.availability_prompt}</span>
                    </div>
                  )}
                  <button
                    type="button"
                    className="rg-button rg-primary"
                    onClick={() => onOpen(item.tab, item.target)}>
                    {item.cta}
                    <ArrowRight size={14} />
                  </button>
                </article>
              );})}
            </div>
          ) : (
            <div className="rg-info">
              <ShieldCheck size={17} />
              <span>
                {data?.ways_to_help_note ||
                  'Explore the Roles & Supplies tabs or check Mission Control for current status.'}
              </span>
            </div>
          )}

          {conflicts.length > 0 && (
            <div className="lh-conflict-box" role="note">
              <strong>Roles skipped due to overlapping LocalHands commitments</strong>
              <ul>
                {conflicts.map(c => (
                  <li key={c.role_id}>
                    {c.role_title}: {c.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="rg-hint">
            {data?.ways_to_help_disclaimer ||
              'Suggestions are read-only and never enroll you or create a commitment.'}
          </p>
        </section>
      </div>

      <aside className="rg-panel rg-opportunity-aside">
        <span className="rg-kicker">THE DETAILS</span>
        <h3>{o.starts_at ? 'Put some good on your calendar.' : 'A shared goal, at your pace.'}</h3>
        <dl>
          <dt>Organizer</dt>
          <dd>
            {brief?.organizer_name || o.host_name}
            {brief?.organization?.verified && (
              <small>
                <span className="lh-org-verified">
                  <ShieldCheck size={13} />
                  Reviewed org · {brief.organization.name}
                </span>
              </small>
            )}
          </dd>
          <dt>When</dt>
          <dd>
            <CalendarDays size={13} style={{verticalAlign: 'middle', marginRight: 5}} />
            {dateLabel(o)}
            {o.ends_at && (
              <small>
                Until{' '}
                {new Intl.DateTimeFormat(undefined, {
                  month: 'short',
                  day: 'numeric',
                  hour: 'numeric',
                  minute: '2-digit',
                  timeZone: o.timezone,
                }).format(new Date(o.ends_at))}{' '}
                ({o.timezone})
              </small>
            )}
          </dd>
          <dt>Location and meeting instructions</dt>
          <dd>
            <MapPin size={13} style={{verticalAlign: 'middle', marginRight: 5}} />
            {brief?.location_policy.public_label ||
              o.location.venue ||
              o.location.city ||
              'Shared by host'}
            <small>
              {brief?.location_policy.privacy_note ||
                'Exact arrival instructions are shared privately through Inbox after confirmation.'}
            </small>
          </dd>
          <dt>Recognition</dt>
          <dd>
            Host-confirmed hours &amp; receipts
            <small>
              Offers and invitations never earn credit until actual attendance or receipts are confirmed.
            </small>
          </dd>
        </dl>
        {o.is_organizer && (
          <button
            type="button"
            className="rg-button rg-primary"
            onClick={() => onOpen('host')}>
            <Settings2 size={15} />
            Open hosting panel
          </button>
        )}
        <button
          type="button"
          className="rg-button"
          disabled={!isMember}
          onClick={onOpenPlanner}>
          <PanelsTopLeft size={15} />
          Task coordination
        </button>
      </aside>
    </div>
  );
}
