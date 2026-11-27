import React, {useCallback, useEffect, useRef, useState} from 'react';
import {CheckCircle2, Clock3, KeyRound, ShieldCheck, UserPlus, X} from 'lucide-react';
import {api, uuid} from './api';
import './service.css';

type StationData = {
  project_id: string;
  title: string;
  starts_at: string | null;
  timezone: string;
  roles: {id: string; title: string; slots: number; remaining: number}[];
};

type StationConfirmation = {
  title: string;
  detail: string;
  tone: 'confirmed' | 'waitlisted';
};

export default function ArrivalStation({
  projectId,
  onClose,
  onChanged,
}: {
  projectId: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [station, setStation] = useState<StationData | null>(null);
  const [tab, setTab] = useState<'code' | 'walkin'>('code');
  const [privateCode, setPrivateCode] = useState('');
  const [roleId, setRoleId] = useState('');
  const [walkinName, setWalkinName] = useState('');
  const [walkinContact, setWalkinContact] = useState('');
  const [joinWaitlist, setJoinWaitlist] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState<StationConfirmation | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const clearTimerRef = useRef<number | null>(null);

  const loadStation = useCallback(async () => {
    const res = await api<StationData>(`/projects/${projectId}/arrival-station/start`, {});
    setStation(res);
    setRoleId(prev => {
      if (prev && res.roles.some(r => r.id === prev)) return prev;
      return res.roles.find(r => r.remaining > 0)?.id || res.roles[0]?.id || '';
    });
  }, [projectId]);

  useEffect(() => {
    loadStation().catch(e => setError((e as Error).message));
  }, [loadStation]);

  const clearDisplayForNextPerson = useCallback(() => {
    if (clearTimerRef.current) {
      window.clearInterval(clearTimerRef.current);
      clearTimerRef.current = null;
    }
    setPrivateCode('');
    setWalkinName('');
    setWalkinContact('');
    setDone(null);
    setError('');
    setSecondsLeft(0);
    setTab('code');
  }, []);

  function startAutoClear(confirmation: StationConfirmation) {
    setPrivateCode('');
    setWalkinName('');
    setWalkinContact('');
    setDone(confirmation);
    setSecondsLeft(8);
    if (clearTimerRef.current) window.clearInterval(clearTimerRef.current);
    clearTimerRef.current = window.setInterval(() => {
      setSecondsLeft(prev => {
        if (prev <= 1) {
          clearDisplayForNextPerson();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  }

  useEffect(() => () => {
    if (clearTimerRef.current) window.clearInterval(clearTimerRef.current);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        clearDisplayForNextPerson();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [clearDisplayForNextPerson, onClose]);

  const chosenRole = station?.roles.find(r => r.id === roleId);

  return (
    <div className="lh-arrival-overlay" role="dialog" aria-modal="true" aria-label="Shared Arrival Station">
      <div className="rg-panel lh-arrival-station">
        <header className="lh-service-heading">
          <div>
            <span className="rg-kicker">SHARED CHECK-IN DEVICE</span>
            <h2>{station?.title || 'Event check-in kiosk'}</h2>
            <p>Record one person’s arrival at a time. Their details clear from this screen after 8 seconds. The host must approve actual volunteer minutes separately.</p>
          </div>
          <button
            type="button"
            className="rg-button"
            onClick={() => {
              clearDisplayForNextPerson();
              onClose();
            }}>
            <X size={16} /> Close station
          </button>
        </header>

        {error && <p className="rg-error" role="alert">{error}</p>}

        {done ? (
          <div className="lh-arrival-done" role="status">
            <CheckCircle2 size={38} />
            <h3>{done.title}</h3>
            <p>{done.detail}</p>
            <div className="rg-info">
              <Clock3 size={16} /> Screen clears automatically in {secondsLeft}s · Arrival marks presence only; actual minutes still require host verification.
            </div>
            <button type="button" className="rg-button rg-primary" onClick={clearDisplayForNextPerson}>
              Done — clear for next person
            </button>
          </div>
        ) : (
          <>
            <div className="lh-hub-tabs" role="tablist" aria-label="Arrival method">
              <button
                type="button"
                role="tab"
                className="rg-button"
                aria-selected={tab === 'code'}
                aria-pressed={tab === 'code'}
                onClick={() => {setTab('code'); setError('');}}>
                <KeyRound size={15} /> Registered volunteer code
              </button>
              <button
                type="button"
                role="tab"
                className="rg-button"
                aria-selected={tab === 'walkin'}
                aria-pressed={tab === 'walkin'}
                onClick={() => {setTab('walkin'); setError('');}}>
                <UserPlus size={15} /> Walk-in arrival
              </button>
            </div>

            {tab === 'code' ? (
              <form
                className="lh-arrival-form"
                onSubmit={async e => {
                  e.preventDefault();
                  setBusy(true);
                  setError('');
                  try {
                    const res = await api<{ok: boolean; role_title: string; already_checked_in: boolean}>(
                      `/projects/${projectId}/arrival-station/checkin`,
                      {private_code: privateCode.trim()},
                    );
                    onChanged();
                    startAutoClear({
                      tone: 'confirmed',
                      title: res.already_checked_in ? 'Already checked in' : 'Checked in for ' + res.role_title,
                      detail: 'Welcome! Your arrival is recorded for this shift.',
                    });
                  } catch (err) {
                    setError((err as Error).message);
                  } finally {
                    setBusy(false);
                  }
                }}>
                <label className="rg-field">
                  Enter your personal check-in code
                  <input
                    autoComplete="off"
                    required
                    minLength={4}
                    maxLength={24}
                    value={privateCode}
                    onChange={e => setPrivateCode(e.target.value)}
                    placeholder="e.g. V-8F3K"
                  />
                </label>
                <button type="submit" className="rg-button rg-primary" disabled={busy || privateCode.trim().length < 4}>
                  Check in now
                </button>
              </form>
            ) : (
              <form
                className="lh-arrival-form"
                onSubmit={async e => {
                  e.preventDefault();
                  if (!roleId) return;
                  setBusy(true);
                  setError('');
                  try {
                    const res = await api<{ok: boolean; mode: 'confirmed' | 'waitlisted'; role_title: string}>(
                      `/projects/${projectId}/arrival-station/walkin`,
                      {
                        role_id: roleId,
                        name: walkinName.trim(),
                        contact_note: walkinContact.trim(),
                        join_waitlist_if_full: joinWaitlist,
                        request_key: uuid(),
                      },
                    );
                    await loadStation();
                    onChanged();
                    startAutoClear({
                      tone: res.mode,
                      title: res.mode === 'confirmed' ? `Spot reserved · ${res.role_title}` : `Added to waitlist · ${res.role_title}`,
                      detail: res.mode === 'confirmed'
                        ? 'Thank you for helping today! No details remain on this shared screen.'
                        : 'All places just filled. The waitlist queue will hold your spot in order.',
                    });
                  } catch (err) {
                    setError((err as Error).message);
                    await loadStation().catch(() => {});
                  } finally {
                    setBusy(false);
                  }
                }}>
                <label className="rg-field">
                  Role
                  <select value={roleId} onChange={e => setRoleId(e.target.value)} required>
                    {station?.roles.map(r => (
                      <option key={r.id} value={r.id}>
                        {r.title} ({r.remaining > 0 ? `${r.remaining} open` : 'Full — waitlist'})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="rg-field">
                  Your name
                  <input
                    autoComplete="off"
                    required
                    minLength={2}
                    maxLength={80}
                    value={walkinName}
                    onChange={e => setWalkinName(e.target.value)}
                    placeholder="Full name"
                  />
                </label>
                <label className="rg-field">
                  Optional contact note for today’s coordinator
                  <input
                    autoComplete="off"
                    maxLength={160}
                    value={walkinContact}
                    onChange={e => setWalkinContact(e.target.value)}
                    placeholder="Only seen in the private host log"
                  />
                </label>
                <label className="rg-checkbox">
                  <input type="checkbox" checked={joinWaitlist} onChange={e => setJoinWaitlist(e.target.checked)} />
                  Join waitlist automatically if the final spot is taken before submission
                </label>
                <button type="submit" className="rg-button rg-primary" disabled={busy || !roleId || (chosenRole?.remaining === 0 && !joinWaitlist)}>
                  {chosenRole?.remaining === 0 ? 'Join walk-in waitlist' : 'Complete walk-in check-in'}
                </button>
              </form>
            )}
          </>
        )}
      </div>
    </div>
  );
}
