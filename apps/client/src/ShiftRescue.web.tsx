import React,{useState} from 'react';
import {Clock3,LifeBuoy} from 'lucide-react';
import {categories,type Opportunity,type ShortNotice} from './community-api';

type Policy={enabled:boolean;window_hours:number;response_minutes:number};
type Candidate={id:string;name:string;reason:string;respond_by:string};
type Incident={id:string;role_id:string;target:number;accepted:number;status:'open'|'stopped'|'filled'|'unfilled';
 filled_at:string|null;opened_at:string;responses:Record<string,number>;
 search:{revision:number;profiles_checked:number;truncated:boolean;candidates:Candidate[]}|null};
export type ShiftRescueView={eligible:boolean;configured:Policy;incidents:Incident[]};

export function ShortNoticeSettings({value,onChange,disabled}:{value:ShortNotice;onChange:(value:ShortNotice)=>void;disabled:boolean}){
 const timezone=Intl.DateTimeFormat().resolvedOptions().timeZone;
 const set=(patch:Partial<ShortNotice>)=>onChange({...value,...patch});
 const times=Array.from({length:24},(_,hour)=>hour);
 return <fieldset className="rg-editor-block lh-mission-fields" disabled={disabled}>
  <legend>Short-notice help</legend>
  <label className="rg-checkbox"><input type="checkbox" checked={value.enabled}
   onChange={e=>set({enabled:e.target.checked,timezone})}/>Let hosts invite me to cover a canceled shift</label>
  {value.enabled&&<>
   <p>Invitations appear in your LocalHands inbox. Your matching location and travel radius still apply.</p>
   <span className="rg-field-label">Causes I can cover at short notice</span>
   <div className="rg-skill-choices">{categories.map(category=><button type="button" key={category}
    aria-pressed={value.categories.includes(category)} className={value.categories.includes(category)?'selected':''}
    onClick={()=>set({categories:value.categories.includes(category)?value.categories.filter(c=>c!==category):[...value.categories,category]})}>{category}</button>)}</div>
   <div className="rg-form-grid">
    <label className="rg-field">Minimum notice I need before a shift (minutes)<input type="number" min={15} max={720} required
     value={value.notice_minutes} onChange={e=>set({notice_minutes:Number(e.target.value)})}/></label>
    <label className="rg-field">Travel time to allow between commitments (minutes)<input type="number" min={0} max={180} required
     value={value.travel_minutes} onChange={e=>set({travel_minutes:Number(e.target.value)})}/></label>
    <label className="rg-field">Invitations per day<input type="number" min={1} max={5} required
     value={value.daily_limit} onChange={e=>set({daily_limit:Number(e.target.value)})}/></label>
    <label className="rg-field">Invitations per week<input type="number" min={1} max={15} required
     value={value.weekly_limit} onChange={e=>set({weekly_limit:Number(e.target.value)})}/></label>
   </div>
   <label className="rg-checkbox"><input type="checkbox" checked={value.quiet_start!==null}
    onChange={e=>set(e.target.checked?{quiet_start:22,quiet_end:8,timezone}:{quiet_start:null,quiet_end:null})}/>Set quiet hours</label>
   {value.quiet_start!==null&&<div className="rg-form-grid">
    <label className="rg-field">Quiet hours start<select value={value.quiet_start} onChange={e=>set({quiet_start:Number(e.target.value)})}>
     {times.map(hour=><option key={hour} value={hour}>{String(hour).padStart(2,'0')}:00</option>)}</select></label>
    <label className="rg-field">Quiet hours end<select value={value.quiet_end??8} onChange={e=>set({quiet_end:Number(e.target.value)})}>
     {times.map(hour=><option key={hour} value={hour}>{String(hour).padStart(2,'0')}:00</option>)}</select></label>
    <small>{value.timezone.replaceAll('_',' ')}</small>
   </div>}
  </>}
 </fieldset>;
}

const statusLabels={open:'Finding coverage',filled:'Replacement confirmed',stopped:'Rescue stopped',unfilled:'Shift started with an open place'};

export function ShiftRescuePanel({opportunity,view,busy,onAction}:{opportunity:Opportunity;view:ShiftRescueView;
 busy:boolean;onAction:(action:string,data:unknown,message:string)=>void}){
 const [policy,setPolicy]=useState(view.configured);
 function apply(enabled:boolean){
  onAction('configure_shift_rescue',{...policy,enabled},enabled?'Shift Rescue is ready.':'Shift Rescue stopped.');
 }
 return <section className="rg-panel lh-mission-summary">
  <div className="lh-mission-heading"><LifeBuoy size={22}/><div><h2>Shift Rescue</h2>
   <p>Cover a released place with a qualified volunteer who has opted into short-notice invitations.</p></div></div>
  {view.eligible? <>
   <div className="rg-form-grid">
    <label className="rg-field">Watch for cancellations within<select value={policy.window_hours}
     onChange={e=>setPolicy(value=>({...value,window_hours:Number(e.target.value)}))}>
     {[4,12,24,48,72].map(hours=><option key={hours} value={hours}>{hours} hours</option>)}</select></label>
    <label className="rg-field">Maximum time to respond<select value={policy.response_minutes}
     onChange={e=>setPolicy(value=>({...value,response_minutes:Number(e.target.value)}))}>
     {[10,15,30,60,120].map(minutes=><option key={minutes} value={minutes}>{minutes} minutes</option>)}</select></label>
   </div>
   <button className="rg-button rg-primary" disabled={busy} onClick={()=>apply(true)}>{view.configured.enabled?'Save Shift Rescue settings':'Enable Shift Rescue'}</button>
  </>:<p className="rg-hint">Enable this for a future public event at a reviewed organization’s public venue.</p>}
  {view.configured.enabled&&<button className="rg-button" disabled={busy} onClick={()=>apply(false)}>Stop Shift Rescue</button>}
  {view.configured.enabled&&!view.incidents.length&&<p className="rg-hint">When a confirmed volunteer cancels, review replacement suggestions here and choose whom to invite.</p>}
  {view.incidents.map(incident=>{
   const remaining=Math.max(0,incident.target-incident.accepted);
   const active=incident.responses.invited||0;
   const fresh=incident.search?.revision===opportunity.revision;
   return <article key={incident.id} className="lh-mission-work">
    <h3>{opportunity.roles.find(role=>role.id===incident.role_id)?.title||'Volunteer role'} · {statusLabels[incident.status]}</h3>
    <p>{incident.accepted} confirmed · {remaining} rescue {remaining===1?'place':'places'} open</p>
    {Boolean(Object.keys(incident.responses).length)&&<p>{active} awaiting reply · {incident.responses.accepted||0} accepted · {(incident.responses.expired||0)+(incident.responses.declined||0)+(incident.responses.canceled||0)} closed offers</p>}
    {incident.status==='open'&&view.eligible&&<>
     <button className="rg-button" disabled={busy||active>=remaining} onClick={()=>onAction('search_shift_rescue',{rescue_id:incident.id},'Eligible backups updated.')}>
      Find eligible backups</button>
     {fresh&&incident.search?.candidates.length===0&&<p>No volunteers in the searched pool meet the current skills and short-notice requirements.</p>}
     {fresh&&incident.search?.truncated&&<p className="rg-hint">The search used a limited volunteer pool.</p>}
     {fresh&&incident.search?.candidates.map(candidate=><div className="lh-mission-work" key={candidate.id}>
      <strong>{candidate.name}</strong><p>{candidate.reason}</p>
      <p className="lh-mission-time"><Clock3 size={15}/> Proposed response deadline {new Date(candidate.respond_by).toLocaleString()}</p>
      <button className="rg-button" disabled={busy||active>=remaining} onClick={()=>onAction('invite_volunteer',{rescue_id:incident.id,proposal_id:candidate.id},'Backup invitation sent to their inbox.')}>
       Invite {candidate.name}</button>
     </div>)}
    </>}
   </article>;
  })}
 </section>;
}
