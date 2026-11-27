import React, {useEffect, useRef, useState} from 'react';
import {ArrowLeft, ArrowRight, Bell, CalendarDays, Check, Clock3, Compass, HandHeart, Mail, MapPin, Package, Plus, RotateCcw, Users} from 'lucide-react';
import PracticeLab,{practiceLabs} from './PracticeLab.web';
import {BadgeArt,BadgeReveal} from './Badges.web';
import {PointCoin,HeaderPoints} from './CommunityPoints.web';
import {api, hours} from './api';
import {dateLabel, Role, Place} from './community-api';
import BrandMark from './BrandMark.web';
import './guided.css';

const skillOptions = ['Programming', 'Teaching', 'Gardening', 'Carpentry', 'Logistics', 'Coordination'];
const chapters = ['Your skills', 'Find a role', 'Show up', 'See your impact', 'Host an event'];
type Match = {
  role: Role;
  event: {id: string; title: string; goal: string; host: string; location: Place; starts_at: string; timezone: string; supply: string};
  reason: string;
};
const initialHost = {
  title: 'Neighborhood Garden Morning',
  purpose: 'Plant native flowers and mulch the shared paths with neighbors.',
  venue: 'Maple Street Community Garden',
  date: '',
  role: 'Planting crew',
  skill: '',
  supplies: 'Gardening gloves',
  announcement: 'Meet at the garden gate 10 minutes early. Bring water and wear closed-toe shoes.',
};
const initial = {step: 0, practiceId:'', skills: [] as string[], choice: null as Match | null, host: initialHost, donated: true, confirmed: false};
const storageKey = 'localhands.walkthrough.v1';
function readProgress(account?:string): typeof initial {
  try {
    const raw = account ? localStorage.getItem(storageKey+'.'+account) : sessionStorage.getItem(storageKey);
    return raw ? {...initial, ...JSON.parse(raw)} : initial;
  } catch {return initial;}
}
function Action({children, onClick, primary = true, disabled = false, type = 'button'}: {
  children: React.ReactNode; onClick?: () => void; primary?: boolean; disabled?: boolean; type?: 'button' | 'submit';
}) {
  return <button className={`rg-button ${primary ? 'rg-primary' : ''}`} onClick={onClick} disabled={disabled} type={type}>{children}</button>;
}
function Note({title, children, from}: {title: string; children: React.ReactNode; from: string}) {
  return <div className="lh-practice-note"><span><Mail size={19}/></span><div><small>{from}</small><strong>{title}</strong><p>{children}</p></div></div>;
}

export default function Walkthrough({onExit,account,onComplete,onTutorial}: {onExit: () => void; account?:string; onComplete?:(projectId:string)=>void; onTutorial?:()=>void}) {
  const [progress, setProgress] = useState(()=>readProgress(account));
  const [matches, setMatches] = useState<Match[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef<HTMLHeadingElement>(null);
  const {step, skills, choice, host, donated, confirmed} = progress;
  const labels=account?[...chapters,'Community toolkit']:chapters;
  const chapter = step>=11?5:step <= 1 ? step : step <= 3 ? 2 : step === 4 ? 3 : 4;
  const selected = choice?.event;
  const go = (next: number) => setProgress(current => ({...current, step: next}));
  function updateHost(key: keyof typeof initialHost, value: string) {
    setProgress(current => ({...current, host: {...current.host, [key]: value}}));
  }
  useEffect(() => {
    try {if(account)localStorage.setItem(storageKey+'.'+account,JSON.stringify(progress));else sessionStorage.setItem(storageKey, JSON.stringify(progress));} catch {}
  }, [progress,account]);
  useEffect(() => {
    heading.current?.focus({preventScroll: true});
    window.scrollTo(0, 0);
  }, [step, confirmed]);
  const skillKey = skills.join(',');
  useEffect(() => {
    if (step !== 1) return;
    let active = true;
    setBusy(true);
    setError('');
    api<Match[]>('/walkthrough/recommendations', {skills: skillKey ? skillKey.split(',') : []})
      .then(list => {if (active) setMatches(list);})
      .catch((err: Error) => {if (active) setError(err.message);})
      .finally(() => {if (active) setBusy(false);});
    return () => {active = false;};
  }, [step, skillKey]);

  async function createPractice() {
    if(busy)return;
    if(!account || progress.practiceId){go(7);return;}
    setError('');setBusy(true);
    try {
      const start=new Date(host.date);
      const project=await api<{id:string}>('/community',{
        title:host.title.trim(),goal:host.purpose.trim(),category:'Neighborhood',demo:true,visibility:'private',
        starts_at:start.toISOString(),ends_at:new Date(start.getTime()+7200000).toISOString(),
        timezone:Intl.DateTimeFormat().resolvedOptions().timeZone,location:{city:'Claremont',region:'California',country:'United States',venue:host.venue.trim()},
        roles:[{id:'practice-role',title:host.role.trim(),description:'Help the practice team complete the event.',slots:2,minutes:120,skills:host.skill?[host.skill]:[]}],
        supplies:host.supplies.trim()?[{id:'practice-supply',title:host.supplies.trim(),unit:'items',quantity:2,kind:'donate'}]:[],
      });
      setProgress(old=>({...old,step:7,practiceId:project.id}));
    } catch(err){setError((err as Error).message);} finally {setBusy(false);}
  }
  function restart() {
    setError('');
    setMatches([]);
    setBusy(false);
    setProgress(initial);
  }
  const titles = ['Build your demo profile', 'Find your first community event', 'Request your place',
    confirmed ? 'Check your inbox' : 'Your request is pending', 'Your good work counted', 'Host your first event', 'Add a role and supplies',
    'Try the hosting panel', 'Send a role announcement', 'Your announcement was delivered', 'You finished hosting an event'];
  const minDate = new Date(Date.now() + 60000);
  const localDate = (date: Date) => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const defaultDate = localDate(new Date(Date.now() + 86400000));

  return <div className="community-app lh-walkthrough">
    <header className="lh-walkthrough-top">
      <button className="rg-plain rg-logo" onClick={onExit}><BrandMark/>LocalHands</button>
      <HeaderPoints practice total={step>=4&&choice?Math.floor(100*Math.cbrt(150+choice.role.minutes)):0} gain={step===4&&choice?{from:0,to:Math.floor(100*Math.cbrt(150+choice.role.minutes)),key:4}:null}/>
      <div className="lh-walkthrough-controls">{onTutorial&&<button className="rg-button" onClick={onTutorial}>Workspace tutorial</button>}
       <button className="rg-button" onClick={onExit}>{account?'Pause tutorial':'Exit demo'} <ArrowRight size={14}/></button></div>
    </header>
    <main className="lh-walkthrough-frame">
      <aside className="lh-walkthrough-rail" aria-label="Demo progress">
        <span className="lh-demo-label"><Compass size={15}/> {account?'Account tutorial · ~10 min':'Guided demo'}</span>
        <ol>{labels.map((label, index) => <li key={label} aria-current={index === chapter ? 'step' : undefined}>
          <span>{index < chapter ? <Check size={14}/> : index + 1}</span>{label}
        </li>)}</ol>
        <p>{account?'About ten minutes. Practice a shift, host a private event, and explore the tools your team can use. Pause anytime and resume from Settings.':'Practice with fictional events, a sample host, and a private demo profile.'}</p>
        {!account && step > 0 && <button className="rg-text-button" onClick={restart}><RotateCcw size={14}/>Start over</button>}
      </aside>
      <section className="lh-walkthrough-card">
        <div className="lh-demo-mobile">Step {chapter + 1} of {labels.length} · {account?'Account tutorial':'Guided demo'}</div>
        <div className="lh-demo-stage lh-screen-enter" key={step}>
          {account&&step>=11&&<span className="rg-kicker">Community toolkit · {step-10} of {practiceLabs.length}</span>}<h1 tabIndex={-1} ref={heading}>{step>=11?practiceLabs[step-11]?.title:titles[step]}</h1>
          {step === 0 && <>
            <p>Choose skills you’d like to use in the fictional community of Claremont. You can also try a beginner role. No email or password needed.</p>
            <div className="lh-demo-profile"><span className="rg-avatar">GV</span><div><strong>Guest volunteer</strong><small><MapPin size={13}/>Claremont, California</small></div></div>
            <div className="rg-skill-choices lh-demo-skills">{skillOptions.map(skill => <button key={skill} type="button"
              aria-pressed={skills.includes(skill)} className={skills.includes(skill) ? 'selected' : ''}
              onClick={() => setProgress(current => ({...current, skills: current.skills.includes(skill) ? current.skills.filter(s => s !== skill) : [...current.skills, skill]}))}>
              {skills.includes(skill) ? <Check size={15}/> : <Plus size={15}/>} {skill}
            </button>)}</div>
            <div className="lh-demo-actions"><Action onClick={() => go(1)}>{skills.length ? 'Find roles that fit' : 'Find beginner roles'} <ArrowRight size={16}/></Action>
              {!account&&<Action primary={false} onClick={() => go(5)}>Try hosting first</Action>}</div>
          </>}
          {step === 1 && <>
            <p>{skills.length ? `Your demo skills: ${skills.join(', ')}. Pick a matched role or try a beginner role.` : 'These roles welcome volunteers without prior experience.'}</p>
            {busy ? <p role="status">Matching roles…</p> : error ?
              <div className="rg-error" role="alert">{error} Go back and try again.</div> :
              <div className="lh-demo-results">{matches.map(item => <button key={item.event.id + item.role.id} className="lh-demo-match"
                onClick={() => setProgress(current => ({...current, choice: item, step: 2}))}>
                <span className="lh-demo-match-icon">{item.role.skills.length ? <HandHeart size={20}/> : <Users size={20}/>}</span>
                <span><strong>{item.role.title}</strong><small>{item.event.title} · {dateLabel(item.event)}</small><p>{item.reason}</p></span>
                <ArrowRight size={16}/></button>)}</div>}
            <Action primary={false} onClick={() => go(0)}><ArrowLeft size={15}/>Change skills</Action>
          </>}
          {step === 2 && selected && choice && <>
            <p>Send a request to {selected.host}. The host confirms your place before you’re expected to show up.</p>
            <div className="lh-demo-event"><strong>{selected.title} · {choice.role.title}</strong><p>{selected.goal}</p><div><CalendarDays size={15}/>{dateLabel(selected)}</div>
              <div><MapPin size={15}/>{selected.location.venue}</div><div><Clock3 size={15}/>{hours(choice.role.minutes)} of volunteering</div></div>
            <label className="rg-checkbox lh-demo-donate"><input type="checkbox" checked={donated} onChange={e => setProgress(current => ({...current, donated: e.target.checked}))}/>Also pledge 2 {selected.supply}</label>
            <div className="lh-demo-actions"><Action onClick={() => setProgress(current => ({...current, step: 3, confirmed: false}))}>Request this role <ArrowRight size={16}/></Action><Action primary={false} onClick={() => go(1)}>Back to roles</Action></div>
          </>}
          {step === 3 && selected && choice && !confirmed && <>
            <p className="lh-demo-success" role="status"><Check size={17}/>Request sent to {selected.host}.</p>
            <p>In a real event, wait for the host to confirm your place. We’ll simulate that response so you can see what arrives in your inbox.</p>
            <Action onClick={() => setProgress(current => ({...current, confirmed: true}))}>Simulate a host reply <Mail size={16}/></Action>
          </>}
          {step === 3 && selected && choice && confirmed && <>
            <p className="lh-demo-success" role="status"><Check size={17}/>Your demo host confirmed your place.</p>
            <Note from={selected.host} title="Your volunteer place is confirmed">You’re booked as {choice.role.title} for {selected.title}.</Note>
            <Note from={`${selected.host} · Role announcement`} title="Where to meet">Meet at the entrance to {selected.location.venue} ten minutes before the event.
              {donated && ` Bring your pledged ${selected.supply} to the check-in table.`}</Note>
            <Note from="LocalHands · Event reminder" title="Your event starts within 24 hours">{dateLabel(selected)} at {selected.location.venue}. Check your inbox for updates before you leave.</Note>
            <p>In the real app, hosts can send updates to everyone, selected roles, or individual volunteers.</p>
            <Action onClick={() => go(4)}>Simulate attending the event <ArrowRight size={16}/></Action>
          </>}
          {step === 4 && selected && choice && <>
            <Note from={selected.host} title="Your attendance was verified">Thanks for helping at {selected.title}! I verified {choice.role.minutes} minutes of volunteering{donated ? ' and marked your supply pledge received' : ''}.</Note>
            <div className="lh-demo-impact"><span><CalendarDays size={20}/><strong>1</strong>Event attended</span>
              <span><Clock3 size={20}/><strong>{hours(choice.role.minutes)}</strong>Verified hours</span>
              <span><PointCoin size={22}/><strong>{Math.floor(100*Math.cbrt(150+choice.role.minutes))}</strong>Community Points</span></div>
            <BadgeReveal badge={{id:"first-step",title:"First good step",description:"You showed up for your first community event."}} contribution={selected.title} onDone={()=>go(5)}/>
            <p>In the real app, only host-confirmed contributions count. These practice rewards stay in the demo.</p>
            <div className="lh-demo-actions"><Action onClick={() => go(5)}>Try hosting an event <ArrowRight size={16}/></Action><Action primary={false} onClick={onExit}>{account?'Pause tutorial':'Exit demo'}</Action></div>
          </>}
          {step === 5 && <form onSubmit={e => {e.preventDefault(); setProgress(current => ({...current, step: 6, host: {...current.host, date: current.host.date || defaultDate}}));}}>
            <p>Your tutorial event is fictional and stays private. Pick a name, purpose, and optional meeting point. Set a start time to create a community event. Ongoing community goals don’t need a date.</p>
            <label className="rg-field">Event name<input value={host.title} onChange={e => updateHost('title', e.target.value)} required minLength={3} maxLength={100}/></label>
            <label className="rg-field">What will happen?<textarea value={host.purpose} onChange={e => updateHost('purpose', e.target.value)} required minLength={20} maxLength={2000} rows={3}/></label>
            <div className="rg-form-grid"><label className="rg-field">Meeting point<input value={host.venue} onChange={e => updateHost('venue', e.target.value)} maxLength={160}/></label>
              <label className="rg-field">Starts<input type="datetime-local" min={localDate(minDate)} value={host.date || defaultDate} onChange={e => updateHost('date', e.target.value)} required/></label></div>
            <p>Your practice event runs for two hours. When creating a real event, you’ll choose an end time too.</p>
            <div className="lh-demo-actions"><Action type="submit">Continue to roles <ArrowRight size={16}/></Action><Action primary={false} onClick={() => go(choice ? 4 : 0)}>Back</Action></div>
          </form>}
          {step === 6 && <form onSubmit={e => {e.preventDefault(); void createPractice();}}>
            <p>Give volunteers a specific job. Set a required skill only if the job needs it, and list supplies neighbors could lend or donate.</p>
            <label className="rg-field">Volunteer role<input value={host.role} onChange={e => updateHost('role', e.target.value)} required minLength={3} maxLength={100}/></label>
            <label className="rg-field">Required skill<select value={host.skill} onChange={e => updateHost('skill', e.target.value)}><option value="">Open to beginners</option>{skillOptions.map(skill => <option key={skill}>{skill}</option>)}</select></label>
            <label className="rg-field">Supply request (optional)<input value={host.supplies} onChange={e => updateHost('supplies', e.target.value)} maxLength={100}/></label>
            <div className="lh-demo-actions">{error&&<p role="alert" className="rg-error">{error}</p>}<Action type="submit" disabled={busy}>{busy?'Saving…':'Create practice event'} <ArrowRight size={16}/></Action><Action primary={false} onClick={() => go(5)}>Back to details</Action></div>
          </form>}
          {step === 7 && <>
            <p>{host.title} is ready. Review the first request before confirming a place.</p>
            <div className="lh-demo-event"><strong>Taylor Morgan</strong><p>Requested role: {host.role}{host.skill && ` · Profile skill: ${host.skill}`}</p>
              {host.date && <div><CalendarDays size={16}/>{new Date(host.date).toLocaleString()} · {host.venue}</div>}
              {host.supplies && <div><Package size={16}/>Supplies requested: {host.supplies}</div>}</div>
            <Action onClick={() => go(8)}>Confirm volunteer place <Check size={16}/></Action>
          </>}
          {step === 8 && <form onSubmit={e => {e.preventDefault(); go(9);}}>
            <p className="lh-demo-success"><Check size={17}/>Taylor’s place is confirmed.</p>
            <div className="lh-demo-event"><Bell size={19}/><p>With a dated event, LocalHands shows a reminder to you and your confirmed volunteers within 24 hours of the start.</p></div>
            <p>Send the {host.role} role a meeting point or a note about what to bring.</p>
            <label className="rg-field">Role announcement<textarea required minLength={5} maxLength={4000} rows={4}
              value={host.announcement} onChange={e => updateHost('announcement', e.target.value)}/></label>
            <Action type="submit">Send practice announcement <Mail size={16}/></Action>
          </form>}
          {step === 9 && <>
            <p className="lh-demo-success"><Check size={17}/>Announcement delivered to Taylor’s practice inbox.</p>
            <Note from={`${host.title} · ${host.role}`} title="A note before we meet">{host.announcement}</Note>
            <p>After the event, open the host’s service roster and approve the time Taylor actually volunteered. Use the practice action below to record two hours.</p>
            <Action onClick={() => go(10)}>Confirm Taylor’s 2 hours <Check size={16}/></Action>
          </>}
          {step === 10 && <>
            <p className="lh-demo-success"><Check size={17}/>Taylor’s two hours have been approved. Taylor’s practice inbox and impact totals have been updated.</p>
            <div className="lh-demo-badge"><BadgeArt id="first-step" size={49}/><div><strong>First good step</strong><p>One event attended and two verified hours earned Taylor {Math.floor(100*Math.cbrt(150+120))} Community Points.</p></div></div>
            <p>In a real event, you can also track supplies, look for skill-matched volunteers, and coordinate tasks in the workspace.</p>
            <div className="lh-demo-actions"><Action onClick={account?()=>go(11):onExit}>{account?'Explore the community toolkit':'Return to LocalHands'} <ArrowRight size={16}/></Action>
              {!account&&<Action primary={false} onClick={choice ? restart : () => go(0)}>{choice ? 'Start over' : 'Try volunteering'}</Action>}</div>
          </>}
          {account&&step>=11&&practiceLabs[step-11]&&<PracticeLab key={step} index={step-11} onNext={()=>{
            if(step<10+practiceLabs.length)go(step+1);
            else if(progress.practiceId){onComplete?.(progress.practiceId);}
            else go(5);
          }}/>}
        </div>
      </section>
    </main>
  </div>;
}
