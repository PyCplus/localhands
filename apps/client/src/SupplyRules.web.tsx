import React,{useState} from 'react';
import type {Pledge,Supply,SupplyPolicy,SupplyProgress} from './community-api';

type OnAction=(action:string,data:unknown,message:string)=>void;

export function AcceptanceRules({policy}:{policy:SupplyPolicy}){
 return <div className="lh-supply-rules">
  <strong>What this organization accepts</strong>
  <ul><li>Clean, uncontaminated items</li>
   {policy.new_only&&<li>New and unused</li>}{policy.unopened&&<li>Unopened</li>}
   {policy.original_packaging&&<li>In original packaging</li>}
   {policy.minimum_days!==null&&<li>At least {policy.minimum_days} days before the labeled date</li>}
  </ul>
  <p><strong>Drop-off</strong> · {policy.collection_hours}</p>
  {!!policy.substitutions.length&&<p><strong>Alternatives for review</strong> · {policy.substitutions.join(', ')}</p>}
 </div>;
}

export function ItemOfferFields({supply,namePrefix='',requestedOnly=false}:{supply:Supply;namePrefix?:string;requestedOnly?:boolean}){
 const [variant,setVariant]=useState('requested');
 const policy=supply.acceptance;
 if(!policy)return null;
 return <fieldset className="lh-mission-fields rg-editor-block"><legend>{requestedOnly?supply.title+' checklist':'Check your items'}</legend>
  <AcceptanceRules policy={policy}/>
  {requestedOnly?<input type="hidden" name={namePrefix+'variant'} value="requested"/>:<label className="rg-field">What are you offering?<select name={namePrefix+'variant'} value={variant} onChange={e=>setVariant(e.target.value)}>
   <option value="requested">The requested item</option>
   {!!policy.substitutions.length&&<option value="substitution">A listed alternative</option>}
   <option value="other">Ask about a different item</option>
  </select></label>}
  {variant==='substitution'&&<label className="rg-field">Choose the alternative<select name={namePrefix+'offered_item'} required>
   <option value="">Choose an item</option>{policy.substitutions.map(item=><option key={item}>{item}</option>)}</select></label>}
  {variant==='other'&&<label className="rg-field">Name and size of offered item<input name={namePrefix+'offered_item'} required minLength={3} maxLength={100}/></label>}
  <label className="rg-field">Condition<select name={namePrefix+'condition'} required defaultValue="">
   <option value="">Choose condition</option><option value="new">New and unused</option>
   {!policy.new_only&&<option value="used">Used and in good condition</option>}</select></label>
  <label className="rg-checkbox"><input name={namePrefix+'clean'} type="checkbox" required/>The items are clean and uncontaminated.</label>
  {policy.unopened&&<label className="rg-checkbox"><input name={namePrefix+'unopened'} type="checkbox" required/>All items are unopened.</label>}
  {policy.original_packaging&&<label className="rg-checkbox"><input name={namePrefix+'original_packaging'} type="checkbox" required/>All items are in their original packaging.</label>}
  {policy.minimum_days!==null&&<label className="rg-field">Earliest expiry or best-before date on any item offered<input name={namePrefix+'expires_on'} type="date" required/></label>}
  {variant!=='requested'&&<p className="rg-hint">Wait for approval before bringing a substitute. Your offer will not reserve any of the requested quantity until the organization approves it.</p>}
 </fieldset>;
}

export function pledgeOffer(form:FormData,policy:SupplyPolicy|undefined,prefix=''){
 if(!policy)return undefined;
 return {version:policy.version,variant:form.get(prefix+'variant'),offered_item:form.get(prefix+'offered_item')||'',condition:form.get(prefix+'condition'),
  clean:form.has(prefix+'clean'),unopened:form.has(prefix+'unopened'),original_packaging:form.has(prefix+'original_packaging'),
  expires_on:form.get(prefix+'expires_on')||null};
}

export function SupplyLedger({progress,unit}:{progress:SupplyProgress;unit:string}){
 return <div className="resource-quantity lh-supply-ledger"><span><b>{progress.received}/{progress.quantity??'–'}</b> {unit} received</span>
  <span><b>{progress.unreviewed_pledged??progress.pledged}</b> pledged</span>
  {!!progress.awaiting_review&&<span><b>{progress.awaiting_review}</b> awaiting review</span>}
  {!!progress.approved&&<span><b>{progress.approved}</b> approved</span>}
  {!!progress.in_transit&&<span><b>{progress.in_transit}</b> in transit</span>}
  {!!progress.custody_exception&&<span><b>{progress.custody_exception}</b> awaiting review of items in transit</span>}
  {!!progress.rejected&&<span><b>{progress.rejected}</b> rejected</span>}
  <span><b>{progress.available}</b> available to pledge</span>
 </div>;
}

export function SupplyPolicyEditor({supply,busy,onAction}:{supply:Supply;busy:boolean;onAction:OnAction}){
 const p=supply.acceptance;
 return <details className="rg-advanced"><summary>{supply.title} · {p?`Rules version ${p.version}`:'Set acceptance rules'}</summary>
  <form key={p?.version||0} onSubmit={event=>{
   event.preventDefault();const f=new FormData(event.currentTarget);
   const days=String(f.get('days')||'');
   onAction('set_supply_policy',{supply_id:supply.id,policy:{collection_hours:String(f.get('hours')||''),
    new_only:f.has('new_only'),unopened:f.has('unopened'),original_packaging:f.has('original_packaging'),
    minimum_days:days?Number(days):null,substitutions:String(f.get('substitutions')||'').split('\n').map(item=>item.trim()).filter(Boolean)}},
   'The updated item rules are available to donors.');
  }}>
   <label className="rg-field">Drop-off hours and instructions<input name="hours" required minLength={5} maxLength={240} defaultValue={p?.collection_hours}/></label>
   <label className="rg-checkbox"><input name="new_only" type="checkbox" defaultChecked={p?.new_only}/>Require new, unused items</label>
   <label className="rg-checkbox"><input name="unopened" type="checkbox" defaultChecked={p?.unopened}/>Require unopened items</label>
   <label className="rg-checkbox"><input name="original_packaging" type="checkbox" defaultChecked={p?.original_packaging}/>Require original packaging</label>
   <label className="rg-field">Minimum days before labeled date (optional)<input name="days" type="number" min={0} max={730} defaultValue={p?.minimum_days??''}/></label>
   <label className="rg-field">Alternatives you can review<textarea name="substitutions" maxLength={807} defaultValue={p?.substitutions.join('\n')} placeholder="One alternative per line"/></label>
   <button className="rg-button rg-primary" disabled={busy}>Save item rules</button>
  </form>
 </details>;
}

export function PledgeReview({pledge,busy,open,onAction}:{pledge:Pledge;busy:boolean;open:boolean;onAction:OnAction}){
 if(pledge.status!=='review_pending')return null;
 return <form className="lh-supply-rules" onSubmit={event=>{
  event.preventDefault();onAction('approve_pledge',{pledge_id:pledge.id,verified_compatibility:true},'The alternative was approved and reserved.');
 }}>
  <p>Alternative proposed: {pledge.item_offer?.offered_item}</p>
  <label className="rg-checkbox"><input type="checkbox" required/>We can use this alternative and have room for it.</label>
  <div className="lh-actions">
   <button className="rg-button rg-primary" disabled={busy||!open}>Approve alternative</button>
   <button type="button" className="rg-button" disabled={busy} onClick={()=>onAction('decline_pledge',{pledge_id:pledge.id},'The donor was notified.')}>Decline offer</button>
  </div>
 </form>;
}

export function RejectAtReceipt({pledge,busy,onAction}:{pledge:Pledge;busy:boolean;onAction:OnAction}){
 return <details className="rg-advanced"><summary>Record rejected items</summary>
  <form onSubmit={event=>{
   event.preventDefault();const f=new FormData(event.currentTarget);
   onAction('fulfill',{pledge_id:pledge.id,quantity:Number(f.get('accepted')),rejected:Number(f.get('rejected')),
    rejection_reason:String(f.get('reason'))},'Accepted and rejected quantities recorded.');
  }}><div className="rg-form-grid">
   <label className="rg-field">Accepted units<input name="accepted" type="number" min={0} max={pledge.quantity} defaultValue={0} required/></label>
   <label className="rg-field">Rejected units<input name="rejected" type="number" min={1} max={pledge.quantity} required/></label>
  </div><label className="rg-field">Reason shared with the donor<textarea name="reason" minLength={5} maxLength={400} required rows={2}/></label>
   <button className="rg-button" disabled={busy}>Save quantities received and rejected</button>
  </form>
 </details>;
}
