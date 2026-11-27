import React,{useEffect,useState} from 'react';
import {ArrowLeft,ArrowRight,CalendarDays,Package,Plus} from 'lucide-react';
import {api,ApiError} from './api';
import type {Place} from './community-api';

type Reservation={id:string;borrower_name:string;borrower_id:string;target_project:string;supply_id:string;
 starts_at:string;ends_at:string;quantity:number;status:string;terms:string;checkout_ack?:string;
 history:{stage:string;at:string;condition?:string}[]};
type Asset={id:string;revision:number;title:string;description:string;quantity:number;location:Place;terms:string;
 organization:string;is_owner:boolean;listed:boolean;calendar:{starts_at:string;ends_at:string;quantity:number}[];reservations?:Reservation[]};
type Need={project_id:string;project_title:string;supply_id:string;title:string;available:number};
type Inventory={items:Asset[];can_list:boolean};
const format=(date:string)=>new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(date));
const loanLabels:Record<string,string>={requested:'Awaiting lender approval',approved:'Approved · awaiting checkout',
 checked_out:'Checked out',return_pending:'Return awaiting confirmation',disputed:'Condition review',returned:'Returned',canceled:'Canceled'};

export default function EquipmentLibrary({locality,localities,signedIn,onSignIn,onOpportunity,onNotice,onChanged,initialAsset,version:externalVersion}:{locality:string;localities:Place[];
 signedIn:boolean;onSignIn:()=>void;onOpportunity:(id:string)=>void;onNotice:(text:string)=>void;onChanged:()=>void;initialAsset:string|null;version:number}){
 const [inventory,setInventory]=useState<Inventory|null>(null),[selected,setSelected]=useState<Asset|null>(null);
 const [needs,setNeeds]=useState<Need[]>([]),[create,setCreate]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [version,setVersion]=useState(0);
 useEffect(()=>{if(initialAsset)void open(initialAsset);},[initialAsset,externalVersion]);
 useEffect(()=>{
  const controller=new AbortController();
  api<Inventory>('/equipment?'+new URLSearchParams({locality}),undefined,controller.signal)
   .then(value=>{if(!controller.signal.aborted)setInventory(value);})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message);});
  return()=>controller.abort();
 },[locality,version]);
 useEffect(()=>{
  setNeeds([]);
  if(!selected||!signedIn||selected.is_owner)return;
  const controller=new AbortController();
  api<{items:Need[]}>(`/equipment/${selected.id}/requests`,undefined,controller.signal)
   .then(value=>{if(!controller.signal.aborted)setNeeds(value.items);})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message);});
  return()=>controller.abort();
 },[selected?.id,signedIn]);
 async function open(id:string){
  setBusy(true);setError('');
  try{setSelected(await api<Asset>('/equipment/'+id));setCreate(false);}
  catch(e){setError((e as Error).message);}
  finally{setBusy(false);}
 }
 async function mutate(action:string,data:Record<string,unknown>={}){
  if(!selected||busy)return;
  setBusy(true);setError('');
  try{
   const result=await api<Asset>(`/equipment/${selected.id}/actions`,{revision:selected.revision,action,...data});
   setSelected(result);setVersion(value=>value+1);onChanged();onNotice('Equipment loan updated.');
  }catch(e){
   setError((e as Error).message);
   if(e instanceof ApiError&&e.status===409)await api<Asset>('/equipment/'+selected.id).then(setSelected).catch(()=>{});
  }finally{setBusy(false);}
 }
 async function save(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();if(busy)return;
  const form=new FormData(event.currentTarget);
  setBusy(true);setError('');
  try{
   const city=String(form.get('city'));
   const center=localities.find(item=>item.city===city);
   const result=await api<Asset>('/equipment',{title:form.get('title'),description:form.get('description'),
    quantity:Number(form.get('quantity')),terms:form.get('terms'),
    location:{city,region:center?.region||'',country:center?.country||'',venue:form.get('venue')}});
   setSelected(result);setCreate(false);setVersion(value=>value+1);onNotice('Equipment is listed in the library.');
  }catch(e){setError((e as Error).message);}
  finally{setBusy(false);}
 }
 async function request(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();if(!selected||busy)return;
  const form=new FormData(event.currentTarget),need=needs[Number(form.get('need'))];
  if(!need)return;
  setBusy(true);setError('');
  try{
   const result=await api<Asset>(`/equipment/${selected.id}/reservations`,{revision:selected.revision,
    target_project:need.project_id,supply_id:need.supply_id,starts_at:new Date(String(form.get('start'))).toISOString(),
    ends_at:new Date(String(form.get('end'))).toISOString(),quantity:Number(form.get('quantity')),terms_accepted:form.has('terms')});
   setSelected(result);onNotice('Loan request sent to the equipment owner.');
  }catch(e){setError((e as Error).message);}
  finally{setBusy(false);}
 }
 function conditionForm(row:Reservation,name:string,label:string){
  return <form className="lh-mission-work" onSubmit={event=>{
   event.preventDefault();const f=new FormData(event.currentTarget);
   void mutate(name,{reservation_id:row.id,condition:String(f.get('condition')),acknowledged:true});
  }}><label className="rg-field">Describe the equipment’s current condition<textarea name="condition" minLength={5} maxLength={500} required rows={2}/></label>
   <label className="rg-checkbox"><input type="checkbox" required/>I inspected the equipment and all included accessories.</label>
   <button className="rg-button rg-primary" disabled={busy}>{label}</button></form>;
 }
 return <section data-tour-id="equipment-library">
  <header className="rg-section-heading"><div><span className="rg-kicker">GOOD THINGS ARE BETTER SHARED</span>
   <h1 data-tour-id="equipment-heading">Equipment library</h1><p>Borrow useful equipment from a reviewed local organization for your next community effort.</p></div>
   {inventory?.can_list&&<button className="rg-button rg-primary" onClick={()=>{setCreate(true);setSelected(null);setError('');}}><Plus size={15}/>List equipment</button>}
  </header>
  {error&&<p role="alert" className="rg-error">{error}</p>}
  {create?<section className="rg-panel"><h2>Make equipment available to your neighbors</h2><form onSubmit={save}>
   <label className="rg-field">Equipment name<input name="title" minLength={3} maxLength={100} required/></label>
   <label className="rg-field">What’s included?<textarea name="description" minLength={20} maxLength={1000} required rows={3}/></label>
   <div className="rg-form-grid">
    <label className="rg-field">Quantity<input name="quantity" type="number" min={1} max={100} defaultValue={1} required/></label>
    <label className="rg-field">City<input name="city" list="lh-equipment-cities" defaultValue={locality} required maxLength={100}/></label>
   </div><datalist id="lh-equipment-cities">{localities.map(city=><option key={city.city}>{city.city}</option>)}</datalist>
   <label className="rg-field">Public pickup venue<input name="venue" maxLength={160} required/></label>
   <label className="rg-field">Lending and return terms<textarea name="terms" minLength={10} maxLength={1000} required rows={3}/></label>
   <div className="lh-actions"><button className="rg-button rg-primary" disabled={busy}>Publish equipment listing</button>
    <button type="button" className="rg-button" onClick={()=>setCreate(false)}>Back</button></div>
  </form></section>:selected?<>
   <button className="rg-text-button" onClick={()=>{setSelected(null);setError('');}}><ArrowLeft size={14}/>Back to equipment</button>
   <section className="rg-panel"><h2>{selected.title}</h2><p>{selected.description}</p>
    <p>{selected.organization} · {selected.location.city} · {selected.quantity} available in total</p>
    <p><strong>Pickup</strong> · {selected.location.venue}</p><p><strong>Lending terms</strong> · {selected.terms}</p>
    {selected.calendar.length>0&&<details className="rg-advanced"><summary>Reserved dates</summary><ul>{selected.calendar.map((row,index)=><li key={index}>
     {format(row.starts_at)}–{format(row.ends_at)} · {row.quantity} reserved</li>)}</ul><p>Equipment still checked out stays reserved until return is confirmed.</p></details>}
    {selected.is_owner?<button className="rg-button" disabled={busy} onClick={()=>void mutate(selected.listed?'hide':'list')}>{selected.listed?'Hide from library':'Show in library'}</button>:
     !signedIn?<button className="rg-button rg-primary" onClick={onSignIn}>Sign in to request a loan</button>:
     needs.length>0&&selected.listed?<details className="rg-advanced"><summary>Request equipment for your event</summary><form onSubmit={request}>
      <label className="rg-field">Your borrowing request<select name="need">{needs.map((need,index)=><option key={need.project_id+need.supply_id} value={index}>{need.project_title} · {need.title}</option>)}</select></label>
      <div className="rg-form-grid"><label className="rg-field">Checkout<input name="start" type="datetime-local" required/></label>
       <label className="rg-field">Return by<input name="end" type="datetime-local" required/></label>
       <label className="rg-field">Quantity<input name="quantity" type="number" min={1} max={selected.quantity} defaultValue={1} required/></label></div>
      <label className="rg-checkbox"><input name="terms" type="checkbox" required/>I reviewed and accept these lending terms for my organization.</label>
      <p className="rg-hint">Approval adds the equipment owner to the linked community effort so both groups can coordinate the loan.</p>
      <button className="rg-button rg-primary" disabled={busy}>Ask to borrow</button></form></details>:
     <p className="rg-hint">A reviewed organization with an open equipment request can request a loan here.</p>}
   </section>
   {selected.reservations?.map(row=><section key={row.id} className="rg-panel"><h3>{row.borrower_name} · {loanLabels[row.status]}</h3>
    <p><CalendarDays size={14}/> {format(row.starts_at)} to {format(row.ends_at)} · {row.quantity} items</p>
    <button type="button" className="rg-text-button" onClick={()=>onOpportunity(row.target_project)}>Open the linked community effort <ArrowRight size={14}/></button>
    {row.status==='requested'&&<div className="lh-actions">
     {selected.is_owner&&<button className="rg-button rg-primary" disabled={busy} onClick={()=>void mutate('approve',{reservation_id:row.id})}>Approve loan</button>}
     <button className="rg-button" disabled={busy} onClick={()=>void mutate('cancel',{reservation_id:row.id})}>Cancel request</button></div>}
    {row.status==='approved'&&(selected.is_owner?<>
     {row.checkout_ack?conditionForm(row,'checkout','Confirm checkout'):<p>Waiting for the borrower to acknowledge checkout.</p>}
     <button className="rg-button" disabled={busy} onClick={()=>void mutate('release',{reservation_id:row.id})}>Cancel the equipment reservation</button>
    </>:conditionForm(row,'borrower_checkout','Acknowledge checkout'))}
    {!selected.is_owner&&['checked_out','disputed'].includes(row.status)&&conditionForm(row,'borrower_return','Report equipment returned')}
    {selected.is_owner&&row.status==='return_pending'&&conditionForm(row,'confirm_return','Confirm equipment returned')}
    {['checked_out','return_pending'].includes(row.status)&&<details className="rg-advanced"><summary>Report a condition problem</summary>
     {conditionForm(row,'dispute','Open condition review')}</details>}
    <details className="rg-advanced"><summary>Loan history and agreed terms</summary><p>{row.terms}</p><ul>{row.history.map((entry,index)=><li key={index}>
     {entry.stage.replaceAll('_',' ')} · {format(entry.at)}{entry.condition?` · ${entry.condition}`:''}</li>)}</ul></details>
   </section>)}
  </>:<>
   {!inventory?<p role="status">Opening the equipment library…</p>:inventory.items.length?<div className="rg-opportunity-grid">
    {inventory.items.map(item=><button key={item.id} className="rg-panel rg-opportunity-card" onClick={()=>void open(item.id)} disabled={busy}>
     <div className="rg-card-body"><Package size={28}/><h2>{item.title}</h2><p>{item.description}</p><p>{item.organization} · {item.location.city}</p>
      <p>{item.quantity} in inventory · {item.calendar.length} reserved windows</p><span>View availability <ArrowRight size={14}/></span></div></button>)}
   </div>:<section className="rg-panel"><h2>No equipment listings yet</h2><p>Reviewed organizations can list equipment here when they have something available to lend.</p></section>}
  </>}
 </section>;
}
