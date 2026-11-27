import React,{useEffect,useState} from 'react';
import {ArrowRight,GitMerge} from 'lucide-react';
import {api} from './api';
import {communityAction,type Opportunity} from './community-api';

type BatchMission={id:string;title:string;due_at:string};
type Proposal={id:string;project_id:string;project_title:string;name:string;reason:string};
type Run={id:string;status:string;expires_at:string;pool_truncated:boolean;
 objective:{places:number};greedy:{places:number};proposals:Proposal[];
 missions:{id:string;title:string;covered:number;open:number}[]};
type BatchView={projects:BatchMission[];can_run:boolean;latest:Run|null};

export default function MissionBatch({id,onChanged}:{id:string;onChanged:()=>void}){
 const [view,setView]=useState<BatchView|null>(null),[selection,setSelection]=useState<string[]>([]);
 const [pending,setPending]=useState<string|null>(null),[sent,setSent]=useState<string[]>([]);
 const [error,setError]=useState(''),[notice,setNotice]=useState('');
 const path=`/projects/${id}/mission-batch`;
 useEffect(()=>{
  const controller=new AbortController();
  api<BatchView>(path,undefined,controller.signal).then(value=>{
   if(!controller.signal.aborted){setView(value);setError('');}
  }).catch(e=>{if(!controller.signal.aborted)setError(e.message);});
  return()=>controller.abort();
 },[path]);

 async function runBatch(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();if(pending||!selection.length)return;
  setPending('run');setNotice('');setError('');
  try{
   const anchor=await api<Opportunity>(`/projects/${id}/community`);
   const result=await api<Run>(path,{revision:anchor.revision,other_projects:selection});
   setView(current=>current?{...current,latest:result}:current);setSent([]);onChanged();
  }catch(e){setError((e as Error).message);}
  finally{setPending(null);}
 }

 async function invite(run:Run,proposal:Proposal){
  if(pending)return;
  setPending(proposal.id);setNotice('');setError('');
  try{
   const target=await api<Opportunity>(`/projects/${proposal.project_id}/community`);
   await communityAction(target,'invite_volunteer',{batch_project_id:id,batch_id:run.id,proposal_id:proposal.id});
   setSent(previous=>[...previous,proposal.id]);setNotice(`Invitation sent to ${proposal.name}.`);onChanged();
  }catch(e){setError((e as Error).message);}
  finally{setPending(null);}
 }

 const latest=view?.latest;
 const expired=Boolean(latest&&new Date(latest.expires_at).getTime()<=Date.now());
 if(view&&!view.projects.length&&!latest)return null;
 return <section className="rg-panel lh-mission-summary">
  <div className="lh-mission-heading"><GitMerge size={22}/><div><h2>Match across Skill Missions</h2>
   <p>Look for volunteers across several missions at once. Each match is a suggestion you can review and invite.</p></div></div>
  {view?.can_run&&view.projects.length>0&&<form onSubmit={runBatch}>
   <fieldset className="lh-mission-fields rg-editor-block"><legend>Include other missions</legend>
    <p className="rg-hint">Choose up to seven missions due within the next 30 days.</p>
    {view.projects.map(project=><label className="rg-checkbox" key={project.id}><input type="checkbox"
     checked={selection.includes(project.id)} disabled={Boolean(pending)||(selection.length>=7&&!selection.includes(project.id))}
     onChange={event=>setSelection(previous=>event.target.checked?[...previous,project.id]:previous.filter(item=>item!==project.id))}/>{project.title}</label>)}
   </fieldset>
   <button className="rg-button rg-primary" disabled={Boolean(pending)||!selection.length}>{pending==='run'?'Matching…':'Find batch matches'} <ArrowRight size={14}/></button>
  </form>}
  {error&&<p className="rg-error" role="alert">{error}</p>}
  {notice&&<p role="status">{notice}</p>}
  {latest&&<div className="lh-mission-work">
   <h3>{latest.objective.places} places proposed across {latest.missions.length} missions</h3>
   <p>{latest.status==='OPTIMAL'?'Best result for the candidates searched.':'Matching reached its time limit. There may be a better result.'}</p>
   {latest.pool_truncated&&<p>This search checked a limited number of eligible volunteers. It may not include everyone available.</p>}
   <ul>{latest.missions.map(mission=><li key={mission.id}>{mission.title} · {mission.covered} of {mission.open} open places proposed</li>)}</ul>
   {expired&&<p>These suggestions have expired. Run matching again before sending invitations.</p>}
   {latest.proposals.map(proposal=><article className="lh-mission-work" key={proposal.id}>
    <strong>{proposal.name} · {proposal.project_title}</strong><p>{proposal.reason}</p>
    <button className="rg-button" disabled={expired||Boolean(pending)||sent.includes(proposal.id)}
     onClick={()=>void invite(latest,proposal)}>{sent.includes(proposal.id)?'Invitation sent':`Invite ${proposal.name}`}</button>
   </article>)}
  </div>}
 </section>;
}
