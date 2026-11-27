import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {ArrowRight, Compass} from 'lucide-react';
import BrandMark from './BrandMark.web';
import {revealTourTarget, TourOverlay, useTourTarget} from './TourOverlay.web';
import {replacementExplanation} from './tour-registry';
import type {SandboxState} from './Sandbox.web';

type StoryState = {
  sandbox: SandboxState;
  page: string;
  detailId?: string;
  tab: string;
  recruitmentTrigger?: string;
};

type Beat = {
  stage: string;
  title: string;
  description: string;
  target: string;
  intent?: string;
  done?: (state: StoryState) => boolean;
  completed?: (state: StoryState) => boolean;
  nextTarget?: string;
};

const hasPlace = ({sandbox}: StoryState) => sandbox.visit_status === 'confirmed' || sandbox.visit_status === 'attended';
const visitOpen = (state: StoryState) => state.detailId === state.sandbox.visit_id;
const recoveryOpen = (state: StoryState) => state.detailId === state.sandbox.recovery_event_id;
const replaced = ({sandbox}: StoryState) => sandbox.recovery_stage === 'replaced';
const invited = (state: StoryState) => state.sandbox.recovery_has_pending_invite || replaced(state);

const mobileNavigation = ['nav-menu'];

const beats: Beat[] = [
  {stage:'Discover', title:'Open the community pantry', description:'The pantry wants families to spend less time waiting for groceries. It has posted a welcome-table shift so neighbors can greet visitors and get bags ready for pickup.', target:'demo-pantry', intent:'page:discover', done:visitOpen},
  {stage:'Contribute', title:'Open Roles', description:'Open Roles to see where help is needed. Each role explains what you’ll do, how long it takes, and what experience or access arrangements to check before signing up.', target:'opportunity-roles', intent:'visit:overview', done:state => visitOpen(state) && state.tab === 'roles'},
  {stage:'Contribute', title:'Request the welcome table role', description:'Choose the welcome table to offer one hour greeting visitors and preparing pickup bags. LocalHands sends a request so the pantry can confirm who will be there.', target:'demo-request-role', intent:'visit:roles', done:state => Boolean(state.sandbox.visit_status), completed:state => Boolean(state.sandbox.visit_status)},
  {stage:'Host response', title:'Simulate organizer approval', description:'Take the pantry organizer’s turn in this simulation. Approving your request reserves the place and lets the pantry count on you for the shift.', target:'demo-host-confirm', intent:'visit:roles', done:hasPlace, completed:hasPlace},
  {stage:'Coordinate', title:'Open Mission Control', description:'Mission Control brings staffing and supplies together. The pantry can see which roles are covered, what has actually arrived, and where it still needs help.', target:'opportunity-mission', intent:'visit:roles', done:state => visitOpen(state) && state.tab === 'mission'},
  {stage:'Recover', title:'Simulate a volunteer cancellation', description:'Now try a fictional garden workday. The lead carpenter cancels, putting the raised-bed repair at risk. LocalHands flags that single vacancy so the organizer can keep the rest of the team in place.', target:'demo-recovery-cancel', intent:'scenario:recovery', done:state => ['canceled','invited','replaced'].includes(state.sandbox.recovery_stage ?? ''), completed:state => ['canceled','invited','replaced'].includes(state.sandbox.recovery_stage ?? '')},
  {stage:'Recover', title:'Open the Hosting panel', description:'The hosting panel shows the open carpentry role alongside the volunteers who are still confirmed. Use it to respond to the gap without asking everyone to sign up again.', target:'opportunity-host', intent:'scenario:recovery', done:state => recoveryOpen(state) && state.tab === 'host'},
  {stage:'Recover', title:'Find a replacement', description:replacementExplanation, target:'recruitment-search', intent:'recovery:host', done:state => recoveryOpen(state) && state.recruitmentTrigger === 'manual', completed:invited},
  {stage:'Recover', title:'Review a carpentry match', description:'Read the match explanation to see why this neighbor fits the carpentry role. Open the invitation to give them a chance to take the shift.', target:'demo-recovery-candidate', nextTarget:'demo-recovery-send', intent:'recovery:host', done:invited, completed:invited},
  {stage:'Recover', title:'Simulate the volunteer’s acceptance', description:'Take the invited neighbor’s turn in this simulation. Accepting confirms the replacement for the carpentry role. The original team keeps its other commitments.', target:'demo-recovery-accept', intent:'recovery:host', done:replaced, completed:replaced},
  {stage:'Verify', title:'Simulate the host verifying your time', description:'Back at the pantry, take the host’s turn to verify the hour you worked. That creates an attendance record you can use to show your contribution.', target:'demo-host-verify', intent:'visit:roles', done:state => state.sandbox.visit_status === 'attended', completed:state => state.sandbox.visit_status === 'attended'},
  {stage:'Celebrate', title:'Open Impact', description:'Open Impact to see how verified participation builds a contribution history and contributes to badge progress.', target:'nav-impact', done:state => state.page === 'impact' && !state.detailId},
  {stage:'Celebrate', title:'Open your Service Passport', description:'The Service Passport records the pantry shift and its verified hour. You can export this record when a school or community group asks for proof of service.', target:'impact-passport', intent:'page:impact', done:state => state.page === 'hours' && !state.detailId},
  {stage:'Finish', title:'See community results', description:'Open What worked to see what local projects accomplished. Hosts can share reviewed results so volunteers and donors can see what their work made possible.', target:'subnav-results', intent:'page:priorities', done:state => state.page === 'results' && !state.detailId},
  {stage:'Finish', title:'Keep exploring', description:'You’ve seen how a posted need becomes a confirmed commitment, how a team can recover from a cancellation, and how completed work gets recorded. Explore the Sandbox to try those tools on your own.', target:'demo-explore', intent:'page:results'},
];

export function GuidedDemoEntrance({leaving = false, error, onRetry}: {
  leaving?: boolean;
  error?: string;
  onRetry?: () => void;
}) {
  return createPortal(<section className="lh-demo-entrance" data-leaving={leaving} aria-hidden={leaving || undefined}>
    <div>
      <BrandMark size={54} />
      <div role="status">
        <h1>Opening the Guided Demo</h1>
        <p>{error || 'Getting your fictional neighborhood ready…'}</p>
      </div>
      {error && onRetry && <button type="button" className="rg-button" onClick={onRetry}>Try again</button>}
    </div>
  </section>, document.body);
}

export default function GuidedDemo({actor, state, busy, suspended, navigate, onEnd}: {
  actor: string;
  state: StoryState;
  busy: boolean;
  suspended: boolean;
  navigate: (intent: string, signal?: AbortSignal) => Promise<void>;
  onEnd: () => void;
}) {
  const storageKey = 'localhands.guided.v4.' + actor;
  const [index, setIndex] = useState(() => {
    try {
      const stored = Number(sessionStorage.getItem(storageKey));
      return Number.isInteger(stored) && stored >= 0 && stored < beats.length ? stored : 0;
    } catch { return 0; }
  });
  const [attempt, setAttempt] = useState(0);
  const [prepared, setPrepared] = useState(false);
  const [problem, setProblem] = useState('');
  const [opening, setOpening] = useState(() => index === 0);
  const nav = useRef(navigate);
  const armed = useRef(false);
  const card = useRef<HTMLElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  nav.current = navigate;

  const beat = beats[index];
  const final = index === beats.length - 1;
  const alreadyDone = Boolean(beat.completed?.(state));
  const actionApplied = armed.current && beat.done?.(state);
  const form = useTourTarget(!suspended && prepared && beat.nextTarget ? beat.nextTarget : null);
  const targetId = form && beat.nextTarget ? beat.nextTarget : beat.target;
  const target = useTourTarget(!suspended && prepared && !alreadyDone && !actionApplied ? targetId : null,
    targetId.startsWith('nav-') ? mobileNavigation : undefined);
  const preparing = !prepared && !problem;
  const mobileMenu = target?.dataset.tourId === 'nav-menu';
  const coveredEntrance = index === 0 && opening && !problem;

  function go(at: number) {
    armed.current = false;
    setPrepared(false);
    setProblem('');
    setIndex(at);
    setAttempt(n => n + 1);
  }

  useLayoutEffect(() => {
    if (!coveredEntrance) heading.current?.focus({preventScroll:true});
  }, [index, suspended, coveredEntrance]);

  useEffect(() => {
    try { sessionStorage.setItem(storageKey, String(index)); } catch {}
    const controller = new AbortController();
    const prepare = async () => {
      try {
        if (beat.intent) await nav.current(beat.intent, controller.signal);
        if (!controller.signal.aborted) setPrepared(true);
      } catch (error) {
        if (!controller.signal.aborted) setProblem((error as Error).message || 'This part of the demo could not open.');
      }
    };
    void prepare();
    return () => controller.abort();
  }, [index, attempt, storageKey, beat]);

  useEffect(() => {
    if (suspended || !prepared || target || alreadyDone) return;
    const timer = window.setTimeout(() => setProblem('This control is unavailable. Try loading the highlighted action again.'), 4500);
    return () => window.clearTimeout(timer);
  }, [index, prepared, target, alreadyDone, suspended, attempt]);

  useEffect(() => {
    if (!suspended && armed.current && !busy && beat.done?.(state)) {
      go(index + 1);
    }
  }, [state, beat, index, busy, suspended]);

  useEffect(() => {
    if (suspended) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !event.defaultPrevented) {
        event.preventDefault();
        onEnd();
      }
    };
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [onEnd, suspended]);

  if (suspended) return null;

  return <>
    {final && <section className="rg-panel lh-demo-next" aria-label="After the Guided Demo">
      <h2>See what you can do in the Sandbox</h2>
      <p>Try organizing an activity, coordinating a supply drive, or volunteering in another fictional neighborhood project.</p>
      <button type="button" data-tour-id="demo-explore" className="rg-button rg-primary" onClick={onEnd}>
        Explore Sandbox <ArrowRight size={14} />
      </button>
    </section>}
    {index === 0 && <GuidedDemoEntrance leaving={!coveredEntrance} />}
    <TourOverlay target={target} card={card} interactive coveredEntrance={coveredEntrance}
      onTargetReady={() => setOpening(false)}
      onTargetClick={() => { if (!mobileMenu && !final && (!beat.nextTarget || form)) armed.current = true; }}>
    <aside ref={card} className="lh-tour lh-tour-card" role="dialog" aria-label="Guided Demo" aria-describedby="guided-demo-instruction" inert={coveredEntrance}>
      <header>
        <span><Compass size={14} aria-hidden="true" /> Fictional demo</span>
      </header>
      <span className="lh-tour-step-count">Step {index + 1} of {beats.length} · {beat.stage}</span>
      <progress value={index + 1} max={beats.length} aria-label="Guided demo progress" />
      <h2 ref={heading} tabIndex={-1}>{form ? 'Send the invitation' : beat.title}</h2>
      <p id="guided-demo-instruction">{form ? 'Send the invitation to the selected neighbor. They choose whether to accept, and the role counts as covered once they do.' : beat.description}</p>
      {mobileMenu && <p className="lh-tour-instruction">Open navigation to find Impact.</p>}
      {preparing && <p role="status">Opening this view…</p>}
      {!target && !alreadyDone && problem && <div className="lh-tour-fallback">
        <p role="status">{problem}</p>
        <button type="button" className="rg-text-button" onClick={() => go(index)}>Try again</button>
      </div>}
      <div className="lh-tour-actions">
        <button type="button" className="rg-text-button" onClick={onEnd}>End guide</button>
        {alreadyDone && prepared && <button type="button" className="rg-button rg-primary" onClick={() => go(index + 1)}>Continue <ArrowRight size={14} /></button>}
        {!alreadyDone && target && <button type="button" className="rg-button" onClick={() => revealTourTarget(target)}>Go to highlight</button>}
      </div>
    </aside>
    </TourOverlay>
  </>;
}
