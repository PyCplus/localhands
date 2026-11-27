import React,{useEffect,useRef,useState} from 'react';
import {ArrowRight,CheckCircle2,Layers3,Package,ShoppingBag} from 'lucide-react';
import {api,ApiError,uuid} from './api';
import type {Opportunity,Supply,SupplyPolicy} from './community-api';
import {ItemOfferFields,pledgeOffer} from './SupplyRules.web';

type Open=(tab:string,target?:string)=>void;
type Scenario={buildable_now:number;buildable_after:number;additional_kits:number;material_total_after:number;parts:{supply_id:string;title:string;preview_available:number;per_kit:number;shortfall:number;limiting:boolean}[]};
type Plan={revision:number;target:number;current_target:number;minimum_target:number;max_offerable_target:number;quantities_available:boolean;can_offer:boolean;offer_reason:string;explanation:string;
 items:{supply_id:string;title:string;unit:string;quantity:number;available_to_offer:number;unavailable:number;supply:Supply;policy:SupplyPolicy|null}[]};

export function CombinedImpact({opportunity:o,version,onPlan}:{opportunity:Opportunity;version:number;onPlan:(target:number)=>void}){
 const kit=o.kits!;const [amounts,setAmounts]=useState<Record<string,number>>({}),[target,setTarget]=useState(kit.target),[data,setData]=useState<Scenario|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState('');
 useEffect(()=>{const c=new AbortController();setBusy(true);setError('');
  if(!Number.isInteger(target)||Object.values(amounts).some(v=>!Number.isInteger(v)||v<0)){setBusy(false);setError('Use whole, nonnegative component quantities.');return()=>c.abort()}
  const timer=window.setTimeout(()=>{api<Scenario>(`/projects/${o.id}/kit-scenarios`,{target,additions:Object.entries(amounts).filter(([,q])=>q>0).map(([supply_id,quantity])=>({supply_id,quantity}))},c.signal)
   .then(setData).catch(e=>{if(!c.signal.aborted)setError(e.message)}).finally(()=>{if(!c.signal.aborted)setBusy(false)})},200);
  return()=>{c.abort();window.clearTimeout(timer)};
 },[o.id,o.revision,version,target,amounts]);
 return <section className="rg-panel lh-resource-impact" aria-label="Combined resource preview"><span className="rg-kicker">A LITTLE OF EACH CAN DO MORE</span><h2><Layers3 size={23}/>Compare donations toward complete kits</h2><p className="rg-body-copy">Two missing ingredients can limit the same kit. Try them together to see what changes.</p>
 <div className="lh-combined-inputs">{kit.parts.map(p=><label className="rg-field" key={p.supply_id}>{p.title}<input aria-label={`Incoming ${p.title}`} type="number" min={0} max={10000} step={1} value={amounts[p.supply_id]??0} onChange={e=>setAmounts(v=>({...v,[p.supply_id]:Number(e.target.value)}))}/><small>{p.available} free received units · {p.per_kit} per kit</small></label>)}</div>
 <label className="rg-field">Preview kit target<input aria-label="Combined preview kit target" type="number" min={Math.max(1,kit.assembled+kit.reserved)} max={kit.target} step={1} value={target} onChange={e=>setTarget(Number(e.target.value))}/></label>
 {error&&<p className="rg-error" role="alert">{error}</p>}{busy&&<p role="status">{data?'Updating the comparison…':'Checking the recipe…'}</p>}
 {data&&<div aria-busy={busy} className={error?'lh-preview-stale':''}><div className="lh-impact-result" aria-live="polite"><div><span>Buildable now</span><strong>{data.buildable_now}</strong></div><ArrowRight size={24}/><div><span>If these components arrive</span><strong>{data.buildable_after}</strong></div><aside><b>+{data.additional_kits}</b><span>more kits with enough supplies</span></aside></div>
 <ul className="lh-combined-gaps">{data.parts.map(p=><li key={p.supply_id}><Package size={15}/><strong>{p.title}</strong><span>{p.shortfall?`${p.shortfall} more units needed`:'Enough for this target'}{p.limiting?' · limiting component':''}</span></li>)}</ul>
 <button className="rg-button rg-primary" disabled={busy||!!error||!data.additional_kits} onClick={()=>onPlan(data.material_total_after)}><ShoppingBag size={16}/>Review a contribution plan</button></div>}
 <p className="rg-hint">This comparison changes no saved target, pledge or points. Other people’s promises are separate from received stock. People, preparation, transport and assembly still need their own confirmations.</p></section>;
}

export function ContributionPlan({opportunity:o,initialTarget,onOpen,onChanged,onReceipt,stale,version}:{opportunity:Opportunity;initialTarget?:number;onOpen:Open;onChanged:()=>void;onReceipt?:()=>void;stale:boolean;version:number}){
 const kit=o.kits!;const [target,setTarget]=useState(initialTarget??Math.min(kit.target,kit.assembled+kit.reserved+kit.materials_buildable+3)),[plan,setPlan]=useState<Plan|null>(null),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[loadError,setLoadError]=useState(''),[success,setSuccess]=useState(''),[request,setRequest]=useState(0);
 const pending=useRef<{revision:number;action:string;data:unknown}|null>(null);const [retry,setRetry]=useState(false);
 useEffect(()=>{const c=new AbortController();setLoading(true);setLoadError('');
  if(!Number.isInteger(target)){setLoading(false);setLoadError('Choose a whole kit target.');return()=>c.abort()}
  api<Plan>(`/projects/${o.id}/contribution-plan?target=${target}`,undefined,c.signal).then(setPlan).catch(e=>{if(!c.signal.aborted)setLoadError(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)});
  return()=>c.abort();
 },[o.id,o.revision,target,request,version]);
 async function send(body:{revision:number;action:string;data:unknown}){setBusy(true);setError('');setSuccess('');pending.current=body;try{await api(`/projects/${o.id}/community`,body);pending.current=null;setRetry(false);setSuccess('Your items were offered together. They remain promises until the host confirms actual receipts. You can review or withdraw each item in Supplies.');setRequest(v=>v+1);onReceipt?.();onChanged()}catch(e){setError((e as Error).message);if(e instanceof ApiError){pending.current=null;setRetry(false);setRequest(v=>v+1)}else setRetry(true)}finally{setBusy(false)}}
 return <section className="rg-panel lh-contribution-plan" aria-label="Contribution shopping list"><span className="rg-kicker">GIVE TOWARD A COMPLETE RESULT</span><h2><ShoppingBag size={24}/>Review the supplies you will offer</h2><p className="rg-body-copy">Enter the total number of kits you want to help supply. The list below shows the additional items needed after supplies already received are counted.</p>
 <label className="rg-field">Help the community reach<input aria-label="Contribution kit target" type="number" min={Math.max(1,kit.assembled+kit.reserved)} max={kit.target} step={1} disabled={busy||retry} value={target} onChange={e=>{setTarget(Number(e.target.value));setSuccess('');setError('')}}/><small>Current saved target: {kit.target} kits. This choice does not edit it.</small></label>
 {loading&&<p role="status">{plan?'Updating your shopping list…':'Checking available components…'}</p>}{(error||loadError)&&<p className="rg-error" role="alert">{error||loadError}</p>}{success&&<div className="rg-info" role="status"><CheckCircle2 size={20}/><div>{success}<button className="rg-button" onClick={()=>onOpen('supplies')}>Review my item offers<ArrowRight size={14}/></button></div></div>}
 {retry&&<button className="rg-button rg-primary" disabled={busy} onClick={()=>{if(pending.current)void send(pending.current)}}>Retry sending this offer</button>}
 {plan&&<form aria-busy={loading||busy} onSubmit={e=>{e.preventDefault();if(busy||loading||stale||retry||!plan.can_offer)return;const f=new FormData(e.currentTarget);const items=plan.items.map((p,i)=>({supply_id:p.supply_id,quantity:p.quantity,item_offer:pledgeOffer(f,p.policy||undefined,`item-${i}-`)}));void send({revision:plan.revision,action:'pledge_bundle',data:{target_kits:target,items,consent:f.has('consent'),request_key:uuid()}})}}>
 <fieldset className="lh-plan-fields" disabled={busy||retry||loading||stale}><div className="lh-contribution-items">{plan.items.map((p,i)=><article key={p.supply_id}><div><Package size={21}/><h3>{p.title}</h3><strong>{p.quantity} {p.unit}</strong></div><p>{p.supply.description}</p><small>{p.available_to_offer} units remain available to offer{p.unavailable?` · ${p.unavailable} needed units are already reserved or unavailable`:''}</small>{p.policy&&<ItemOfferFields key={p.supply_id+':'+p.policy.version} supply={{...p.supply,acceptance:p.policy}} namePrefix={`item-${i}-`} requestedOnly/>}</article>)}</div>
 {!plan.items.length&&<p className="rg-info">Received components already cover this target. Explore a larger target or help with preparation and assembly.</p>}
 {!plan.quantities_available&&plan.items.length>0&&<div className="rg-info"><div>Some needed quantities are already promised or unavailable. Existing offers still need receipts.{plan.max_offerable_target>=plan.minimum_target&&plan.max_offerable_target<target&&<button className="rg-button" type="button" disabled={busy||retry} onClick={()=>setTarget(plan.max_offerable_target)}>Compare {plan.max_offerable_target} kits instead</button>}</div></div>}
 {plan.offer_reason&&<p className="rg-hint">{plan.offer_reason}</p>}{plan.offer_reason.startsWith('Sign in')&&<button className="rg-button rg-primary" type="button" onClick={()=>onOpen('auth')}>Sign in to offer supplies</button>}
 {plan.can_offer&&<><label className="rg-checkbox"><input name="consent" type="checkbox" required disabled={busy||loading||retry||stale}/>I can provide every listed item in the stated quantity. I agree to share my name with the host and receive participant updates for this event or goal.</label><button className="rg-button rg-primary" disabled={busy||loading||retry||stale||!!loadError} type="submit">{busy?'Saving your offers…':'Offer these items together'}<ArrowRight size={15}/></button></>}
 <p className="rg-hint">{plan.explanation} Substitutes can be offered individually from Supplies.</p></fieldset></form>}
 </section>;
}
