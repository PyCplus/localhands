import React, { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowRight, ChevronDown, Compass, FlaskConical, HeartHandshake, Menu, ShieldCheck, UserPlus, X } from 'lucide-react';
import BrandMark from './BrandMark.web';
import LandingIllustration, { type LandingScene } from './LandingIllustration.web';
import './landing.css';

export type LandingProps = {
  signedIn?: boolean;
  userName?: string;
  demoUrl?: string;
  onDashboard?: () => void;
  onAuth?: (mode: 'signup' | 'signin', nextIntent?: string) => void;
  onBrowse?: (page?: 'discover' | 'map' | 'priorities') => void;
  onHost?: () => void;
};

const FAQ_ITEMS = [
  {
    q: 'Do I need an account to try LocalHands?',
    a: 'No. You can try the Guided Demo or explore the full Sandbox using fictional practice data, and browse available public listings without signing in.',
  },
  {
    q: 'Is the sandbox connected to real volunteers?',
    a: 'No. Every person, project, message, and contribution in the Guided Demo and Sandbox is fictional and kept separate from real accounts.',
  },
  {
    q: 'How are service hours verified?',
    a: 'Volunteers submit actual time after participating, and authorized hosts review it before it counts as verified. Schools and other institutions decide which records they accept.',
  },
  {
    q: 'Does LocalHands share my home address?',
    a: 'No. You control your profile visibility and location preferences. Public map requests show only venues deliberately published by eligible reviewed hosts.',
  },
  {
    q: 'Can I help if I only have a little time?',
    a: 'Yes. You can filter by duration and look for short help requests, flexible community goals, and Skill Missions when available.',
  },
];

const journey: { scene: LandingScene; title: string; description: string }[] = [
  { scene: 'need', title: 'Discover a need', description: 'Explore volunteer opportunities, neighborhood requests, and resource shortages near you.' },
  { scene: 'offer', title: 'Offer what you can', description: 'Contribute time, skills, supplies, or support that fits your situation.' },
  { scene: 'coordinate', title: 'Coordinate the work', description: 'Bring volunteers, supplies, roles, and next steps together in one place.' },
  { scene: 'result', title: 'See what changed', description: 'Follow contributions and outcomes that hosts have reviewed.' },
];

const pantryStory: { label: string; scene: LandingScene; title: string; description: string }[] = [
  {
    label: 'The need',
    scene: 'offer',
    title: 'Stock the neighborhood pantry',
    description: 'The host posts shifts for sorting food and asks for pantry staples.',
  },
  {
    label: 'The gap',
    scene: 'coordinate',
    title: 'A pickup still needs a driver',
    description: 'Mission Control shows that sorting is covered and the delivery role is still open.',
  },
  {
    label: 'The response',
    scene: 'volunteer',
    title: 'A volunteer takes the delivery role',
    description: 'The volunteer applies and the host confirms their place. Food offers count toward received supplies once the host logs what arrives.',
  },
  {
    label: 'The result',
    scene: 'result',
    title: 'The host verifies the delivery',
    description: 'The host records the supplies received and publishes the outcome.',
  },
];

export default function Landing({
  signedIn = false,
  userName,
  demoUrl,
  onDashboard,
  onAuth,
  onBrowse,
  onHost,
}: LandingProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [infoDialog, setInfoDialog] = useState<'privacy' | 'support' | ''>('');
  const menuButton = useRef<HTMLButtonElement>(null);
  const infoPanel = useRef<HTMLElement>(null);
  const demoBase = demoUrl || '/demo';
  const firstName = userName?.trim().split(/\s+/)[0] || '';

  useEffect(() => {
    if (!menuOpen && !infoDialog) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        if (infoDialog) setInfoDialog('');
        else { setMenuOpen(false); menuButton.current?.focus(); }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [menuOpen, infoDialog]);

  useEffect(() => {
    if (!infoDialog) return;
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const panel = infoPanel.current;
    const focusables = () => Array.from(panel?.querySelectorAll<HTMLElement>('a[href],button,[tabindex="0"]') || []);
    focusables()[0]?.focus();
    const trapFocus = (event: KeyboardEvent) => {
      if (event.key !== 'Tab') return;
      const elements = focusables();
      const first = elements[0], last = elements[elements.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    };
    document.addEventListener('keydown', trapFocus);
    return () => {
      document.body.style.overflow = overflow;
      document.removeEventListener('keydown', trapFocus);
      previous?.focus({ preventScroll: true });
    };
  }, [infoDialog]);

  const scrollToSection = (id: string) => {
    setMenuOpen(false);
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const section = document.getElementById(id);
    section?.focus({ preventScroll: true });
    section?.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth' });
  };

  const handleAuthClick = (
    event: React.MouseEvent<HTMLAnchorElement>,
    mode: 'signup' | 'signin',
    nextIntent?: string,
  ) => {
    if (!onAuth || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
      return;
    }
    event.preventDefault();
    setMenuOpen(false);
    onAuth(mode, nextIntent);
  };

  const handleBrowseClick = (
    event: React.MouseEvent<HTMLAnchorElement>,
    page: 'discover' | 'map' | 'priorities' = 'discover',
  ) => {
    if (!onBrowse || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
      return;
    }
    event.preventDefault();
    setMenuOpen(false);
    onBrowse(page);
  };

  const handleHostClick = (event: React.MouseEvent<HTMLAnchorElement>) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
      return;
    }
    if (signedIn && onHost) {
      event.preventDefault();
      setMenuOpen(false);
      onHost();
    } else if (!signedIn && onAuth) {
      event.preventDefault();
      setMenuOpen(false);
      onAuth('signup', 'host');
    }
  };

  const entryPaths = [
    {
      id: 'guided-demo',
      cta: 'Try Guided Demo',
      description: 'See a community project come together. No account needed.',
      href: `${demoBase}?demo=1&fresh=1`,
      icon: Compass,
      variant: 'primary' as const,
      onClick: undefined,
    },
    {
      id: 'sandbox',
      cta: 'Explore Sandbox',
      description: 'Explore the full platform using fictional people and projects.',
      href: `${demoBase}?sandbox=1`,
      icon: FlaskConical,
      variant: 'secondary' as const,
      onClick: undefined,
    },
    {
      id: 'real-account',
      cta: signedIn ? 'Go to Dashboard' : 'Create Free Account',
      description: signedIn ? 'Continue with your community workspace.' : 'Join real opportunities, organize projects, and track your service.',
      href: signedIn ? '/?page=discover' : '/?account=create',
      icon: signedIn ? HeartHandshake : UserPlus,
      variant: 'account' as const,
      onClick: signedIn
        ? (event: React.MouseEvent<HTMLAnchorElement>) => {
            if (!onDashboard || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
            event.preventDefault();
            onDashboard();
          }
        : (event: React.MouseEvent<HTMLAnchorElement>) => handleAuthClick(event, 'signup'),
    },
  ];

  return (
    <div className="lh-landing">
      <a className="landing-skip" href="#landing-main">
        Skip to content
      </a>

      <header className="landing-header">
        <a className="landing-brand" href="/" aria-label="LocalHands home">
          <BrandMark />
          <span>LocalHands</span>
        </a>

        <div className="landing-mobile-controls">
          {signedIn ? (
            <button
              type="button"
              className="landing-mobile-login"
              onClick={() => onDashboard?.()}
            >
              Dashboard
            </button>
          ) : (
            <a
              className="landing-mobile-login"
              href="/?account=signin"
              onClick={(event) => handleAuthClick(event, 'signin')}
            >
              Log In
            </a>
          )}
          <button
            type="button"
            className="landing-menu"
            ref={menuButton}
            aria-controls="landing-navigation"
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>

        <nav id="landing-navigation" className={menuOpen ? 'open' : ''} aria-label="Main navigation">
          <button type="button" onClick={() => scrollToSection('how-it-works')}>
            How It Works
          </button>
          <button type="button" onClick={() => scrollToSection('resource-map')}>
            Resource Map
          </button>
          <button type="button" onClick={() => scrollToSection('landing-mission')}>
            Our Mission
          </button>

          {signedIn ? (
            <div className="landing-header-auth">
              {firstName && <span className="landing-signed-pill">Signed in as {firstName}</span>}
              <button
                type="button"
                className="landing-button account small"
                onClick={() => {
                  setMenuOpen(false);
                  onDashboard?.();
                }}
              >
                Go to Dashboard
                <ArrowRight size={15} />
              </button>
            </div>
          ) : (
            <div className="landing-header-auth">
              <a
                className="landing-nav-login"
                href="/?account=signin"
                onClick={(event) => handleAuthClick(event, 'signin')}
              >
                Log In
              </a>
              <a
                className="landing-button account small"
                href="/?account=create"
                onClick={(event) => handleAuthClick(event, 'signup')}
              >
                Create Free Account
              </a>
            </div>
          )}
        </nav>

      </header>

      {menuOpen && (
        <button
          type="button"
          className="landing-menu-dismiss"
          aria-label="Close navigation"
          tabIndex={-1}
          onClick={() => setMenuOpen(false)}
        />
      )}

      <main id="landing-main" tabIndex={-1}>
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="landing-hero-mark"><BrandMark size={78} /></div>
          <p className="landing-eyebrow">Your community, in action</p>
          <h1 id="landing-title">
            <span>Find where you're needed.</span>{' '}
            <span>Bring people together.</span>{' '}
            <span className="landing-accent">Make change happen.</span>
          </h1>
          <p className="landing-lead">
            LocalHands connects neighbors, volunteers, and community organizations to find real
            needs nearby, contribute time, skills, or supplies, and coordinate the work needed to
            solve them. From the first offer of help to a verified result, everything comes
            together in one place.
          </p>

          <div className="landing-actions" role="group" aria-label="Choose how to start">
            {entryPaths.map((route) => (
              <React.Fragment key={route.id}>
                <a
                  className={`landing-button landing-entry ${route.variant}`}
                  aria-describedby={`landing-${route.id}-description`}
                  href={route.href}
                  onClick={route.onClick}
                >
                  <route.icon size={18} aria-hidden="true" />
                  <span>{route.cta}</span>
                  <ArrowRight size={16} aria-hidden="true" />
                </a>
                <span className="landing-assistive-text" id={`landing-${route.id}-description`}>{route.description}</span>
              </React.Fragment>
            ))}
          </div>

          <p className="landing-disclosure">Fictional demos · No account needed</p>
          <a className="landing-text" href="/?page=discover" onClick={(event) => handleBrowseClick(event)}>
            Browse public opportunities <ArrowRight size={15} aria-hidden="true" />
          </a>
          <button className="landing-scroll" type="button" aria-label="Jump to How It Works" onClick={() => scrollToSection('how-it-works')}>
            <ArrowDown size={19} aria-hidden="true" />
          </button>
        </section>

        <section id="how-it-works" className="landing-section landing-journey" tabIndex={-1} aria-labelledby="landing-journey-title">
          <h2 id="landing-journey-title">Good intentions are a start. LocalHands helps turn them into action.</h2>
          <p className="landing-intro">A simple path from recognizing a community need to seeing the result of working together.</p>
          <ol className="landing-journey-list" role="list">
            {journey.map((stage) => (
              <li key={stage.scene}>
                <LandingIllustration scene={stage.scene} />
                <h3>{stage.title}</h3>
                <p>{stage.description}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="resource-map" className="landing-section landing-map" tabIndex={-1} aria-labelledby="landing-map-title">
          <p className="landing-eyebrow">Find what's needed near you</p>
          <h2 id="landing-map-title">See where a helping hand could make a difference.</h2>
          <p className="landing-intro">Explore publicly shared requests for volunteers and supplies, see what’s still needed, and find out how to help.</p>
          <figure className="landing-map-figure">
            <div className="landing-map-frame">
              <div className="landing-map-label">
                <span>Resource Map · Claremont</span>
                <span>Fictional sandbox preview</span>
              </div>
              <picture>
                <source media="(max-width: 600px)" srcSet="/assets/landing-resource-map-mobile.webp" width={880} height={660} />
                <img
                  src="/assets/landing-resource-map.webp"
                  alt="The LocalHands resource map displaying fictional volunteer role circles and supply request triangles in Claremont"
                  width={2080}
                  height={1040}
                  loading="lazy"
                  decoding="async"
                />
              </picture>
            </div>
            <figcaption>
              <p>Circles show volunteer roles. Triangles show supply requests. Color indicates need or whether a request needs reconfirmation.</p>
              <p className="landing-map-attribution"><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> · <a href="https://www.openstreetmap.fr/">OSM France</a> / <a href="https://www.hotosm.org/">HOT</a></p>
            </figcaption>
          </figure>
          <div className="landing-section-actions">
            <a className="landing-button primary" href="/?page=map" onClick={(event) => handleBrowseClick(event, 'map')}>
              Explore Resource Map <ArrowRight size={16} aria-hidden="true" />
            </a>
            <a className="landing-text" href="/?page=discover" onClick={(event) => handleBrowseClick(event)}>Browse opportunities in a list</a>
            <a className="landing-text" href={`${demoBase}?sandbox=1&page=map`}>Explore the sandbox map</a>
          </div>
        </section>

        <section id="coordination" className="landing-section landing-coordination" aria-labelledby="landing-coordination-title">
          <h2 id="landing-coordination-title">Finding people is only the beginning. Getting things done takes coordination.</h2>
          <p className="landing-intro">A community project can need volunteers, supplies, transportation, and preparation at the same time. LocalHands brings those commitments together and shows what still needs attention.</p>
          <figure className="landing-campaign">
            <figcaption>
              <p className="landing-eyebrow">Fictional pantry example</p>
              <h3>A neighborhood pantry drive</h3>
            </figcaption>
            <ol role="list">
              {pantryStory.map((step) => (
                <li key={step.label}>
                  <LandingIllustration scene={step.scene} />
                  <p className="landing-eyebrow">{step.label}</p>
                  <h4>{step.title}</h4>
                  <p>{step.description}</p>
                </li>
              ))}
            </ol>
          </figure>
          <p className="landing-intro"><strong>LocalHands connects the whole process, from discovering needs and coordinating commitments to managing changes and checking what was completed.</strong></p>
          <a className="landing-button secondary" href={entryPaths[0].href}>Try the fictional pantry demo <ArrowRight size={16} aria-hidden="true" /></a>
        </section>

        <section className="landing-section landing-participation" aria-labelledby="landing-participation-title">
          <h2 id="landing-participation-title">There's more than one way to help.</h2>
          <p className="landing-intro">Whatever you have to offer, LocalHands helps you find a useful place to begin.</p>
          <div className="landing-personas">
            <article id="for-volunteers" tabIndex={-1}>
              <LandingIllustration scene="volunteer" />
              <h3>I want to volunteer</h3>
              <p>Find a short request, a role that fits your skills, or a way to give supplies.</p>
              <a className="landing-text" href="/?page=discover" onClick={(event) => handleBrowseClick(event)}>
                Find Opportunities <ArrowRight size={15} aria-hidden="true" />
              </a>
            </article>
            <article id="for-organizers" tabIndex={-1}>
              <LandingIllustration scene="organize" />
              <h3>I want to organize</h3>
              <p>Create an event or goal, fill volunteer roles, coordinate supplies, and publish outcomes.</p>
              <a className="landing-text" href="/?account=create&next=host" onClick={handleHostClick}>
                {signedIn ? 'Start Organizing' : 'Create an account to start organizing'} <ArrowRight size={15} aria-hidden="true" />
              </a>
            </article>
            <article id="for-neighbors" tabIndex={-1}>
              <LandingIllustration scene="neighbor" />
              <h3>I want to strengthen my neighborhood</h3>
              <p>Suggest a shared priority, ask for a hand, or join a project with people nearby.</p>
              <a className="landing-text" href="/?page=priorities" onClick={(event) => handleBrowseClick(event, 'priorities')}>
                Explore Community <ArrowRight size={15} aria-hidden="true" />
              </a>
            </article>
          </div>
        </section>

        <section className="landing-section landing-impact" aria-labelledby="landing-impact-title">
          <h2 id="landing-impact-title">See the good you do. Keep doing it together.</h2>
          <p className="landing-intro">Keep host-reviewed service records, see recognition you’ve earned, and connect with people you’ve worked alongside. You choose what to share.</p>
          <figure className="landing-passport">
            <figcaption className="landing-eyebrow">Fictional Service Passport example</figcaption>
            <LandingIllustration scene="result" />
            <h3>Neighborhood pantry delivery</h3>
            <p className="landing-approved"><ShieldCheck size={18} aria-hidden="true" /> Host-approved service</p>
          </figure>
        </section>

        <section id="landing-mission" className="landing-section landing-mission" tabIndex={-1} aria-labelledby="landing-mission-title">
          <p className="landing-eyebrow">Why LocalHands exists</p>
          <h2 id="landing-mission-title">A stronger community starts when helping becomes easier.</h2>
          <p>We believe helping your community should be simple, meaningful, and accessible to everyone. Every neighborhood has people who want to contribute and needs waiting to be addressed, but good intentions often get lost between scattered posts, unanswered messages, missing supplies, and unfilled volunteer roles.</p>
          <p>LocalHands exists to close that gap. We bring residents, volunteers, and organizations together to identify what matters, match people with useful opportunities, coordinate the resources and commitments required, and show what was accomplished.</p>
          <p><strong>Our mission is to make community action easier to start, easier to organize, and easier to sustain so helping one another becomes part of everyday life.</strong></p>
          <div id="landing-faq" className="landing-faq-list" tabIndex={-1}>
            <h3>Common questions</h3>
            {FAQ_ITEMS.map((item) => (
              <details key={item.q}>
                <summary>{item.q}<ChevronDown size={17} aria-hidden="true" /></summary>
                <p>{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="landing-section landing-final" aria-labelledby="landing-final-title">
          <h2 id="landing-final-title">Your community has a place for you.</h2>
          <p className="landing-intro">Explore the possibilities, experience how LocalHands works, or create an account and get involved.</p>
          <div className="landing-actions">
            <a className="landing-button primary" href={entryPaths[2].href} onClick={entryPaths[2].onClick}>
              {entryPaths[2].cta} <ArrowRight size={17} aria-hidden="true" />
            </a>
            <a className="landing-button secondary" href={entryPaths[0].href}>Try Guided Demo</a>
            <a className="landing-text" href={entryPaths[1].href}>Explore Sandbox <ArrowRight size={15} aria-hidden="true" /></a>
          </div>
          {!signedIn && <p className="landing-disclosure">Already have an account? <a href="/?account=signin" onClick={(event) => handleAuthClick(event, 'signin')}>Log In</a></p>}
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-footer-brand">
          <a className="landing-brand" href="/">
            <BrandMark />
            <span>LocalHands</span>
          </a>
          <p>Turn community goals into coordinated action.</p>
        </div>

        <nav aria-label="Footer navigation">
          {!signedIn && (
            <a href="/?account=signin" onClick={(event) => handleAuthClick(event, 'signin')}>
              Log In
            </a>
          )}
          <a href="/?page=discover" onClick={(event) => handleBrowseClick(event, 'discover')}>
            Browse
          </a>
          <button type="button" onClick={() => scrollToSection('how-it-works')}>How It Works</button>
          <button type="button" onClick={() => scrollToSection('landing-faq')}>FAQ</button>
          <button type="button" onClick={() => setInfoDialog('privacy')}>
            Privacy
          </button>
          <button type="button" onClick={() => scrollToSection('landing-mission')}>
            About
          </button>
          <button type="button" onClick={() => setInfoDialog('support')}>
            Support
          </button>
          <a href={`${demoBase}?sandbox=1&learn=library`}>Help & tutorials</a>
        </nav>
      </footer>

      {infoDialog && (
        <div className="landing-info-backdrop" onClick={() => setInfoDialog('')}>
          <section
            ref={infoPanel}
            role="dialog"
            aria-modal="true"
            aria-labelledby="landing-info-title"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="landing-info-header">
              <h2 id="landing-info-title">
                {infoDialog === 'privacy' ? 'Privacy at LocalHands' : 'Support at LocalHands'}
              </h2>
              <button
                type="button"
                aria-label="Close dialog"
                onClick={() => setInfoDialog('')}
              >
                <X size={20} />
              </button>
            </header>
            {infoDialog === 'privacy' ? (
              <>
                <p>
                  Public listings can be read without an account. A real account stores only the
                  profile, applications, messages, and contributions you choose to create. Your
                  profile visibility, matching availability, notifications, and ranking choices can
                  be changed anytime in Settings.
                </p>
                <p>
                  Demo and sandbox sessions use fictional records kept separate from real accounts.
                  Map tiles are loaded from OSM France using normal browser requests. This overview
                  explains how the app handles data in plain language.
                </p>
              </>
            ) : (
              <p>
                For questions about a specific opportunity, open its listing to find the host
                contact options. Signed-in members can report a listing or profile.
              </p>
            )}
            <div className="landing-info-footer">
              <a
                className="landing-button primary small"
                href="/?page=discover"
                onClick={(event) => {
                  setInfoDialog('');
                  handleBrowseClick(event, 'discover');
                }}
              >
                Browse opportunities <ArrowRight size={15} aria-hidden="true" />
              </a>
              <button type="button" className="landing-text" onClick={() => setInfoDialog('')}>
                Close
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}



