import React,{lazy,Suspense} from 'react';
import {ArrowRight,BookOpen,RefreshCw,CheckCircle2,Clock3,Flag,Layers3,Package,ShieldCheck,Truck,Users,Wrench} from 'lucide-react';
import type {Opportunity} from './community-api';
import './service.css';
import OutcomeReview from './OutcomeReview.web';
import PilotFeedback from './PilotFeedback.web';
import {PartnerSummary} from './PartnerCoordination.web';
import {PreparationJourney,ResourceImpact} from './CampaignJourney.web';
import {useCampaignReadiness,type ReadinessHookState} from './CampaignBrief.web';

const RecoveryView=lazy(()=>import('./RecoveryView.web'));
const icons:Record<string,typeof Users>={role:Users,goods:Package,equipment:Wrench,transport:Truck,kits:Layers3,task:Flag,preparation:BookOpen};

export default function MissionControl({
 opportunity:o,
 onOpen,
 onChanged,
 readinessState,
 jumpTarget,
 onAction,
 onReceipt,
 feedbackEnabled=true,
 practice=false,
}:{
 opportunity:Opportunity;
 onOpen:(tab:string,target?:string)=>void;
 onChanged:()=>void;
 readinessState?:ReadinessHookState;
 jumpTarget?:string;
 onAction?:(action:string,data:unknown,message:string)=>Promise<void>|void;
 onReceipt?:()=>void;
 feedbackEnabled?:boolean;
 practice?:boolean;
}){
 const internal=useCampaignReadiness(readinessState?null:o,onChanged);
 const {data,error,refreshing,revisionTick,refresh,clearErrorAndRefresh}=readinessState||internal;
 const current=data?{...o,revision:data.revision,closed:data.closed,kits:data.kits}:o;
 const showRecovery=Boolean(data?.is_organizer&&onAction&&!o.demo&&!o.microtask&&o.kind!=='help'&&(
  data?.requirements.some(r=>r.kind==='role'&&r.status!=='complete')||
  Boolean(o.host?.recruitment)||
  Boolean(o.host?.role_signups?.some(s=>s.status==='withdrawn'))
 ));

 return <section data-tour-id="mission-control" className="lh-mission-control">{error&&<p role="alert" className="lh-service-error">{error}<button className="rg-button" onClick={clearErrorAndRefresh}>Try again</button></p>}{!data?(!error&&<p role="status">Checking what your community needs…</p>):<><header className={'lh-mission-banner '+(data.blocker_count||data.stale?'needs-attention':'')}><div><span className="rg-kicker">MISSION CONTROL</span><h2>{!data.requirements.length?'Give your goal a plan.':data.status==='complete'?'A community effort, brought to life.':data.blocker_count?'A little help makes the difference.':'The pieces are coming together.'}</h2><p>Check confirmed volunteers, received supplies, completed work, and what still needs attention.</p><button className="rg-button lh-readiness-refresh" disabled={refreshing} onClick={refresh}><RefreshCw size={14}/>Refresh readiness</button>{data.deadline&&<small><Clock3 size={14}/>Target {new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short',timeZone:data.timezone}).format(new Date(data.deadline))} · {data.timezone}</small>}</div><div className="lh-blocker-number"><strong>{data.blocker_count}</strong><span>{data.blocker_count===1?'requirement needs help':'requirements need help'}</span></div></header>
 <p className="lh-readiness-status" role="status">{refreshing?'Updating readiness…':`Checked ${new Date(data.checked_at).toLocaleTimeString()}`}{error?' · Last successful result; refresh before changing commitments.':''}</p>
 {(data.stale||data.overdue)&&<p className="lh-service-warning"><Flag size={18}/>{data.stale?'This listing needs its organization to reconfirm that the need is current.':''} {data.overdue?'The target time has passed with work still unverified. Review what actually happened.':''}</p>}
 {!o.demo&&!o.microtask&&o.kind!=='help'&&<PreparationJourney key={o.id} opportunity={current} disabled={!!error} rows={data.preparation} blocksAssembly={data.preparation_blocks_assembly} onOpen={onOpen} onChanged={()=>{refresh();onChanged()}}/>}{!o.demo&&!o.microtask&&o.kind!=='help'&&<PartnerSummary opportunity={current} onOpen={onOpen}/>}{data.kits&&!data.closed&&data.kits.assembled<data.kits.target&&<ResourceImpact key={o.id+':'+data.kits.version} opportunity={current} onOpen={onOpen} version={revisionTick} initialMode={jumpTarget==='lh-contribution-plan'?'plan':undefined} focusPreview={jumpTarget==='lh-what-your-help-unlocks'} stale={!!error} onReceipt={onReceipt} onChanged={()=>{refresh();onChanged()}}/>}
 {showRecovery&&<Suspense fallback={<p role="status">Loading recovery explanation…</p>}><RecoveryView opportunity={current} busy={refreshing} version={revisionTick} onOpen={onOpen} onAction={onAction!}/></Suspense>}
 <div data-tour-id="outcome-review" id="lh-outcome-panel" tabIndex={-1}><OutcomeReview opportunity={current} canShare={!practice} disabled={!!error} canMarkMet={!error&&data.requirements.length>0&&!data.stale&&data.requirements.every(r=>r.status==='complete')} onChanged={()=>{refresh();onChanged()}} onCreatedDraft={id=>onOpen('draft',id)}/></div>{!o.demo&&feedbackEnabled&&<PilotFeedback opportunity={current} enabled={feedbackEnabled}/>}<div className="lh-readiness-bars"><div><span>Confirmed people and approved supplies <strong>{data.coverage_percent}%</strong></span><progress max={100} value={data.coverage_percent}/><small>Confirmed volunteers plus supply offers approved or recorded as received</small></div><div><span>Verified progress <strong>{data.evidence_percent}%</strong></span><progress max={100} value={data.evidence_percent}/><small>Completed tasks and goods recorded as received</small></div></div>
 <div className="lh-mission-columns"><section className="rg-panel"><div className="lh-service-heading"><div><span className="rg-kicker">THE PIECES THAT MATTER</span><h2>What’s needed now</h2></div><span className="rg-tag">{data.requirements.length} requirements</span></div>{data.requirements.length?<div data-tour-id="mission-control-gaps" className="lh-requirements">{data.requirements.map(r=>{const Icon=icons[r.kind]||Flag;return <article key={r.id} className={r.status}><span className="lh-requirement-icon"><Icon size={20}/></span><div><strong>{r.title}</strong><p>{r.detail}</p><div className="lh-requirement-numbers"><span>{r.committed} / {r.needed} covered</span><span>{r.fulfilled} / {r.needed} verified</span>{r.pending>0&&<span>{r.pending} pending</span>}</div></div><button className="rg-icon-button" aria-label={`Open ${r.title}`} onClick={()=>onOpen(r.tab,r.target)}>{r.status==='complete'?<CheckCircle2 size={21}/>:<ArrowRight size={19}/>}</button></article>})}</div>:<div className="lh-service-empty"><Layers3 size={32}/><p>Add volunteer roles, supplies or a task plan to see what it takes to make this happen.</p>{o.is_organizer&&<button className="rg-button rg-primary" onClick={()=>onOpen('host')}>Start your plan <ArrowRight size={15}/></button>}</div>}</section><aside><section data-tour-id="mission-control-next-action" className="rg-panel lh-next-actions"><span className="rg-kicker">ONE GOOD NEXT STEP</span><h2>{data.actions.length?'Keep things moving.':'Everything has its evidence.'}</h2>{data.actions.map((a,i)=><button key={a.id} onClick={()=>onOpen(data.is_organizer&&a.id.startsWith('role:')?'host':a.tab,data.is_organizer&&a.id.startsWith('role:')?'lh-host-recovery':a.target)}><span>{i+1}</span><div><strong>{a.label}</strong><small>{a.title}</small></div><ArrowRight size={16}/></button>)}</section><section data-tour-id="mission-control-proof" className="rg-panel lh-proof-card"><ShieldCheck size={22}/><h2>Completed work and supplies received</h2><dl><dt>Host-verified time</dt><dd>{Math.floor(data.proof.verified_minutes/60)}h {data.proof.verified_minutes%60}m</dd><dt>Donation units received</dt><dd>{data.proof.received_units}</dd><dt>Complete kits checked</dt><dd>{data.proof.kits_completed}</dd><dt>Deliveries received</dt><dd>{data.proof.deliveries_confirmed}</dd></dl><small>These totals update when a host verifies work or records a delivery as received. Pending offers and invitations are shown separately.</small></section></aside></div><p className="rg-hint">{data.explanation}</p></>}</section>;
}
