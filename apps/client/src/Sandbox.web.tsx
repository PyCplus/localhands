import React,{useState} from 'react';
import {ArrowRight,ChartNoAxesColumnIncreasing,CheckCircle2,FlaskConical,Gift,Lightbulb,Mail,Plus,Users} from 'lucide-react';
import {api} from './api';
import type {Opportunity} from './community-api';

export type SandboxState={visit_id:string;visit_status:string|null;ballot_saved:boolean;hosted:{id:string;title:string}[];
 neighbors:{id:string;name:string}[];pantry_pledge_pending:boolean;organization_review_pending:boolean;
 mission_id:string;mission_status:string|null;delivery_id:string|null;delivery_status:string|null;
 kit_drive_id:string|null;delivery_driver_pending:boolean;delivery_dropoff_recorded:boolean;equipment_id:string|null;equipment_status:string|null;equipment_checkout_ack:boolean;
 crew_event_id:string|null;outcome_project_id:string|null;staff_event_id:string|null;staff_status:string|null;staff_role:string|null;connected_campaign_id:string|null;connected_preparation_id:string|null;connected_preparation_status:string|null;connected_notebook_gap:number;contribution_campaign_id:string|null;contribution_pending:boolean;contribution_received:boolean;contribution_packed:number;recovery_event_id:string|null;recovery_stage:string|null;recovery_has_pending_invite:boolean;partner_campaign_id:string|null;partner_link_status:string|null;waitlist_event_id:string|null;waitlist_stage:string|null};
export type SandboxTemplate='pantry'|'garden'|'coding';
export const scenarios=[
 {id:'pantry',title:'Pantry sorting day',skill:'Logistics',category:'Food & essentials',venue:'Claremont Community Pantry',
  purpose:'Sort incoming grocery donations and prepare bags for neighbors picking up food.',
  role:'Intake coordinator',description:'Organize incoming donations and keep the packing team supplied.'},
 {id:'garden',title:'Community garden repair',skill:'Carpentry',category:'Environment',venue:'Maple Street Community Garden',
  purpose:'Repair raised garden beds and prepare the paths so neighbors can use the garden.',
  role:'Garden bed repair lead',description:'Use hand tools to secure raised beds and show helpers how to work safely.'},
 {id:'coding',title:'Free coding workshop',skill:'Programming',category:'Education',venue:'Claremont Library',
  purpose:'Help local students write their first computer program in a free library workshop.',
  role:'Coding mentor',description:'Help beginners debug their first exercises and demonstrate basic programming.'},
] as const;

export function SandboxStart({onClose,onStart}:{onClose:()=>void;onStart:()=>void}) {
 const [error,setError]=useState(''),[busy,setBusy]=useState(false);
 return <form onSubmit={async e=>{
  e.preventDefault();if(busy)return;
  const name=String(new FormData(e.currentTarget).get('name')||'').trim()||'Demo Neighbor';
  setBusy(true);setError('');
  try{await api('/sandbox/start',{name});onStart();}
  catch(e){setError((e as Error).message);setBusy(false);}
 }}>
  <p className="rg-body-copy">Start instantly with a private practice account and fictional neighbors. No email or password is required.</p>
  <label className="rg-field">Display name (optional)<input name="name" maxLength={60} placeholder="Demo Neighbor"/></label>
  {error&&<div className="rg-error" role="alert">{error}</div>}
  <div className="lh-actions"><button className="rg-button rg-primary" disabled={busy}><FlaskConical size={16}/>{busy?'Opening your sandbox…':'Enter the sandbox'}</button>
   <button className="rg-button" type="button" onClick={onClose}>Back</button></div>
 </form>;
}

export function SandboxGuide({progress,busy,onVisit,onMission,onIdeas,onInbox,onImpact,onRank,onPeople,onOpen,onTemplate,onAdvance,onExit,onMap,onMine,onResults}:{
 progress:SandboxState;busy:boolean;onVisit:()=>void;onMission:()=>void;onIdeas:()=>void;onInbox:()=>void;onImpact:()=>void;onRank:()=>void;onPeople:()=>void;
 onOpen:(id:string)=>void;onTemplate:(template:SandboxTemplate)=>void;onAdvance:(action:string)=>void;onExit:()=>void;onMap:()=>void;onMine?:()=>void;onResults?:()=>void;
}) {
 const [choice,setChoice]=useState('volunteer');
 const choices=[['volunteer','Help at the pantry',onVisit],['supplies','Bring supplies together',()=>onAdvance('setup_contribution_campaign')],['recovery','Keep an event covered',()=>onAdvance('setup_recovery_rehearsal')],['map','Find nearby needs',onMap],['ideas','Shape a community idea',onIdeas],['crew','Volunteer with friends',()=>onAdvance('setup_crew')],['equipment','Borrow equipment',()=>onAdvance('setup_equipment')],['hosting','Host a garden day',()=>onTemplate('garden')],['skills','Contribute a skill',onMission],['kits','Assemble school kits',()=>onAdvance('setup_school_kit_drive')],['transport','Coordinate a donation pickup',()=>onAdvance('setup_delivery')],['waitlist','Try a recurring shift',()=>onAdvance('setup_recurring_waitlist')],['staff','Share event-day responsibilities',()=>onAdvance('setup_event_staff')],['partners','Work with a partner organization',()=>onAdvance('setup_partner_coordination')],['results','Review a community result',()=>onAdvance('setup_outcome_review')]] as const;
 return <section><p>What would you like to try? Everyone here is fictional, so feel free to explore.</p><label className="rg-field">Choose a scenario<select value={choice} onChange={e=>setChoice(e.target.value)}>{choices.map(([id,title])=><option key={id} value={id}>{title}</option>)}</select></label><div className="lh-actions"><button className="rg-button rg-primary" disabled={busy} onClick={()=>choices.find(([id])=>id===choice)?.[2]()}>Try this scenario <ArrowRight size={14}/></button>
 {progress.visit_status==='requested'&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('host_reply')}>Let the host confirm my place</button>}
 {progress.visit_status==='confirmed'&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('verify_visit')}>Let the host verify my time</button>}
 {progress.contribution_pending&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('contribution_host_receive')}>Let the library receive my items</button>}
 {progress.contribution_received&&!progress.contribution_pending&&!progress.contribution_packed&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('contribution_host_pack')}>Let the team finish the kits</button>}
 {progress.recovery_stage==='ready'&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('recovery_cancel_specialist')}>Try a volunteer cancellation</button>}
 {progress.recovery_has_pending_invite&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('recovery_invitee_accept')}>Let the invited neighbor accept</button>}
 <button className="rg-text-button" onClick={onExit}>Leave sandbox</button></div></section>;
}

export function SandboxHost({opportunity,busy,onAdvance}:{opportunity:Opportunity;busy:boolean;onAdvance:(action:string)=>void}) {
 const rows=opportunity.host?.role_signups||[];
 const confirmed=rows.some(r=>r.status==='confirmed');
 const skilled=rows.some(r=>r.status==='confirmed'&&opportunity.roles.some(role=>role.id===r.role_id&&role.skills.length));
 const canFinish=confirmed&&Boolean(opportunity.starts_at&&new Date(opportunity.starts_at)>new Date());
 return <section className="rg-panel lh-sandbox-host"><h3><FlaskConical size={17}/> Practice with fictional volunteers</h3>
  <p>Let fictional volunteers take their turn, then review their responses in the hosting panel.</p>
  {opportunity.priority_id&&<p>To practice earning the organizer badge, choose Move practice time past the event. Approve attendance in the Host tab, then record and publish the outcome linked to the community priority.</p>}
  <div className="lh-actions">
   <button className="rg-button" disabled={busy} onClick={()=>onAdvance('staff_invitee_reply')}>Let a teammate accept a staff offer</button>
   {!rows.length&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('send_signups')}>Send practice signups</button>}
   {skilled&&!rows.some(r=>r.status==='withdrawn')&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('cancel_specialist')}>Simulate a skilled volunteer canceling</button>}
   {!!opportunity.host?.role_invitations?.length&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('reply_to_invitation')}>Let the invited volunteer respond</button>}
   {canFinish&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('wrap_hosted_event')}>Move practice time past the event</button>}
  </div>
 </section>;
}

export function SandboxWelcome({actor,onTour,onScenario}:{actor:string;onTour:()=>void;onScenario:()=>void}){
 const key='localhands.sandbox.welcome.v3.'+actor;
 const [closed,setClosed]=useState(()=>{try{return sessionStorage.getItem(key)==='1'}catch{return false}});
 const dismiss=()=>{try{sessionStorage.setItem(key,'1')}catch{}setClosed(true)};
 if(closed)return null;
 return <section className="lh-sandbox-welcome" aria-label="Welcome to the sandbox"><h2>Make yourself at home.</h2><p>Everyone here is fictional. Try a scenario, take an optional tour, or explore on your own.</p><div className="lh-actions"><button className="rg-button rg-primary" onClick={()=>{dismiss();onTour()}}>Start interactive tour</button><button className="rg-button" onClick={()=>{dismiss();onScenario()}}>Try a scenario</button><button className="rg-text-button" onClick={dismiss}>Explore freely</button></div></section>;
}
export function SandboxPracticeActions({progress:p,detailId,busy,onAdvance}:{progress:SandboxState;detailId:string;busy:boolean;onAdvance:(name:string)=>void}){
 const visit=detailId===p.visit_id,kit=detailId===p.contribution_campaign_id,recovery=detailId===p.recovery_event_id;
 if(!visit&&!kit&&!recovery)return null;
 return <section className="lh-practice-strip" data-tour-id="practice-actions" aria-label="Fictional neighbors’ turns"><p><strong>Fictional neighbors’ turns</strong><br/>Try the other side of this community activity.</p>
 {visit&&p.visit_status==='requested'&&<button data-tour-id="demo-host-confirm" className="rg-button" disabled={busy} onClick={()=>onAdvance('host_reply')}>Simulate organizer approval</button>}
 {visit&&p.visit_status==='confirmed'&&<button data-tour-id="demo-host-verify" className="rg-button" disabled={busy} onClick={()=>onAdvance('verify_visit')}>Simulate host verification</button>}
 {visit&&!p.visit_status&&<small>Request a role first, then let the host respond here.</small>}
 {visit&&p.visit_status==='attended'&&<small>Practice time verified.</small>}
 {kit&&p.contribution_pending&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('contribution_host_receive')}>Let the library receive my items</button>}
 {kit&&p.contribution_received&&!p.contribution_pending&&!p.contribution_packed&&<button className="rg-button" disabled={busy} onClick={()=>onAdvance('contribution_host_pack')}>Let the team check the kits</button>}
 {kit&&!p.contribution_pending&&!p.contribution_received&&<small>Review and offer a contribution plan, then simulate receipt here.</small>}
 {recovery&&p.recovery_stage==='ready'&&<button data-tour-id="demo-recovery-cancel" className="rg-button" disabled={busy} onClick={()=>onAdvance('recovery_cancel_specialist')}>Simulate a cancellation</button>}
 {recovery&&p.recovery_has_pending_invite&&<button data-tour-id="demo-recovery-accept" className="rg-button" disabled={busy} onClick={()=>onAdvance('recovery_invitee_accept')}>Simulate volunteer acceptance</button>}
 {recovery&&p.recovery_stage==='replaced'&&<small>Replacement accepted; other commitments preserved.</small>}
 </section>;
}
