import React,{useState} from 'react';
import {ArrowRight,Check} from 'lucide-react';

// Each choice previews a different outcome. Nothing here acts on a live neighbor.
export const practiceLabs = [
  {title:'Choose an opportunity you can attend', scene:'You have one free hour on Saturday. Use Discover to check skills, location, time, and the host’s access and expense information. What will you do with the reading shift?', choices:[
    ['Save for later','It goes into Saved. Saving does not reserve a place.'],
    ['Request a place','My applications tracks the request. After confirmation, My schedule shows the shift and its calendar export.'],
    ['Look for a remote Skill Mission','A mission asks for one small deliverable. Check the due date, submit your work and wait for organization review.']]},
  {title:'Read a resource map',scene:'The pantry has received 6 of 10 boxes. Its packing shift needs two more volunteers for 90 minutes each. The pickup is tomorrow. Pick a marker to inspect.',choices:[
    ['Triangle · donations','Four boxes still need to arrive. A pledge records your offer. The outstanding need decreases after the host records the quantity received. Check the acceptance rules and delivery window.'],
    ['Circle · volunteer time','The packing team needs 180 volunteer minutes. Confirmed volunteers reduce that gap. A nearer deadline raises urgency.'],
    ['Check who published the request','The map shows reviewed organizations, public venues and the last confirmation. Stale listings need reconfirmation.']]},
  {title:'Put a neighborhood idea to work',scene:'Three neighbors have asked for safer paths to the library. Choose how to get involved.',choices:[
    ['Rank a priority','Add or reuse a suggestion, rank your top three and revise your ballot later. Community priorities show what neighbors mention most.'],
    ['Organize the cleanup','Start an event from the priority. The link carries through to its outcome so supporters can see what changed.'],
    ['Ask for a small favor','A help request works for a single neighbor too. Describe the task and share exact meeting details privately after confirmation.']]},
  {title:'Keep the shift covered',scene:'Your packing lead cancels. A confirmed driver is still available. Decide what to check before inviting a replacement.',choices:[
    ['Run shift recovery','The host panel shows qualified, opted-in neighbors and preserves confirmed commitments. You choose whom to invite.'],
    ['Check the task planner','Review the task graph, dependencies, skills and effort. Approve a match proposal, then let the invited volunteer accept.'],
    ['Check the waitlist','For recurring shifts, review the next eligible person and their offer expiry. Each dated event has its own volunteer places and attendance records.']]},
  {title:'Coordinate tools, supplies and transport',scene:'Your school drive needs a borrowed cart, donated notebooks and a pickup driver. Choose one handoff to rehearse.',choices:[
    ['Reserve the cart','Use the equipment library to agree on pickup, condition and return with the lender.'],
    ['Receive the notebooks','Inspect the offer against the supply rules. Record quantities received or rejected. Kit readiness shows which missing item limits the next bundle.'],
    ['Arrange the pickup','Check the driver’s capacity and pickup window. Confirm pickup and drop-off before recording a handoff as complete.']]},
  {title:'Run the event with a team',scene:'A partner pantry offers volunteers for two sessions. One person needs a reviewed skill and another is arriving as a walk-in.',choices:[
    ['Prepare the roster','Review intake requirements and skill evidence. Host staff can manage check-in, attendance and walk-ins within their assigned permissions.'],
    ['Bring a crew','Invite friends to a crew. Each person chooses whether to participate, and the host reviews the crew’s places.'],
    ['Coordinate partners','Link participating organizations to a campaign. Track shared needs, contributions and outcomes while each partner retains its own approvals.']]},
  {title:'Close the loop',scene:'The event is over. Four kits reached the school and one volunteer needs their time corrected. Choose the record you would open.',choices:[
    ['Service Passport','My hours shows verified attendance, outside-service submissions and correction requests. Use Print filtered record to print the selected entries or save them as a PDF through your browser.'],
    ['Campaign results','Review the host report, confirm the outcome and post what was delivered. Results connect the work to the original neighborhood priority.'],
    ['Impact and leaderboard','Verified work updates points, badge progress and opt-in local or global rank. The community points counter is available in the header.']]},
  {title:'Stay connected on your terms',scene:'You want to keep helping with the same team. Choose how you will hear from them.',choices:[
    ['Connect with people','Open a shared-event profile, send a friend request, then message after acceptance. Use Profile preferences to choose whether your badges and ranks are public.'],
    ['Follow event messages','Inbox collects invitations, role announcements, reminders and host confirmations. Settings lets you choose in-app alerts and available email notifications.'],
    ['Set my preferences','Choose skills, availability, discovery radius and matching consent. Settings also holds privacy, account management and the tutorial replay.']]},
];

export default function PracticeLab({index,onNext}:{index:number;onNext:()=>void}) {
  const [selected,select]=useState<number|null>(null);
  const [explored,setExplored]=useState<number[]>([]);
  const lab=practiceLabs[index];
  return <><p>{lab.scene}</p><p className="rg-hint">Select all three actions to read what happens, then choose Continue. Viewed {explored.length}/3</p><div className="lh-lab-options">{lab.choices.map(([label],i)=>
    <button key={label} className="rg-button" aria-pressed={selected===i} onClick={()=>{select(i);setExplored(items=>items.includes(i)?items:[...items,i]);}}>{label}{explored.includes(i)&&<Check size={15}/>}</button>
  )}</div>{selected!==null&&<p className="lh-lab-result" role="status">{lab.choices[selected][1]}</p>}
    <button className="rg-button rg-primary" disabled={explored.length<lab.choices.length} onClick={onNext}>{index===practiceLabs.length-1?'Finish tutorial':'Continue'} <ArrowRight size={16}/></button></>;
}
