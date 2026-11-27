import React, {useCallback, useEffect, useState} from 'react';
import {ArrowRight, BellRing, Check, ClipboardCheck, ShieldCheck} from 'lucide-react';
import {api, uuid} from './api';
import OrganizerReports from './OrganizerReports.web';
import ProgramRecovery from './ProgramRecovery.web';
import './service.css';

type OutsideOrgClaim = {
  id: string;
  user_id: string;
  user_name: string;
  activity_title: string;
  description: string;
  service_date: string;
  start_time: string;
  minutes: number;
  verified_minutes: number | null;
  status: string;
  receipt_status: string;
  contribution_id: string | null;
  review_reason: string;
};

type OverviewAction = {
  id: string;
  project_id: string;
  title: string;
  kind: string;
  count: number;
  label: string;
  tab: string;
  target: string;
};

type OrganizerOverview = {
  hosted_count: number;
  pending_applications: number;
  pending_hour_claims: number;
  at_risk_roles: number;
  waitlist_waiting: number;
  upcoming_events: number;
  action_items: OverviewAction[];
};

export default function OrganizerHub({
  version,
  onOpen,
  onChanged,
}: {
  version: number;
  onOpen: (projectId: string, tab: string, target: string) => void;
  onChanged?: () => void;
}) {
  const [data, setData] = useState<OrganizerOverview | null>(null);
  const [error, setError] = useState('');
  const [mode, setMode] = useState<'overview' | 'reports' | 'recovery' | 'outside'>('overview');
  const [outsideEligible, setOutsideEligible] = useState(false);
  const [outsideClaims, setOutsideClaims] = useState<OutsideOrgClaim[]>([]);

  const loadOutside = useCallback(async () => {
    const res = await api<{eligible: boolean; items: OutsideOrgClaim[]}>('/organizations/me/outside-claims');
    setOutsideEligible(res.eligible);
    setOutsideClaims(res.items);
  }, []);

  useEffect(() => {
    loadOutside().catch(() => {});
  }, [version, loadOutside]);

  useEffect(() => {
    const controller = new AbortController();
    api<OrganizerOverview>('/organizer/overview', undefined, controller.signal)
      .then(res => {
        if (!controller.signal.aborted) {
          setData(res);
          setError('');
        }
      })
      .catch(e => {
        if (!controller.signal.aborted) setError((e as Error).message);
      });
    return () => controller.abort();
  }, [version]);

  if (error) {
    return (
      <div className="rg-error" role="alert">
        {error}
      </div>
    );
  }
  if (!data || (data.hosted_count === 0 && !outsideEligible && outsideClaims.length === 0)) return null;

  const pendingOutsideCount = outsideClaims.filter(c => c.status === 'submitted').length;

  return (
    <section className="rg-panel lh-organizer-hub" aria-label="Organizer overview">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">ORGANIZER WORKSPACE</span>
          <h2>
            <ClipboardCheck size={20} style={{verticalAlign: 'middle', marginRight: 7}} />
            Host overview
          </h2>
          <p>Confirm volunteer requests, review submitted hours, fill canceled shifts, and review volunteer work submitted directly to your organization.</p>
        </div>
        <div className="lh-actions">
          <span className="rg-tag accent">
            {data.upcoming_events} upcoming · {data.hosted_count} total
          </span>
          <button
            type="button"
            className="rg-button"
            aria-pressed={mode === 'overview'}
            onClick={() => setMode('overview')}>
            Overview
          </button>
          <button
            type="button"
            className="rg-button"
            aria-pressed={mode === 'reports'}
            onClick={() => setMode('reports')}>
            Reports & CSV
          </button>
          {data.hosted_count >= 2 && (
            <button
              type="button"
              className="rg-button"
              aria-pressed={mode === 'recovery'}
              onClick={() => setMode('recovery')}>
              Program recovery
            </button>
          )}
          {(outsideEligible || outsideClaims.length > 0) && (
            <button
              type="button"
              className="rg-button"
              aria-pressed={mode === 'outside'}
              onClick={() => setMode('outside')}>
              Outside claims {pendingOutsideCount > 0 ? `(${pendingOutsideCount})` : ''}
            </button>
          )}
        </div>
      </div>

      {mode === 'reports' ? (
        <OrganizerReports version={version} onOpen={(pid) => onOpen(pid, 'host', 'service-roster')} />
      ) : mode === 'recovery' ? (
        <ProgramRecovery version={version} onApplied={() => { onChanged?.(); }} />
      ) : mode === 'outside' ? (
        <OutsideClaimsReviewer claims={outsideClaims} onReload={() => { void loadOutside(); onChanged?.(); }} />
      ) : (
        <>
          <div className="lh-organizer-stats">
            <div className="lh-organizer-stat">
              <strong>{data.pending_applications}</strong>
              <span>Applications waiting</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{data.pending_hour_claims}</strong>
              <span>Hour claims to review</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{data.at_risk_roles}</strong>
              <span>Open shift places</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{data.waitlist_waiting}</strong>
              <span>Waitlist queued</span>
            </div>
          </div>

          {data.action_items.length > 0 && (
            <div className="lh-organizer-actions">
              {data.action_items.map(item => (
                <button
                  key={item.id}
                  type="button"
                  className="lh-organizer-action-row"
                  onClick={() => onOpen(item.project_id, item.tab, item.target)}>
                  <div>
                    <strong>{item.title}</strong>
                    <small>
                      <BellRing size={12} style={{verticalAlign: 'middle', marginRight: 5}} />
                      {item.label}
                    </small>
                  </div>
                  <ArrowRight size={16} />
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function OutsideClaimsReviewer({
  claims,
  onReload,
}: {
  claims: OutsideOrgClaim[];
  onReload: () => void;
}) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [reason, setReason] = useState<Record<string, string>>({});
  const [minutes, setMinutes] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function decide(claim: OutsideOrgClaim, decision: 'verify' | 'needs_changes' | 'decline') {
    setBusyId(claim.id);
    setError('');
    setNotice('');
    try {
      const mins = minutes[claim.id] ? Number(minutes[claim.id]) : claim.minutes;
      await api(`/outside-service/claims/${claim.id}/review`, {
        decision,
        minutes: decision === 'verify' ? mins : undefined,
        reason: (reason[claim.id] || '').trim(),
        request_key: uuid(),
      });
      setNotice(
        decision === 'verify'
          ? `Verified ${mins} minutes for ${claim.user_name} (${claim.activity_title}).`
          : `Updated ${claim.activity_title}.`,
      );
      onReload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="lh-outside-review">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">OUTSIDE-SERVICE VERIFICATION</span>
          <h3>Volunteer work performed outside listed events</h3>
          <p>Review the date, duration, and evidence for work submitted to your organization. Approval adds the verified hours to the volunteer’s Service Passport.</p>
        </div>
      </div>
      {error && <p className="rg-error" role="alert">{error}</p>}
      {notice && <p className="rg-info" role="status"><ShieldCheck size={15} /> {notice}</p>}
      {claims.length === 0 ? (
        <p className="rg-hint">No outside-service claims submitted to your organization yet.</p>
      ) : (
        <div className="lh-claim-list">
          {claims.map(claim => (
            <article key={claim.id} className="lh-claim-review">
              <div className="lh-service-heading">
                <div>
                  <strong>{claim.user_name} · {claim.activity_title}</strong>
                  <small>{claim.service_date} at {claim.start_time} · {claim.verified_minutes ?? claim.minutes}m requested</small>
                  <p>{claim.description}</p>
                  {claim.contribution_id && <code>Receipt · {claim.contribution_id}</code>}
                </div>
                <span className={`lh-state ${claim.receipt_status === 'disputed' ? 'disputed' : claim.status}`}>{claim.status.replaceAll('_', ' ')}</span>
              </div>
              {claim.status === 'submitted' && (
                <div className="lh-outside-actions">
                  <div className="lh-service-filters">
                    <label className="rg-field">
                      Verified minutes
                      <input
                        type="number"
                        min={15}
                        max={720}
                        value={minutes[claim.id] ?? String(claim.minutes)}
                        onChange={e => setMinutes(v => ({...v, [claim.id]: e.target.value}))}
                      />
                    </label>
                    <label className="rg-field">
                      Note / reason (required to request changes or decline)
                      <input
                        maxLength={500}
                        value={reason[claim.id] || ''}
                        onChange={e => setReason(v => ({...v, [claim.id]: e.target.value}))}
                        placeholder="Optional note when verifying"
                      />
                    </label>
                  </div>
                  <div className="lh-actions">
                    <button type="button" className="rg-button rg-primary" disabled={busyId !== null} onClick={() => void decide(claim, 'verify')}>
                      <Check size={14} /> Verify & issue receipt
                    </button>
                    <button type="button" className="rg-button" disabled={busyId !== null} onClick={() => void decide(claim, 'needs_changes')}>
                      Request changes
                    </button>
                    <button type="button" className="rg-button" disabled={busyId !== null} onClick={() => void decide(claim, 'decline')}>
                      Decline
                    </button>
                  </div>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
