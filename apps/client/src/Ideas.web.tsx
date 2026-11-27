import React,{useEffect,useState} from 'react';
import {ArrowDown,ArrowRight,ArrowUp,Lightbulb,MapPin} from 'lucide-react';
import {api} from './api';
import type {Place} from './community-api';

type Idea={id:string;title:string;mentions:number;distinct_participants?:number;points:number;scope?:string;priority_id:string|null;priority_status:string|null};
type SimilarIdea={id:string;title:string;distinct_participants:number;mentions?:number;scope:string;priority_id:string|null;priority_status:string|null};
type Answer={idea_id:string|null;title:string;note:string};
type Board={ideas:Idea[];ballot:Answer[];recurring_themes?:SimilarIdea[];scope?:string};
const empty=()=>({idea_id:null,title:'',note:''});
const areaFields=['city','region','country'] as const;

function SimilarMatches({area,query,selectedIds,onChoose}:{area:{city:string;region:string;country:string};query:string;selectedIds:string[];onChoose:(item:SimilarIdea)=>void}){
 const [matches,setMatches]=useState<SimilarIdea[]>([]);
 useEffect(()=>{
  const q=query.trim();
  if(!area.city.trim()||q.length<3){setMatches([]);return;}
  let active=true;
  const timer=window.setTimeout(()=>{
   const params=new URLSearchParams({city:area.city,region:area.region,country:area.country,q});
   api<{matches:SimilarIdea[]}>('/ideas/similar?'+params.toString()).then(res=>{if(active)setMatches(res.matches||[]);}).catch(()=>{});
  },220);
  return()=>{active=false;window.clearTimeout(timer);};
 },[area.city,area.region,area.country,query]);
 const visible=matches.filter(m=>!selectedIds.includes(m.id));
 if(!visible.length)return null;
 return <div className="lh-similar-box" role="region" aria-label="Similar ideas already suggested">
  <strong>Similar ideas in {area.city}</strong>
  <small>Join an existing need to unite support, or keep your own wording if yours is distinct.</small>
  {visible.map(m=><div key={m.id} className="lh-similar-row">
   <div><span>{m.title}</span><small>{m.distinct_participants} {m.distinct_participants===1?'neighbor':'neighbors'} · {m.scope}</small></div>
   <button type="button" className="rg-button" onClick={()=>onChoose(m)}>Use this idea</button>
  </div>)}
 </div>;
}

export default function Ideas({place,canEdit,onSignIn,onPriority}:{place:Pick<Place,'city'|'region'|'country'>;canEdit:boolean;onSignIn:()=>void;onPriority:(id:string)=>void}) {
 const [area,setArea]=useState({city:place.city||'Claremont',region:place.city?place.region:'California',country:place.city?place.country:'United States'});
 const [lookup,setLookup]=useState(area);
 const [board,setBoard]=useState<Board|null>(null),[answers,setAnswers]=useState<Answer[]>([empty(),empty(),empty()]);
 const [error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
 const query=new URLSearchParams(lookup).toString();
 const [version,setVersion]=useState(0);
 useEffect(()=>{
  let active=true;
  setBoard(null);
  api<Board>('/ideas?'+query).then(data=>{
   if(active){setBoard(data);setAnswers(data.ballot.length===3?data.ballot:[empty(),empty(),empty()]);}
  }).catch(e=>{if(active)setError(e.message);});
  return()=>{active=false;};
 },[query,canEdit,version]);
 function change(i:number,patch:Partial<Answer>){setAnswers(current=>current.map((a,n)=>n===i?{...a,...patch}:a));}
 function move(i:number,target:number){
  setAnswers(current=>{const copy=[...current];[copy[i],copy[target]]=[copy[target],copy[i]];return copy;});
 }
 function useIdea(idea:Idea){
  if(!canEdit){onSignIn();return;}
  if(answers.some(a=>a.idea_id===idea.id)){document.getElementById('lh-ballot')?.scrollIntoView({block:'start'});return;}
  const free=answers.findIndex(a=>!a.title&&!a.idea_id);
  if(free<0){setNotice('All three spots are filled. Choose which ranked idea to replace in your ballot.');}
  else{change(free,{idea_id:idea.id,title:idea.title,note:''});setNotice(`Added “${idea.title}” to rank ${free+1}. Edit your note and save when ready.`);}
  document.getElementById('lh-ballot')?.scrollIntoView({block:'start'});
 }
 async function organize(idea:Idea) {
  if(idea.priority_id){onPriority(idea.priority_id);return;}
  if(!canEdit){onSignIn();return;}
  setBusy(true);setError('');
  try{const result=await api<{priority_id:string}>(`/ideas/${idea.id}/organize`,{});onPriority(result.priority_id);}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <>
  <header className="lh-page-intro"><div><span className="lh-lead-in"><Lightbulb size={17}/>Community priorities</span><h1>What should change in your community?</h1>
   <p>Rank three changes you’d like to see. Choose an existing idea or write your own, then add details and save your three choices.</p></div>
   <a className="rg-button rg-primary" href="#lh-ballot">My three ideas <ArrowDown size={15}/></a></header>
  <form className="rg-panel lh-idea-area" onSubmit={e=>{e.preventDefault();setError('');setNotice('');setLookup({...area});}}>
   <div className="rg-form-grid">{areaFields.map(field=><label key={field} className="rg-field">{field[0].toUpperCase()+field.slice(1)}
    <input value={area[field]} onChange={e=>setArea(current=>({...current,[field]:e.target.value}))} required={field!=='region'} maxLength={100}/></label>)}</div>
   <button className="rg-button"><MapPin size={15}/>View community</button></form>
  {error&&<div className="rg-error" role="alert">{error}</div>}
  {!board?<p role="status">Loading community ideas…</p>:<>
   {!!board.recurring_themes?.length&&<section className="rg-panel lh-themes-panel" aria-label="Recurring neighborhood themes">
    <h2>Recurring themes in {board.scope||lookup.city}</h2>
    <p className="rg-body-copy">Number of people supporting each idea in this area. Each person counts once per idea.</p>
    <div className="lh-theme-chips">{board.recurring_themes.map(t=><div key={t.id} className="lh-theme-chip">
     <strong>{t.title}</strong>
     <small>{t.distinct_participants} distinct {t.distinct_participants===1?'resident':'residents'} · {t.scope}{t.priority_status?` · ${t.priority_status}`:''}</small>
    </div>)}</div>
   </section>}
   <section className="rg-panel"><h2>Most-mentioned ideas in {lookup.city}</h2><p className="rg-body-copy">Ideas with the most neighbors behind them appear first. Higher ballot rankings break ties.</p>
    {board.ideas.map(idea=><IdeaRow key={idea.id+':'+version} idea={idea} busy={busy} onUse={()=>useIdea(idea)} onOrganize={()=>void organize(idea)}/>)}
    {!board.ideas.length&&<p className="rg-body-copy">Be the first to share three ideas here.</p>}
   </section>
   <section className="rg-panel" id="lh-ballot"><h2>{board.ballot.length?'Edit your three ideas':'Rank your three ideas'}</h2>
    <p className="rg-body-copy">Choose an existing title or write one of your own. Notes are shared with this community.</p>
    {notice&&<p className="rg-info" role="status">{notice}</p>}
    {!canEdit?<button className="rg-button rg-primary" onClick={onSignIn}>Sign in to submit ideas</button>:
     <form onSubmit={async e=>{
      e.preventDefault();setBusy(true);setError('');setNotice('');
      try{await api('/ideas/ballot',{location:lookup,answers});setVersion(v=>v+1);setNotice('Your ranked ideas were saved. You can come back and change them.');}
      catch(e){setError((e as Error).message);}finally{setBusy(false);}
     }}>
      {answers.map((answer,index)=><fieldset className="lh-idea-answer" key={index}><legend>Rank {index+1}</legend>
       <div className="lh-actions"><button type="button" className="rg-button" aria-label={`Move rank ${index+1} up`} disabled={index===0} onClick={()=>move(index,index-1)}><ArrowUp size={14}/>Move up</button>
        <button type="button" className="rg-button" aria-label={`Move rank ${index+1} down`} disabled={index===2} onClick={()=>move(index,index+1)}><ArrowDown size={14}/>Move down</button></div>
       <label className="rg-field">Suggestion for rank {index+1}<select value={answer.idea_id||''} onChange={e=>{
        const idea=board.ideas.find(item=>item.id===e.target.value);
        change(index,{idea_id:idea?.id||null,title:idea?.title||answer.title});
       }}><option value="">Write my own or edit the title</option>{board.ideas.map(idea=><option value={idea.id} key={idea.id}>{idea.title}</option>)}</select></label>
       {!answer.idea_id&&<><label className="rg-field">Idea title for rank {index+1}<input value={answer.title} required minLength={3} maxLength={100}
        onChange={e=>change(index,{title:e.target.value})}/></label>
        <SimilarMatches area={lookup} query={answer.title} selectedIds={answers.map(a=>a.idea_id||'').filter(Boolean)}
         onChoose={m=>change(index,{idea_id:m.id,title:m.title})}/></>}
       <label className="rg-field">Your input for rank {index+1} (optional)<textarea value={answer.note} rows={2} maxLength={500} onChange={e=>change(index,{note:e.target.value})}/></label>
      </fieldset>)}
      <button className="rg-button rg-primary" disabled={busy}>Save my three ideas <ArrowRight size={15}/></button>
     </form>}
   </section>
  </>}
 </>;
}

function IdeaRow({idea,busy,onUse,onOrganize}:{idea:Idea;busy:boolean;onUse:()=>void;onOrganize:()=>void}) {
 const [notes,setNotes]=useState<{note:string}[]|null>(null),[error,setError]=useState('');
 return <details className="lh-idea-row" onToggle={e=>{
  if(e.currentTarget.open&&!notes){api<{note:string}[]>(`/ideas/${idea.id}/answers`).then(setNotes).catch(e=>setError(e.message));}
 }}>
  <summary><strong>{idea.title}</strong><span>{idea.distinct_participants??idea.mentions} {(idea.distinct_participants??idea.mentions)===1?'neighbor':'neighbors'}{idea.scope?` · ${idea.scope}`:''}</span></summary>
  {error&&<p role="alert">{error}</p>}
  {notes?.length?<ul>{notes.map((item,i)=><li key={i}>{item.note}</li>)}</ul>:<p className="rg-body-copy">To add details, select this idea in one of your three choices and enter a note before saving.</p>}
  <div className="lh-actions"><button className="rg-button" onClick={onUse}>Add my input</button>
   <button className="rg-button rg-primary" disabled={busy} onClick={onOrganize}>{idea.priority_id?'View community priority':'Organize around this'} <ArrowRight size={15}/></button></div>
  <p className="rg-hint">Earn Idea into action by organizing a dated event for this idea and posting what changed.</p>
 </details>;
}
