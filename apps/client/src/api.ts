export type Task={id:string;title:string;description:string;minutes:number;skills:string[];deps:string[];done:boolean};
export type Member={id:string;name:string;role:string;skills:string[];capacity:number;available:boolean;opted_in:boolean;color:number};
export type Assignment={id:string;task_id:string;member_id:string;status:string;created_at:string};
export type Proposal={task_id:string;member_id:string;preserved:boolean;reason:string};
export type Match={status:string;coverage_status:string;proposals:Proposal[];unmatched:{task_id:string;reason:string}[];seconds:number;covered:number;total:number;revision:number};
export type Project={id:string;revision:number;join_code:string|null;is_organizer:boolean;title:string;goal:string;demo:boolean;plan_status:string;plan_source:string;plan_version:number;tasks:Task[];members:Member[];assignments:Assignment[];match:Match|null;activity:{id:string;actor:string;text:string;at:string}[];starts_at?:string|null;timezone?:string;help_request?:boolean;help_status?:'open'|'completed'|'canceled';roles?:{id:string;minutes:number}[];role_signups?:{user_id:string;role_id:string;status:string;verified_minutes?:number}[]};
export function roleLoad(project:Project,memberId:string){return (project.role_signups||[]).filter(s=>s.user_id===memberId&&['confirmed','attended'].includes(s.status)).reduce((n,s)=>n+(s.verified_minutes??project.roles?.find(r=>r.id===s.role_id)?.minutes??0),0)}
export type User={id:string;name:string;email:string};
export const skills=['Coordination','Programming','Teaching','Design','Outreach','Logistics','Gardening','Carpentry','Cooking','First aid','Tutoring','3D printing','Transportation','Translation','Physical labor','IT support','Packing and sorting'];
const base=process.env.EXPO_PUBLIC_API_URL || (typeof window!=='undefined'&&window.location.port==='8081'?`${window.location.protocol}//${window.location.hostname}:8000`:'');
let customBase='';
export function isDemoPage(){
 return typeof window!=='undefined' && /^\/demo\/?$/.test(window.location?.pathname || '');
}
export function getApiBase(){return isDemoPage()?'/demo':customBase||base;}
export function setApiBase(url:string){customBase=url.trim().replace(/\/+$/,'');}
export class ApiError extends Error {constructor(message:string,public status:number){super(message)}}
export function uuid(){return typeof crypto.randomUUID==='function'?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')}
export async function api<T>(path:string,body?:unknown,signal?:AbortSignal):Promise<T>{
 const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),45000);
 const abort=()=>controller.abort();
 if(signal?.aborted)abort();else signal?.addEventListener('abort',abort,{once:true});
 try {const r=await fetch(`${getApiBase()}/v1${path}`,{signal:controller.signal,credentials:'include',headers:{'Content-Type':'application/json'},...(body!==undefined?{method:'POST',body:JSON.stringify(body)}:{})});
 if(!r.ok){const data=await r.json().catch(()=>({}));const message=typeof data.detail==='string'?data.detail:Array.isArray(data.detail)?data.detail.map((x:{msg:string})=>x.msg.replace('Value error, ','')).join('; '):`Something went wrong (${r.status}). Please try again.`;throw new ApiError(message,r.status)}return r.json();}catch(e){if(e instanceof ApiError)throw e;throw new Error('Could not reach your workspace. Check your connection and try again.')}finally{clearTimeout(timer);signal?.removeEventListener('abort',abort)}
}
export const hours=(minutes:number)=>`${+(minutes/60).toFixed(1)}h`;
export async function downloadFile(path:string,filename:string){
 const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),45000);
 try {
  const response=await fetch(`${getApiBase()}/v1${path}`,{credentials:'include',signal:controller.signal});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw new ApiError(typeof data.detail==='string'?data.detail:'Could not download this file.',response.status)}
  const url=URL.createObjectURL(await response.blob());const link=document.createElement('a');link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();window.setTimeout(()=>URL.revokeObjectURL(url),10000);
 } finally {clearTimeout(timer)}
}
export const initials=(name:string)=>name.split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase();
