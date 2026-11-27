import React,{useState} from 'react';
import {Bell,Check,Info,Mail,Moon,Settings2,Sparkles,Sun,UserRound} from 'lucide-react';
import {api} from './api';
import {useBadgeRevealPreferences,type BadgeRevealStyle} from './badge-unlock/preferences';
import './settings.css';

export type Settings = {
  theme:'light'|'dark';
  event_reminders_in_app:boolean;
  message_alerts_in_app:boolean;
  event_reminders_email:boolean;
  message_alerts_email:boolean;
};
export type SettingsResponse = Settings & {theme_saved?:boolean;email_delivery_available:boolean;email_verification_available:boolean};

const notificationOptions = [
  {title:'Upcoming events',description:'Get a reminder within 24 hours of an event you’re hosting or confirmed to attend.',inApp:'event_reminders_in_app',email:'event_reminders_email'},
  {title:'Direct messages',description:'Show new messages in the main Inbox badge. You can always read them in Messages.',inApp:'message_alerts_in_app',email:'message_alerts_email'},
] as const;

export default function SettingsPage({settings,appearance,busy,onSave,onProfile,onVerified,onGuide,onOpenBadgeLab}:{settings:SettingsResponse;appearance:Settings['theme'];busy:boolean;onSave:(settings:Settings)=>void;onProfile:()=>void;onVerified:()=>void;onGuide?:()=>void;onOpenBadgeLab?:()=>void}) {
  const {email_delivery_available:available,email_verification_available:canVerify,theme_saved,...account}=settings;
  const saved={...account,theme:appearance};
  const [draft,setDraft]=useState(saved);
  const [revealPrefs,updateRevealPrefs]=useBadgeRevealPreferences();
  const changed=Object.keys(saved).some(key=>saved[key as keyof Settings]!==draft[key as keyof Settings]);

  return <div data-tour-id="settings-content" className="lh-settings">
    <header className="lh-settings-header"><Settings2 size={26}/><div><h1>Settings</h1><p>Manage appearance, notifications, profile privacy, and your account.</p></div></header>
    <form onSubmit={e=>{e.preventDefault();if(changed&&!busy)onSave(draft);}}>
      <section className="rg-panel lh-settings-panel">
        <h2>Appearance</h2>
        <div role="radiogroup" aria-label="Color theme" className="lh-theme-options">
          {([{id:'light',label:'Light',symbol:Sun},{id:'dark',label:'Dark',symbol:Moon}] as const).map(theme=><label key={theme.id} className="lh-theme-option">
            <input type="radio" name="theme" value={theme.id} checked={draft.theme===theme.id} onChange={()=>setDraft(current=>({...current,theme:theme.id}))}/>
            <span className={`lh-theme-swatch ${theme.id}`} aria-hidden="true"><i/><b/><b/></span>
            <span><theme.symbol size={17}/>{theme.label}</span>
          </label>)}
        </div>
      </section>
      <section className="rg-panel lh-settings-panel">
        <h2><Bell size={19}/> Notifications</h2>
        {notificationOptions.map(option=><fieldset key={option.inApp} className="lh-notification-row">
          <legend>{option.title}</legend><p>{option.description}</p>
          <div className="lh-actions">
            <label className="rg-checkbox"><input type="checkbox" checked={draft[option.inApp]} onChange={e=>setDraft({...draft,[option.inApp]:e.target.checked})}/>In app</label>
            <label className="rg-checkbox"><input type="checkbox" disabled={!available} checked={draft[option.email]} onChange={e=>setDraft({...draft,[option.email]:e.target.checked})}/>Email</label>
          </div>
        </fieldset>)}
        {!available&&(canVerify?<VerifyEmail onVerified={onVerified}/>:
          <p className="rg-info"><Mail size={17}/> Email delivery is currently unavailable.</p>)}
      </section>
      <button type="submit" className="rg-button rg-primary" disabled={busy||!changed}><Check size={16}/>{busy?'Saving…':'Save settings'}</button>
    </form>
    <section className="rg-panel lh-settings-panel lh-settings-profile"><div><h2>Profile and privacy</h2><p>Manage your skills, location, and profile visibility.</p></div>
      <div className="lh-actions">
        <button className="rg-button" onClick={onProfile}><UserRound size={16}/>Edit profile preferences</button>
        {onGuide&&<button data-tour-id="settings-tours" type="button" className="lh-header-help" onClick={onGuide}><Info size={16}/>Tutorials & Tours</button>}
      </div>
    </section>
    <section className="rg-panel lh-settings-panel lh-settings-reveal">
      <h2><Sparkles size={19}/> Badge unlock animations</h2>
      <p>Choose animation length, motion, and sound for badge reveals. These preferences apply to this browser.</p>
      <div role="radiogroup" aria-label="Badge reveal style" className="lh-reveal-style-options">
        {([
          {id:'cinematic',title:'Full cinematic',note:'Play the complete badge animation with lighting and particle effects.'},
          {id:'compact',title:'Quick reveal',note:'Show a shorter badge animation, lasting about 1–3 seconds.'},
          {id:'reduced',title:'Reduced motion',note:'Show the badge and its description immediately, with motion disabled.'},
        ] as {id:BadgeRevealStyle;title:string;note:string}[]).map(option=><label key={option.id} className="lh-reveal-style-card">
          <input type="radio" name="badge-reveal-style" value={option.id} checked={revealPrefs.style===option.id} onChange={()=>updateRevealPrefs({style:option.id})}/>
          <span><strong>{option.title}</strong><small>{option.note}</small></span>
        </label>)}
      </div>
      <label className="rg-checkbox">
        <input type="checkbox" checked={revealPrefs.soundEnabled} onChange={e=>updateRevealPrefs({soundEnabled:e.target.checked})}/>
        Play subtle chime audio on badge reveal (muted by default)
      </label>
      {onOpenBadgeLab&&<div className="lh-settings-dev-row">
        <small>Local development tools</small>
        <button type="button" className="rg-button" onClick={onOpenBadgeLab}><Sparkles size={15}/>Open Badge Animation Studio</button>
      </div>}
    </section>
  </div>;
}

function VerifyEmail({onVerified}:{onVerified:()=>void}) {
  const [sent,setSent]=useState(false);
  const [entering,setEntering]=useState(false);
  const [code,setCode]=useState('');
  const [pending,setPending]=useState(false);
  const [error,setError]=useState('');
  async function verify(confirm:boolean){
    if(pending)return;
    setPending(true);setError('');
    try{
      if(confirm){
        await api('/settings/email-verification/confirm',{code});
        onVerified();
      }else{
        await api('/settings/email-verification/request',{});
        setSent(true);setEntering(true);
      }
    }catch(error){setError((error as Error).message);}
    finally{setPending(false);}
  }
  return <div className="lh-email-verification">
    <span><Mail size={17}/> Verify your account address to turn on email alerts.</span>
    {entering&&<label className="rg-field">Verification code<input autoComplete="one-time-code" maxLength={32} value={code} onChange={event=>setCode(event.target.value)}
      onKeyDown={event=>{if(event.key==='Enter'){event.preventDefault();if(code.trim().length>=16)void verify(true);}}}/></label>}
    <div className="lh-actions">
      {entering&&<button type="button" className="rg-button rg-primary" disabled={pending||code.trim().length<16} onClick={()=>void verify(true)}>Verify email</button>}
      <button type="button" className="rg-button" disabled={pending} onClick={()=>void verify(false)}>{sent?'Send another code':'Send verification code'}</button>
      {!entering&&<button type="button" className="rg-text-button" onClick={()=>setEntering(true)}>I have a code</button>}
    </div>
    {sent&&!error&&<small role="status">Check the email inbox for your account address. Enter the code here within 15 minutes.</small>}
    {error&&<p className="rg-error" role="alert">{error}</p>}
  </div>;
}
