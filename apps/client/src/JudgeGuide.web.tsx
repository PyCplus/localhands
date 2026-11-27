import React,{useEffect,useRef,useState} from 'react';
import {ArrowLeft,ArrowRight,CheckCircle2,FlaskConical} from 'lucide-react';
import type {SandboxState} from './Sandbox.web';

const chapters=[
 {label:'Discover',title:'Find a neighborhood need',note:'Start in Claremont. A fictional pantry needs welcoming volunteers and supplies. Open the map, then select a request to see the missing pieces.',proof:'One place to find published needs for people and goods.'},
 {label:'Volunteer',title:'Help at the pantry',note:'Open the welcome table role and request a place. Then take the fictional host’s turn here to approve it.',proof:'An application becomes a commitment only after the host approves.'},
 {label:'Unlock',title:'See what your supplies could unlock',note:'Next, help the fictional library prepare five welcome kits. Choose “Combine items.” Try 3 notebook sets on their own, then add 3 pencil sets. See what changes before offering anything.',proof:'The recipe uses received, available stock. A projection is not a completed result.'},
 {label:'Recover',title:'Recover after a cancellation',note:'Try the garden’s staffing rehearsal: cancel one specialist, review a suggested backup in Host, and send an invitation. Then let that fictional volunteer accept.',proof:'Existing commitments stay protected. A suggested replacement still chooses whether to help.'},
 {label:'Verify',title:'Verify the work',note:'Return to your pantry contribution. Simulate the host reviewing actual service, then open your Service Passport to see the approved record.',proof:'Only host-reviewed service counts. Arrival, applications and promises are separate.'},
 {label:'Explore',title:'Keep the good going',note:'Explore how LocalHands connects a need, a contribution and a reviewed result. These are fictional practice records in your private demo workspace.',proof:'Try more tools here, or return to the main site to create your own account.'},
];

export default function JudgeGuide({sandbox,busy,onOpen,onAdvance,onMap,onHours,onExit,onReplay,onExplore,onTutorial}:{
 sandbox:SandboxState;busy:boolean;onOpen:(id:string,tab:string,target?:string)=>void;
 onAdvance:(action:string,id?:string)=>void;onMap:()=>void;onHours:()=>void;
 onExit:()=>void;onReplay:()=>void;onExplore:()=>void;onTutorial:()=>void;
}){
 function readChapter(){
  const requested=Number(new URLSearchParams(window.location.search).get('chapter'));
  return Number.isInteger(requested)&&requested>=0&&requested<chapters.length?requested:0;
 }
 const [step,setStep]=useState(readChapter);
 const heading=useRef<HTMLHeadingElement>(null);
 const initial=useRef(true);
 useEffect(()=>{
  const restore=()=>setStep(readChapter());
  window.addEventListener('popstate',restore);
  return()=>window.removeEventListener('popstate',restore);
 },[]);
 useEffect(()=>{
  if(initial.current){initial.current=false;return}
  heading.current?.focus({preventScroll:true});
  document.getElementById('lh-judge-guide')?.scrollIntoView({block:'start'});
 },[step]);
 function visitStep(next:number){
  const url=new URL(window.location.href);
  url.searchParams.set('chapter',String(next));
  window.history.pushState(window.history.state,'',url);
  setStep(next);
 }
 const {title,note,proof}=chapters[step];
 const confirmed=['confirmed','attended'].includes(sandbox.visit_status||'');
 const attended=sandbox.visit_status==='attended';
 const action=(label:string,run:()=>void,primary=true)=><button type="button" className={'rg-button'+(primary?' rg-primary':'')} disabled={busy} onClick={run}>{label}<ArrowRight size={14}/></button>;
 return <>
  <nav className="lh-judge-rail" aria-label="Judge tour navigation">
   <span><FlaskConical size={16}/><strong>Fictional demo</strong><span>{step+1} / {chapters.length}</span></span>
   <div><button type="button" className="rg-button" aria-label="Previous chapter" disabled={busy||step===0} onClick={()=>visitStep(step-1)}><ArrowLeft size={15}/><span>Back</span></button>
    {step<chapters.length-1?<button type="button" className="rg-button rg-primary" disabled={busy} onClick={()=>visitStep(step+1)}>Next chapter <ArrowRight size={15}/></button>:
     <button type="button" className="rg-button" disabled={busy} onClick={onExit}>Exit demo</button>}</div>
  </nav>
  <section id="lh-judge-guide" className="rg-panel lh-judge-guide" aria-labelledby="lh-judge-chapter" aria-busy={busy}>
   <div className="lh-judge-eyebrow"><span className="rg-kicker">A NEED. A CONTRIBUTION. A RESULT.</span><span>About 90 seconds · go at your own pace</span></div>
   <ol className="lh-judge-chapters" aria-label="Demo chapters">{chapters.map((chapter,index)=><li key={chapter.label}>
    <button type="button" aria-current={step===index?'step':undefined} disabled={busy} onClick={()=>visitStep(index)}><span>{index+1}</span>{chapter.label}</button>
   </li>)}</ol>
   <h2 id="lh-judge-chapter" ref={heading} tabIndex={-1}>{title}</h2>
   <p className="lh-judge-description">{note}</p>
   <div className="lh-judge-proof"><CheckCircle2 size={16}/><p>{proof}</p></div>
   <div className="lh-actions lh-judge-primary">
    {step===0&&action('Open resource map',onMap)}
    {step===1&&<>
     {sandbox.visit_status==='requested'&&action('Let the host confirm',()=>onAdvance('host_reply',sandbox.visit_id))}
     {action(confirmed?'View confirmed pantry role':'Open pantry roles',()=>onOpen(sandbox.visit_id,'roles','role-welcome'),sandbox.visit_status!=='requested')}
     {confirmed&&<span className="lh-judge-status" role="status"><CheckCircle2 size={16}/>Practice place confirmed</span>}
    </>}
    {step===2&&action('Open contribution preview',()=>sandbox.contribution_campaign_id?onOpen(sandbox.contribution_campaign_id,'mission','lh-what-your-help-unlocks'):onAdvance('setup_contribution_campaign'))}
    {step===3&&<>
     {!sandbox.recovery_event_id&&action('Open recovery rehearsal',()=>onAdvance('setup_recovery_rehearsal'))}
     {sandbox.recovery_stage==='ready'&&action('Simulate specialist cancellation',()=>onAdvance('recovery_cancel_specialist'))}
     {sandbox.recovery_event_id&&sandbox.recovery_stage==='canceled'&&!sandbox.recovery_has_pending_invite&&action('Find and invite a backup',()=>onOpen(sandbox.recovery_event_id!,'host'))}
     {sandbox.recovery_has_pending_invite&&action('Let the backup accept',()=>onAdvance('recovery_invitee_accept'))}
     {sandbox.recovery_stage==='replaced'&&<><span className="lh-judge-status" role="status"><CheckCircle2 size={16}/>Backup confirmed; existing commitment preserved</span>{action('View recovered coverage',()=>onOpen(sandbox.recovery_event_id!,'mission'))}</>}
    </>}
    {step===4&&<>
     {!confirmed&&sandbox.visit_status!=='requested'&&action('First, request a pantry role',()=>{visitStep(1);onOpen(sandbox.visit_id,'roles','role-welcome')})}
     {sandbox.visit_status==='requested'&&action('First, let the host confirm',()=>onAdvance('host_reply',sandbox.visit_id))}
     {sandbox.visit_status==='confirmed'&&action('Verify practice attendance',()=>onAdvance('verify_visit',sandbox.visit_id))}
     {attended&&action('Open Service Passport',onHours)}
     {attended&&<span className="lh-judge-status" role="status"><CheckCircle2 size={16}/>Pantry service reviewed in this demo</span>}
     {sandbox.contribution_pending&&action('Let the library receive my items',()=>onAdvance('contribution_host_receive'),false)}
     {sandbox.contribution_received&&!sandbox.contribution_pending&&!sandbox.contribution_packed&&action('Verify kit assembly',()=>onAdvance('contribution_host_pack'),false)}
     {sandbox.contribution_packed>0&&<span role="status">{sandbox.contribution_packed} practice kits checked</span>}
    </>}
    {step===5&&<>{action('Explore sandbox',onExplore)}<a className="rg-button" href="/?account=create">Try LocalHands for real <ArrowRight size={14}/></a></>}
   </div>
   {step===5&&<dl className="lh-judge-recap">
    <div><dt>Pantry contribution</dt><dd>{attended?'Practice service verified':confirmed?'Place confirmed; service not verified':'No verified service yet'}</dd></div>
    <div><dt>Cancellation recovery</dt><dd>{sandbox.recovery_stage==='replaced'?'Replacement accepted':sandbox.recovery_has_pending_invite?'Invitation awaiting acceptance':'No replacement confirmed yet'}</dd></div>
    <div><dt>Library supplies</dt><dd>{sandbox.contribution_packed?`${sandbox.contribution_packed} practice kits checked`:sandbox.contribution_received?'Received; assembly not verified':sandbox.contribution_pending?'Offered; receipt still pending':'No received contribution yet'}</dd></div>
   </dl>}
   <div className="lh-actions lh-judge-secondary">
    {step<chapters.length-1&&<button type="button" className="rg-text-button" disabled={busy} onClick={()=>visitStep(chapters.length-1)}>Skip to end</button>}
    {step===chapters.length-1&&<button type="button" className="rg-text-button" disabled={busy} onClick={onReplay}>Start a fresh demo</button>}
    <button type="button" className="rg-text-button" onClick={onTutorial}>Workspace tutorial</button>
    <button type="button" className="rg-text-button" disabled={busy} onClick={onExit}>Exit demo</button>
   </div>
  </section>
 </>;
}
