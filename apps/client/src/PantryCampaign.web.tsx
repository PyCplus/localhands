import React from 'react';
import {ArrowRight,Package,Users} from 'lucide-react';
import type {Opportunity,PantryCampaign} from './community-api';

type Action=(name:string,data:unknown,message:string)=>void;

export function PantryCampaignPanel({campaign,onOpen}:{campaign:PantryCampaign;onOpen:(tab:'supplies'|'roles',id:string)=>void}){
 return <section className="rg-panel lh-mission-summary" aria-label="Pantry campaign readiness">
  <h2>{campaign.title}</h2>
  <div className="rg-form-grid">
   <div className="lh-mission-work"><h3><Package size={17}/> Supplies</h3><ul>{campaign.supplies.map(item=><li key={item.id}>
    <button type="button" className="rg-text-button" onClick={()=>onOpen('supplies',item.id)}>{item.title} <ArrowRight size={14}/></button>
    <p>{item.received} of {item.requested} {item.unit} received</p></li>)}</ul></div>
   <div className="lh-mission-work"><h3><Users size={17}/> Volunteer roles</h3><ul>{campaign.roles.map(role=><li key={role.id}>
    <button type="button" className="rg-text-button" onClick={()=>onOpen('roles',role.id)}>{role.title} <ArrowRight size={14}/></button>
    <p>{role.closed?'Closed':`${role.confirmed} of ${role.places} confirmed`}{role.verified>0?` · ${role.verified} completed`:''}</p></li>)}</ul></div>
  </div>
 </section>;
}

export function PantryCampaignHost({opportunity,busy,onAction}:{opportunity:Opportunity;busy:boolean;onAction:Action}){
 const config=opportunity.host?.campaign_setup;
 const enabled=opportunity.host?.can_manage_pantry_campaign;
 const supplies=opportunity.supplies.filter(supply=>supply.kind==='donate');
 if((!enabled||!supplies.length||!opportunity.roles.length)&&!config)return null;
 return <section className="rg-panel lh-mission-summary"><h2>Pantry campaign</h2>
  <p>Select supply requests and volunteer roles to track together in one pantry campaign. Each request keeps its own quantity and status.</p>
  {enabled&&<details className="rg-advanced"><summary>{config?'Edit campaign links':'Connect supplies and volunteer roles'}</summary>
   <form key={JSON.stringify(config)} onSubmit={event=>{
    event.preventDefault();const f=new FormData(event.currentTarget);
    onAction('set_pantry_campaign',{title:f.get('title'),supply_ids:f.getAll('supply'),role_ids:f.getAll('role')},'Pantry campaign updated.');
   }}>
    <label className="rg-field">Campaign name<input name="title" defaultValue={config?.title||opportunity.title} minLength={3} maxLength={100} required/></label>
    <div className="rg-form-grid">
     <fieldset className="rg-editor-block lh-mission-fields"><legend>Donation lines</legend>{supplies.map(item=><label key={item.id} className="rg-checkbox">
      <input name="supply" value={item.id} type="checkbox" defaultChecked={config?.supply_ids.includes(item.id)}/>{item.title}</label>)}</fieldset>
     <fieldset className="rg-editor-block lh-mission-fields"><legend>Volunteer roles</legend>{opportunity.roles.map(role=><label key={role.id} className="rg-checkbox">
      <input name="role" value={role.id} type="checkbox" defaultChecked={config?.role_ids.includes(role.id)}/>{role.title}</label>)}</fieldset>
    </div>
    <button className="rg-button rg-primary" disabled={busy}>Save pantry campaign</button>
   </form>
  </details>}
  {config&&<button className="rg-button" disabled={busy} onClick={()=>onAction('remove_pantry_campaign',{},'Campaign links removed.')}>Remove campaign links</button>}
 </section>;
}
