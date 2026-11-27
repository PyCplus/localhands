import React,{useEffect,useState} from 'react';
import {ArrowRight,ArrowLeft,Check,CheckCircle2,Eye,EyeOff,Loader2,MapPin,ShieldCheck,Sprout,Users,Plus,Navigation,Mail,KeyRound} from 'lucide-react';
import {api,User,skills} from './api';
import {Preferences,Place} from './community-api';
import './account.css';
import {MatchingPreferences} from './Matching.web';
import BrandMark from './BrandMark.web';

export type AuthLink={kind:'confirm'|'recovery';tokenHash:string};
type AuthView='signup'|'signin'|'waiting'|'resend'|'recover'|'confirm'|'reset';
type AuthConfig={message:string;email_confirmation:boolean;password_recovery:boolean};

export default function AccountForm({onSignedIn,onDemos,onPasswordReset,initialMode='signup',authLink,demoUrl}:{
 onSignedIn:(user:User,kind:'signup'|'signin')=>Promise<void>;onDemos:()=>void;onPasswordReset:()=>Promise<void>;
 initialMode?:'signup'|'signin';authLink:AuthLink|null;demoUrl?:string
}){
 const [view,setView]=useState<AuthView>(authLink?.kind==='confirm'?'confirm':authLink?.kind==='recovery'?'reset':initialMode);
 const [pending,setPending]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const [email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirmation,setConfirmation]=useState('');
 const [show,setShow]=useState(false),[authInfo,setAuthInfo]=useState<AuthConfig|null>(null);
 useEffect(()=>{api<AuthConfig>('/auth/config').then(setAuthInfo).catch(()=>{})},[]);
 const signup=view==='signup',signin=view==='signin',newPassword=signup||view==='reset';
 const mismatch=newPassword&&confirmation.length>0&&password!==confirmation;
 const title={
  signup:'Create your account',signin:'Welcome back',waiting:'Check your inbox',resend:'Get a new confirmation link',
  recover:'Reset your password',confirm:'Confirm your email',reset:'Choose a new password'
 }[view];
 const description={
  signup:'Join people making a difference nearby. Find ways to help, organize projects, and see the good you do together.',
  signin:'Pick up where you left off with your community.',
  waiting:'If your address is eligible, you’ll receive a confirmation link. Open it to finish creating your account.',
  resend:'Enter the email you used to sign up.',
  recover:'Enter your account email and we’ll send a reset link if the account exists.',
  confirm:'Confirm your address to finish setting up your LocalHands account.',
  reset:'Use at least 10 characters. After saving, sign in with your new password.'
 }[view];
 const submitLabel={signup:'Create my account',signin:'Sign in',waiting:'Send another link',resend:'Send confirmation link',recover:'Send reset link',confirm:'Confirm email and continue',reset:'Save new password'}[view];

 function changeView(next:AuthView){
  setView(next);setError('');setNotice('');setPassword('');setConfirmation('');setShow(false);
 }
 async function submit(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();
  if(pending)return;
  setError('');setNotice('');
  if(newPassword&&(!password.trim()||password!==confirmation)){
   setError(!password.trim()?'Choose a password containing more than spaces.':'The passwords do not match.');return;
  }
  const data=new FormData(event.currentTarget);
  setPending(true);
  let signedIn=false;
  try{
   if(signup||signin){
    const result=await api<User|{status:'confirmation_required';email:string}>(signup?'/auth/register':'/auth/login',{
     email,password,...(signup?{name:data.get('name'),confirmation_password:confirmation}:{})
    });
    if('status' in result){setEmail(result.email);changeView('waiting');return}
    signedIn=true;
    await onSignedIn(result,signup?'signup':'signin');
   }else if(view==='confirm'){
    const user=await api<User>('/auth/confirm',{token_hash:authLink?.tokenHash});
    signedIn=true;
    await onSignedIn(user,'signup');
   }else if(view==='reset'){
    await api('/auth/reset',{token_hash:authLink?.tokenHash,password,confirmation_password:confirmation});
    changeView('signin');
    setNotice('Password updated. Sign in with your new password.');
    await onPasswordReset();
   }else{
    await api(view==='recover'?'/auth/recover':'/auth/resend',{email});
    setNotice(view==='recover'?'If an account exists for that email, a reset link is on its way.':'If confirmation is still needed, a fresh link is on its way.');
   }
  }catch(e){
   if(signedIn){changeView('signin');setError('You signed in, but setup couldn’t load. Sign in again to resume.')}
   else setError((e as Error).message);
  }finally{setPending(false)}
 }

 return <>
  <div className={signup||signin?'rg-auth-intro rg-auth-brand':'rg-auth-intro'}>
   {signup||signin?<BrandMark size={56}/>:<span className="rg-auth-illustration">{view==='reset'?<KeyRound size={24}/>:<Mail size={24}/>}</span>}
   <div><h3>{title}</h3><p>{description}</p></div>
  </div>
  <form onSubmit={submit}>
   {signup&&<label className="rg-field">Your name<input name="name" required maxLength={80} autoComplete="name" placeholder="The name hosts and volunteers will see" disabled={pending}/></label>}
   {(signup||signin||view==='recover'||view==='resend')&&<label className="rg-field">Email address<input name="email" type="email" value={email} onChange={e=>setEmail(e.target.value)} required maxLength={200} autoComplete="email" placeholder="you@example.com" disabled={pending}/></label>}
   {view==='waiting'&&<div className="rg-auth-address"><Mail size={17}/><strong>{email}</strong></div>}
   {(signup||signin||view==='reset')&&<label className="rg-field">{view==='reset'?'New password':'Password'}<div className="rg-password-field"><input name="password" type={show?'text':'password'} required minLength={10} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)} autoComplete={newPassword?'new-password':'current-password'} disabled={pending}/><button type="button" aria-label={show?'Hide password':'Show password'} aria-pressed={show} onClick={()=>setShow(!show)}>{show?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label>}
   {newPassword&&<><p className={`rg-password-rule ${Array.from(password).length>=10?'valid':''}`}><CheckCircle2 size={13}/>At least 10 characters.</p><label className="rg-field">Confirm password<div className="rg-password-field"><input name="confirmation_password" type={show?'text':'password'} required minLength={10} maxLength={128} value={confirmation} onChange={e=>setConfirmation(e.target.value)} autoComplete="new-password" disabled={pending} aria-invalid={mismatch} aria-describedby={mismatch?'password-match-error':undefined}/>{confirmation&&password===confirmation&&<span className="rg-password-match"><Check size={16}/></span>}</div></label>{mismatch&&<p id="password-match-error" className="rg-password-mismatch">The passwords don’t match yet.</p>}</>}
   {notice&&<div className="rg-auth-notice" role="status"><CheckCircle2 size={17}/>{notice}</div>}
   {error&&<div className="rg-error" role="alert">{error}</div>}
   <button className="rg-button rg-primary full" type="submit" disabled={pending}>{pending?<><Loader2 size={16} className="spin"/>Working…</>:<>{submitLabel}<ArrowRight size={15}/></>}</button>
  </form>
  <div className="rg-auth-actions">
   <button disabled={pending} onClick={()=>changeView(signin?'signup':'signin')}>{signin?'Create an account':signup?'Already have an account? Sign in':'Back to sign in'}</button>
   {signin&&authInfo?.password_recovery&&<button disabled={pending} onClick={()=>changeView('recover')}>Forgot password?</button>}
   {((signin&&authInfo?.email_confirmation)||view==='confirm')&&<button disabled={pending} onClick={()=>changeView('resend')}>Resend confirmation</button>}
   {view==='reset'&&<button disabled={pending} onClick={()=>changeView('recover')}>Request a new reset link</button>}
   {view==='waiting'&&<button disabled={pending} onClick={()=>changeView('signup')}>Use a different email</button>}
  </div>
  {(signup||signin)&&authInfo&&<div className="rg-account-service-note"><ShieldCheck size={14}/><span>{authInfo.message}</span></div>}
  {(signup||signin)&&(demoUrl
   ?<a className="rg-text-button" href={demoUrl+'?demo=1&fresh=1'}>Try Guided Demo <ArrowRight size={13}/></a>
   :<button className="rg-text-button" disabled={pending} onClick={onDemos}>Explore demos without an account <ArrowRight size={13}/></button>)}
 </>
}

export function OnboardingWizard({user,initial,localities,onSaved}:{user:User;initial:Preferences;localities:Place[];onSaved:(profile:Preferences,close:boolean)=>void}){
 const [data,setData]=useState<Preferences>({...initial}),[step,setStep]=useState(Math.min(3,Math.max(1,initial.onboarding_step))),[pending,setPending]=useState(false),[error,setError]=useState('');
 const patch=(value:Partial<Preferences>)=>setData(d=>({...d,...value}));
 async function save(next:number,finish=false,close=false){if(pending)return;setError('');setPending(true);try{const profile=await api<Preferences>('/profile',{...data,discovery_locality:data.discovery_locality||data.city||data.region||data.country,use_radius:data.use_radius&&data.lat!==null&&data.lng!==null,onboarding_step:next,onboarding_completed:finish});setData(profile);onSaved(profile,close);if(!close)setStep(next)}catch(e){setError((e as Error).message)}finally{setPending(false)}}
 return <div className="rg-onboarding"><ol className="rg-onboarding-progress" aria-label="Account setup progress">{['Your skills','Your community','Your preferences'].map((name,i)=><li key={name} className={step===i+1?'active':step>i+1?'complete':''} aria-current={step===i+1?'step':undefined}><span>{step>i+1?<Check size={13}/>:i+1}</span>{name}</li>)}</ol>
 <p className="rg-account-created"><CheckCircle2 size={15}/>Your account is ready, {user.name.split(' ')[0]}. Let’s make it yours.</p>
 {step===1&&<><div className="rg-onboarding-title"><Users size={27}/><h3>There’s more than one way to help.</h3><p>Choose skills you’re comfortable offering. You can update these any time, and beginner-friendly roles don’t require any.</p></div><div className="rg-skill-choices rg-onboarding-skills">{skills.map(skill=><button type="button" key={skill} aria-pressed={data.skills.includes(skill)} disabled={pending} className={data.skills.includes(skill)?'selected':''} onClick={()=>patch({skills:data.skills.includes(skill)?data.skills.filter(s=>s!==skill):[...data.skills,skill]})}>{data.skills.includes(skill)?<Check size={14}/>:<Plus size={14}/>} {skill}</button>)}</div><div className="rg-info"><ShieldCheck size={16}/>Signing up never commits you to a role. You request the work you want to do.</div></>}
 {step===2&&<><div className="rg-onboarding-title"><MapPin size={27}/><h3>Find good things close to home.</h3><p>Location is optional. Choose a city, state, or country—or leave it blank and explore everywhere.</p></div><label className="rg-field">City (optional)<input list="onboarding-cities" autoComplete="address-level2" value={data.city} maxLength={100} disabled={pending} onChange={e=>{const city=e.target.value,known=localities.find(l=>l.city===city);patch(known?{...known,discovery_locality:known.city}:{city,discovery_locality:city,lat:null,lng:null})}}/></label><datalist id="onboarding-cities">{localities.map(l=><option value={l.city} key={l.city}>{l.region}, {l.country}</option>)}</datalist><div className="rg-form-grid"><label className="rg-field">State / region (optional)<input autoComplete="address-level1" value={data.region} disabled={pending} maxLength={100} onChange={e=>patch({region:e.target.value})}/></label><label className="rg-field">Country (optional)<input autoComplete="country-name" value={data.country} disabled={pending} maxLength={100} onChange={e=>patch({country:e.target.value})}/></label></div><label className="rg-field">Home address (private, optional)<input autoComplete="street-address" value={data.address} maxLength={240} disabled={pending} onChange={e=>patch({address:e.target.value})} placeholder="You can leave this blank"/></label><div className="rg-form-grid"><label className="rg-field">Nearby opportunities<select value={data.radius_km} disabled={pending} onChange={e=>patch({radius_km:Number(e.target.value)})}>{[5,10,25,50,100,250].map(n=><option key={n} value={n}>Within {n} km</option>)}</select></label><label className="rg-checkbox"><input type="checkbox" checked={data.use_radius} disabled={pending} onChange={e=>patch({use_radius:e.target.checked})}/>Use a radius filter</label></div><button className="rg-text-button" type="button" disabled={pending} onClick={()=>{if(!navigator.geolocation){setError('Device location is unavailable. You can choose a city instead.');return}navigator.geolocation.getCurrentPosition(p=>patch({lat:p.coords.latitude,lng:p.coords.longitude,use_radius:true}),()=>setError('Location wasn’t available. You can continue with a city or leave location blank.'))}}><Navigation size={14}/>Use my device location</button><div className="rg-info"><ShieldCheck size={16}/>Your home address and search coordinates are private. Radius search uses a supported city’s center or your device location. Typing a street address does not set the search center.</div>{data.use_radius&&data.lat===null&&<p className="rg-hint">To search within a radius, select a suggested city or choose Use my device location. Otherwise, search by city, state, or country.</p>}</>}
 {step===3&&<><div className="rg-onboarding-title"><ShieldCheck size={27}/><h3>Choose what others can see</h3><p>You can volunteer and host with the same account. Only share the public profile information you’re comfortable with.</p></div><div className="rg-onboarding-summary"><span><strong>{user.name}</strong><small>{user.email}</small></span><span><strong>{data.skills.length?`${data.skills.length} skills selected`:'Open to beginner-friendly roles'}</strong><small>{[data.city,data.region,data.country].filter(Boolean).join(', ')||'Exploring all communities'}</small></span></div><MatchingPreferences value={data} onChange={patch} disabled={pending}/><label className="rg-checkbox"><input type="checkbox" checked={data.leaderboard_opt_in} disabled={pending} onChange={e=>patch({leaderboard_opt_in:e.target.checked})}/>Show my display name and general area on community leaderboards</label><p className="rg-hint">This is optional. Your email, home address, and private messages never appear on a leaderboard. Only host-confirmed contributions count.</p><div className="rg-info"><Sprout size={18}/>After setup, open Discover to request a volunteer role or offer supplies. Choose Host something good to create your own event or goal.</div></>}
 {error&&<div className="rg-error" role="alert">{error}</div>}
 <div className="rg-onboarding-actions">{step>1&&<button type="button" className="rg-button" disabled={pending} onClick={()=>setStep(step-1)}><ArrowLeft size={14}/>Back</button>}<button className="rg-button rg-primary" type="button" disabled={pending} onClick={()=>save(step===3?3:step+1,step===3,step===3)}>{pending?<Loader2 className="spin" size={15}/>:step===3?'Finish setup':'Save & continue'}<ArrowRight size={14}/></button></div><button className="rg-text-button rg-finish-later" disabled={pending} onClick={()=>save(step,false,true)}>Finish later · I can explore without these details</button>
 </div>
}
