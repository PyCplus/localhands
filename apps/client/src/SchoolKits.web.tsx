import React,{useState} from 'react';
import {ArrowRight,Boxes} from 'lucide-react';
import type {KitProgress,Opportunity} from './community-api';

type Action=(action:string,data:unknown,message:string)=>void;

export function KitReadiness({kit,onPacking}:{kit:KitProgress;onPacking?:()=>void}){
 const bottlenecks=kit.parts.filter(part=>part.bottleneck);
 return <section className="rg-panel lh-mission-summary" aria-label="School kit progress">
  <div className="lh-mission-heading"><Boxes size={22}/><div><h2>{kit.title}</h2>
   <p>{kit.assembled} of {kit.target} kits assembled and verified</p></div></div>
  <div className="lh-supply-ledger"><span><b>{kit.can_reserve}</b> more kits have enough received components</span><span><b>{kit.reserved}</b> kits have materials reserved</span></div>
  {!!bottlenecks.length&&<p><strong>Most useful right now</strong> · {bottlenecks.map(part=>part.title).join(', ')}</p>}
  <ul>{kit.parts.map(part=><li key={part.supply_id}>{part.title} · {part.per_kit} per kit · {part.available} available for assembly</li>)}</ul>
  {kit.packing_role_id&&onPacking&&<button type="button" className="rg-button" onClick={onPacking}>See the packing role <ArrowRight size={14}/></button>}
 </section>;
}

export function KitHost({opportunity,busy,onAction,onPreparation}:{opportunity:Opportunity;busy:boolean;onAction:Action;onPreparation?:()=>void}){
 const kit=opportunity.host?.kits;
 const preparationBlocked=Boolean(opportunity.host?.preparation_blockers?.length);
 const supplies=opportunity.supplies.filter(item=>item.kind==='donate'&&item.item_category==='School supplies');
 const [parts,setParts]=useState<Record<string,number>>(()=>Object.fromEntries(kit?.parts.map(part=>[part.supply_id,part.per_kit])||[]));
 if(!opportunity.host?.can_manage_supply_rules||!supplies.length)return null;
 return <section className="rg-panel lh-mission-summary" id="lh-kit-inventory">
  <div className="lh-mission-heading"><Boxes size={22}/><div><h2>School kit inventory</h2>
   <p>Reserve supplies the host has recorded as received. After packing, enter the number of complete kits you inspected against the recipe.</p></div></div>
  <details className="rg-advanced"><summary>{kit?`Edit kit recipe · Version ${kit.version}`:'Set a kit recipe'}</summary>
   <form onSubmit={event=>{
    event.preventDefault();const values=new FormData(event.currentTarget);
    onAction('set_kit_recipe',{title:values.get('title'),target:Number(values.get('target')),
     packing_role_id:values.get('packing')||null,parts:supplies.filter(item=>parts[item.id]>0).map(item=>({supply_id:item.id,per_kit:parts[item.id]}))},'Kit recipe saved.');
   }}>
    <div className="rg-form-grid">
     <label className="rg-field">Kit name<input name="title" defaultValue={kit?.title||'School supply kits'} minLength={3} maxLength={100} required/></label>
     <label className="rg-field">Complete kit target<input name="target" type="number" min={1} max={1000} defaultValue={kit?.target??20} required/></label>
    </div>
    <fieldset className="lh-mission-fields rg-editor-block"><legend>Components per kit</legend>
     <p className="rg-hint">Set a quantity for each required item. Leave unused supplies at zero.</p>
     <div className="rg-form-grid">{supplies.map(item=><label key={item.id} className="rg-field">{item.title}
      <input type="number" min={0} max={item.quantity} value={parts[item.id]??0}
       onChange={e=>setParts(previous=>({...previous,[item.id]:Number(e.target.value)}))}/></label>)}</div>
    </fieldset>
    <label className="rg-field">Linked packing role (optional)<select name="packing" defaultValue={kit?.packing_role_id||''}>
     <option value="">No linked role</option>{opportunity.roles.filter(role=>!role.delivery).map(role=><option key={role.id} value={role.id}>{role.title}</option>)}
    </select></label>
    <button className="rg-button" disabled={busy||!!kit?.reserved||!supplies.some(item=>parts[item.id]>0)}>Save kit recipe</button>
   </form>
  </details>
  {kit&&<>
   <div className="lh-supply-ledger"><span><b>{kit.assembled}/{kit.target}</b> verified kits</span><span><b>{kit.reserved}</b> reserved</span><span><b>{kit.can_reserve}</b> with enough received components</span></div>
   <ul>{kit.parts.map(part=><li key={part.supply_id}>{part.title} · {part.received} received · {part.allocated} held · {part.used} used</li>)}</ul>
   {preparationBlocked&&<div className="rg-info"><div><strong>Complete the required preparation before assembly.</strong><p>{opportunity.host?.preparation_blockers?.join(', ')} needs a verified deliverable before assembly.</p>{onPreparation&&<button type="button" className="rg-button" onClick={onPreparation}>Open preparation in Mission Control <ArrowRight size={14}/></button>}</div></div>}
   {kit.can_reserve>0&&<form className="lh-actions" onSubmit={event=>{
    event.preventDefault();const f=new FormData(event.currentTarget);
    onAction('reserve_kits',{quantity:Number(f.get('quantity'))},'Components reserved for packing.');
   }}><label className="rg-field">Kits to reserve<input name="quantity" type="number" min={1} max={kit.can_reserve} defaultValue={1} required/></label>
    <button className="rg-button rg-primary" disabled={busy||preparationBlocked}>Reserve components</button></form>}
   {(kit.allocations||[]).filter(row=>row.status==='reserved').map(row=><article className="lh-mission-work" key={row.id}>
    <h3>{row.quantity} kits reserved · Recipe {row.recipe_version}</h3>
    <form onSubmit={event=>{
     event.preventDefault();const f=new FormData(event.currentTarget);
     onAction('verify_kit_build',{allocation_id:row.id,assembled:Number(f.get('assembled')),checked_complete:true},'Complete kits verified.');
    }}>
     <label className="rg-field">Complete kits assembled<input name="assembled" type="number" min={1} max={row.quantity} defaultValue={row.quantity} required/></label>
     <label className="rg-checkbox"><input type="checkbox" required/>I checked each counted kit against the recipe.</label>
     <div className="lh-actions"><button className="rg-button rg-primary" disabled={busy||preparationBlocked}>Verify complete kits</button>
      <button type="button" className="rg-button" disabled={busy} onClick={()=>onAction('release_kit_reservation',{allocation_id:row.id},'Components released.')}>Return reserved supplies to available stock</button></div>
    </form>
   </article>)}
   {(kit.allocations||[]).some(row=>row.status!=='reserved')&&<details className="rg-advanced"><summary>Assembly history</summary>
    <ul>{(kit.allocations||[]).filter(row=>row.status!=='reserved').map(row=><li key={row.id}>
     {row.status==='verified'?`${row.assembled} kits verified`:`${row.quantity} reservations released`} · Recipe {row.recipe_version}</li>)}</ul>
   </details>}
  </>}
 </section>;
}
