import React, {useEffect, useState} from 'react';
import {AlertTriangle, ArrowRight, CheckCircle2, Copy, Layers, Package, RefreshCw, ShieldCheck} from 'lucide-react';
import {api,isDemoPage} from './api';
import './service.css';

export type PublishedResultCard = {
  id: string;
  project_id: string;
  title: string;
  headline: string;
  category: string;
  locality: string;
  organization_name: string;
  published_at: string;
  outcome_decision: string;
  outcome_explanation: string;
  original_need: {priority_id: string | null; title: string; description: string} | null;
  offered_vs_received: {id: string; title: string; unit: string; kind: string; requested: number; offered: number; received: number; shortfall: number}[];
  checked_outputs: {verified_minutes: number; attended_count: number; received_units: number; kits_completed: number; kits_target: number; deliveries_confirmed: number};
  limiting_component: string;
  remaining_need: string[];
  partner_comment: string;
  partner_verified: string[];
  preparation_steps: {title: string; blocks_kits: boolean}[];
  allow_rerun: boolean;
  needs_review: boolean;
  review_flag_reason: string;
};

export function ResultCardView({
  card,
  canRerun = true,
  canShare = true,
  onCreatedDraft,
  onOpenProject,
}: {
  card: PublishedResultCard;
  canRerun?: boolean;
  canShare?: boolean;
  onCreatedDraft: (newProjectId: string) => void;
  onOpenProject?: (projectId: string) => void;
}) {
  const [showRerun, setShowRerun] = useState(false);
  const [title, setTitle] = useState(`Run again: ${card.title}`.slice(0, 100));
  const [targetKits, setTargetKits] = useState(String(card.checked_outputs.kits_target ? Math.max(card.checked_outputs.kits_target * 2, 10) : 10));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [shareNote,setShareNote] = useState('');
  const storyPath='/?story='+encodeURIComponent(card.project_id);

  return (
    <article className="rg-panel lh-result-card">
      <div className="lh-service-heading">
        <div>
          <span className="rg-kicker">HOST-REVIEWED COMMUNITY RECORD · {card.organization_name}</span>
          <h3>{card.headline}</h3>
          <small>{card.title} · {card.locality} · {new Date(card.published_at).toLocaleDateString()}</small>
        </div>
        <span className={`lh-state ${card.needs_review ? 'disputed' : 'verified'}`}>
          {card.needs_review ? 'Needs review' : card.outcome_decision === 'met' ? 'Target met' : 'Partly achieved'}
        </span>
      </div>

      {card.needs_review && (
        <div className="lh-result-flag" role="alert">
          <AlertTriangle size={16} />
          <span>{card.review_flag_reason || 'Verified records changed after publishing. Host review requested.'}</span>
        </div>
      )}

      {card.original_need && (
        <div className="lh-result-need">
          <strong>Original community need · {card.original_need.title}</strong>
          <p>{card.original_need.description}</p>
        </div>
      )}

      <div className="lh-three-col-proof">
        <div>
          <span className="rg-kicker">1. OFFERED ITEMS</span>
          <strong>{card.offered_vs_received.reduce((n, i) => n + i.offered, 0)} pledged</strong>
          <small>Offers from volunteers and donors awaiting fulfillment</small>
        </div>
        <div>
          <span className="rg-kicker">2. ACTUAL RECEIPTS</span>
          <strong>{card.checked_outputs.received_units} received</strong>
          <small>Host-checked goods delivered on site</small>
        </div>
        <div>
          <span className="rg-kicker">3. CHECKED OUTPUTS</span>
          <strong>
            {card.checked_outputs.kits_target > 0
              ? `${card.checked_outputs.kits_completed} / ${card.checked_outputs.kits_target} kits`
              : `${Math.round((card.checked_outputs.verified_minutes / 60) * 10) / 10}h verified`}
          </strong>
          <small>{card.checked_outputs.attended_count} attended · {Math.round(card.checked_outputs.verified_minutes)}m verified</small>
        </div>
      </div>

      {card.offered_vs_received.length > 0 && (
        <div className="lh-result-lines">
          {card.offered_vs_received.map(row => (
            <div key={row.id} className="lh-result-line-row">
              <span>{row.title}</span>
              <span>{row.offered} offered · <strong>{row.received}</strong> / {row.requested} {row.unit} received</span>
            </div>
          ))}
        </div>
      )}

      {card.limiting_component && (
        <div className="lh-result-bottleneck">
          <Package size={16} />
          <span><strong>Limiting ingredient:</strong> {card.limiting_component}</span>
        </div>
      )}

      {card.partner_comment && (
        <blockquote className="lh-partner-quote">
          <ShieldCheck size={15} />
          <span><strong>Partner feedback:</strong> {card.partner_comment}</span>
        </blockquote>
      )}

      {card.outcome_explanation && <p className="rg-body-copy">{card.outcome_explanation}</p>}

      {error && <p className="rg-error" role="alert">{error}</p>}

      <div className="lh-actions">
        {canShare && !isDemoPage() && !card.needs_review && <>
          <a className="rg-button" href={storyPath}>Read impact story <ArrowRight size={14}/></a>
          <button className="rg-button" type="button" onClick={async()=>{
            try{
              await navigator.clipboard.writeText(new URL(storyPath,window.location.origin).href);
              setShareNote('Public story link copied.');
            }catch{setShareNote('Open the story and copy the address from your browser.')}
          }}><Copy size={14}/>Copy story link</button>
        </>}
        {onOpenProject && (
          <button type="button" className="rg-button" onClick={() => onOpenProject(card.project_id)}>
            View original effort <ArrowRight size={14} />
          </button>
        )}
        {canRerun && card.allow_rerun && (
          <button type="button" className="rg-button rg-primary" onClick={() => setShowRerun(v => !v)}>
            <Copy size={14} /> Run this again
          </button>
        )}
      </div>
      {shareNote&&<p role="status">{shareNote}</p>}

      {showRerun && (
        <form
          className="lh-rerun-form"
          onSubmit={async e => {
            e.preventDefault();
            setBusy(true);
            setError('');
            try {
              const payload: {title?: string; target_kits?: number} = {title: title.trim()};
              if (card.checked_outputs.kits_target > 0 && Number(targetKits) > 0) {
                payload.target_kits = Number(targetKits);
              }
              const res = await api<{id: string}>(`/projects/${card.project_id}/run-again`, payload);
              setShowRerun(false);
              onCreatedDraft(res.id);
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}>
          <p className="rg-hint">Creates a fresh <strong>Private</strong> draft with zero volunteers, zero stock, and zero earned hours. Review details and confirm fresh commitments before publishing.</p>
          <div className="rg-form-grid">
            <label className="rg-field">
              New draft title
              <input required minLength={3} maxLength={100} value={title} onChange={e => setTitle(e.target.value)} />
            </label>
            {card.checked_outputs.kits_target > 0 && (
              <label className="rg-field">
                New kit target (scales parts proportionally)
                <input type="number" min={1} max={500} required value={targetKits} onChange={e => setTargetKits(e.target.value)} />
              </label>
            )}
          </div>
          <div className="lh-actions">
            <button type="submit" className="rg-button rg-primary" disabled={busy}>
              {busy ? 'Creating draft…' : 'Create private draft'}
            </button>
            <button type="button" className="rg-button" onClick={() => setShowRerun(false)}>Cancel</button>
          </div>
        </form>
      )}
    </article>
  );
}

type ImpactStory=Pick<PublishedResultCard,'project_id'|'title'|'headline'|'locality'|'published_at'|'outcome_decision'|'outcome_explanation'|'checked_outputs'>;
export function PublicImpactStory({id,onBrowse,onOpen}:{id:string;onBrowse:()=>void;onOpen:(id:string)=>void}){
 const [story,setStory]=useState<ImpactStory|null>(null),[message,setMessage]=useState(''),[attempt,retry]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();
  setStory(null);setMessage('');
  api<ImpactStory>('/impact-stories/'+encodeURIComponent(id),undefined,controller.signal)
   .then(data=>{if(!controller.signal.aborted)setStory(data)})
   .catch(error=>{if(!controller.signal.aborted)setMessage(error.message)});
  return()=>controller.abort();
 },[id,attempt]);
 return <article className="rg-panel lh-result-card" aria-label="Public impact story">
  <span className="rg-tag">Host-reviewed community result</span>
  {story?<><h1>{story.headline}</h1><p>{story.title}{story.locality?' · '+story.locality:''}</p>
   <p>{story.outcome_decision==='met'?'Target met':'Partly achieved'} · {new Date(story.published_at).toLocaleDateString()}</p>
   {story.outcome_explanation&&<p>{story.outcome_explanation}</p>}
   <dl className="lh-three-col-proof">
    <div><dt>Verified volunteer minutes</dt><dd>{story.checked_outputs.verified_minutes}</dd></div>
    <div><dt>Supply units received</dt><dd>{story.checked_outputs.received_units}</dd></div>
    {story.checked_outputs.kits_target>0&&<div><dt>Checked kits</dt><dd>{story.checked_outputs.kits_completed} of {story.checked_outputs.kits_target}</dd></div>}
   </dl>
   <button className="rg-button" onClick={()=>onOpen(story.project_id)}>View the original opportunity <ArrowRight size={14}/></button>
  </>:message?<div role="alert"><p>{message}</p><button className="rg-button" onClick={()=>retry(n=>n+1)}>Try again</button></div>:<p role="status">Opening the impact story.</p>}
  <button className="rg-button rg-primary" onClick={onBrowse}>Find a way to help <ArrowRight size={14}/></button>
 </article>;
}

export function NeighborhoodResults({
  locality,
  canRerun,
  canShare,
  onSignIn,
  onCreatedDraft,
  onOpenProject,
}: {
  locality: string;
  canRerun: boolean;
  canShare: boolean;
  onSignIn: () => void;
  onCreatedDraft: (newProjectId: string) => void;
  onOpenProject: (projectId: string) => void;
}) {
  const [items, setItems] = useState<PublishedResultCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filterLocal, setFilterLocal] = useState(false);

  async function load() {
    setLoading(true);
    try {
      const qs = filterLocal && locality ? `?locality=${encodeURIComponent(locality)}` : '';
      const res = await api<{items: PublishedResultCard[]}>(`/result-cards${qs}`);
      setItems(res.items);
      setError('');
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load().catch(() => {});
  }, [filterLocal, locality]);

  return (
    <section className="lh-results-feed" aria-label="Neighborhood result cards">
      <div className="rg-page-heading">
        <div>
          <span className="rg-kicker">COMPLETED COMMUNITY PROJECTS</span>
          <h1>Neighborhood results</h1>
          <p>See what each project needed, what the host confirmed was received or completed, and which supplies limited the result. Use Run this again to start your own draft.</p>
        </div>
        <div className="lh-actions">
          {locality && (
            <button type="button" className="rg-button" aria-pressed={filterLocal} onClick={() => setFilterLocal(v => !v)}>
              <Layers size={14} /> {filterLocal ? `Showing ${locality}` : `Filter: ${locality}`}
            </button>
          )}
          <button type="button" className="rg-button" onClick={() => void load()}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {error && <p className="rg-error" role="alert">{error}</p>}
      {loading ? (
        <p role="status">Opening verified community results…</p>
      ) : items.length === 0 ? (
        <div className="rg-empty">
          <CheckCircle2 size={28} />
          <h3>No published result cards yet</h3>
          <p>After a community goal or event records a host outcome review, its organizer can publish a reusable result card here.</p>
        </div>
      ) : (
        <div className="lh-result-grid">
          {items.map(card => (
            <ResultCardView
              key={card.id}
              card={card}
              canRerun={canRerun}
              canShare={canShare}
              onOpenProject={onOpenProject}
              onCreatedDraft={id => {
                if (!canRerun) {
                  onSignIn();
                  return;
                }
                onCreatedDraft(id);
              }}
            />
          ))}
        </div>
      )}
    </section>
  );
}
