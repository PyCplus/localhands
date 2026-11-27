import React,{useEffect,useState} from 'react';
import {ArrowRight, Ban, Check, Flag, Globe2, Link2, MapPin, MessageCircle, Pencil, RotateCcw, Search, Send, Star, UserPlus, Users} from 'lucide-react';
import {api,hours,initials} from './api';
import type {Badge,Opportunity} from './community-api';
import {BadgeArt,getBadgeVisualProfile,getTierConfig} from './Badges.web';
import {PointCoin} from './CommunityPoints.web';

type Person={id:string;name:string};
type Connection='none'|'sent'|'received'|'friends'|'blocked';
type EarnedBadge=Pick<Badge,'id'|'title'|'description'>;
type Showcase={about:string;featured_badge_ids:string[]};
type Member=Person&{public:boolean;locality:string;badges:EarnedBadge[];showcase:Showcase|null;global_rank:number|null;local_rank:number|null;community_points:number|null;connection:Connection;impact:{events:number;minutes:number;helps:number;organizes:number}|null};
type Thread=Person&{connection:Connection;unread:number};
type Notice={id:string;actor_id:string;name:string;kind:'friend_request'|'friend_accepted'|'priority_opened'|'friend_invite';project_id:string|null;project_title:string|null;read_at:string|null};
export type SocialState={threads:Thread[];notices:Notice[]};
export const emptySocial:SocialState={threads:[],notices:[]};
type Conversation={name:string;connection:Connection;messages:{id:string;body:string;mine:boolean;created_at:string}[]};
const projectAction=(id:string)=>`/members/${id}/connection`;
const memberLink=(id:string)=>`${window.location.origin}${window.location.pathname}?member=${encodeURIComponent(id)}`;

export function ReportForm({kind,target,onDone}:{kind:'profile'|'message'|'listing';target:string;onDone:()=>void}) {
  const [error,setError]=useState(''),[busy,setBusy]=useState(false);
  return <form onSubmit={async e=>{
    e.preventDefault();if(busy)return;
    const reason=new FormData(e.currentTarget).get('reason');
    setBusy(true);setError('');
    try{await api('/reports',{kind,target_id:target,reason});onDone();}
    catch(e){setError((e as Error).message);}finally{setBusy(false);}
  }}>
    <label className="rg-field">Why are you reporting this?<textarea name="reason" minLength={5} maxLength={500} required rows={3}/></label>
    {error&&<p className="rg-error" role="alert">{error}</p>}
    <button className="rg-button rg-primary" disabled={busy}>Submit report</button>
  </form>;
}

export function People({onOpen,onProfile,initialPeople=[]}:{onOpen:(id:string)=>void;onProfile:()=>void;initialPeople?:Person[]}) {
  const [query,setQuery]=useState(''),[rows,setRows]=useState<Person[]>([]),[error,setError]=useState(''),[loading,setLoading]=useState(false);
  useEffect(()=>{
    if(query.trim().length<2){setRows([]);setLoading(false);setError('');return;}
    let active=true;
    const timer=window.setTimeout(()=>{
      setLoading(true);setError('');
      api<Person[]>('/members?'+new URLSearchParams({q:query.trim()})).then(data=>{if(active)setRows(data);})
        .catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});
    },250);
    return()=>{active=false;window.clearTimeout(timer);};
  },[query]);
  const results=query.trim()?rows:initialPeople;
  return <><header className="lh-page-intro"><div><h1>Find your neighbors</h1><p>Look up someone by display name or meet people at events you join.</p></div>
    <button className="rg-button" onClick={onProfile}>My profile <ArrowRight size={15}/></button></header>
    <label className="lh-people-search"><Search size={19}/><input aria-label="Find a neighbor by name" value={query} maxLength={80}
      onChange={e=>setQuery(e.target.value)} placeholder="Search by display name"/></label>
    {error&&<p className="rg-error" role="alert">{error}</p>}
    <div className="lh-people-results">{loading?<p role="status">Finding neighbors…</p>:results.length?results.map(p=>
      <button className="rg-button" key={p.id} onClick={()=>onOpen(p.id)}><span className="rg-avatar">{initials(p.name)}</span>{p.name}<ArrowRight size={14}/></button>):
      <p>{query.trim().length>=2?'No discoverable profiles match that name.':'Enter at least two characters to search public profiles.'}</p>}</div></>;
}

export function MemberProfile({id,viewer,onSettings,onConnect,onMessage,onSignIn,onChanged,onNotice,onReplayBadge,onCatalog}:{
  id:string;viewer?:string;onSettings:()=>void;onConnect:(id:string)=>void;onMessage:(id:string)=>void;onSignIn:()=>void;
  onChanged:()=>void;onNotice:(s:string)=>void;onCatalog:()=>void;onReplayBadge?:(badge:EarnedBadge)=>void;
}) {
  const [profile,setProfile]=useState<Member|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[report,setReport]=useState(false);
  const [editingShowcase,setEditingShowcase]=useState(false);
  useEffect(()=>{
    let active=true;
    api<Member>(`/members/${encodeURIComponent(id)}`).then(p=>{if(active)setProfile(p);}).catch(e=>{if(active)setError(e.message);});
    return()=>{active=false;};
  },[id,viewer]);
  async function action(action:string) {
    if(!viewer){onSignIn();return;}
    setBusy(true);setError('');
    try{
      const result=await api<{connection:Connection}>(projectAction(id),{action});
      setProfile(old=>old?{...old,connection:result.connection}:old);
      onChanged();
    }catch(e){setError((e as Error).message);}finally{setBusy(false);}
  }
  const own=viewer===id;
  if(!profile)return error?<div className="rg-error" role="alert">{error}</div>:<p role="status">Opening profile…</p>;
  const selected=profile.showcase?.featured_badge_ids??[];
  const featured=selected.flatMap(badgeId=>profile.badges.filter(badge=>badge.id===badgeId));
  const remaining=profile.badges.filter(badge=>!selected.includes(badge.id));
  return <><header className="lh-member-hero">
    <span className="rg-avatar lh-profile-avatar">{initials(profile.name)}</span>
    <div><h1>{profile.name}</h1>{profile.locality&&<p><MapPin size={15}/>{profile.locality}</p>}</div>
    <div className="lh-actions">
      {own&&profile.showcase&&<button className="rg-button rg-primary" onClick={()=>setEditingShowcase(true)}><Pencil size={15}/>Edit showcase</button>}
      {own&&<button className="rg-button" onClick={onSettings}>Profile preferences</button>}
      {profile.public&&<button className="rg-button" onClick={async()=>{
        try{await navigator.clipboard.writeText(memberLink(id));onNotice('Profile link copied.');}
        catch{onNotice(memberLink(id));}
      }}><Link2 size={15}/>Copy profile link</button>}
      {!own&&profile.connection==='none'&&<button className="rg-button rg-primary" disabled={busy} onClick={()=>void action('request')}><UserPlus size={16}/>Add friend</button>}
      {!own&&profile.connection==='sent'&&<span className="rg-tag">Request sent</span>}
      {profile.connection==='received'&&<button className="rg-button rg-primary" onClick={()=>onConnect(id)}>Respond in Inbox <ArrowRight size={14}/></button>}
      {profile.connection==='friends'&&<button className="rg-button rg-primary" onClick={()=>onMessage(id)}><MessageCircle size={16}/>Message</button>}
    </div>
  </header>
  {error&&<p className="rg-error" role="alert">{error}</p>}
  {own&&!profile.public&&<p className="rg-info">Your introduction, badges, and ranks are private. You can share them in Profile preferences.</p>}
  {own&&editingShowcase&&profile.showcase&&<ShowcaseEditor value={profile.showcase} badges={profile.badges} publicProfile={profile.public}
    onCancel={()=>setEditingShowcase(false)} onSave={value=>{
      setProfile(current=>current?{...current,showcase:value}:current);
      setEditingShowcase(false);onNotice('Profile showcase saved.');
    }}/>}
  {profile.showcase?.about&&<section className="rg-panel lh-profile-about"><h2>About</h2><p>{profile.showcase.about}</p></section>}
  {profile.impact&&<div className="lh-profile-showcase">
    <section className="rg-panel lh-profile-impact"><h2>Community impact</h2>
      <dl className="lh-profile-stats">
        <div><dt>Time volunteered</dt><dd>{hours(profile.impact.minutes)}</dd></div>
        <div><dt>Events and goals attended</dt><dd>{profile.impact.events}</dd></div>
        <div><dt>Help requests completed</dt><dd>{profile.impact.helps}</dd></div>
        <div><dt>Community ideas organized</dt><dd>{profile.impact.organizes}</dd></div>
      </dl>
    </section>
    {(profile.local_rank!==null||profile.global_rank!==null||profile.community_points!==null)&&<section className="rg-panel lh-profile-score"><h2>Leaderboards</h2>
      <dl className="lh-profile-ranks">
        {profile.community_points!==null&&<div><dt><PointCoin/>Community Points</dt><dd>{profile.community_points.toLocaleString()}</dd></div>}
        {profile.local_rank!==null&&<div><dt><MapPin size={18}/>Local rank</dt><dd>#{profile.local_rank}</dd></div>}
        {profile.global_rank!==null&&<div><dt><Globe2 size={18}/>Global rank</dt><dd>#{profile.global_rank}</dd></div>}
      </dl>
    </section>}
  </div>}
  {(own||profile.public)&&<section className="rg-panel lh-profile-collection"><div className="rg-section-heading"><h2>Badge collection</h2><span className="rg-tag">{profile.badges.length} earned</span></div>
    {own&&<button className="rg-button" onClick={onCatalog}>Browse all badges</button>}
    {featured.length>0&&<><h3 className="lh-featured-title"><Star size={16}/>Featured badges</h3><BadgeCollection badges={featured} featured onReplay={own?onReplayBadge:undefined}/></>}
    {remaining.length>0&&<>{featured.length>0&&<h3 className="lh-featured-title">Other earned badges</h3>}<BadgeCollection badges={remaining} onReplay={own?onReplayBadge:undefined}/></>}
    {!profile.badges.length&&<p className="rg-body-copy">Verified community contributions earn badges.</p>}
  </section>}
  {!own&&viewer&&<section className="rg-panel">
    <div className="lh-actions">
      {profile.connection==='friends'&&<button className="rg-button" disabled={busy} onClick={()=>void action('unfriend')}>Unfriend</button>}
      <button className="rg-button" disabled={busy} onClick={()=>void action(profile.connection==='blocked'?'unblock':'block')}><Ban size={15}/>{profile.connection==='blocked'?'Unblock':'Block member'}</button>
      <button className="rg-button" onClick={()=>setReport(current=>!current)}><Flag size={15}/>Report profile</button>
    </div>
    {report&&<ReportForm kind="profile" target={id} onDone={()=>{setReport(false);onNotice('Report submitted.');}}/>}
  </section>}</>;
}

function BadgeCollection({badges,featured=false,onReplay}:{badges:EarnedBadge[];featured?:boolean;onReplay?:(badge:EarnedBadge)=>void}) {
  return <div className={`lh-profile-badges${featured?' lh-featured-badges':''}`}>
    {badges.map(badge=>{
      const profile = getBadgeVisualProfile(badge.id);
      const tierCfg = getTierConfig(profile.tier);
      return <article key={badge.id} className={onReplay?"lh-replay-card":undefined}>
        <BadgeArt id={badge.id} size={94}/>
        <span className={`lh-tier-tag lh-tier-tag--${profile.tier}`}>{tierCfg.rarityLabel}</span>
        <strong>{badge.title}</strong>
        <small>{badge.description}</small>
        {onReplay&&<button type="button" aria-label={"Replay "+badge.title} className="rg-button lh-badge-replay-btn" onClick={()=>onReplay(badge)}><RotateCcw size={13}/>Replay reveal</button>}
      </article>;
    })}
  </div>;
}

function ShowcaseEditor({value,badges,publicProfile,onCancel,onSave}:{value:Showcase;badges:EarnedBadge[];publicProfile:boolean;onCancel:()=>void;onSave:(saved:Showcase)=>void}) {
  const [draft,setDraft]=useState(value);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const selected=draft.featured_badge_ids;
  function toggle(id:string){
    setDraft(current=>({...current,featured_badge_ids:current.featured_badge_ids.includes(id)?
      current.featured_badge_ids.filter(item=>item!==id):[...current.featured_badge_ids,id]}));
  }
  return <form className="rg-panel lh-showcase-editor" aria-label="Edit profile showcase" onSubmit={async event=>{
    event.preventDefault();if(busy)return;
    setBusy(true);setError('');
    try{onSave(await api<Showcase>('/members/me/showcase',draft));}
    catch(error){setError((error as Error).message);setBusy(false);}
  }}>
    <h2>Edit showcase</h2>
    <p className="rg-body-copy">{publicProfile?'People visiting your public profile can see this introduction and your featured badges.':'Only you can see your showcase while your profile is private.'}</p>
    <label className="rg-field">Short introduction<textarea autoFocus rows={3} maxLength={280} value={draft.about} disabled={busy}
      placeholder="Share what you care about or how you like to help." onChange={event=>setDraft({...draft,about:event.target.value})}/></label>
    <fieldset className="lh-showcase-picker"><legend>Featured badges</legend>
      <p className="rg-body-copy">Choose up to three earned badges. {selected.length} of 3 selected.</p>
      {badges.length?<div className="lh-actions">{badges.map(badge=><button key={badge.id} type="button" className="rg-button" aria-pressed={selected.includes(badge.id)}
        disabled={busy||(!selected.includes(badge.id)&&selected.length===3)} onClick={()=>toggle(badge.id)}><BadgeArt id={badge.id} size={25}/>{badge.title}</button>)}</div>:
        <p className="rg-hint">Earn a badge to feature it here.</p>}
    </fieldset>
    {error&&<p className="rg-error" role="alert">{error}</p>}
    <div className="lh-actions"><button type="submit" className="rg-button rg-primary" disabled={busy}><Check size={15}/>{busy?'Saving…':'Save showcase'}</button>
      <button type="button" className="rg-button" disabled={busy} onClick={onCancel}>Cancel</button></div>
  </form>;
}

export function EventConnections({opportunity:o,onProfile,onNotice,social,canInvite}:{opportunity:Opportunity;onProfile:(id:string)=>void;
  onNotice:(message:string)=>void;social:SocialState;canInvite:boolean;
}) {
  const [neighbors,setNeighbors]=useState<Person[]>([]),[friend,setFriend]=useState(''),[busy,setBusy]=useState(false);
  const confirmed=Boolean(o.role_signups?.some(s=>s.status==='confirmed'||s.status==='attended'));
  useEffect(()=>{
    let active=true;
    if(confirmed&&o.kind==='event'&&!o.demo)api<Person[]>(`/projects/${o.id}/neighbors`).then(data=>{if(active)setNeighbors(data);}).catch(()=>{});
    return()=>{active=false;};
  },[o.id,o.revision,confirmed,o.kind,o.demo]);
  const friends=social.threads.filter(p=>p.connection==='friends');
  if(!neighbors.length&&!(canInvite&&friends.length))return null;
  return <section className="rg-panel lh-event-connections">
    {neighbors.length>0&&<><h2>{o.role_signups?.some(s=>s.status==='attended')?'Connect with someone you helped with':'People helping with you'}</h2>
      <div className="lh-actions">{neighbors.map(p=><button className="rg-button" key={p.id} onClick={()=>onProfile(p.id)}><span className="rg-avatar">{initials(p.name)}</span>{p.name} <ArrowRight size={14}/></button>)}</div></>}
    {canInvite&&friends.length>0&&<form onSubmit={async e=>{
      e.preventDefault();if(!friend||busy)return;setBusy(true);
      try{await api(`/members/${friend}/invite`,{project_id:o.id});onNotice('Your friend can review the opportunity in their inbox.');}
      catch(e){onNotice((e as Error).message);}finally{setBusy(false);}
    }}><label className="rg-field">Invite a friend to help<select value={friend} onChange={e=>setFriend(e.target.value)}><option value="">Choose a friend</option>{friends.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <button className="rg-button rg-primary" disabled={busy||!friend}><UserPlus size={16}/>Send opportunity</button></form>}
  </section>;
}

export function SocialUpdates({social,onChanged,onProfile,onOpportunity,onMessage,onNotice}:{
  social:SocialState;onChanged:()=>void;onProfile:(id:string)=>void;onOpportunity:(id:string)=>void;onMessage:(id:string)=>void;onNotice:(s:string)=>void;
}) {
  const [busy,setBusy]=useState(false);
  if(!social.notices.length)return null;
  async function read(notice:Notice) {
    if(!notice.read_at)await api(`/social/${notice.id}/read`,{});
    onChanged();
  }
  return <section className="rg-panel lh-social-updates"><h2>Neighbors and opportunities</h2>{social.notices.map(n=><article key={n.id}>
    <span className="lh-social-icon">{n.kind.startsWith('friend_')?<UserPlus size={18}/>:<Users size={18}/>}</span>
    <div><p><button className="rg-text-button" onClick={()=>{void read(n).catch(()=>{});onProfile(n.actor_id);}}>{n.name}</button>{' '}
      {n.kind==='friend_request'?'sent you a friend request.':n.kind==='friend_accepted'?'accepted your friend request.':
        n.kind==='friend_invite'?`invited you to help with ${n.project_title}.`:`opened an opportunity you supported: ${n.project_title}.`}</p>
      {n.kind==='friend_request'&&n.project_title&&<p>You both volunteered for <strong>{n.project_title}</strong>.</p>}
      <div className="lh-actions">
        {n.kind==='friend_request'&&['accept','decline'].map(action=><button key={action} className={`rg-button ${action==='accept'?'rg-primary':''}`} disabled={busy} onClick={async()=>{
          setBusy(true);
          try{await api(projectAction(n.actor_id),{action});await read(n);onNotice(action==='accept'?'You’re connected.':'Request declined.');}
          catch(e){onNotice((e as Error).message);}finally{setBusy(false);}
        }}>{action==='accept'?'Accept':'Decline'}</button>)}
        {n.kind==='friend_accepted'&&<button className="rg-button" onClick={()=>{void read(n).catch(()=>{});onMessage(n.actor_id);}}>Open messages <ArrowRight size={14}/></button>}
        {n.project_id&&<button className="rg-button" onClick={()=>{void read(n).catch(()=>{});onOpportunity(n.project_id!);}}>View opportunity <ArrowRight size={14}/></button>}
      </div>
    </div>{!n.read_at&&<span className="rg-tag">New</span>}
  </article>)}</section>;
}

export function Conversations({social,active,setActive,onProfile,onChanged,onNotice}:{
  social:SocialState;active:string|null;setActive:(id:string)=>void;onProfile:(id:string)=>void;onChanged:()=>void;onNotice:(s:string)=>void;
}) {
  const [thread,setThread]=useState<Conversation|null>(null),[draft,setDraft]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[report,setReport]=useState<string|null>(null);
  const url=active?`/messages/${active}`:'';
  useEffect(()=>{
    setThread(null);setError('');setDraft('');setReport(null);
    if(!url)return;
    let mounted=true;
    async function load(){
      try{
        const data=await api<Conversation>(url);
        if(mounted){setThread(data);await api(url+'/read',{});onChanged();}
      }catch(e){if(mounted)setError((e as Error).message);}
    }
    void load();
    const timer=window.setInterval(load,8000);
    return()=>{mounted=false;window.clearInterval(timer);};
  },[url]);
  return <div className="lh-conversations"><section className="rg-panel lh-thread-list" aria-label="Conversations">
    {social.threads.length===0?<p className="rg-body-copy">Accept a friend request to start a conversation.</p>:social.threads.map(p=>
      <button className="rg-button" aria-pressed={active===p.id} key={p.id} onClick={()=>setActive(p.id)}><span className="rg-avatar">{initials(p.name)}</span>{p.name}{p.unread>0&&<span className="rg-tag">{p.unread}</span>}</button>)}</section>
    <section className="rg-panel lh-thread-detail">{error&&<p className="rg-error" role="alert">{error}</p>}
      {thread&&active?<><button className="rg-text-button" onClick={()=>onProfile(active)}><strong>{thread.name}</strong> <ArrowRight size={14}/></button>
        <div className="lh-message-history" aria-label="Conversation messages" aria-live="polite">
          {thread.messages.length?thread.messages.map(m=><div className={`lh-chat-message ${m.mine?'mine':''}`} key={m.id}><p>{m.body}</p>
            <time>{new Date(m.created_at).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})}</time>
            {!m.mine&&<button className="rg-text-button" aria-label="Report message" onClick={()=>setReport(current=>current===m.id?null:m.id)}><Flag size={13}/></button>}
            {report===m.id&&<ReportForm kind="message" target={m.id} onDone={()=>{setReport(null);onNotice('Report submitted.');}}/>}</div>):
            <p className="rg-body-copy">Write a message below to introduce yourself or arrange to volunteer together.</p>}
        </div>
        {thread.connection==='friends'?<form className="lh-message-form" onSubmit={async e=>{
          e.preventDefault();if(!draft.trim()||busy)return;setBusy(true);setError('');
          try{
            const saved=await api<Conversation['messages'][number]>(url,{body:draft});
            setThread(old=>old?{...old,messages:[...old.messages.filter(m=>m.id!==saved.id),saved]}:old);setDraft('');onChanged();
          }catch(e){setError((e as Error).message);}finally{setBusy(false);}
        }}><label className="rg-field">Message<textarea value={draft} maxLength={2000} required rows={2} onChange={e=>setDraft(e.target.value)}/></label>
          <button className="rg-button rg-primary" disabled={busy||!draft.trim()}><Send size={15}/>Send</button></form>:<p className="rg-info"><Check size={15}/>You cannot send messages in this conversation. Messaging requires an accepted friendship and neither person blocking the other.</p>}
      </>:<p className="rg-body-copy">{active?'Opening conversation…':'Choose a person to open your conversation.'}</p>}
    </section></div>;
}
