import React, {useCallback, useEffect, useState} from 'react';
import {ArrowRight, Check, Compass, Loader2, MapPin, RefreshCw, ShieldCheck, UserPlus, Users, X} from 'lucide-react';
import {api, ApiError, hours} from './api';
import {categories, dateLabel, localityLabel, Opportunity, Preferences, Role} from './community-api';
import {ShortNoticeSettings} from './ShiftRescue.web';
import {DeliveryRole,DriverPreferences} from './Delivery.web';
import './matching.css';

type Recommendation = {opportunity: Opportunity; role_id: string; role_title: string; reason: string; score: number};
type Invitation = {id: string; project_id: string; revision: number; role: Role; opportunity: Opportunity; expires_at: string|null;rescue?:boolean};
const deadlineLabel=(value:string)=>new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(value));

export function MatchingPreferences({value, onChange, disabled = false}: {
 value: Preferences; onChange: (patch: Partial<Preferences>) => void; disabled?: boolean;
}) {
 return <section className="lh-matching-preferences">
  <h3>Choose how hosts can find you</h3>
  <p>Choose whether nearby hosts can find you for roles that fit your skills and time.</p>
  <fieldset className="lh-interest-choices">
   <legend>Causes I care about (optional)</legend>
   <p>We’ll show more eligible opportunities in these areas.</p>
   <div className="rg-skill-choices">
    {categories.map(category => <button key={category} type="button" disabled={disabled}
     className={value.interests.includes(category) ? 'selected' : ''} aria-pressed={value.interests.includes(category)}
     onClick={() => onChange({interests: value.interests.includes(category)
      ? value.interests.filter(interest => interest !== category) : [...value.interests, category]})}>
     {value.interests.includes(category) && <Check size={12}/>} {category}
    </button>)}
   </div>
  </fieldset>
  <label className="rg-checkbox">
   <input type="checkbox" checked={value.matching_opt_in} disabled={disabled}
    onChange={event => onChange({matching_opt_in: event.target.checked})}/>
   Let nearby hosts recommend me for volunteer roles
  </label>
  <div className="lh-preference-grid">
   <label className="rg-field">Time I can offer per opportunity
    <select value={value.matching_capacity_minutes} disabled={disabled}
     onChange={event => onChange({matching_capacity_minutes: Number(event.target.value)})}>
     {[0,60,120,240,480,960,1440,2400].map(minutes =>
      <option key={minutes} value={minutes}>{minutes === 0 ? 'Unavailable' : hours(minutes)}</option>)}
     {![0,60,120,240,480,960,1440,2400].includes(value.matching_capacity_minutes) &&
      <option value={value.matching_capacity_minutes}>{hours(value.matching_capacity_minutes)}</option>}
    </select>
   </label>
   <label className="rg-checkbox"><input type="checkbox" checked={value.matching_available} disabled={disabled}
    onChange={event => onChange({matching_available: event.target.checked})}/>I’m available for new invitations</label>
   <label className="rg-checkbox"><input type="checkbox" checked={value.matching_remote} disabled={disabled}
    onChange={event => onChange({matching_remote: event.target.checked})}/>Include remote Skill Missions</label>
   <label className="rg-field">Time across missions with one organization
    <select value={value.matching_batch_capacity_minutes ?? ''} disabled={disabled}
     onChange={event=>onChange({matching_batch_capacity_minutes:event.target.value===''?null:Number(event.target.value)})}>
     <option value="">One mission at a time</option>
     {[0,60,120,240,480,960,1440,2400].map(minutes=><option key={minutes} value={minutes}>{minutes===0?'Skip batch matching':hours(minutes)}</option>)}
     {value.matching_batch_capacity_minutes!==null&&![0,60,120,240,480,960,1440,2400].includes(value.matching_batch_capacity_minutes)&&
      <option value={value.matching_batch_capacity_minutes}>{hours(value.matching_batch_capacity_minutes)}</option>}
    </select><small>Applies to mission matching for the next 30 days.</small>
   </label>
  </div>
  <ShortNoticeSettings value={value.short_notice} onChange={short_notice=>onChange({short_notice})} disabled={disabled}/>
  <DriverPreferences value={value.delivery} onChange={delivery=>onChange({delivery})} disabled={disabled}/>
  <div className="rg-info"><ShieldCheck size={17}/>
   Hosts can see your name, matching declared skills, and city when you opt in. Your address and search coordinates stay private.
   You review every invitation before accepting.
  </div>
  <p className="rg-hint">Matches use your profile city or travel radius. Recorded overlapping events and existing project work are checked. Confirm your calendar before accepting.</p>
 </section>;
}

export function ForYou({profile, onOpen, onPreferences}: {
 profile: Preferences; onOpen: (id: string) => void; onPreferences: () => void;
}) {
 const [items, setItems] = useState<Recommendation[]>([]);
 const [loading, setLoading] = useState(true);
 const [error, setError] = useState('');
 const [refreshKey, setRefreshKey] = useState(0);
 useEffect(() => {
  let active = true;
  setLoading(true);
  setError('');
  api<{items: Recommendation[]}>('/recommendations')
   .then(result => {if (active) setItems(result.items);})
   .catch(error => {if (active) setError(error.message);})
   .finally(() => {if (active) setLoading(false);});
  return () => {active = false;};
 }, [profile.skills.join(','), profile.interests.join(','), profile.city, profile.region, profile.country, profile.lat, profile.lng, profile.radius_km,
     profile.matching_available, profile.matching_remote, profile.matching_capacity_minutes, refreshKey]);
 return <section className="rg-panel lh-for-you" aria-label="Recommended opportunities">
  <div className="rg-section-heading">
   <div><span className="rg-kicker">YOUR SKILLS, CLOSE TO HOME</span><h2>Roles recommended for you</h2></div>
   <button className="rg-icon-button" aria-label="Refresh recommendations" disabled={loading}
    onClick={() => setRefreshKey(key => key + 1)}><RefreshCw size={17}/></button>
  </div>
  {loading ? <p className="lh-matching-status" role="status"><Loader2 size={17} className="spin"/>Looking for your next place to help…</p> :
   error ? <div className="rg-error" role="alert">{error}</div> :
   items.length ? <div className="lh-recommendations">{items.slice(0, 4).map(item =>
    <article key={item.opportunity.id + item.role_id} className="lh-recommendation">
     <span className="lh-match-icon"><Compass size={23}/></span>
     <div><small>{item.opportunity.title}</small><h3>{item.role_title}</h3>
      <span className="lh-match-locality"><MapPin size={13}/>{localityLabel(item.opportunity.location)} · {dateLabel(item.opportunity)}</span>
      <p>{item.reason}</p>
     </div>
     <button className="rg-button" onClick={() => onOpen(item.opportunity.id)}>View role <ArrowRight size={14}/></button>
    </article>)}</div> :
   <div className="lh-match-empty"><Compass size={26}/><div><h3>No recommended roles yet</h3>
    <p>Add your skills and city, then check back as hosts publish open roles.</p>
    <button className="rg-text-button" onClick={onPreferences}>Update matching preferences <ArrowRight size={14}/></button>
   </div></div>}
  {!profile.matching_opt_in && <p className="lh-matching-footnote">Want hosts to find you, too? <button onClick={onPreferences}>Turn on volunteer matching</button></p>}
 </section>;
}

export function HostRecruitment({opportunity, busy, onAction}: {
 opportunity: Opportunity; busy: boolean; onAction: (action: string, data: unknown, message: string) => void;
}) {
 const result = opportunity.host?.recruitment;
 const invitations = opportunity.host?.role_invitations || [];
 const [selected,setSelected]=useState<string|null>(null);
 const [note,setNote]=useState('');
 const [responseMinutes,setResponseMinutes]=useState(2880);
 const candidates=result?.candidates||result?.proposals||[];
 return <section className="rg-panel lh-host-matching">
  <div className="rg-section-heading">
   <div><span className="rg-kicker">FIND THE RIGHT HELPING HANDS</span><h2>Find volunteers for unfilled roles</h2>
    <p>Review nearby volunteers who opted in to matching. Cancellations start a replacement search automatically.</p></div>
   <button data-tour-id="recruitment-search" className="rg-button rg-primary" disabled={busy || opportunity.demo}
    onClick={() => onAction('find_volunteers', {}, 'Volunteer suggestions updated.')}>
    <Users size={16}/>Find volunteers
   </button>
  </div>
  {opportunity.demo && <p className="rg-hint">Publish this opportunity to search for volunteers who have allowed nearby hosts to contact them.</p>}
  {result && <>
   <div className="lh-recruitment-summary">
    <span><strong>{result.proposals.length}</strong> proposed invitations</span>
    <span><strong>{result.candidate_count}</strong> profiles considered</span>
    <span>{result.trigger === 'cancellation' ? 'Updated after a cancellation' : 'Updated by you'}</span>
   </div>
   {result.status !== 'OPTIMAL' && <p className="rg-hint">The search reached its time limit. Review these eligible suggestions or run it again to look for better coverage.</p>}
   {result.pool_truncated && <p className="rg-hint">This search checked a limited number of nearby volunteers. Choose Find volunteers again to refresh the suggestions.</p>}
   {candidates.length>0&&<h3>Eligible nearby volunteers</h3>}
   <div className="lh-recommendations">{candidates.map(proposal =>
    <article className="lh-recommendation" key={proposal.id}>
     <span className="lh-match-icon"><UserPlus size={21}/></span>
     <div><h3>{proposal.name}</h3><small>{proposal.role_title} · {proposal.locality}</small>
      <p>{proposal.reason}</p>
      {result.proposals.some(p=>p.id===proposal.id)&&<span className="rg-tag">Suggested by matching</span>}
      {selected===proposal.id&&<div className="lh-recruitment-note">
       <label className="rg-field">Message to {proposal.name}<textarea rows={3} maxLength={1000} value={note} onChange={e=>setNote(e.target.value)}
         placeholder="Could you help us cover this role?"/></label>
       <label className="rg-field">Time to respond<select value={responseMinutes} onChange={e=>setResponseMinutes(Number(e.target.value))}>
        <option value={30}>30 minutes</option><option value={120}>2 hours</option><option value={720}>12 hours</option>
        <option value={1440}>1 day</option><option value={2880}>2 days</option><option value={10080}>7 days</option>
       </select><small>This window can end sooner if the work starts or closes first.</small></label>
       <button data-tour-id={proposal.role_id==='lead_carpenter'?'demo-recovery-send':undefined} className="rg-button rg-primary" disabled={busy||result.revision!==opportunity.revision}
        onClick={()=>{onAction('invite_volunteer',{proposal_id:proposal.id,note,response_minutes:responseMinutes},'Invitation delivered to the volunteer’s inbox.');setSelected(null);}}>Send invitation <ArrowRight size={14}/></button>
      </div>}</div>
     <button data-tour-id={proposal.role_id==='lead_carpenter'?'demo-recovery-candidate':undefined} className="rg-button" disabled={busy || result.revision !== opportunity.revision}
      onClick={()=>{setSelected(proposal.id);setNote('');setResponseMinutes(2880);}}>
      Ask {proposal.name.split(' ')[0]} to help <ArrowRight size={14}/>
     </button>
    </article>)}</div>
   {result.unfilled.map(role => <p className="lh-unfilled" key={role.role_id}>
    <strong>{role.title} · {role.places} places still open.</strong> {role.reason}
   </p>)}
   {!result.proposals.length && !result.unfilled.length && <p className="rg-body-copy">No places are available for new invitations. Existing requests and invitations may still need a response.</p>}
   {result.revision !== opportunity.revision && <p className="rg-hint">The opportunity changed. Find fresh volunteers before sending an invitation.</p>}
  </>}
  {!result && <p className="rg-body-copy">Find volunteers to see suggestions here. Skill requirements, locality, capacity, and recorded event overlaps shape each match.</p>}
  {invitations.length > 0 && <div className="lh-pending-invites"><h3>Waiting for a response</h3>
   {invitations.map(invitation => <div key={invitation.id}>
    <span><strong>{invitation.name}</strong> · {opportunity.roles.find(role => role.id === invitation.role_id)?.title}</span>
    {invitation.expires_at&&<small>Respond by {deadlineLabel(invitation.expires_at)}</small>}
    <button className="rg-text-button" disabled={busy}
     onClick={() => onAction('cancel_role_invite', {invitation_id: invitation.id}, 'Invitation canceled and replacement suggestions refreshed.')}>Cancel invitation</button>
   </div>)}
  </div>}
 </section>;
}

export function RoleInvitations({onChanged, guidance}: {onChanged: (message: string, accepted: boolean) => void; guidance?: React.ReactNode}) {
 const [items, setItems] = useState<Invitation[]>([]);
 const [confirmed, setConfirmed] = useState<Record<string, boolean>>({});
 const [pending, setPending] = useState(false);
 const [error, setError] = useState('');
 const load = useCallback(async () => setItems(await api<Invitation[]>('/role-invitations')), []);
 useEffect(() => {
  let active = true;
  const refresh = () => {
   if (document.visibilityState === 'hidden') return;
   api<Invitation[]>('/role-invitations').then(items => {if (active) setItems(items);})
    .catch(error => {if (active) setError(error.message);});
  };
  refresh();
  const timer = window.setInterval(refresh, 8000);
  window.addEventListener('focus', refresh);
  return () => {active = false;window.clearInterval(timer);window.removeEventListener('focus', refresh);};
 }, []);
 async function respond(invitation: Invitation, accept: boolean) {
  if (pending) return;
  setPending(true); setError('');
  try {
   await api('/projects/' + invitation.project_id + '/community', {
    revision: invitation.revision, action: accept ? 'accept_role_invite' : 'decline_role_invite',
    data: {invitation_id: invitation.id, availability_confirmed: Boolean(confirmed[invitation.id]),
     delivery_instructions_ack: Boolean(invitation.role.delivery&&confirmed[invitation.id])},
   });
   await load();
   onChanged(accept ? 'Your volunteer place is confirmed.' : 'Invitation declined. The host will see updated replacement suggestions.', accept);
  } catch (error) {
   setError((error as Error).message);
   if (error instanceof ApiError && error.status === 409) await load().catch(() => {});
  } finally {setPending(false);}
 }
 if (!items.length && !error) return null;
 return <section className="rg-panel lh-invitations" aria-label="Volunteer invitations">
  <span className="rg-kicker">A PLACE FOR YOUR SKILLS</span><h2>You’re invited to help.</h2>
  {items.length>0&&guidance}
  {error && <div className="rg-error" role="alert">{error}</div>}
  {items.map(invitation => <article className="lh-invitation" key={invitation.id}>
   <h3>{invitation.role.title}</h3><strong>{invitation.opportunity.title}</strong>
   {invitation.rescue&&<p><strong>Shift Rescue</strong> · A confirmed volunteer place opened.</p>}
   <p>{invitation.role.description}</p>
   <DeliveryRole role={invitation.role}/>
   <p>{dateLabel(invitation.opportunity)} · {hours(invitation.role.minutes)} · {localityLabel(invitation.opportunity.location)}</p>
   {invitation.expires_at&&<p><strong>Respond by {deadlineLabel(invitation.expires_at)}</strong></p>}
   {(invitation.opportunity.starts_at||invitation.role.delivery) && <label className="rg-checkbox">
    <input type="checkbox" checked={Boolean(confirmed[invitation.id])} disabled={pending}
     onChange={event => setConfirmed(value => ({...value, [invitation.id]: event.target.checked}))}/>
    {invitation.role.delivery?'I can make both handoffs, can carry the listed goods, and will report custody changes.':'I checked the event date and time and can attend.'}
   </label>}
   <div className="lh-invitation-actions">
    <button className="rg-button rg-primary" disabled={pending || Boolean((invitation.opportunity.starts_at||invitation.role.delivery) && !confirmed[invitation.id])}
     onClick={() => respond(invitation, true)}><Check size={15}/>Accept invitation</button>
    <button className="rg-button" disabled={pending} onClick={() => respond(invitation, false)}><X size={15}/>Decline</button>
   </div>
  </article>)}
 </section>;
}
