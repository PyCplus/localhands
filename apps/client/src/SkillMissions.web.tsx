import React,{useEffect,useState} from 'react';
import {CheckCircle2,ClipboardCheck,Clock3,Send} from 'lucide-react';
import type {Microtask,Opportunity,Signup} from './community-api';
import {api} from './api';
import './skill-missions.css';

const modeLabels={remote:'Remote',onsite:'On-site',hybrid:'Hybrid'};
const workLabels={submitted:'Awaiting review',revision_requested:'Revision requested',verified:'Work verified'};
type MissionAction=(name:string,data:unknown,message:string)=>void;

function localDatetime(value:string|null|undefined){
 if(!value)return '';
 const date=new Date(value);
 return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

export function missionData(form:FormData,mode:Microtask['work_mode'],preferred:string[]):Microtask{
 const start=String(form.get('mission-start')||'');
 return {work_mode:mode,deliverable:String(form.get('deliverable')),due_at:new Date(String(form.get('mission-due'))).toISOString(),
  earliest_start:start?new Date(start).toISOString():null,min_minutes:Number(form.get('mission-minutes')),
  checklist:String(form.get('checklist')).split('\n').map(item=>item.trim()).filter(Boolean),preferred_skills:preferred,
  organization_reviewed_skills:form.getAll('organization-reviewed-skills').map(String)};
}

export function MissionFields({initial,mode,onMode,preferred,onPreferred,skills,required}:{initial?:Microtask|null;
 mode:Microtask['work_mode'];onMode:(mode:Microtask['work_mode'])=>void;preferred:string[];
 onPreferred:(skills:string[])=>void;skills:string[];required:string[]}){
 return <fieldset className="lh-mission-fields rg-editor-block"><legend>Describe the work the volunteer must deliver</legend>
  <label className="rg-field">Deliverable<textarea required name="deliverable" minLength={10} maxLength={1000} rows={3}
   defaultValue={initial?.deliverable} placeholder="A printable Spanish version of the one-page pantry flyer"/></label>
  <label className="rg-field">Acceptance checklist<textarea required name="checklist" rows={3} maxLength={1927}
   defaultValue={initial?.checklist.join('\n')} placeholder={'Use the approved pantry hours\nKeep the phone number and address unchanged'}/><small>Enter up to eight checks, one per line. Describe an observable result the host can approve.</small></label>
  <div className="rg-form-grid">
   <label className="rg-field">Work mode<select value={mode} onChange={e=>onMode(e.target.value as Microtask['work_mode'])}>
    {Object.entries(modeLabels).map(([value,label])=><option key={value} value={value}>{label}</option>)}
   </select></label>
   <label className="rg-field">Minimum estimated minutes<input name="mission-minutes" type="number" min={15} max={240} defaultValue={initial?.min_minutes||30} required/></label>
   <label className="rg-field">Earliest start (optional)<input name="mission-start" type="datetime-local" defaultValue={localDatetime(initial?.earliest_start)}/></label>
   <label className="rg-field">Work due<input name="mission-due" type="datetime-local" defaultValue={localDatetime(initial?.due_at)} required/></label>
  </div>
  <span className="rg-field-label">Preferred skills</span>
  <div className="rg-skill-choices">{skills.filter(skill=>!required.includes(skill)).map(skill=><button type="button" key={skill}
   aria-pressed={preferred.includes(skill)} className={preferred.includes(skill)?'selected':''}
   disabled={preferred.length>=10&&!preferred.includes(skill)}
   onClick={()=>onPreferred(preferred.includes(skill)?preferred.filter(item=>item!==skill):[...preferred,skill])}>{skill}</button>)}</div>
  {required.length>0&&<fieldset className="rg-advanced"><legend>Organization review (optional)</legend>
   <p className="rg-hint">Select which required skills your organization will review before confirming a volunteer.</p>
   {required.map(skill=><label className="rg-checkbox" key={skill}><input type="checkbox" name="organization-reviewed-skills" value={skill}
    defaultChecked={initial?.organization_reviewed_skills?.includes(skill)}/>Review {skill}</label>)}
  </fieldset>}
 </fieldset>;
}

export function MissionSummary({opportunity}:{opportunity:Opportunity}){
 const mission=opportunity.microtask;
 if(!mission)return null;
 const timing=new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short',timeZone:opportunity.timezone});
 return <section className="rg-panel lh-mission-summary"><div className="lh-mission-heading"><ClipboardCheck size={22}/><div><h2>What you’ll deliver</h2><p>{mission.deliverable}</p></div></div>
  <div className="lh-mission-time"><Clock3 size={16}/><span>{modeLabels[mission.work_mode]} · {mission.min_minutes}–{opportunity.roles[0]?.minutes} min · Due {timing.format(new Date(mission.due_at))}</span></div>
  {mission.earliest_start&&<p>Work can begin {timing.format(new Date(mission.earliest_start))}.</p>}
  {!!mission.organization_reviewed_skills?.length&&<p>Organization review required for {mission.organization_reviewed_skills.join(', ')}.</p>}
  <h3>How the host reviews it</h3><ul>{mission.checklist.map(item=><li key={item}>{item}</li>)}</ul>
 </section>;
}

type EvidenceRecord={id:string;skill:string;organization:string;volunteer:string|null;valid_until:string;active:boolean};

export function OrganizationSkillReviews(){
 const [items,setItems]=useState<EvidenceRecord[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState<string|null>(null);
 useEffect(()=>{
  const controller=new AbortController();
  api<{items:EvidenceRecord[]}>('/skill-evidence',undefined,controller.signal)
   .then(value=>{if(!controller.signal.aborted)setItems(value.items);})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message);});
  return()=>controller.abort();
 },[]);
 async function revoke(item:EvidenceRecord){
  setBusy(item.id);setError('');
  try{
   await api(`/skill-evidence/${item.id}/revoke`,{});
   setItems(previous=>previous.filter(row=>row.id!==item.id));
  }catch(e){setError((e as Error).message);}
  finally{setBusy(null);}
 }
 if(!items.length&&!error)return null;
 return <section className="rg-panel"><h2>Organization skill reviews</h2>
  <p className="rg-body-copy">A review can help fill future roles at the organization that issued it. Revoke it at any time to stop that reuse.</p>
  {error&&<p className="rg-error" role="alert">{error}</p>}
  {items.map(item=><div key={item.id} className="lh-mission-work">
   <strong>{item.skill} · {item.organization}</strong>{item.volunteer&&<p>Volunteer: {item.volunteer}</p>}
   <p>{item.active?'Valid through ':'Inactive · previously valid through '}{new Date(item.valid_until).toLocaleDateString()}</p>
   <button className="rg-button" disabled={busy!==null} onClick={()=>void revoke(item)}>Revoke review</button>
  </div>)}
 </section>;
}

export function MissionWork({opportunity,signup,busy,host,onAction}:{opportunity:Opportunity;signup:Signup;
 busy:boolean;host?:boolean;onAction:MissionAction}){
 const [checked,setChecked]=useState<string[]>([]),[note,setNote]=useState('');
 const [minutes,setMinutes]=useState(opportunity.roles[0]?.minutes||60);
 const mission=opportunity.microtask!;
 const work=opportunity.mission_work?.[signup.id];
 const latest=work?.updates.at(-1);
 if(!work&&signup.status!=='confirmed')return null;
 const send=(name:string,message:string)=>onAction(name,{signup_id:signup.id,note},message);
 return <div className="lh-mission-work">
  <strong>{work?workLabels[work.status]:host?'Waiting for the deliverable':'Ready to send your work?'}</strong>
  {latest&&<p>{latest.note}</p>}
  {!host&&signup.status==='confirmed'&&(!work||work.status==='revision_requested')&&<form onSubmit={e=>{
   e.preventDefault();send('submit_mission','Work sent to the host for review.');
  }}>
   <label className="rg-field">What did you deliver?<textarea value={note} onChange={e=>setNote(e.target.value)} required minLength={5} maxLength={2000} rows={3}/></label>
   <button className="rg-button rg-primary" disabled={busy}><Send size={14}/>Submit for review</button>
  </form>}
  {host&&work?.status==='submitted'&&signup.status==='confirmed'&&<>
   <form onSubmit={e=>{e.preventDefault();onAction('verify_mission',{signup_id:signup.id,minutes,checklist_confirmed:checked.length===mission.checklist.length},'Deliverable verified and contribution recorded.');}}>
    {mission.checklist.map(item=><label key={item} className="rg-checkbox"><input type="checkbox" checked={checked.includes(item)}
     onChange={e=>setChecked(previous=>e.target.checked?[...previous,item]:previous.filter(value=>value!==item))}/>{item}</label>)}
    <label className="rg-field">Verified minutes<input type="number" min={15} max={240} value={minutes} onChange={e=>setMinutes(Number(e.target.value))} required/></label>
    <button className="rg-button rg-primary" disabled={busy||checked.length!==mission.checklist.length}><CheckCircle2 size={14}/>Approve submitted work</button>
   </form>
   <details className="rg-advanced"><summary>Request changes</summary><form onSubmit={e=>{e.preventDefault();send('revise_mission','Feedback sent to the volunteer.');}}>
    <label className="rg-field">Review feedback<textarea value={note} onChange={e=>setNote(e.target.value)} required minLength={5} maxLength={1000}/></label>
    <button className="rg-button" disabled={busy}>Send feedback</button>
   </form></details>
  </>}
 </div>;
}
