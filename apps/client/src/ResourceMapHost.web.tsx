import React,{useEffect,useState} from 'react';
import {MapPinned,ShieldCheck} from 'lucide-react';
import {api} from './api';
import type {Opportunity} from './community-api';
import type {HostMapStatus,Organization,Publication} from './resource-map-api';
import './resource-map.css';

const organizationKinds=['Pantry','Library','School','Community group','Nonprofit'];
const localDate=(value:string)=>{
 const date=new Date(value);
 return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
};

export default function ResourceMapHost({opportunity,onPublished,onClaimed,reviewVersion}:{opportunity:Opportunity;onPublished:()=>void;onClaimed:()=>void;reviewVersion:number}){
 const [data,setData]=useState<HostMapStatus|null>(null);
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 const [busy,setBusy]=useState(false);
 const [loaded,setLoaded]=useState(false);
 useEffect(()=>{
  const controller=new AbortController();
  api<HostMapStatus>(`/resource-map/publication/${opportunity.id}`,undefined,controller.signal)
   .then(value=>{if(!controller.signal.aborted){setData(value);setLoaded(true);}})
   .catch(e=>{if(!controller.signal.aborted){setError(e.message);setLoaded(true);}});
  return()=>controller.abort();
 },[opportunity.id,reviewVersion]);
 const organization=data?.organization;
 const publication=data?.publication;
 const remote=opportunity.microtask?.work_mode==='remote';
 const defaultEnd=opportunity.ends_at||opportunity.microtask?.due_at||new Date(Date.now()+7*86400000).toISOString();
 async function claim(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();
  const form=new FormData(event.currentTarget);
  setBusy(true);setError('');setNotice('');
  try{
   const value=await api<Organization>('/resource-map/organization',{
    name:form.get('name'),kind:form.get('kind'),website:form.get('website')||null,
   });
   setData(previous=>({organization:value,publication:previous?.publication||null}));
   setNotice('Organization submitted for review.');
   onClaimed();
  }catch(e){setError(e instanceof Error?e.message:'Could not submit this organization.');}
  finally{setBusy(false);}
 }
 async function publish(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();
  const form=new FormData(event.currentTarget);
  const lat=String(form.get('latitude')||'').trim(),lng=String(form.get('longitude')||'').trim();
  setBusy(true);setError('');setNotice('');
  try{
   const result=await api<{publication:Publication}>(`/resource-map/publication/${opportunity.id}`,{
    revision:opportunity.revision,public_location:form.get('public')==='on',priority:form.get('priority'),
    expires_at:new Date(String(form.get('expires'))).toISOString(),logistics:form.get('logistics'),
    latitude:lat?Number(lat):null,longitude:lng?Number(lng):null,
   });
   setData(previous=>({organization:previous?.organization||null,publication:result.publication}));
   setNotice('Current needs confirmed on the resource map.');
   onPublished();
  }catch(e){setError(e instanceof Error?e.message:'Could not publish these needs.');}
  finally{setBusy(false);}
 }
 return <section className="rg-panel resource-host">
  <div className="resource-host-heading"><MapPinned size={22}/><div><h2>{remote?'Organization review':'Community resource map'}</h2>
   <p>{remote?'A reviewed organization can publish a remote Skill Mission in Discover.':'Publish supplies and volunteer roles with organization review and a current deadline.'}</p></div></div>
  {!loaded&&<p role="status">Checking whether this listing can appear on the map…</p>}
  {loaded&&data&&!organization?.verified_at&&<>
   {organization&&<p className="resource-status">Awaiting review for {organization.name}. A LocalHands operator verifies your connection to the organization before it can publish.</p>}
   <form onSubmit={claim} key={organization?.name||'new'}>
    <div className="rg-form-grid"><label className="rg-field">Organization name<input name="name" minLength={3} maxLength={100} required defaultValue={organization?.name}/></label>
     <label className="rg-field">Organization type<select name="kind" defaultValue={organization?.kind||'Community group'}>
      {organizationKinds.map(kind=><option key={kind}>{kind}</option>)}</select></label></div>
    <label className="rg-field">Public website (optional)<input name="website" type="url" maxLength={300} defaultValue={organization?.website}/></label>
    <button className="rg-button rg-primary" disabled={busy}>{organization?'Update review request':'Request organization review'}</button>
   </form>
  </>}
  {organization?.verified_at&&<>
   <p className="resource-status"><ShieldCheck size={16}/> {organization.name} · Organization reviewed</p>
   {remote?<p>{opportunity.visibility==='public'?'Volunteers can find this mission in Discover.':'Use Edit details to publish this mission in Discover.'}</p>:opportunity.visibility!=='public'?<p>Make this opportunity public before publishing on the map.</p>:
    <form onSubmit={publish} key={publication?.confirmed_at||'unpublished'}>
     {publication&&<p>Last confirmed {new Date(publication.confirmed_at).toLocaleString()}</p>}
     <div className="rg-form-grid">
      <label className="rg-field">Need deadline<input name="expires" type="datetime-local" defaultValue={localDate(publication?.expires_at||defaultEnd)} required/></label>
      <label className="rg-field">Organizer priority<select name="priority" defaultValue={publication?.priority||'normal'}>
       <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
      </select></label>
     </div>
     <label className="rg-field">Public drop-off or check-in instructions<textarea name="logistics" minLength={10} maxLength={500}
      defaultValue={publication?.logistics} required placeholder="When donations are accepted and where to check in"/></label>
     <details><summary>Enter a different public facility location</summary><p>Selecting a supported city places the marker at its approximate center. Enter public venue coordinates for a more precise marker.</p>
      <div className="rg-form-grid"><label className="rg-field">Public latitude<input name="latitude" type="number" step="any" min="-90" max="90" defaultValue={publication?.latitude}/></label>
       <label className="rg-field">Public longitude<input name="longitude" type="number" step="any" min="-180" max="180" defaultValue={publication?.longitude}/></label></div>
     </details>
     <label className="rg-checkbox"><input name="public" type="checkbox" required/>I confirm these needs are current and this is a public facility or general area.</label>
     <button className="rg-button rg-primary" disabled={busy}>{publication?'Reconfirm current needs':'Publish on resource map'}</button>
    </form>}
  </>}
  {notice&&<p className="resource-status" role="status">{notice}</p>}
  {error&&<p className="rg-error" role="alert">{error}</p>}
 </section>;
}
