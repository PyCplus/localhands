import React, {useState} from 'react';
import {ArrowRight, Bell, Plus, X, type LucideIcon} from 'lucide-react';
import './guided.css';

export function useFirstUse(accountId?: string) {
  const [dismissals, setDismissals] = useState<Record<string, boolean>>({});
  function key(tip: string) {return `localhands.guide.v1.${accountId}.${tip}`;}
  function seen(tip: string) {
    if (!accountId || dismissals[key(tip)]) return true;
    try {return localStorage.getItem(key(tip)) === '1';} catch {return false;}
  }
  function dismiss(tip: string) {
    if (!accountId) return;
    setDismissals(current => ({...current, [key(tip)]: true}));
    try {localStorage.setItem(key(tip), '1');} catch {}
  }
  return {seen, dismiss};
}

export function ContextGuide({title, icon: Icon = Bell, children, onDismiss, action}: {
  title: string; icon?: LucideIcon; children: React.ReactNode; onDismiss?: () => void; action?: React.ReactNode;
}) {
  return <section className="lh-guide lh-context-guide" aria-label={title}>
    <span className="lh-guide-icon"><Icon size={18}/></span>
    <div><h3>{title}</h3><div>{children}</div>{action}</div>
    {onDismiss && <button className="rg-icon-button" aria-label={`Dismiss ${title}`} onClick={onDismiss}><X size={16}/></button>}
  </section>;
}

const hostSteps = [
  {id: 'basics', name: 'Event details', text: 'Describe the work and choose a city or area. Enable an exact date and time for an event. Keep private meeting instructions for an announcement to confirmed volunteers.'},
  {id: 'roles', name: 'Volunteer roles', text: 'Add at least one role for a public listing. Set a headcount, expected time, and any skills the role requires.'},
  {id: 'supplies', name: 'Supplies (optional)', text: 'For each item, choose donation or loan, enter a quantity and unit, and describe acceptable condition. Share private pickup details with confirmed participants.'},
  {id: 'review', name: 'Visibility & save', text: 'Choose public visibility for discovery, or private access through a join code. After saving, open the Host tab to review volunteers, supplies, and announcements.'},
];

export function HostFormGuide({onDismiss}: {onDismiss: () => void}) {
  const [selected, setSelected] = useState(0);
  return <ContextGuide title="Create your first event or goal" icon={Plus} onDismiss={onDismiss}>
    <div className="lh-host-guide-steps">{hostSteps.map((step, index) =>
      <button key={step.id} type="button" className="rg-button" aria-pressed={selected === index} onClick={() => setSelected(index)}>
        {index + 1}. {step.name}
      </button>)}</div>
    <p>{hostSteps[selected].text}</p>
    <button type="button" className="rg-text-button" onClick={() => {
      const section = document.getElementById(`lh-form-${hostSteps[selected].id}`);
      section?.scrollIntoView({block: 'start'});
      section?.focus({preventScroll:true});
    }}>Go to {hostSteps[selected].name.toLowerCase()} <ArrowRight size={14}/></button>
  </ContextGuide>;
}
