import React, {useEffect, useState} from 'react';
import {Check, Handshake, ShieldCheck, Unlink, X} from 'lucide-react';
import {api, uuid} from './api';
import type {Opportunity} from './community-api';
import './partner-coordination.css';

export type PartnerDependency = {
  id: string;
  parent_project_id: string;
  partner_project_id: string | null;
  partner_org_name: string;
  partner_title: string;
  agreed_scope: string;
  agreed_quantity: number | null;
  status: string;
  blocks_kits: boolean;
  verified_count: number;
  needed_count: number;
  available: boolean;
  stale: boolean;
  revoked: boolean;
  revoked_reason?: string;
  confirmed_at: string;
  reference_hash: string;
};

type IncomingInvitation = {
  id: string;
  parent_project_id: string;
  parent_title: string;
  parent_org_name: string;
  partner_project_id: string;
  agreed_scope: string;
  agreed_quantity: number | null;
  blocks_kits: boolean;
  status: string;
  invited_at: string;
};

type PartnerResponse = {
  project_id: string;
  revision: number;
  is_organizer: boolean;
  dependencies: PartnerDependency[];
  incoming_invitations: IncomingInvitation[];
  eligible_targets: {id: string; title: string; org_name: string; kind: string}[];
};

export function PartnerSummary({
  opportunity: o,
  onOpen,
}: {
  opportunity: Opportunity;
  onOpen: (tab: string, target?: string) => void;
}) {
  const [data, setData] = useState<PartnerResponse | null>(null);
  useEffect(() => {
    let active = true;
    api<PartnerResponse>(`/projects/${o.id}/partners`)
      .then(res => {
        if (active) setData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [o.id, o.revision]);

  const visible = data?.dependencies.filter(d => d.status === 'active' || d.revoked) || [];
  if (!visible.length) return null;

  return (
    <section className="rg-panel" aria-label="Partner organization contributions">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">PARTNER ORGANIZATIONS</span>
          <h2>
            <Handshake size={20} style={{verticalAlign: 'middle', marginRight: 7}} />
            Shared partner commitments
          </h2>
          <p>
            Each partner organization manages its own volunteers, credentials, and receipts privately. Only verified status references are shared here.
          </p>
        </div>
        <span className="rg-tag">{visible.length} partner {visible.length === 1 ? 'link' : 'links'}</span>
      </div>
      <div className="lh-partner-grid">
        {visible.map(dep => (
          <article
            key={dep.id}
            className={`lh-partner-card ${dep.revoked ? 'revoked' : dep.stale ? 'stale' : ''}`}>
            <div className="lh-partner-head">
              <div>
                <span className="rg-tag">{dep.partner_org_name}</span>
                <h3 style={{marginTop: 6}}>{dep.partner_title}</h3>
              </div>
              <span className={`rg-tag ${dep.status === 'active' && dep.available ? 'accent' : ''}`}>
                {dep.revoked ? 'Revoked' : dep.stale ? 'Needs partner confirmation' : `${dep.verified_count} / ${dep.needed_count} verified`}
              </span>
            </div>
            <p className="rg-body-copy" style={{margin: 0}}>{dep.agreed_scope}</p>
            <div className="lh-partner-meta">
              <span><ShieldCheck size={12} style={{verticalAlign: 'middle'}} /> Counted once on partner campaign</span>
              <span className="lh-partner-ref">Ref {dep.reference_hash.slice(0, 12)}</span>
              {dep.partner_project_id && (
                <button
                  type="button"
                  className="rg-text-button"
                  onClick={() => onOpen('opportunity', dep.partner_project_id!)}>
                  Open partner listing
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export function PartnerHostPanel({
  opportunity: o,
  onChanged,
}: {
  opportunity: Opportunity;
  onChanged: () => void;
}) {
  const [data, setData] = useState<PartnerResponse | null>(null);
  const [targetId, setTargetId] = useState('');
  const [scope, setScope] = useState('');
  const [qty, setQty] = useState('');
  const [blocksKits, setBlocksKits] = useState(false);
  const [revokeReason, setRevokeReason] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reloadSeq, setReloadSeq] = useState(0);

  useEffect(() => {
    if (!o.is_organizer) return;
    let active = true;
    api<PartnerResponse>(`/projects/${o.id}/partners`)
      .then(res => {
        if (active) setData(res);
      })
      .catch(e => {
        if (active) setError((e as Error).message);
      });
    return () => {
      active = false;
    };
  }, [o.id, o.revision, o.is_organizer, reloadSeq]);

  if (!o.is_organizer || !data) return null;

  async function runAction(payload: object, msg: string) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api(`/projects/${o.id}/partners`, {...payload, request_key: uuid()});
      setNotice(msg);
      setReloadSeq(v => v + 1);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rg-panel" aria-label="Partner organization coordination">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">COORDINATE WITH A PARTNER</span>
          <h2>
            <Handshake size={20} style={{verticalAlign: 'middle', marginRight: 7}} />
            Partner organizations
          </h2>
          <p>
            Invite another verified organization’s public campaign to contribute with reciprocal host consent, keeping private rosters and notes separate.
          </p>
        </div>
      </div>

      {error && <p className="rg-error" role="alert">{error}</p>}
      {notice && <p className="rg-info" role="status">{notice}</p>}

      {data.incoming_invitations.length > 0 && (
        <div className="lh-partner-grid">
          <h3>Invitations from partner organizations</h3>
          {data.incoming_invitations.map(inv => (
            <article key={inv.id} className="lh-partner-card">
              <div className="lh-partner-head">
                <div>
                  <span className="rg-tag">{inv.parent_org_name}</span>
                  <h4 style={{marginTop: 6}}>{inv.parent_title}</h4>
                </div>
                <span className="rg-tag">{inv.status}</span>
              </div>
              <p className="rg-body-copy" style={{margin: 0}}>{inv.agreed_scope}</p>
              {inv.status === 'invited' && (
                <div className="lh-partner-actions">
                  <button
                    type="button"
                    className="rg-button rg-primary"
                    disabled={busy}
                    onClick={() =>
                      void runAction(
                        {action: 'accept', link_id: inv.id, parent_project_id: inv.parent_project_id},
                        'Partner link accepted. Only aggregate progress references will be shared.',
                      )
                    }>
                    <Check size={14} /> Accept partnership
                  </button>
                  <button
                    type="button"
                    className="rg-button"
                    disabled={busy}
                    onClick={() =>
                      void runAction(
                        {action: 'decline', link_id: inv.id, parent_project_id: inv.parent_project_id},
                        'Partner invitation declined.',
                      )
                    }>
                    <X size={14} /> Decline
                  </button>
                </div>
              )}
              {inv.status === 'active' && (
                <div className="lh-partner-actions">
                  <input
                    aria-label={`Reason to end partnership with ${inv.parent_title}`}
                    placeholder="Reason to end partnership (5+ chars)"
                    value={revokeReason[inv.id] || ''}
                    onChange={e => setRevokeReason(prev => ({...prev, [inv.id]: e.target.value}))}
                  />
                  <button
                    type="button"
                    className="rg-button"
                    disabled={busy || (revokeReason[inv.id] || '').trim().length < 5}
                    onClick={() =>
                      void runAction(
                        {
                          action: 'revoke',
                          link_id: inv.id,
                          parent_project_id: inv.parent_project_id,
                          reason: revokeReason[inv.id] || '',
                        },
                        'Partner link ended; existing commitments preserved.',
                      )
                    }>
                    <Unlink size={14} /> Revoke link
                  </button>
                </div>
              )}
            </article>
          ))}
        </div>
      )}

      {data.dependencies.length > 0 && (
        <div className="lh-partner-grid">
          <h3>Requests sent to partner organizations</h3>
          {data.dependencies.map(dep => (
            <article key={dep.id} className={`lh-partner-card ${dep.revoked ? 'revoked' : ''}`}>
              <div className="lh-partner-head">
                <div>
                  <span className="rg-tag">{dep.partner_org_name}</span>
                  <h4 style={{marginTop: 6}}>{dep.partner_title}</h4>
                </div>
                <span className="rg-tag">{dep.status}</span>
              </div>
              <p className="rg-body-copy" style={{margin: 0}}>{dep.agreed_scope}</p>
              <div className="lh-partner-meta">
                <span>{dep.verified_count} / {dep.needed_count} verified</span>
                {dep.revoked_reason && <span>Ended: {dep.revoked_reason}</span>}
              </div>
              {['invited', 'active'].includes(dep.status) && (
                <div className="lh-partner-actions">
                  <input
                    aria-label={`Reason to end ${dep.partner_title}`}
                    placeholder="Reason to end partnership (5+ chars)"
                    value={revokeReason[dep.id] || ''}
                    onChange={e => setRevokeReason(prev => ({...prev, [dep.id]: e.target.value}))}
                  />
                  <button
                    type="button"
                    className="rg-button"
                    disabled={busy || (revokeReason[dep.id] || '').trim().length < 5}
                    onClick={() =>
                      void runAction(
                        {action: 'revoke', link_id: dep.id, reason: revokeReason[dep.id] || ''},
                        'Partner link ended while keeping history intact.',
                      )
                    }>
                    <Unlink size={14} /> Revoke link
                  </button>
                </div>
              )}
            </article>
          ))}
        </div>
      )}

      {!o.demo && (
        <form
          onSubmit={e => {
            e.preventDefault();
            if (!targetId || busy) return;
            void runAction(
              {
                action: 'invite',
                partner_project_id: targetId,
                agreed_scope: scope,
                agreed_quantity: qty.trim() ? Number(qty) : null,
                blocks_kits: blocksKits,
              },
              'Partner coordination invitation sent to the other organization’s host.',
            ).then(() => {
              setTargetId('');
              setScope('');
              setQty('');
              setBlocksKits(false);
            });
          }}>
          <h3>Invite a partner organization’s campaign</h3>
          <label className="rg-field">
            Partner campaign
            <select value={targetId} onChange={e => setTargetId(e.target.value)} required>
              <option value="">Choose a verified partner campaign</option>
              {data.eligible_targets.map(t => (
                <option key={t.id} value={t.id}>
                  {t.org_name} — {t.title} ({t.kind})
                </option>
              ))}
            </select>
          </label>
          <label className="rg-field">
            Agreed contribution scope (10–300 chars)
            <input
              minLength={10}
              maxLength={300}
              required
              value={scope}
              onChange={e => setScope(e.target.value)}
              placeholder="e.g. Print 40 bilingual welcome guides for Friday packing"
            />
          </label>
          <div className="rg-form-grid">
            <label className="rg-field">
              Agreed target count (optional)
              <input
                type="number"
                min={1}
                max={10000}
                value={qty}
                onChange={e => setQty(e.target.value)}
                placeholder="Defaults to partner campaign total"
              />
            </label>
            <label className="rg-checkbox" style={{alignSelf: 'end'}}>
              <input
                type="checkbox"
                checked={blocksKits}
                onChange={e => setBlocksKits(e.target.checked)}
              />
              Require verified partner delivery before kit assembly
            </label>
          </div>
          <button
            type="submit"
            className="rg-button rg-primary"
            disabled={busy || !targetId || scope.trim().length < 10 || o.closed}>
            <Handshake size={15} /> Send partner invitation
          </button>
        </form>
      )}
    </section>
  );
}
