import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckSquare, ClipboardList, Clock3, Hourglass, Mail, Package } from 'lucide-react';
import { api } from './api';
import './service.css';

type ApplicationsResponse = {
  role_requests: {
    project_id: string;
    title: string;
    starts_at: string | null;
    timezone: string;
    signup_id: string;
    role_id: string;
    role_title: string;
    status: string;
    created_at: string;
  }[];
  confirmed_roles: {
    project_id: string;
    title: string;
    starts_at: string | null;
    timezone: string;
    signup_id: string;
    role_id: string;
    role_title: string;
    status: string;
    checklist: string[];
    private_code?: string;
  }[];
  waitlist_entries: {
    project_id: string;
    title: string;
    starts_at: string | null;
    timezone: string;
    role_id: string;
    role_title: string;
    status: string;
    position: number | null;
    offer_expires_at: string | null;
  }[];
  pending_invitations: {
    invitation_id: string;
    project_id: string;
    title: string;
    role_id: string;
    role_title: string;
    expires_at: string | null;
  }[];
  supply_pledges: {
    project_id: string;
    title: string;
    pledge_id: string;
    supply_id: string;
    supply_title: string;
    quantity: number;
    unit: string;
    status: string;
  }[];
};

export default function MyApplications({
  version,
  onOpen,
  onInbox,
}: {
  version: number;
  onOpen: (projectId: string, tab?: string, target?: string) => void;
  onInbox: () => void;
}) {
  const [data, setData] = useState<ApplicationsResponse | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    api<ApplicationsResponse>('/me/applications', undefined, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setData(res);
          setError('');
        }
      })
      .catch((e) => {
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
  if (!data) return null;

  const totalPending =
    data.role_requests.length +
    data.waitlist_entries.length +
    data.pending_invitations.length +
    data.supply_pledges.length;
  const withChecklistOrCode = data.confirmed_roles.filter((r) => r.checklist.length > 0 || Boolean(r.private_code));
  if (totalPending === 0 && withChecklistOrCode.length === 0) return null;

  return (
    <section className="rg-panel lh-my-applications" aria-label="My pending applications and checklists">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">YOUR REQUESTS AND OFFERS</span>
          <h2>
            <ClipboardList size={19} style={{ verticalAlign: 'middle', marginRight: 7 }} />
            My requests & preparation
          </h2>
          <p>Track pending applications, waitlist spots, supply offers, and confirmed preparation checklists.</p>
        </div>
        <div className="rg-tags">
          {data.role_requests.length > 0 && <Tag>{data.role_requests.length} awaiting confirmation</Tag>}
          {data.waitlist_entries.length > 0 && <Tag>{data.waitlist_entries.length} waitlisted</Tag>}
          {data.pending_invitations.length > 0 && <Tag>{data.pending_invitations.length} invited</Tag>}
          {data.supply_pledges.length > 0 && <Tag>{data.supply_pledges.length} pledges active</Tag>}
        </div>
      </div>

      <div className="lh-organizer-actions">
        {data.pending_invitations.map((inv) => (
          <button
            key={inv.invitation_id}
            type="button"
            className="lh-organizer-action-row"
            onClick={onInbox}>
            <div>
              <strong>
                <Mail size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Invitation: {inv.role_title} · {inv.title}
              </strong>
              <small>
                Review in Inbox to accept or decline
                {inv.expires_at ? ` · expires ${new Date(inv.expires_at).toLocaleString()}` : ''}
              </small>
            </div>
            <ArrowRight size={16} />
          </button>
        ))}

        {data.waitlist_entries.map((w) => (
          <button
            key={`${w.project_id}:${w.role_id}`}
            type="button"
            className="lh-organizer-action-row"
            onClick={() => onOpen(w.project_id, 'roles', `role-${w.role_id}`)}>
            <div>
              <strong>
                <Hourglass size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                {w.status === 'offered' ? 'Waitlist offer held: ' : 'Waitlisted: '}
                {w.role_title} · {w.title}
              </strong>
              <small>
                {w.status === 'offered'
                  ? `Open role tab to accept before ${w.offer_expires_at ? new Date(w.offer_expires_at).toLocaleTimeString() : 'expiry'}`
                  : `Queue position #${w.position ?? 1}`}
              </small>
            </div>
            <ArrowRight size={16} />
          </button>
        ))}

        {data.role_requests.map((r) => (
          <button
            key={r.signup_id}
            type="button"
            className="lh-organizer-action-row"
            onClick={() => onOpen(r.project_id, 'roles', `role-${r.role_id}`)}>
            <div>
              <strong>
                <Clock3 size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Pending approval: {r.role_title} · {r.title}
              </strong>
              <small>Request sent · awaiting organizer confirmation</small>
            </div>
            <ArrowRight size={16} />
          </button>
        ))}

        {data.supply_pledges.map((s) => (
          <button
            key={s.pledge_id}
            type="button"
            className="lh-organizer-action-row"
            onClick={() => onOpen(s.project_id, 'supplies', `supply-${s.supply_id}`)}>
            <div>
              <strong>
                <Package size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Supply pledge: {s.quantity} {s.unit} · {s.supply_title}
              </strong>
              <small>
                {s.title} · {s.status.replaceAll('_', ' ')}
              </small>
            </div>
            <ArrowRight size={16} />
          </button>
        ))}

        {withChecklistOrCode.map((c) => (
          <div key={c.signup_id} className="lh-organizer-action-row lh-checklist-summary">
            <div>
              <strong>
                <CheckSquare size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Confirmed prep · {c.role_title} ({c.title})
              </strong>
              {c.private_code && (
                <small style={{ display: 'block', marginTop: 4 }}>
                  Personal kiosk arrival code: <code className="lh-checkin-code" style={{ fontSize: 12, padding: '1px 6px' }}>{c.private_code}</code>
                </small>
              )}
              {c.checklist.length > 0 && (
                <ul className="lh-role-checklist-list">
                  {c.checklist.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              )}
            </div>
            <button
              type="button"
              className="rg-button"
              onClick={() => onOpen(c.project_id, 'roles', `role-${c.role_id}`)}>
              Open role
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}

function Tag({ children }: { children: React.ReactNode }) {
  return <span className="rg-tag">{children}</span>;
}
