import React,{useEffect,useState} from 'react';
import {ArrowRight,Clock3,HandHeart} from 'lucide-react';
import {api} from './api';
import {dateLabel,localityLabel,type Opportunity} from './community-api';

type Match=Opportunity&{quick_supply_id?:string;quick_role_minutes?:number;quick_event_minutes?:number};
type Search={minutes:string;method:string};

export default function QuickHelp({location,account,onOpen,onMap,onPreferences}:{
 location:string;account?:string;onOpen:(id:string,tab:string,target:string)=>void;
 onMap:()=>void;onPreferences:()=>void;
}){
 const [minutes,setMinutes]=useState('30'),[method,setMethod]=useState('any');
 const [search,setSearch]=useState<Search|null>(null);
 const [result,setResult]=useState<Match[]|null>(null),[error,setError]=useState('');
 const loading=Boolean(search&&!result&&!error);
 useEffect(()=>{
  if(!search)return;
  setResult(null);setError('');
  const controller=new AbortController();
  const params=new URLSearchParams({quick:'true',contribution:search.method,locality:location});
  if(search.minutes&&search.method!=='goods')params.set('max_minutes',search.minutes);
  api<Match[]>('/discover?'+params,undefined,controller.signal)
   .then(items=>{if(!controller.signal.aborted)setResult(items)})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message)});
  return()=>controller.abort();
 },[search,location,account]);
 function find(next:Search){setSearch({...next})}
 return <section className="rg-panel lh-quick-help" id="lh-quick-help" aria-labelledby="lh-quick-title">
  <h2 id="lh-quick-title"><HandHeart size={22}/> Find a way to help</h2>
  <p>Start with the time and kind of help you can offer{location?' near '+location:''}.</p>
  <form aria-busy={loading} onSubmit={e=>{e.preventDefault();find({minutes,method})}}>
   <label className="rg-field">Time available<select value={minutes} disabled={method==='goods'} onChange={e=>setMinutes(e.target.value)}>
    <option value="15">15 minutes</option><option value="30">30 minutes</option><option value="60">1 hour</option><option value="">Flexible</option>
   </select></label>
   <label className="rg-field">How you’d like to help<select value={method} onChange={e=>setMethod(e.target.value)}>
    <option value="any">Any volunteer role</option><option value="remote">From home</option><option value="onsite">In person</option><option value="goods">Donate supplies</option><option value="skills">Use my skills</option>
   </select></label>
   <button className="rg-button rg-primary" type="submit" disabled={loading}>{loading?'Finding opportunities…':'Find opportunities'} <ArrowRight size={15}/></button>
  </form>
  {method==='goods'&&<p className="rg-hint">Supply requests use quantities and may have their own handoff schedule.</p>}
  {method==='skills'&&!account&&<button className="rg-text-button" onClick={onPreferences}>Sign in to match your profile skills</button>}
  {error?<div className="rg-error" role="alert">{error}<button className="rg-text-button" onClick={()=>search&&find(search)}>Try again</button></div>:
   search&&!result?<p role="status">Checking published openings.</p>:null}
  {result&&<div className="lh-quick-results">
   <p role="status">{result.length?result.length+' published '+(result.length===1?'match':'matches'):'No published openings match those choices yet.'}</p>
   {!result.length?<><p className="rg-hint">Try a wider time window or a different way to help. Matching preferences are optional and do not apply you to an event.</p><div className="lh-actions">
    {search?.minutes&&search?.method!=='goods'&&<button className="rg-button" onClick={()=>{setMinutes('');find({method:search.method,minutes:''})}}>Try flexible time</button>}
    {search?.method!=='remote'&&<button className="rg-button" onClick={()=>{setMethod('remote');setMinutes('');find({method:'remote',minutes:''})}}>Browse remote roles</button>}
    <button className="rg-button" onClick={onPreferences}>{account?'Review matching preferences':'Sign in to offer help'}</button>
    <button className="rg-button" onClick={onMap}>Open the resource map</button>
   </div></>:<ul>{result.slice(0,12).map(item=>{
    const supply=item.supplies.find(s=>s.id===item.quick_supply_id);
    const role=item.roles.find(r=>r.id===item.best_fit_role_id);
    const remote=role?.participation_mode==='remote'||item.fit_reasons?.includes('Remote');
    return <li key={item.id}>
     <div><h3>{supply?.title||role?.title||item.title}</h3><p>{item.title} · {remote?'Remote':localityLabel(item.location)||'Area not specified by host'}</p>
      {supply?<small>{item.supply_progress?.[supply.id]?.available} {supply.unit} still open for offers</small>:
       <small><Clock3 size={13}/> {item.quick_event_minutes?dateLabel(item)+' · '+item.quick_event_minutes+' min event':item.quick_role_minutes?item.quick_role_minutes+' min estimated':'Time to confirm with host'} · Host reviews requests</small>}
      <div className="lh-fit-reasons" aria-label="Why this matches">
       {supply?<span>Published supply request · goods must be received</span>:<>
        {(item.fit_reasons||[]).map(reason=><span key={reason}>{reason}</span>)}
        <span>{role?.skills.length?'Matches your shared skills':'No specialist skills required'}</span>
       </>}
      </div>
      {!!item.unknown_details?.length&&<p className="rg-hint lh-fit-unknown">Confirm with the host: {item.unknown_details.join(' · ')}</p>}
     </div>
     <button className="rg-button" onClick={()=>onOpen(item.id,supply?'supplies':'roles',supply?'supply-'+supply.id:role?'role-'+role.id:'')}>{supply?'View supply request':'View role'} <ArrowRight size={14}/></button>
    </li>;
   })}</ul>}
   {result.length>12&&<p className="rg-hint">Showing the first 12. Use Discover to browse more opportunities.</p>}
  </div>}
 </section>;
}
