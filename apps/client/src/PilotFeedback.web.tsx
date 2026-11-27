import React, {useEffect, useState} from 'react';
import {CheckCircle2, MessageSquareHeart} from 'lucide-react';
import {api, ApiError} from './api';
import type {Opportunity} from './community-api';

type Submission = {
  role_perspective: string;
  clarity_rating: number;
  admin_minutes_spent: number | null;
  friction_point: string;
  improvement_suggestion: string;
  consent_to_share_with_organizer: boolean;
  allow_anonymized_summary: boolean;
  updated_at: string;
};

type FeedbackResponse = {
  project_id: string;
  eligible: boolean;
  role_perspective: string;
  own_submission: Submission | null;
  aggregate: {
    response_count: number;
    avg_clarity_rating: number | null;
    avg_admin_minutes: number | null;
    friction_points: string[];
    suggestions: string[];
    anonymized_note: string;
  } | null;
};

export default function PilotFeedback({opportunity: o, enabled = true}: {opportunity: Opportunity; enabled?: boolean}) {
  const [data, setData] = useState<FeedbackResponse | null>(null);
  const [hidden, setHidden] = useState(false);
  const [rating, setRating] = useState(5);
  const [adminMins, setAdminMins] = useState('');
  const [friction, setFriction] = useState('');
  const [suggestion, setSuggestion] = useState('');
  const [consent, setConsent] = useState(false);
  const [allowSummary, setAllowSummary] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [savedNote, setSavedNote] = useState('');
  const canFetch =
    enabled &&
    !o.demo &&
    (o.is_organizer ||
      Boolean(o.role_signups?.some(s => ['confirmed', 'attended'].includes(s.status))) ||
      Boolean(o.supply_pledges?.some(p => ['pledged', 'approved', 'fulfilled'].includes(p.status))));

  useEffect(() => {
    if (!canFetch) {
      setData(null);
      return;
    }
    let active = true;
    setHidden(false);
    setError('');
    setSavedNote('');
    api<FeedbackResponse>(`/projects/${o.id}/pilot-feedback`)
      .then(res => {
        if (!active) return;
        setData(res);
        if (res.own_submission) {
          setRating(res.own_submission.clarity_rating);
          setAdminMins(
            res.own_submission.admin_minutes_spent !== null
              ? String(res.own_submission.admin_minutes_spent)
              : '',
          );
          setFriction(res.own_submission.friction_point || '');
          setSuggestion(res.own_submission.improvement_suggestion || '');
          setConsent(res.own_submission.consent_to_share_with_organizer);
          setAllowSummary(res.own_submission.allow_anonymized_summary);
        }
      })
      .catch(e => {
        if (!active) return;
        if (e instanceof ApiError && [401, 403, 404].includes(e.status)) {
          setHidden(true);
        } else {
          setError((e as Error).message);
        }
      });
    return () => {
      active = false;
    };
  }, [o.id, canFetch]);

  if (!canFetch || hidden || (!data && !error)) return null;

  return (
    <section className="rg-panel" aria-label="Consented pilot feedback">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">OPTIONAL FEEDBACK</span>
          <h2>
            <MessageSquareHeart size={20} style={{verticalAlign: 'middle', marginRight: 7}} />
            Share how this coordination felt
          </h2>
          <p>
            Voluntary pilot observations help improve clarity. No points or hours are awarded for feedback.
          </p>
        </div>
        {data?.own_submission && (
          <span className="rg-tag accent">
            <CheckCircle2 size={12} /> Saved
          </span>
        )}
      </div>

      {error && (
        <p className="rg-error" role="alert">
          {error}
        </p>
      )}
      {savedNote && (
        <p className="rg-info" role="status">
          {savedNote}
        </p>
      )}

      {data?.aggregate && (
        <div className="lh-outcome" style={{marginBottom: 16}}>
          <strong>
            Organizer aggregate ({data.aggregate.response_count}{' '}
            {data.aggregate.response_count === 1 ? 'response' : 'responses'})
          </strong>
          <p>
            {data.aggregate.avg_clarity_rating !== null
              ? `Average workflow clarity: ${data.aggregate.avg_clarity_rating} / 5`
              : 'No consented responses recorded yet.'}
            {data.aggregate.avg_admin_minutes !== null
              ? ` · Avg host admin time: ${data.aggregate.avg_admin_minutes}m`
              : ''}
          </p>
          <small className="rg-hint">{data.aggregate.anonymized_note}</small>
          {data.aggregate.friction_points.length > 0 && (
            <ul>
              {data.aggregate.friction_points.map((item, idx) => (
                <li key={idx}>Friction: {item}</li>
              ))}
            </ul>
          )}
          {data.aggregate.suggestions.length > 0 && (
            <ul>
              {data.aggregate.suggestions.map((item, idx) => (
                <li key={idx}>Suggestion: {item}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {data && (
        <form
          onSubmit={async e => {
            e.preventDefault();
            if (!consent || busy) return;
            setBusy(true);
            setError('');
            setSavedNote('');
            try {
              const res = await api<FeedbackResponse>(`/projects/${o.id}/pilot-feedback`, {
                clarity_rating: rating,
                admin_minutes_spent: adminMins.trim() ? Number(adminMins) : null,
                friction_point: friction,
                improvement_suggestion: suggestion,
                consent_to_share_with_organizer: consent,
                allow_anonymized_summary: allowSummary,
              });
              setData(res);
              setSavedNote('Your optional pilot feedback was saved without adding points.');
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}>
          <div className="rg-form-grid">
            <label className="rg-field">
              How clear was the workflow? (1–5)
              <select value={rating} onChange={e => setRating(Number(e.target.value))}>
                <option value={5}>5 — Very clear without coaching</option>
                <option value={4}>4 — Mostly clear</option>
                <option value={3}>3 — Mixed; needed some guesswork</option>
                <option value={2}>2 — Confusing in places</option>
                <option value={1}>1 — Could not tell what to do next</option>
              </select>
            </label>
            {data.role_perspective === 'organizer' && (
              <label className="rg-field">
                Admin time spent (minutes, optional)
                <input
                  type="number"
                  min={0}
                  max={1440}
                  value={adminMins}
                  onChange={e => setAdminMins(e.target.value)}
                  placeholder="e.g. 25"
                />
              </label>
            )}
          </div>
          <label className="rg-field">
            Anything confusing or repeated? (optional)
            <input
              maxLength={500}
              value={friction}
              onChange={e => setFriction(e.target.value)}
              placeholder="e.g. Finding where to confirm arrival"
            />
          </label>
          <label className="rg-field">
            Suggested fix for next time (optional)
            <input
              maxLength={500}
              value={suggestion}
              onChange={e => setSuggestion(e.target.value)}
              placeholder="e.g. Link Inbox instructions directly from Roles"
            />
          </label>
          <label className="rg-checkbox">
            <input
              type="checkbox"
              checked={consent}
              required
              onChange={e => setConsent(e.target.checked)}
            />
            I consent to share this anonymized observation with the campaign organizer.
          </label>
          <label className="rg-checkbox">
            <input
              type="checkbox"
              checked={allowSummary}
              onChange={e => setAllowSummary(e.target.checked)}
            />
            Allow anonymized friction/suggestion text in aggregate pilot notes (never includes my name).
          </label>
          <button type="submit" className="rg-button rg-primary" disabled={busy || !consent}>
            {busy ? 'Saving…' : data.own_submission ? 'Update feedback' : 'Submit feedback'}
          </button>
        </form>
      )}
    </section>
  );
}
