import React,{useCallback,useEffect,useState} from 'react';
import {ArrowRight,BookOpen,CheckCircle2,GitBranch,Layers3,Leaf,Link2,Package,ShieldCheck,SlidersHorizontal} from 'lucide-react';
import {api,uuid} from './api';
import type {Opportunity} from './community-api';
import './campaign-journey.css';
import {CombinedImpact,ContributionPlan} from './ContributionPlanner.web';

export type Preparation={id:string;title:string;source_project_id:string|null;needed:number;committed:number;fulfilled:number;status:string;available:boolean;complete:boolean;blocks_kits:boolean;reason:string;detail:string};
type Manager={revision:number;links:{id:string;blocks_kits:boolean;source:Preparation}[];candidates:{id:string;revision:number;title:string;due_at:string}[];pool_truncated:boolean;can_gate_kits:boolean;history:{link_id:string;action:string;reason:string;at:string}[]};
type Open=(tab:string,target?:string)=>void;

export function PreparationJourney({opportunity:o,rows,blocksAssembly,onOpen,onChanged,disabled=false}:{opportunity:Opportunity;rows:Preparation[];blocksAssembly:boolean;disabled?:boolean;onOpen:Open;onChanged:()=>void}){
 const [manager,setManager]=useState<Manager|null>(null),[source,setSource]=useState(''),[reason,setReason]=useState(''),[gate,setGate]=useState(false),[share,setShare]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[feedback,setFeedback]=useState('');
 const load=useCallback(async()=>{if(o.is_organizer)setManager(await api<Manager>(`/projects/${o.id}/preparation`))},[o.id,o.is_organizer]);
 useEffect(()=>{if(!o.is_organizer)return;const c=new AbortController();api<Manager>(`/projects/${o.id}/preparation`,undefined,c.signal).then(setManager).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[o.id,o.revision,o.is_organizer]);
 async function act(action:string,data:object){if(!manager||disabled)return;setBusy(true);setError('');setFeedback('');try{await api(`/projects/${o.id}/preparation`,{revision:manager.revision,action,...data,request_key:uuid()});await load();onChanged();if(action==='link'){setSource('');setReason('');setShare(false)}setFeedback(action==='link'?'Preparation connected. Its verified work will update this effort.':'Preparation removed. The original work and its service record remain.')}catch(e){setError((e as Error).message);await load().catch(()=>{})}finally{setBusy(false)}}
 const protectedGate=Boolean(o.host?.kits?.allocations?.some(a=>['reserved','verified'].includes(a.status)));
 const complete=rows.length>0&&rows.every(r=>r.complete);
 const verified=Boolean(o.kits&&o.kits.assembled>=o.kits.target&&complete);
 if(!rows.length&&!o.is_organizer)return null;
 return <section className="rg-panel lh-preparation" aria-label="Connected preparation"><div className="lh-service-heading"><div><span className="rg-kicker">SMALL CONTRIBUTIONS. ONE SHARED RESULT.</span><h2><GitBranch size={23}/>Preparation needed before assembly</h2><p>Complete a preparation task that this event needs before its next stage can begin.</p></div><span className="rg-tag">{rows.filter(r=>r.complete).length}/{rows.length} preparation verified</span></div>
 {rows.length>0&&<><ol className="lh-campaign-path"><li className={complete?'complete':'current'}><BookOpen size={21}/><strong>Prepare together</strong><small>{complete?'Deliverables verified':`${rows.filter(r=>r.complete).length} of ${rows.length} verified`}</small></li><li className={blocksAssembly?'waiting':o.kits&&o.kits.assembled>=o.kits.target?'complete':'current'}><Layers3 size={21}/><strong>{o.kits?'Assemble the kits':'Bring it to life'}</strong><small>{blocksAssembly?'Waiting for preparation':o.kits?`${o.kits.assembled} kits verified`:'Use the existing roles and resources'}</small></li><li className={o.closed?'complete':verified?'current':'waiting'}><ShieldCheck size={21}/><strong>Verify the result</strong><small>{o.closed?'Host outcome recorded':verified?'Ready for the host’s outcome review':'Actual evidence, then a host review'}</small></li></ol>
 <div className="lh-preparation-list">{rows.map(r=><article key={r.id} className={r.complete?'complete':''}><span>{r.complete?<CheckCircle2 size={23}/>:<BookOpen size={23}/>}</span><div><strong>{r.title}</strong><p>{r.reason}</p><small>{r.detail}{r.blocks_kits?' · Assembly prerequisite':''}</small></div>{r.source_project_id&&<button className="rg-button" onClick={()=>onOpen('opportunity',r.source_project_id!)}>{r.complete?'View verified work':'Open preparation'}<ArrowRight size={14}/></button>}</article>)}</div>
 {blocksAssembly&&<p className="lh-service-warning"><ShieldCheck size={18}/>The host requires this preparation before kit assembly. A submitted draft still needs review.</p>}</>}
 {error&&<p className="rg-error" role="alert">{error}</p>}{feedback&&<p className="rg-info" role="status">{feedback}</p>}
 {o.is_organizer&&manager&&<details className="lh-preparation-editor" open={!rows.length}><summary><Link2 size={16}/>{rows.length?'Manage preparation links':'Connect a Skill Mission'}</summary><form onSubmit={e=>{e.preventDefault();const candidate=manager.candidates.find(c=>c.id===source);if(candidate)void act('link',{source_project_id:source,source_revision:candidate.revision,reason,blocks_kits:gate,share_result:share})}}>
 <p>Select a published Skill Mission owned by your organization. Volunteers apply and submit work on that mission. Its host reviews completion and records service time there.</p>
 <label className="rg-field">Preparation mission<select aria-label="Preparation mission" required value={source} onChange={e=>setSource(e.target.value)}><option value="">Choose your published Skill Mission</option>{manager.candidates.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
 {!manager.candidates.length&&<p className="rg-hint">Create a published Skill Mission first, then return here to connect it. It must belong to your reviewed organization.</p>}{manager.pool_truncated&&<p className="rg-hint">Showing candidates from your 100 most recent public opportunities.</p>}
 <label className="rg-field">Why this preparation matters<textarea required minLength={10} maxLength={300} value={reason} onChange={e=>setReason(e.target.value)} placeholder="Clear instructions help every volunteer pack a complete kit."/></label>
 {manager.can_gate_kits&&<label className="rg-checkbox"><input type="checkbox" checked={gate} disabled={protectedGate} onChange={e=>setGate(e.target.checked)}/>Require verified preparation before reserving or verifying kits.</label>}
 <label className="rg-checkbox"><input type="checkbox" required checked={share} onChange={e=>setShare(e.target.checked)}/>Share this mission’s public title, explanation and result with people viewing this effort. Private submissions stay private.</label>
 <button className="rg-button rg-primary" type="submit" disabled={disabled||busy||!source||!share||o.closed}><Link2 size={16}/>Connect preparation</button></form>
 {manager.links.map(l=><div className="lh-preparation-remove" key={l.id}><strong>{l.source.title}</strong>{protectedGate&&l.blocks_kits?<small>This link cannot be removed while assembly materials are reserved or completed kits have been verified.</small>:<details><summary>Remove link with a reason</summary><form onSubmit={e=>{e.preventDefault();void act('remove',{link_id:l.id,reason:String(new FormData(e.currentTarget).get('reason'))})}}><label className="rg-field">Reason for removing this link<input name="reason" required minLength={10} maxLength={300}/></label><button className="rg-button" disabled={disabled||busy||o.closed}>Remove preparation link</button></form></details>}</div>)}
 {!!manager.history.length&&<details className="lh-preparation-history"><summary>Private link history</summary>{[...manager.history].reverse().map((h,i)=><p key={h.at+':'+i}><strong>{h.action==='link'?'Connected':'Removed'}</strong> · {new Date(h.at).toLocaleString()}<br/>{h.reason}</p>)}</details>}
 </details>}
 </section>;
}

type Part={supply_id:string;title:string;unit:string;per_kit:number;available:number;preview_available:number;shortfall:number;limiting:boolean;can_pledge_quantity:number;unreceived:number};
type Scenario={revision:number;title:string;recipe_version:number;target:number;current_target:number;minimum_target:number;assembled:number;reserved:number;buildable_now:number;buildable_after:number;additional_kits:number;material_total_now:number;material_total_after:number;parts:Part[];preparation:Preparation[];explanation:string};
function SingleResourceImpact({opportunity:o,onOpen,version}:{opportunity:Opportunity;onOpen:Open;version:number}){
 const kit=o.kits!;
 const [source,setSource]=useState(kit.parts.find(p=>p.bottleneck&&(o.supplies.find(s=>s.id===p.supply_id)?.quantity||0)>p.received)?.supply_id||''),[quantity,setQuantity]=useState(1),[target,setTarget]=useState(kit.target),[data,setData]=useState<Scenario|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState('');
 useEffect(()=>{const c=new AbortController();setBusy(true);setError('');const minimum=Math.max(1,kit.assembled+kit.reserved);
  if(!Number.isInteger(quantity)||!Number.isInteger(target)||(source&&quantity<1)||target<minimum||target>kit.target){setError('Choose whole quantities and keep the preview target within existing reservations and the current target.');setBusy(false);return()=>c.abort()}
  const timer=window.setTimeout(()=>{const query=new URLSearchParams({target:String(target),quantity:String(source?quantity:0)});if(source)query.set('supply_id',source);
   api<Scenario>(`/projects/${o.id}/kit-scenario?${query}`,undefined,c.signal).then(setData).catch(e=>{if(!c.signal.aborted)setError(e.message)}).finally(()=>{if(!c.signal.aborted)setBusy(false)})},200);
  return()=>{c.abort();window.clearTimeout(timer)};
 },[o.id,o.revision,kit.version,kit.assembled,kit.reserved,kit.target,source,quantity,target,version]);
 const chosen=data?.parts.find(p=>p.supply_id===source);
 const incomplete=data?.preparation.some(r=>r.blocks_kits&&!r.complete);
 return <section className="rg-panel lh-resource-impact" aria-label="Resource impact preview"><div className="lh-service-heading"><div><span className="rg-kicker">SEE WHAT YOUR HELP MAKES POSSIBLE</span><h2><Leaf size={23}/>See how supplies affect the kit target</h2><p>Choose an item and quantity to estimate how many additional kits could be made if those supplies arrive.</p></div><span className="rg-tag">Preview only</span></div>
 <div className="lh-impact-controls"><label className="rg-field">If this component arrives<select aria-label="Preview component" value={source} onChange={e=>{setSource(e.target.value);setQuantity(1)}}><option value="">Compare a different kit target</option>{kit.parts.map(p=><option key={p.supply_id} value={p.supply_id}>{p.title} · {p.per_kit} per kit</option>)}</select></label><label className="rg-field">Additional units<input aria-label="Additional component units" type="number" min={1} max={chosen?.unreceived||10000} step={1} disabled={!source} value={source?quantity:0} onChange={e=>setQuantity(Number(e.target.value))}/></label></div>
 <label className="rg-field lh-impact-target"><span><SlidersHorizontal size={16}/>Preview a smaller target <strong>{target} {target===1?'kit':'kits'}</strong></span><input aria-label="Preview kit target" type="range" min={Math.max(1,kit.assembled+kit.reserved)} max={kit.target} step={1} value={target} onChange={e=>setTarget(Number(e.target.value))}/><small>The saved target stays {kit.target}. Verified and reserved kits are protected.</small></label>
 {error&&<p className="rg-error" role="alert">{error}</p>}{busy&&<p role="status">Calculating which required supplies are missing…</p>}
 {data&&<div aria-busy={busy} className={error?'lh-preview-stale':''}><div className="lh-impact-result" aria-live="polite"><div><span>Kits with enough supplies already received</span><strong>{data.buildable_now}</strong></div><ArrowRight size={24}/><div><span>Kits with enough supplies after this delivery</span><strong>{data.buildable_after}</strong></div><aside><b>+{data.additional_kits}</b><span>more kits with enough supplies</span></aside></div>
 <p className="lh-impact-reading">{data.additional_kits>0?`Receiving this contribution would provide supplies for ${data.additional_kits} more complete ${data.additional_kits===1?'kit':'kits'}.`:source?'This component alone does not increase kit output. Another component or the target is the limiting factor.':'Compare the component gaps for this target. Nothing has been changed.'} {data.assembled} already verified · {data.reserved} reserved.</p>
 <div className="lh-impact-gaps">{data.parts.map(p=><article key={p.supply_id} className={p.limiting?'limiting':''}><Package size={20}/><div><strong>{p.title}</strong><small>{p.available} free received units · {p.per_kit} per kit</small></div><span>{p.shortfall?`${p.shortfall} still needed`:'Enough for this target'}{p.limiting&&<small>Supplies still limiting assembly</small>}</span></article>)}</div>
 {incomplete&&<p className="lh-service-warning"><BookOpen size={17}/>Preparation still needs a host review before assembly can start.</p>}
 <div className="lh-actions">{source&&chosen&&chosen.can_pledge_quantity>0&&!o.closed&&!busy&&!error&&<button className="rg-button rg-primary" onClick={()=>onOpen('supplies',source)}>See this supply request<ArrowRight size={15}/></button>}{o.is_organizer&&target<kit.target&&<button className="rg-button" onClick={()=>onOpen('host','lh-kit-inventory')}>Review the target in hosting tools</button>}</div>
 <p className="rg-hint">{data.explanation}</p></div>}
 </section>;
}

export function ResourceImpact({opportunity:o,onOpen,version,onChanged,onReceipt,initialMode,stale=false,focusPreview=false}:{opportunity:Opportunity;onOpen:Open;version:number;onChanged:()=>void;onReceipt?:()=>void;initialMode?:'single'|'combined'|'plan';stale?:boolean;focusPreview?:boolean}){
 const [mode,setMode]=useState<'single'|'combined'|'plan'>(initialMode||'single'),[target,setTarget]=useState<number|undefined>();
 useEffect(()=>{if(initialMode)setMode(initialMode)},[initialMode]);
 useEffect(()=>{
  if(!focusPreview)return;
  const section=document.getElementById('lh-what-your-help-unlocks');
  section?.scrollIntoView({block:'center'});
  section?.querySelector<HTMLButtonElement>('button[aria-selected=true]')?.focus({preventScroll:true});
 },[focusPreview]);
 const tabIds=['single','combined','plan'] as const;
 function onTabKeyDown(e:React.KeyboardEvent,index:number){
  let next=-1;
  if(e.key==='ArrowRight')next=(index+1)%tabIds.length;
  else if(e.key==='ArrowLeft')next=(index-1+tabIds.length)%tabIds.length;
  else if(e.key==='Home')next=0;
  else if(e.key==='End')next=tabIds.length-1;
  if(next>=0){e.preventDefault();setMode(tabIds[next]);(e.currentTarget.parentElement?.children[next] as HTMLElement|undefined)?.focus();}
 }
 return <div className="lh-resource-tools" data-tour-id="contribution-preview" id="lh-contribution-plan" tabIndex={-1}><div className="lh-resource-tabs" id="lh-what-your-help-unlocks" tabIndex={-1} role="tablist" aria-label="Ways to plan your supplies">{([['single','Try one item'],['combined','Combine items'],['plan','Plan a contribution']] as const).map(([id,label],index)=><button data-tour-id={id==='combined'?'combine-items':undefined} role="tab" aria-selected={mode===id} tabIndex={mode===id?0:-1} className={mode===id?'active':''} key={id} onClick={()=>setMode(id)} onKeyDown={e=>onTabKeyDown(e,index)}>{label}</button>)}</div>
 {mode==='single'?<SingleResourceImpact opportunity={o} onOpen={onOpen} version={version}/>:mode==='combined'?<CombinedImpact opportunity={o} version={version} onPlan={value=>{setTarget(value);setMode('plan')}}/>:<ContributionPlan opportunity={o} initialTarget={target} onOpen={onOpen} onChanged={onChanged} onReceipt={onReceipt} stale={stale} version={version}/>}
 </div>;
}
