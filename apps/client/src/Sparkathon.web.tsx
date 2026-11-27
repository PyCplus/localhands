import React,{useEffect,useRef,useState} from 'react';
import {ArrowRight, CalendarDays, Check, Clock3, Compass, HandHeart, Leaf, Mail, Package, UserPlus, Users} from 'lucide-react';
import {api} from './api';
import {BadgeArt,BadgeReveal} from './Badges.web';
import {HeaderPoints} from './CommunityPoints.web';
import BrandMark from './BrandMark.web';

const stages=[
  'A neighbor needs a hand','A small favor made a difference','You helped make it happen',
  'Meet someone you helped with','A recurring need becomes a priority','Neighbors turn an idea into a plan',
  'Keep the event covered','See what you accomplished together',
];
const progressLabels=['Find a way to help','Verified contributions','Neighbors connect','A shared goal','Keep plans on track','What we achieved'];
function readStep() {
  try{const step=Number(sessionStorage.getItem('localhands.pantry.story'));return Number.isInteger(step)&&step>=0&&step<stages.length?step:0;}
  catch{return 0;}
}
type Repair={preserved:{name:string;role:string};candidates:{user_id:string;name:string;role_title:string;reason:string}[]};

export default function Sparkathon({onExit,onSkills,onTutorial}:{onExit:()=>void;onSkills:()=>void;onTutorial:()=>void}) {
  const [step,setStep]=useState(readStep),[repair,setRepair]=useState<Repair|null>(null),[loading,setLoading]=useState(false);
  const [error,setError]=useState(''),[accepted,setAccepted]=useState(false),[messageSent,setMessageSent]=useState(false);
  const [asked,setAsked]=useState('');
  const [contribution,setContribution]=useState<'time'|'supplies'|'organizing'>('time');
  const heading=useRef<HTMLHeadingElement>(null);
  const chapter=step<=1?0:step<=3?step-1:step===4?3:step===7?5:4;
  useEffect(()=>{
    try{sessionStorage.setItem('localhands.pantry.story',String(step));}catch{}
    heading.current?.focus({preventScroll:true});window.scrollTo(0,0);
  },[step]);
  function reset(){setStep(0);setRepair(null);setAccepted(false);setMessageSent(false);setContribution('time');setError('');setAsked('');}
  function next(label:string,Icon=ArrowRight){return <button className="rg-button rg-primary" onClick={()=>setStep(step+1)}>{label}<Icon size={16}/></button>;}
  return <div className="community-app lh-walkthrough">
    <header className="lh-walkthrough-top"><button className="rg-plain rg-logo" onClick={onExit}><BrandMark/>LocalHands</button>
      <HeaderPoints practice total={step>=2?Math.floor(100*Math.cbrt(180)):0} gain={step===2?{from:0,to:Math.floor(100*Math.cbrt(180)),key:2}:null}/>
      <div className="lh-walkthrough-controls"><button className="rg-button" onClick={onExit}>Exit demo <ArrowRight size={15}/></button></div></header>
    <main className="lh-walkthrough-frame">
      <aside className="lh-walkthrough-rail"><span className="lh-demo-label"><Compass size={16}/> Guided demo</span>
        <ol>{progressLabels.map((label,index)=><li key={label} aria-current={index===chapter?'step':undefined}><span>{index<chapter?<Check size={14}/>:index+1}</span>{label}</li>)}</ol>
        <p>See how neighbors find each other, bring the right help, keep plans on track, and celebrate what they accomplish. A fictional community story.</p>
        {step>0&&<button className="rg-text-button" onClick={reset}>Start over</button>}
      </aside>
      <section className="lh-walkthrough-card">
        <div className="lh-demo-mobile">Step {chapter+1} of {progressLabels.length} · Guided demo</div>
        <div className="lh-demo-stage lh-screen-enter" key={step}>
          <span className="rg-tag">Practice · Fictional community</span><h1 tabIndex={-1} ref={heading}>{stages[step]}</h1>
          {step===0&&<>
            <p>At the Claremont pantry, Nora needs one more person to carry grocery boxes from the entrance to the intake table.</p>
            <div className="lh-demo-event"><strong>Help unload the pantry delivery</strong><div><Clock3 size={16}/>30 minutes</div><div><Users size={16}/>One helper needed</div><div><HandHeart size={16}/>Everyone welcome</div></div>
            <div className="lh-demo-actions">{next('Offer to help')}<button className="rg-button" onClick={onSkills}>Try skill matching and hosting</button></div>
          </>}
          {step===1&&<>
            <p className="lh-demo-success" role="status"><Check size={17}/>Your offer was sent to Nora.</p>
            <div className="lh-practice-note"><span><Mail size={18}/></span><div><small>Practice inbox · Nora</small><strong>Your help is confirmed</strong><p>Meet me at the pantry entrance. We’ll carry the boxes together.</p></div></div>
            <p>Fast-forward to after the delivery. Nora checks off your help and verifies the 30 minutes you contributed.</p>
            {next('See the difference you made')}
          </>}
          {step===2&&<BadgeReveal badge={{id:'first-help',title:'First helping hand',description:'Complete a verified help request.'}}
            contribution="30 minutes helping with the pantry delivery" onDone={()=>setStep(3)}/>}
          {step===3&&<>
            <p>You and Maya also signed up for the pantry’s upcoming welcome shift. When you send a friend request, Maya can see the event you share.</p>
            <div className="lh-demo-event"><strong>Maya Rivera</strong><div><CalendarDays size={15}/>Shared event · Pantry welcome shift</div></div>
            {!accepted?<button className="rg-button rg-primary" onClick={()=>setAccepted(true)}><UserPlus size={16}/>Send a practice friend request</button>:
              <><p className="lh-demo-success" role="status"><Check size={16}/>Maya accepted your friend request.</p>
                {!messageSent?<button className="rg-button" onClick={()=>setMessageSent(true)}><Mail size={16}/>Send “Want to help at the pantry again?”</button>:<p className="rg-info">Maya: “Yes. Let’s see what the pantry needs next.”</p>}
                <div className="lh-demo-actions">{next('See the community priority')}</div></>}
          </>}
          {step===4&&<>
            <p>Nora posts a shared priority. Donations arrive every week, and the intake table gets backed up. Neighbors show what they could contribute.</p>
            <div className="lh-demo-event"><strong>Make pantry intake easier</strong><div><HandHeart size={16}/>3 neighbors can give time</div><div><Package size={16}/>2 neighbors can bring supplies</div></div>
            <label className="rg-field">What could you offer?<select value={contribution} onChange={e=>setContribution(e.target.value as typeof contribution)}>
              <option value="time">Give time</option><option value="supplies">Bring supplies</option><option value="organizing">Help organize</option></select></label>
            {next('I’d help',HandHeart)}
          </>}
          {step===5&&<>
            <p>Nora turns the priority into a Saturday sorting event. Your offer to {contribution==='time'?'give time':contribution==='supplies'?'bring supplies':'help organize'} tells her what’s available. You still choose what to commit to.</p>
            <div className="lh-demo-event"><strong>Saturday Pantry Sort</strong><div><CalendarDays size={16}/>90 minutes at the community pantry</div><div><Users size={16}/>Intake coordinator and sorting table helper</div><div><Package size={16}/>Reusable grocery bags requested</div></div>
            {next('See what happens when someone cancels')}
          </>}
          {step===6&&<>
            <p>The intake coordinator cancels. Maya has already confirmed the sorting table. See what LocalHands proposes to cover the gap.</p>
            {error&&<p className="rg-error" role="alert">{error}</p>}
            {!repair?<button className="rg-button rg-primary" disabled={loading} onClick={async()=>{
              setLoading(true);setError('');
              try{setRepair(await api<Repair>('/walkthrough/pantry-repair',{}));}catch(e){setError((e as Error).message);}
              finally{setLoading(false);}
            }}>{loading?'Finding a replacement…':'Find a replacement'}<ArrowRight size={16}/></button>:<>
              <p className="lh-demo-success"><Check size={17}/>{repair.preserved.name} keeps her {repair.preserved.role.toLowerCase()} place.</p>
              <h2>Eligible nearby volunteers</h2>
              {repair.candidates.map(p=><div className="lh-demo-event" key={p.user_id}><strong>{p.name}</strong><div>{p.role_title}</div><p>{p.reason}</p>
               <button className="rg-button" disabled={Boolean(asked)} onClick={()=>setAsked(p.name)}>Ask {p.name.split(' ')[0]} to help</button></div>)}
              {asked?<><p className="lh-demo-success" role="status">Practice invitation sent to {asked}.</p>{next('See the pantry’s outcome')}</>:
               <p>Pick someone to send a practice invitation. They still decide whether to accept.</p>}
            </>}
          </>}
          {step===7&&<>
            <div className="lh-demo-badge"><Leaf size={29}/><div><strong>24 pantry boxes sorted</strong><p>The neighbors cleared the intake table before the afternoon pickup.</p></div></div>
            <p>The update is attached to the need that started it. Neighbors who offered help can see what happened and look for the next opportunity to pitch in.</p>
            <div className="lh-demo-actions"><button className="rg-button rg-primary" onClick={onExit}>Return to LocalHands <ArrowRight size={16}/></button>
              <button className="rg-button" onClick={reset}>Start over</button></div>
          </>}
        </div>
      </section>
    </main>
  </div>;
}
