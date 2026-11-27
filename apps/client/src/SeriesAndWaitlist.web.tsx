import React, {useEffect, useState} from 'react';
import {CalendarPlus, Check, Clock, ListOrdered, Repeat, X} from 'lucide-react';
import {api} from './api';
import {categories, type Opportunity} from './community-api';
import './series-waitlist.css';

export type WaitlistRoleStatus = {
  role_id: string;
  role_title: string;
  slots: number;
  confirmed: number;
  held_offers: number;
  waiting_count: number;
  handoff: string;
  rule: string;
  my_entry: {id: string; status: string; position: number | null; expires_at: string | null} | null;
  offers: {id: string; user_id: string | null; name: string; expires_at: string | null}[];
};

type WaitlistView = {
  project_id: string;
  revision: number;
  roles: Record<string, WaitlistRoleStatus>;
};

export function useWaitlist(opportunity: Opportunity | null, version = 0) {
  const [data, setData] = useState<WaitlistView | null>(null);
  const [reloadSeq, setReloadSeq] = useState(0);
  useEffect(() => {
    if (!opportunity || opportunity.microtask || opportunity.kind === 'help') {
      setData(null);
      return;
    }
    let active = true;
    api<WaitlistView>(`/projects/${opportunity.id}/waitlist`)
      .then(res => {
        if (active) setData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [opportunity?.id, opportunity?.revision, version, reloadSeq]);

  return {data, refreshWaitlist: () => setReloadSeq(v => v + 1)};
}

export function RoleWaitlistControls({
  opportunity: o,
  roleId,
  waitlistRole,
  canParticipate,
  onChanged,
  onSignIn,
}: {
  opportunity: Opportunity;
  roleId: string;
  waitlistRole?: WaitlistRoleStatus;
  canParticipate: boolean;
  onChanged: () => void;
  onSignIn: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [availConfirmed, setAvailConfirmed] = useState(true);

  if (!waitlistRole) return null;
  const open = Math.max(0, waitlistRole.slots - waitlistRole.confirmed - waitlistRole.held_offers);
  const mine = waitlistRole.my_entry;
  if (open > 0 && !mine && !o.is_organizer && waitlistRole.waiting_count === 0) return null;

  async function act(payload: object) {
    setBusy(true);
    setError('');
    try {
      await api(`/projects/${o.id}/waitlist`, payload);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="lh-waitlist-box">
      <div className="lh-partner-meta">
        <span className="rg-tag">
          <ListOrdered size={12} /> {waitlistRole.waiting_count} queued
        </span>
        {waitlistRole.held_offers > 0 && (
          <span className="rg-tag accent">{waitlistRole.held_offers} open offer held</span>
        )}
        {waitlistRole.handoff === 'shift_rescue_active' && (
          <span className="rg-tag">Handled via Shift Rescue</span>
        )}
        {waitlistRole.handoff === 'manual_credential_review' && (
          <span className="rg-tag">Requires manual credential check</span>
        )}
      </div>
      <p className="lh-waitlist-rule">{waitlistRole.rule}</p>
      {error && <p className="rg-error" role="alert">{error}</p>}

      {mine?.status === 'offered' ? (
        <div className="lh-actions">
          {o.starts_at && (
            <label className="rg-checkbox" style={{margin: 0}}>
              <input
                type="checkbox"
                checked={availConfirmed}
                onChange={e => setAvailConfirmed(e.target.checked)}
              />
              I can attend the scheduled time
            </label>
          )}
          <button
            type="button"
            className="rg-button rg-primary"
            disabled={busy || (Boolean(o.starts_at) && !availConfirmed)}
            onClick={() =>
              void act({
                action: 'accept_offer',
                role_id: roleId,
                offer_id: mine.id,
                availability_confirmed: availConfirmed,
              })
            }>
            <Check size={14} /> Accept open place
          </button>
          <button
            type="button"
            className="rg-button"
            disabled={busy}
            onClick={() => void act({action: 'decline_offer', role_id: roleId, offer_id: mine.id})}>
            <X size={14} /> Decline offer
          </button>
        </div>
      ) : mine?.status === 'waiting' ? (
        <div className="lh-actions">
          <span className="rg-tag accent">
            <Clock size={12} /> Your waitlist position: #{mine.position}
          </span>
          <button
            type="button"
            className="rg-text-button"
            disabled={busy}
            onClick={() => void act({action: 'leave', role_id: roleId})}>
            Leave waitlist
          </button>
        </div>
      ) : !o.is_organizer && open === 0 && !o.closed ? (
        <button
          type="button"
          className="rg-button"
          disabled={busy}
          onClick={() => {
            if (!canParticipate) {
              onSignIn();
              return;
            }
            void act({action: 'join', role_id: roleId});
          }}>
          Join waitlist
        </button>
      ) : null}
    </div>
  );
}

export function SeriesHostPanel({
  opportunity: o,
  onOpenProject,
  onChanged,
}: {
  opportunity: Opportunity;
  onOpenProject: (id: string) => void;
  onChanged: () => void;
}) {
  const seriesId = (o as Opportunity & {series?: {series_id: string}}).series?.series_id;
  const [series, setSeries] = useState<{
    series_id: string;
    frequency: string;
    timezone: string;
    occurrences: {id: string; index: number; title: string; starts_at: string; committed: boolean; closed: boolean}[];
  } | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [goal, setGoal] = useState('');
  const [category, setCategory] = useState<string>(categories[0]);
  const [count, setCount] = useState(4);
  const [frequency, setFrequency] = useState<'weekly' | 'biweekly'>('weekly');
  const [firstStart, setFirstStart] = useState(() => {
    const d = new Date(Date.now() + 3 * 86400000);
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  });
  const [duration, setDuration] = useState(120);
  const [newDuration, setNewDuration] = useState(90);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    if (!seriesId) {
      setSeries(null);
      return;
    }
    let active = true;
    api<typeof series>(`/series/${seriesId}`)
      .then(res => {
        if (active) setSeries(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [seriesId, o.revision]);

  if (!o.is_organizer || o.demo) return null;

  return (
    <section className="rg-panel" aria-label="Recurring shifts and waitlist management">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">RECURRING EVENTS AND WAITLIST</span>
          <h2>
            <Repeat size={20} style={{verticalAlign: 'middle', marginRight: 7}} />
            {series ? 'Recurring shift series' : 'Schedule recurring shifts'}
          </h2>
          <p>
            Create explicit weekly or biweekly occurrences preserving your IANA timezone across DST changes, while protecting committed volunteers from silent edits.
          </p>
        </div>
        {!series && (
          <button type="button" className="rg-button" onClick={() => setShowCreate(v => !v)}>
            <CalendarPlus size={14} /> {showCreate ? 'Close creator' : 'Create recurring series'}
          </button>
        )}
      </div>

      {error && <p className="rg-error" role="alert">{error}</p>}
      {notice && <p className="rg-info" role="status">{notice}</p>}

      {series && (
        <>
          <div className="lh-series-grid">
            {series.occurrences.map(occ => (
              <button
                key={occ.id}
                type="button"
                className="lh-series-card"
                onClick={() => onOpenProject(occ.id)}>
                <span className="rg-tag">Occurrence {occ.index + 1}</span>
                <strong>{new Date(occ.starts_at).toLocaleString()}</strong>
                <small>
                  {series.timezone} · {occ.committed ? 'Has accepted commitments (protected)' : 'Uncommitted'}
                </small>
              </button>
            ))}
          </div>
          <div className="lh-partner-actions" style={{marginTop: 14}}>
            <label className="rg-field" style={{margin: 0}}>
              New duration for future uncommitted occurrences (mins)
              <input
                type="number"
                min={15}
                max={1440}
                value={newDuration}
                onChange={e => setNewDuration(Number(e.target.value))}
              />
            </label>
            <button
              type="button"
              className="rg-button"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setError('');
                setNotice('');
                try {
                  const res = await api<{updated_ids: string[]; skipped_committed_ids: string[]}>(
                    `/series/${series.series_id}/edit`,
                    {scope: 'future_uncommitted', duration_minutes: newDuration},
                  );
                  setNotice(
                    `Updated ${res.updated_ids.length} uncommitted occurrences; preserved ${res.skipped_committed_ids.length} committed occurrences.`,
                  );
                  onChanged();
                } catch (e) {
                  setError((e as Error).message);
                } finally {
                  setBusy(false);
                }
              }}>
              Update future uncommitted shifts
            </button>
          </div>
        </>
      )}

      {showCreate && !series && (
        <form
          onSubmit={async e => {
            e.preventDefault();
            setBusy(true);
            setError('');
            setNotice('');
            try {
              const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || o.timezone;
              const startIso = new Date(firstStart).toISOString();
              const res = await api<{occurrences: {id: string}[]}>('/series', {
                title,
                goal,
                category,
                visibility: 'public',
                timezone: tz,
                first_start: startIso,
                duration_minutes: duration,
                frequency,
                count,
                location: o.location,
                roles: o.roles.length
                  ? o.roles
                  : [{id: 'shift-helper', title: 'Shift volunteer', description: 'Support weekly shift tasks.', slots: 2, minutes: duration, skills: []}],
              });
              setShowCreate(false);
              setNotice(`Created ${res.occurrences.length} explicit shift occurrences.`);
              if (res.occurrences[0]) onOpenProject(res.occurrences[0].id);
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}>
          <label className="rg-field">
            Series title
            <input required minLength={3} maxLength={100} value={title} onChange={e => setTitle(e.target.value)} placeholder="Weekly Pantry Intake Shift" />
          </label>
          <label className="rg-field">
            Purpose (20+ chars)
            <textarea required minLength={20} maxLength={2000} rows={2} value={goal} onChange={e => setGoal(e.target.value)} placeholder="Sort incoming donations and greet neighbors each week." />
          </label>
          <div className="rg-form-grid">
            <label className="rg-field">
              Category
              <select value={category} onChange={e => setCategory(e.target.value)}>
                {categories.map(c => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="rg-field">
              Cadence
              <select value={frequency} onChange={e => setFrequency(e.target.value as 'weekly' | 'biweekly')}>
                <option value="weekly">Weekly</option>
                <option value="biweekly">Every 2 weeks</option>
              </select>
            </label>
            <label className="rg-field">
              First shift start
              <input type="datetime-local" required value={firstStart} onChange={e => setFirstStart(e.target.value)} />
            </label>
            <label className="rg-field">
              Occurrences (2–12)
              <input type="number" min={2} max={12} required value={count} onChange={e => setCount(Number(e.target.value))} />
            </label>
            <label className="rg-field">
              Duration (minutes)
              <input type="number" min={15} max={1440} required value={duration} onChange={e => setDuration(Number(e.target.value))} />
            </label>
          </div>
          <button type="submit" className="rg-button rg-primary" disabled={busy}>
            Create {count} shift occurrences
          </button>
        </form>
      )}
    </section>
  );
}
