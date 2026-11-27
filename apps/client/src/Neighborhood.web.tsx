import React,{useEffect,useRef,useState} from 'react';
import {ArrowRight, CalendarDays, Check, Clock3, HandHeart, MapPin, Plus, Sprout, Users} from 'lucide-react';
import {api,skills} from './api';
import {dateLabel,localityLabel,type Place,type Preferences,type Opportunity} from './community-api';
import {BadgeArt} from './Badges.web';
import {PointCoin} from './CommunityPoints.web';
import NeighborhoodIllustration from './NeighborhoodIllustration.web';
import {useCountUp} from './motion';

const ways=['time','supplies','organizing'] as const;
const statusLabel={gathering:'Gathering support',organizing:'Organizing',scheduled:'Scheduled',completed:'Completed'};
export type PriorityTrail={
  idea:{source_kind:string;title:string;distinct_participants:number;followers:number;scope:string;created_at:string};
  organizer_response:{responded:boolean;organizer_name:string;project_id:string|null;project_title:string;created_at:string;status:string};
  planned_action:{linked_count:number;open_count:number;closed_count:number;reopened_count:number;total_role_places:number;total_supply_units:number};
  verified_activity:{label:string;verified_participants:number;verified_minutes:number;verified_supply_points:number;verified_attendances:number};
  host_outcome:{label:string;outcome:string;completed:boolean;latest_review:{project_id:string;project_title:string;decision:string;at:string;explanation:string;shared:boolean}|null};
  unresolved_needs:{open_role_places:number;open_supply_units:number;has_reopened:boolean;awaiting_completion:boolean};
};
export type Priority={
  id:string;revision:number;title:string;description:string;location:Place;status:keyof typeof statusLabel;
  supporters:number;followers?:number;offers:Record<typeof ways[number],number>;my_support:string[];my_notify:boolean;outcome:string;
  projects?:{id:string;title:string;outcome:string;kind:'event'|'goal';closed?:boolean;can_finish:boolean;open:boolean}[];source?:{id:string;title:string};
  trail?:PriorityTrail;
};
export type HelpDraft = {title:string;description:string;location:Place;source?:string};
const localDate=(date:Date)=>new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
const formText=(form:FormData,name:string)=>String(form.get(name)||'').trim();

export function NeighborhoodHome({onAsk,onSuggest,onHelp,onPriorities,onImpact,next,nextBadge,onOpen,communityPoints,demoUrl,onHost,onTutorial}:{
  onAsk:()=>void;onSuggest:()=>void;onHelp:()=>void;onPriorities:()=>void;onImpact:()=>void;
  next?:{id:string;title:string;starts_at:string|null;timezone:string};
  communityPoints?:number;
  demoUrl?:string;onHost?:()=>void;onTutorial?:()=>void;
  nextBadge?:{id:string;title:string;description:string;percent:number};onOpen:(id:string)=>void;
}) {
  const pointsAnim=useCountUp(communityPoints??0,{startFromZero:true,durationMs:850});
  return <section className="lh-neighborhood-hero">
    <div>
      <div className="lh-lead-in"><Sprout size={17}/> Your community</div>
      <h1>Turn community needs into action.</h1>
      <p>Find a way to contribute your time, skills or supplies, and see what your help makes possible.</p>
      <div className="lh-actions"><button className="rg-button rg-primary" onClick={onHelp}>Find a way to help <ArrowRight size={16}/></button>
        {demoUrl?<a className="rg-button" href={demoUrl+'?sandbox=1'}>Explore Sandbox <ArrowRight size={16}/></a>:
         <button className="rg-button" onClick={onAsk}>Ask for a hand</button>}</div>
      {demoUrl&&<div className="lh-hero-introduction">
       <p>Explore LocalHands in fictional scenarios. No account needed.</p>
       <ol aria-label="How LocalHands works"><li>Find a need</li><li>Coordinate together</li><li>Verify what happened</li></ol>
       <div className="lh-actions"><button className="rg-text-button" onClick={onHost}>Organize a community project <ArrowRight size={14}/></button>
        <a className="rg-text-button" href={demoUrl+'?demo=1&fresh=1'}>Try Guided Demo</a></div>
      </div>}
    </div>
    <aside className="lh-hero-neighbors">
      <NeighborhoodIllustration/>
      {next?<><CalendarDays size={23}/><strong>Your next commitment</strong><span>{next.title} · {dateLabel(next)}</span>
        <button className="rg-text-button" onClick={()=>onOpen(next.id)}>View details <ArrowRight size={14}/></button></>:
        <><HandHeart size={25}/><strong>Help choose the next community project</strong><span>See what your neighbors want to work on together.</span>
        <button className="rg-text-button" onClick={onPriorities}>Community priorities <ArrowRight size={14}/></button></>}
      <button className="rg-text-button" onClick={onSuggest}><Plus size={15}/> Suggest a need</button>
    </aside>
    {communityPoints!==undefined&&<button className={pointsAnim.delta>0?'lh-next-badge lh-next-badge-gain':'lh-next-badge'} onClick={onImpact}><PointCoin size={43} spinning={pointsAnim.animating||pointsAnim.delta>0}/><span><strong>{pointsAnim.value.toLocaleString()} Community Points{pointsAnim.delta>0&&<em key={pointsAnim.pulseKey} className="lh-points-delta lh-compact-delta">+{pointsAnim.delta.toLocaleString()}</em>}</strong>
      {nextBadge&&<small>Next badge · {nextBadge.title}</small>}</span>{nextBadge?<span className="lh-badge-progress" aria-label={`${nextBadge.percent}% toward ${nextBadge.title}`}><i className="lh-badge-progress-fill" style={{width:`${nextBadge.percent}%`}}/></span>:<span/>}<ArrowRight size={16}/></button>}
  </section>;
}

function LocationFields({place}:{place?:Partial<Place>}) {
  return <div className="rg-form-grid">
    <label className="rg-field">City<input name="city" required maxLength={100} defaultValue={place?.city}/></label>
    <label className="rg-field">Region<input name="region" maxLength={100} defaultValue={place?.region}/></label>
    <label className="rg-field">Country<input name="country" required maxLength={100} defaultValue={place?.country}/></label>
  </div>;
}
function readLocation(form:FormData) {
  return {city:formText(form,'city'),region:formText(form,'region'),country:formText(form,'country')};
}

export function HelpForm({prefs,busy,onSave}:{prefs:Preferences;busy:boolean;onSave:(body:unknown)=>void}) {
  const [privateRequest,setPrivateRequest]=useState(false);
  const [error,setError]=useState('');
  return <form onSubmit={e=>{
    e.preventDefault();
    const f=new FormData(e.currentTarget),start=new Date(formText(f,'start')),end=new Date(formText(f,'end'));
    if(end<=start||end<=new Date()){setError('Choose a future time window with an end after the start.');return;}
    const goal=formText(f,'description'),required=formText(f,'skill');
    onSave({title:formText(f,'title'),goal,help_request:true,category:'Neighborhood',
      starts_at:start.toISOString(),ends_at:end.toISOString(),timezone:Intl.DateTimeFormat().resolvedOptions().timeZone,
      location:{...readLocation(f),venue:privateRequest?'':formText(f,'venue')},
      meeting_instructions:formText(f,'instructions'),visibility:privateRequest?'private':'public',
      roles:[{id:'helper',title:'Extra hand',description:goal,minutes:Number(f.get('minutes')),slots:Number(f.get('helpers')),skills:required?[required]:[]}]});
  }}>
    <p className="rg-body-copy">Ask for something a neighbor can do in one visit, like carrying boxes or sorting donations.</p>
    {error&&<p className="rg-error" role="alert">{error}</p>}
    <label className="rg-field">What do you need help with?<input name="title" required minLength={3} maxLength={100} placeholder="Carry boxes to the pantry intake table"/></label>
    <label className="rg-field">What will a helper do?<textarea name="description" required minLength={20} maxLength={1000} rows={3}/></label>
    <div className="rg-form-grid">
      <label className="rg-field">Window starts<input type="datetime-local" name="start" required defaultValue={localDate(new Date(Date.now()+86400000))}/></label>
      <label className="rg-field">Window ends<input type="datetime-local" name="end" required defaultValue={localDate(new Date(Date.now()+90000000))}/></label>
      <label className="rg-field">Expected minutes<input type="number" name="minutes" required min={15} max={240} defaultValue={30}/></label>
      <label className="rg-field">Helpers<input type="number" name="helpers" required min={1} max={5} defaultValue={1}/></label>
    </div>
    <label className="rg-field">Required skill (optional)<select name="skill"><option value="">Anyone can help</option>{skills.map(s=><option key={s}>{s}</option>)}</select></label>
    <LocationFields place={prefs}/>
    <label className="rg-checkbox"><input type="checkbox" checked={privateRequest} onChange={e=>setPrivateRequest(e.target.checked)}/>Keep this within my group using a join code</label>
    {!privateRequest&&<label className="rg-field">Public meeting place<input name="venue" maxLength={160} placeholder="Pantry entrance"/></label>}
    <label className="rg-field">Instructions for confirmed helpers only<textarea name="instructions" maxLength={500} rows={2}/></label>
    <button className="rg-button rg-primary" type="submit" disabled={busy}>Post help request <ArrowRight size={15}/></button>
  </form>;
}

export function PriorityForm({prefs,draft,busy,onSave}:{prefs:Preferences;draft?:HelpDraft|null;busy:boolean;onSave:(body:unknown)=>void}) {
  return <form onSubmit={e=>{
    e.preventDefault();
    const f=new FormData(e.currentTarget);
    onSave({title:formText(f,'title'),description:formText(f,'description'),location:readLocation(f),
      source_project_id:f.get('source')==='on'?draft?.source:null});
  }}>
    <p className="rg-body-copy">Describe a shared need, who it affects, and what neighbors could do together.</p>
    <label className="rg-field">Community need<input name="title" required minLength={3} maxLength={100} defaultValue={draft?.title}/></label>
    <label className="rg-field">What would help?<textarea name="description" required minLength={20} maxLength={2000} defaultValue={draft?.description} rows={4}/></label>
    <LocationFields place={draft?.location||prefs}/>
    {draft?.source&&<label className="rg-checkbox"><input type="checkbox" name="source"/>Link the completed public request</label>}
    <button className="rg-button rg-primary" type="submit" disabled={busy}>Share community priority <ArrowRight size={15}/></button>
  </form>;
}

export function PriorityBoard({location,onOpen,onCreate}:{location:string;onOpen:(p:Priority)=>void;onCreate:()=>void}) {
  const [rows,setRows]=useState<Priority[]>([]);
  const [sort,setSort]=useState('supported');
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');
    api<Priority[]>('/priorities?'+new URLSearchParams({locality:location,sort}))
      .then(items=>{if(active)setRows(items);}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[location,sort]);
  return <>
    <header className="lh-page-intro"><div><h1>Community priorities</h1><p>See what neighbors want to change and offer something you can do.</p></div>
      <button className="rg-button rg-primary" onClick={onCreate}><Plus size={16}/>Suggest a need</button></header>
    <div className="lh-board-controls"><label>Sort priorities <select value={sort} onChange={e=>setSort(e.target.value)}><option value="supported">Most supported</option><option value="newest">Newest</option></select></label></div>
    {error&&<p className="rg-error" role="alert">{error}</p>}
    {loading?<p role="status">Loading community priorities…</p>:rows.length===0?<section className="rg-panel"><h2>What could neighbors do together?</h2><p>Share a need {location?`in ${location}`:'in your community'} to start the conversation.</p></section>:
      <div className="lh-priority-grid">{rows.map(p=><button className="rg-panel lh-priority-card" key={p.id} onClick={()=>onOpen(p)}>
        <span className="rg-tag">{statusLabel[p.status]}</span><h2>{p.title}</h2><p>{p.description}</p>
        <span className="lh-priority-meta"><MapPin size={15}/>{localityLabel(p.location)}<Users size={15}/>{p.supporters} ready to help</span>
        <span className="lh-priority-link">View priority <ArrowRight size={15}/></span></button>)}</div>}
  </>;
}

export function PriorityDetail({value,onUpdate,onBack,onOrganize,onOpportunity,canAct,onSignIn}:{
  value:Priority;onUpdate:(p:Priority)=>void;onBack:()=>void;onOrganize:()=>void;onOpportunity:(id:string)=>void;canAct:boolean;onSignIn:()=>void;
}) {
  const [offers,setOffers]=useState(value.my_support),[notify,setNotify]=useState(value.my_notify);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('');
  const pending=useRef(false);
  async function save(path:string,body:unknown,feedback:string) {
    if(!canAct){onSignIn();return;}
    if(pending.current)return;
    pending.current=true;setBusy(true);setError('');setStatus('');
    try{onUpdate(await api<Priority>(`/priorities/${value.id}/${path}`,body));setStatus(feedback);}
    catch(e){setError((e as Error).message);}
    finally{pending.current=false;setBusy(false);}
  }
  const active=value.projects?.find(p=>p.can_finish);
  return <div className="lh-priority-detail">
    <button className="rg-back-link" onClick={onBack}>Back to community priorities</button>
    <header className="lh-page-intro"><div><span className="rg-tag">{statusLabel[value.status]}</span><h1>{value.title}</h1><p>{value.description}</p>
      <span className="lh-priority-meta"><MapPin size={15}/>{localityLabel(value.location)}</span></div></header>
    {error&&<p className="rg-error" role="alert">{error}</p>}{status&&<p className="rg-info" role="status"><Check size={15}/>{status}</p>}
    <section className="rg-panel"><h2>{value.supporters} {value.supporters===1?'neighbor ready':'neighbors ready'} to help{typeof value.followers==='number'?` · ${value.followers} following`:''}</h2>
      <p className="rg-body-copy">Select what you could offer or follow updates only. This records your interest. Apply separately when an event or goal is created.</p>
      <form onSubmit={e=>{e.preventDefault();void save('support',{kinds:offers,notify},offers.length?'Your offer is saved.':notify?'You are following updates for this priority.':'Your offer has been removed.');}}>
        <div className="lh-actions">{ways.map(way=><button type="button" className="rg-button" aria-pressed={offers.includes(way)} key={way}
          onClick={()=>setOffers(current=>current.includes(way)?current.filter(x=>x!==way):[...current,way])}>{offers.includes(way)&&<Check size={14}/>} {way==='time'?'Give time':way==='supplies'?'Bring supplies':'Help organize'} · {value.offers[way]}</button>)}</div>
        <label className="rg-checkbox"><input type="checkbox" checked={notify} onChange={e=>setNotify(e.target.checked)}/>Notify me when an opportunity opens</label>
        <button className="rg-button rg-primary" disabled={busy||(!offers.length&&!notify&&!value.my_support.length&&!value.my_notify)}>{offers.length?'I’d help':notify?'Follow updates':'Remove my offer'}</button>
      </form>
    </section>
    {value.trail&&<section className="rg-panel lh-trail-panel" aria-label="Progress from idea to outcome">
      <h2>Progress from idea to outcome</h2>
      <p className="rg-body-copy">Host updates describe progress. Verified hours and goods received are listed separately so you can check what has been confirmed.</p>
      <ol className="lh-trail-list">
        <li><span className="rg-kicker">1 · IDEA &amp; RESIDENT VOICE</span><strong>{value.trail.idea.title}</strong>
          <small>{value.trail.idea.distinct_participants} distinct {value.trail.idea.distinct_participants===1?'neighbor':'neighbors'} · {value.trail.idea.followers} following · {value.trail.idea.scope||'Local area'}</small></li>
        <li><span className="rg-kicker">2 · ORGANIZER RESPONSE</span><strong>{value.trail.organizer_response.responded?`${value.trail.organizer_response.organizer_name} opened ${value.trail.organizer_response.project_title}`:'Awaiting an organizer response'}</strong>
          <small>Status: {statusLabel[value.status]}</small></li>
        <li><span className="rg-kicker">3 · PLANNED ACTION</span><strong>{value.trail.planned_action.linked_count} public {value.trail.planned_action.linked_count===1?'effort':'efforts'}</strong>
          <small>{value.trail.planned_action.total_role_places} role places · {value.trail.planned_action.total_supply_units} supply units · {value.trail.planned_action.closed_count} closed · {value.trail.planned_action.reopened_count} reopened</small></li>
        <li className="canonical"><span className="rg-kicker">4 · {value.trail.verified_activity.label.toUpperCase()}</span><strong>{value.trail.verified_activity.verified_participants} verified contributors</strong>
          <small>{Math.round(value.trail.verified_activity.verified_minutes)} verified minutes · {value.trail.verified_activity.verified_supply_points} supply credits · {value.trail.verified_activity.verified_attendances} verified attendances</small></li>
        <li className="narrative"><span className="rg-kicker">5 · {value.trail.host_outcome.label.toUpperCase()}</span><strong>{value.trail.host_outcome.outcome?value.trail.host_outcome.outcome:value.trail.host_outcome.latest_review?`${value.trail.host_outcome.latest_review.decision} (${value.trail.host_outcome.latest_review.project_title})`:'No organizer outcome recorded yet'}</strong>
          {value.trail.host_outcome.latest_review?.shared&&<small>{value.trail.host_outcome.latest_review.explanation}</small>}</li>
        <li><span className="rg-kicker">6 · UNRESOLVED NEEDS</span><strong>{value.trail.unresolved_needs.open_role_places} open roles · {value.trail.unresolved_needs.open_supply_units} supplies remaining</strong>
          <small>{value.trail.unresolved_needs.has_reopened?'Includes a reopened campaign. ':''}{value.trail.unresolved_needs.awaiting_completion?'Work is still underway.':'Current priority cycle complete.'}</small></li>
      </ol>
    </section>}
    {value.source&&<section className="rg-panel"><h2>Where it started</h2><button className="rg-text-button" onClick={()=>onOpportunity(value.source!.id)}>{value.source.title} <ArrowRight size={15}/></button></section>}
    <section className="rg-panel"><h2>Work underway</h2>
      {value.projects?.map(project=><div className="lh-linked-project" key={project.id}><CalendarDays size={18}/><div><strong>{project.title}</strong>
        <p>{project.open?'Open community ':'Past community '}{project.kind}</p>
        {project.outcome&&project.outcome!==value.outcome&&<p>{project.outcome}</p>}</div><button className="rg-button" onClick={()=>onOpportunity(project.id)}>{project.open?'Help with this':'View details'} <ArrowRight size={14}/></button></div>)}
      {value.outcome&&<div className="lh-outcome"><h3>What happened</h3><p>{value.outcome}</p></div>}
      {['gathering','completed'].includes(value.status)&&<button className="rg-button rg-primary" onClick={canAct?onOrganize:onSignIn}><Plus size={16}/>{value.status==='completed'?'Organize a follow-up':'Organize around this'}</button>}
      {active&&<form className="lh-outcome-form" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void save('outcome',
        {revision:value.revision,project_id:active.id,outcome:formText(f,'outcome')},'Your community outcome is published.');}}>
        <label className="rg-field">What did you accomplish together?<textarea name="outcome" rows={3} minLength={10} maxLength={2000} required placeholder="We sorted 24 pantry boxes and cleared the intake table."/></label>
        <button className="rg-button rg-primary" disabled={busy}>Publish outcome <Check size={15}/></button></form>}
    </section>
  </div>;
}

export function HelpSummary({opportunity:o}:{opportunity:Opportunity}) {
  const active=o.role_signups?.find(s=>['requested','confirmed','attended'].includes(s.status));
  return <section className="rg-panel"><h2>{o.help_status==='completed'?'Help completed':o.help_status==='canceled'?'Request canceled':'What the requester needs'}</h2>
    <p className="rg-body-copy">{o.goal}</p><div className="lh-priority-meta"><Clock3 size={16}/>{o.roles[0]?.minutes} minutes
      <MapPin size={16}/>{o.location.venue||localityLabel(o.location)}</div>
    {active&&<p className="rg-info"><Check size={17}/>{active.status==='requested'?'Offer sent. Wait for the requester to confirm.':active.status==='confirmed'?'Your help is confirmed.':'The requester verified your help.'}</p>}
    {o.meeting_instructions&&<div className="lh-outcome"><h3>Meeting instructions</h3><p>{o.meeting_instructions}</p></div>}
  </section>;
}

export function HelpManagement({opportunity:o,busy,onAction}:{opportunity:Opportunity;busy:boolean;onAction:(action:string,data:unknown,notice:string)=>void}) {
  const [minutes,setMinutes]=useState<Record<string,number>>({});
  const signups=o.host?.role_signups||[];
  return <section className="rg-panel">
    <h2>Manage offers of help</h2>
    {signups.length===0&&<p className="rg-body-copy">Offers will appear here. Review each offer and confirm the help you need.</p>}
    {signups.map(signup=><div className="rg-host-person" key={signup.id}>
      <span><strong>{signup.name}</strong><small>{signup.status==='requested'?'Offered to help':signup.status==='attended'?'Help verified':signup.status}</small></span>
      {o.help_status==='open'&&signup.status==='requested'&&<button className="rg-button rg-primary" disabled={busy}
        onClick={()=>onAction('confirm_role',{signup_id:signup.id},'Help confirmed. The volunteer has been notified.')}>Confirm offer <Check size={14}/></button>}
      {o.help_status==='open'&&signup.status==='confirmed'&&<form className="rg-verify-row" onSubmit={e=>{
        e.preventDefault();onAction('attendance',{signup_id:signup.id,minutes:minutes[signup.id]??o.roles[0].minutes},'Help verified.');
      }}><label>Minutes helped<input type="number" required min={15} max={240} value={minutes[signup.id]??o.roles[0].minutes}
        onChange={e=>setMinutes(current=>({...current,[signup.id]:Number(e.target.value)}))}/></label>
        <button className="rg-button rg-primary" disabled={busy}>Verify help <Check size={14}/></button></form>}
    </div>)}
    {o.help_status==='open'&&<div className="lh-actions">
      <button className="rg-button rg-primary" disabled={busy||!signups.some(s=>s.status==='attended')||signups.some(s=>s.status==='confirmed')}
        onClick={()=>onAction('finish_help',{},'Help request completed.')}>Mark help request completed</button>
      <button className="rg-button" disabled={busy} onClick={()=>{if(window.confirm('Cancel the request and notify helpers?'))onAction('cancel_help',{},'Help request canceled.');}}>Cancel request</button>
    </div>}
  </section>;
}
