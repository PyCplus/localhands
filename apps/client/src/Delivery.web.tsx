import React,{useRef} from 'react';
import {PackageCheck,Truck} from 'lucide-react';
import type {DeliveryJob,DeliveryPreferences,Opportunity,Place,Role} from './community-api';
import {uuid} from './api';

const categories=new Set(['School supplies','Books','Hygiene']);
const format=(time:string)=>new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(time));
const terminal=new Set(['delivered','canceled','returned']);
const labels:Record<string,string>={proposed:'Awaiting organization approval',open:'Looking for a driver',scheduled:'Pickup scheduled',
 in_transit:'In transit',exception:'Custody needs review',delivered:'Delivery recorded',canceled:'Trip canceled',returned:'Custody resolved'};
type OnAction=(action:string,data:unknown,message:string)=>void;

export function DriverPreferences({value,onChange,disabled}:{value:DeliveryPreferences;onChange:(value:DeliveryPreferences)=>void;disabled:boolean}){
 return <fieldset className="rg-editor-block lh-mission-fields" disabled={disabled}><legend>Donation Transport</legend>
  <label className="rg-checkbox"><input type="checkbox" checked={value.enabled} onChange={e=>onChange({...value,enabled:e.target.checked})}/>
   Include me in donation driver matching</label>
  {value.enabled&&<div className="rg-form-grid">
   <label className="rg-field">Total cargo weight (kg)<input type="number" min={1} max={250} value={value.kilograms} required
    onChange={e=>onChange({...value,kilograms:Number(e.target.value)})}/></label>
   <label className="rg-field">Total cargo volume (liters)<input type="number" min={1} max={1000} value={value.liters} required
    onChange={e=>onChange({...value,liters:Number(e.target.value)})}/></label>
   <label className="rg-field">Heaviest box I can lift (kg)<input type="number" min={1} max={40} value={value.lift_kilograms} required
    onChange={e=>onChange({...value,lift_kilograms:Number(e.target.value)})}/></label>
  </div>}
 </fieldset>;
}

export function DeliveryRole({role}:{role:Role}){
 const trip=role.delivery;
 if(!trip)return null;
 return <div className="lh-mission-work"><strong>Donation Transport</strong>
  <p>Pickup area: {trip.pickup_area.city} · {trip.kilograms} kg · {trip.liters} L</p>
  <p>Pickup {format(trip.pickup_start)} to {format(trip.pickup_end)}</p>
  <p>Drop-off {format(trip.dropoff_start)} to {format(trip.dropoff_end)}</p>
 </div>;
}

export default function DeliveryPanel({opportunity:o,localities,busy,onAction}:{opportunity:Opportunity;localities:Place[];
 busy:boolean;onAction:OnAction}){
 const lastRequest=useRef<{content:string;id:string}|null>(null);
 const jobs=o.delivery_jobs||[];
 const openPledges=(o.supply_pledges||[]).filter(pledge=>['pledged','approved'].includes(pledge.status)&&
  !jobs.some(job=>job.pledge_id===pledge.id&&!terminal.has(job.status))&&
  o.supplies.some(supply=>supply.id===pledge.supply_id&&supply.kind==='donate'&&categories.has(supply.item_category||'')));
 if(!jobs.length&&!(o.can_propose_delivery&&openPledges.length))return null;
 function act(action:string,data:Record<string,unknown>,message:string){
  const content=JSON.stringify([action,data]);
  if(lastRequest.current?.content!==content)lastRequest.current={content,id:uuid()};
  onAction(action,{...data,request_id:lastRequest.current.id},message);
 }
 function submit(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();
  const form=new FormData(event.currentTarget);
  const data:Record<string,unknown>={};
  for(const key of ['pledge_id','pickup_city','pickup_site'])data[key]=String(form.get(key)||'');
  for(const key of ['pickup_start','pickup_end','dropoff_start','dropoff_end'])data[key]=new Date(String(form.get(key))).toISOString();
  for(const key of ['planning_minutes','kilograms','liters','lift_kilograms'])data[key]=Number(form.get(key));
  data.public_staffed_pickup=form.has('public_staffed_pickup');
  data.lawful_packaged_goods=form.has('lawful_packaged_goods');
  act('propose_delivery',data,'The receiving organization can now review the trip.');
 }
 const quantityForm=(job:DeliveryJob,action:string,title:string,receipt=false)=><form className="lh-actions" onSubmit={event=>{
  event.preventDefault();const form=new FormData(event.currentTarget);
  const quantity=Number(form.get('quantity'));
  act(action,{job_id:job.id,quantity,...(receipt?{rejected:Number(form.get('rejected'))}:{})},'Handoff recorded.');
 }}>
  <label className="rg-field">{receipt?'Accepted quantity':'Handoff quantity'}<input name="quantity" type="number" min={receipt?0:1} max={job.quantity} required/></label>
  {receipt&&<label className="rg-field">Rejected quantity<input name="rejected" type="number" min={0} max={job.quantity} defaultValue={0} required/></label>}
  <button className="rg-button rg-primary" disabled={busy}>{title}</button>
 </form>;
 return <section className="rg-panel lh-mission-summary"><div className="lh-mission-heading"><Truck size={22}/><div>
  <h2 data-tour-id="host-transport">Donation Transport</h2><p>Move approved boxed goods between staffed public sites. The organization records quantities received after pickup and drop-off are confirmed.</p>
 </div></div>
  {o.can_propose_delivery&&openPledges.length>0&&<details className="rg-advanced"><summary>Propose pickup for a donation pledge</summary>
   <form onSubmit={submit}>
    <label className="rg-field">Existing pledge<select name="pledge_id">{openPledges.map(p=><option value={p.id} key={p.id}>{p.quantity} · {o.supplies.find(s=>s.id===p.supply_id)?.title}</option>)}</select></label>
    <label className="rg-field">Public pickup city<select name="pickup_city" required><option value="">Choose a city</option>{localities.map(city=><option key={city.city}>{city.city}</option>)}</select></label>
    <label className="rg-field">Staffed pickup site<input name="pickup_site" minLength={6} maxLength={300} required placeholder="Building, street address, and where to check in"/>
     <small>Shared with the receiving organization and accepted driver.</small></label>
    <div className="rg-form-grid">{[['pickup_start','Pickup opens'],['pickup_end','Pickup closes'],['dropoff_start','Drop-off opens'],['dropoff_end','Drop-off closes']].map(([name,label])=><label className="rg-field" key={name}>{label}<input type="datetime-local" name={name} required/></label>)}</div>
    <div className="rg-form-grid">{[['planning_minutes','Travel and handling allowance (min)',5,240],['kilograms','Total kg',1,250],['liters','Total liters',1,1000],['lift_kilograms','Heaviest box (kg)',1,40]].map(([name,label,min,max])=><label className="rg-field" key={name}>{label}<input type="number" name={String(name)} min={min} max={max} required/></label>)}</div>
    <label className="rg-checkbox"><input type="checkbox" name="public_staffed_pickup" required/>Pickup is at an approved staffed public site.</label>
    <label className="rg-checkbox"><input type="checkbox" name="lawful_packaged_goods" required/>These are lawful, safely packaged goods that meet the request’s conditions.</label>
    <button className="rg-button rg-primary" disabled={busy}>Send pickup proposal to the organization</button>
   </form>
  </details>}
  {jobs.map(job=>{
   const has=(name:string)=>job.events.some(event=>event.stage===name);
   return <article className="lh-mission-work" key={job.id}>
    <h3>{job.title}</h3><strong>{labels[job.status]||job.status}</strong>
    <p>{job.quantity} units · {job.pickup_city} · {job.kilograms} kg</p>
    {job.pickup_site&&<p><strong>Staffed pickup site</strong><br/>{job.pickup_site}</p>}
    {!terminal.has(job.status)&&<p>Pickup {format(job.pickup_start)} to {format(job.pickup_end)}<br/>Drop-off {format(job.dropoff_start)} to {format(job.dropoff_end)}</p>}
    {job.status==='proposed'&&job.caller==='recipient'&&<form onSubmit={event=>{
     event.preventDefault();act('approve_delivery',{job_id:job.id,verified_site_and_goods:true},'The delivery role is open for invitations.');
    }}><label className="rg-checkbox"><input type="checkbox" required/>I reviewed the cargo, staffed site and windows.</label>
     <button className="rg-button rg-primary" disabled={busy}>Approve and open driver role</button></form>}
    {job.status==='open'&&job.caller==='recipient'&&<p>Use Find volunteers in the hosting panel to invite an eligible driver.</p>}
    {(['proposed','open'].includes(job.status)&&job.caller!=='driver'||job.status==='scheduled'&&job.caller==='recipient'&&!has('donor_pickup')&&!has('driver_pickup'))&&
     <button className="rg-button" disabled={busy} onClick={()=>act('cancel_delivery',{job_id:job.id},'Trip canceled.')}>Cancel trip</button>}
    {job.status==='scheduled'&&job.caller==='donor'&&!has('donor_pickup')&&quantityForm(job,'donor_pickup','Confirm goods handed over')}
    {job.status==='scheduled'&&job.caller==='driver'&&!has('driver_pickup')&&quantityForm(job,'driver_pickup','Confirm goods picked up')}
    {job.status==='in_transit'&&job.caller==='driver'&&!has('driver_dropoff')&&quantityForm(job,'driver_dropoff','Confirm goods dropped off')}
    {job.status==='in_transit'&&job.caller==='recipient'&&!has('recipient_receipt')&&quantityForm(job,'recipient_receipt','Record actual receipt',true)}
    {job.status==='exception'&&job.caller==='recipient'&&<form onSubmit={event=>{
     event.preventDefault();const form=new FormData(event.currentTarget);
     act('resolve_delivery_return',{job_id:job.id,custody_resolved:true,reason:String(form.get('reason'))},'Custody resolution recorded.');
    }}><label className="rg-field">Describe where the goods were returned or how the issue was resolved<textarea name="reason" minLength={10} maxLength={400} required rows={2}/></label>
     <label className="rg-checkbox"><input type="checkbox" required/>I have checked the current location of these goods.</label>
     <button className="rg-button" disabled={busy}>Close trip without recording a delivery</button></form>}
    {job.status==='delivered'&&<p><PackageCheck size={16}/> {job.accepted_quantity} units accepted and recorded</p>}
    {!!job.events.length&&<details className="rg-advanced"><summary>Handoff history</summary>
     <ul>{job.events.map((event,index)=><li key={event.stage+index}>{event.stage.replaceAll('_',' ')} · {format(event.at)}{event.quantity!==undefined?` · ${event.quantity} units`:''}</li>)}</ul>
    </details>}
   </article>;
  })}
 </section>;
}
