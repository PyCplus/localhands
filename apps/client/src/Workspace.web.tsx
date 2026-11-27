import {isDemoPage} from './api';
import React,{lazy,Suspense,useEffect,useLayoutEffect,useRef,useState} from 'react';
import {ArrowRight,ArrowUpRight,Bookmark,Plus,Check,CheckCircle2,Clock3,Copy,KeyRound,Users,Search,Bell,LogOut,MapPin,Mail,CalendarDays,HeartHandshake,SlidersHorizontal,PanelsTopLeft,ShieldCheck,Leaf,BookOpen,Package, Trophy, Medal, ChevronRight, ChevronDown, X, Loader2, Globe2, RotateCcw, Sparkles, Sprout, HandHeart, Send, Target, Menu, Settings2, Compass, LayoutGrid, Navigation, Flag, LockKeyhole, CircleAlert, Info, MapPinned} from 'lucide-react';
import BrandMark from './BrandMark.web';
import CategoryArt from './CategoryArt.web';
import MyApplications from './MyApplications.web';
import OrganizerHub from './OrganizerHub.web';
import {OrgQualificationsHost,RoleOrientationPanel,VolunteerQualifications,type OrgIntakeTemplate} from './OrgQualifications.web';
import {NeighborhoodResults,PublicImpactStory} from './ResultCard.web';
import QuickHelp from './QuickHelp.web';

import {DemoOptions,InteractiveTutorial,type TutorialDestination} from './GettingStarted.web';
import './final-sprint.css';
import Landing from './Landing.web';
import GuidedDemo,{GuidedDemoEntrance} from './GuidedDemo.web';
import type {TourPage} from './tour-registry';
import './styles.css';
import AccountForm,{AuthLink,OnboardingWizard} from './AccountSignup.web';
import {api,ApiError,User,Project,skills,hours,initials,uuid} from './api';
import {Microtask,Opportunity,Preferences,Role,Supply,Impact,Message,Ranking,Place,Signup,Pledge,emptyPreferences,categories,itemCategories,dateLabel,localityLabel,opportunityKind,sampleDetails,communityAction} from './community-api';
import './community.css';
import './interaction.css';
import {ForYou, HostRecruitment, MatchingPreferences, RoleInvitations} from './Matching.web';
import './guided.css';
import Ideas from './Ideas.web';
import {SandboxGuide,SandboxHost,SandboxStart,SandboxWelcome,SandboxPracticeActions,scenarios,type SandboxState,type SandboxTemplate} from './Sandbox.web';
import './sandbox.css';
import {ContextGuide, HostFormGuide, useFirstUse} from './Guidance.web';
import {ALL_BADGE_CATALOG,BadgeArt,getBadgeVisualProfile,getTierConfig} from './Badges.web';
import {BadgeUnlockProvider,useBadgeUnlock} from './badge-unlock/controller.web';
import {isDevPreviewAllowed} from './badge-unlock/preferences';
const BadgePreviewLab=lazy(()=>import('./badge-unlock/BadgePreviewLab.web'));
import {HeaderPoints,PointCoin,PointsBalance,PointsRules} from './CommunityPoints.web';
import {AnimatedNumber} from './motion';
import {HelpForm,HelpManagement,HelpSummary,NeighborhoodHome,PriorityBoard,PriorityDetail,PriorityForm,type HelpDraft,type Priority} from './Neighborhood.web';
import {Conversations,EventConnections,MemberProfile,People,ReportForm,SocialUpdates,emptySocial,type SocialState} from './Social.web';
import './neighborhood.css';
import SettingsPage,{type SettingsResponse} from './Settings.web';
import {SaveOpportunityButton,ShareOpportunity} from './SavedOpportunities.web';
import {PartnerHostPanel} from './PartnerCoordination.web';
import {RoleWaitlistControls,SeriesHostPanel,useWaitlist} from './SeriesAndWaitlist.web';
import './theme.css';

const Planner=lazy(()=>import('./Planner.web'));
const Walkthrough=lazy(()=>import('./Walkthrough.web'));
const Sparkathon=lazy(()=>import('./Sparkathon.web'));
const ResourceMap=lazy(()=>import('./ResourceMap.web'));
import {MissionFields,MissionSummary,MissionWork,OrganizationSkillReviews,missionData} from './SkillMissions.web';

import {ShiftRescuePanel} from './ShiftRescue.web';
import DeliveryPanel,{DeliveryRole} from './Delivery.web';
import {KitReadiness,KitHost} from './SchoolKits.web';
import {PantryCampaignPanel,PantryCampaignHost} from './PantryCampaign.web';
import {AcceptanceRules,ItemOfferFields,PledgeReview,RejectAtReceipt,SupplyLedger,SupplyPolicyEditor,pledgeOffer} from './SupplyRules.web';

const EquipmentLibrary=lazy(()=>import('./EquipmentLibrary.web'));
const MissionBatch=lazy(()=>import('./MissionBatch.web'));
const ResourceMapHost=lazy(()=>import('./ResourceMapHost.web'));
const ServicePassport=lazy(()=>import('./ServicePassport.web'));
const HostService=lazy(()=>import('./HostService.web'));
const MissionControl=lazy(()=>import('./MissionControl.web'));
const EventStaff=lazy(()=>import('./EventStaff.web'));
import {StaffAssignments,StaffManager} from './EventStaff.web';
const CrewPanel=lazy(()=>import('./Crew.web'));
import {CrewInvitations} from './Crew.web';
import {MySchedule} from './ServicePassport.web';
import './service.css';
import {CampaignBrief,CampaignReceiptBanner,useCampaignReadiness,type CampaignReceipt} from './CampaignBrief.web';
const RecoveryView=lazy(()=>import('./RecoveryView.web'));

function pollWhileVisible(callback:()=>void,interval:number){
 const refresh=()=>{if(document.visibilityState==='visible')callback()};
 const timer=window.setInterval(refresh,interval);
 document.addEventListener('visibilitychange',refresh);
 return()=>{window.clearInterval(timer);document.removeEventListener('visibilitychange',refresh)};
}

function LoadingWorkspace(){
 return <div className="rg-loading" role="status"><Logo/><Loader2 className="spin" size={20}/>Opening your community…</div>;
}

type Page='staff'|'equipment'|'map'|'discover'|'mine'|'impact'|'leaders'|'inbox'|'priorities'|'people'|'ideas'|'results'|'settings'|'saved'|'hours'|'schedule'|'badges';
const pageTitles: Record<Page, string> = {
 badges:'Badges', staff: 'Staff workspace', equipment: 'Equipment library', map: 'Resource map', discover: 'Discover',
 mine: 'My work', impact: 'My impact', leaders: 'Leaderboards', inbox: 'Inbox',
 priorities: 'Community priorities', people: 'People', ideas: 'Ideas and poll', results: 'Community results',
 settings: 'Settings', saved: 'Saved opportunities', hours: 'My hours', schedule: 'My schedule',
};
type Modal='demos'|'tutorial'|'sample-example'|'sandbox-tools'|'badge-lab'|'auth'|'onboarding'|'location'|'create'|'edit'|'preferences'|'pledge'|'help'|'suggest'|'report'|'join-help'|'sandbox-start'|'reset-sandbox'|'welcome'|null;
const sidebarPages:Page[]=['discover','map','equipment','saved','priorities','ideas','results','mine','impact','leaders','people','inbox','settings','hours','schedule','badges'];
function pageFromUrl(params:URLSearchParams):Page{
 const requested=params.get('page');
 return requested==='staff'?'staff':sidebarPages.find(page=>page===requested)??(params.get('map')==='1'?'map':'discover');
}
function clearAccountEntry(){
 const url=new URL(window.location.href);
 if(!url.searchParams.has('account')&&!url.searchParams.has('next'))return;
 url.searchParams.delete('account');
 url.searchParams.delete('next');
 window.history.replaceState(window.history.state,'',url);
}
type NoticeTone='info'|'milestone'|'error';
type Notice={message:string;tone:NoticeTone;key:number;roleId?:string};
function Logo(){return <span className="rg-logo"><BrandMark/>LocalHands</span>}
function Button({children,onClick,primary=false,disabled=false,type='button',className='',...rest}:React.ButtonHTMLAttributes<HTMLButtonElement>&{children:React.ReactNode;primary?:boolean}){return <button {...rest} type={type} onClick={onClick} disabled={disabled} className={`rg-button ${primary?'rg-primary':''} ${className}`}>{children}</button>}
function Tag({children,accent=false}:{children:React.ReactNode;accent?:boolean}){return <span className={`rg-tag ${accent?'accent':''}`}>{children}</span>}
function Art({category,large=false}:{category:string;large?:boolean}){return <CategoryArt category={category} large={large}/>}

export default function Workspace(){
 return <BadgeUnlockProvider><WorkspaceInner/></BadgeUnlockProvider>;
}

function WorkspaceInner(){
 const {activeItem,playBadgeUnlock,enqueueBadgeUnlocks,clearQueue}=useBadgeUnlock();
 const [user,setUser]=useState<User|null>(null),[ready,setReady]=useState(false),[page,setPage]=useState<Page>(()=>pageFromUrl(new URLSearchParams(window.location.search))),[modal,setModal]=useState<Modal>(null),[prefs,setPrefs]=useState<Preferences>(emptyPreferences),[localities,setLocalities]=useState<Place[]>([]),[discover,setDiscover]=useState<Opportunity[]>([]),[mine,setMine]=useState<Project[]>([]),[detail,setDetail]=useState<Opportunity|null>(null),[impact,setImpact]=useState<Impact|null>(null),[messages,setMessages]=useState<Message[]>([]),[rankings,setRankings]=useState<Ranking[]>([]),[selectedMessage,setSelectedMessage]=useState<Message|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[q,setQ]=useState(''),[category,setCategory]=useState(''),[kind,setKind]=useState(''),[location,setLocation]=useState(''),[radius,setRadius]=useState(false),[leadersLocal,setLeadersLocal]=useState(true),[detailTab,setDetailTab]=useState('overview'),[pledgeSupply,setPledgeSupply]=useState<Supply|null>(null),[planner,setPlanner]=useState(false),[menu,setMenu]=useState(false);
 const [authMode,setAuthMode]=useState<'signup'|'signin'>('signup');
 const [authLink,setAuthLink]=useState<AuthLink|null>(null);
 const [hackathonDemo,setHackathonDemo]=useState(false);
 const [accountSettings,setAccountSettings]=useState<{userId:string;value:SettingsResponse}|null>(null);
 const [browserTheme,setBrowserTheme]=useState<'light'|'dark'>(()=>document.documentElement.dataset.theme==='dark'?'dark':'light');
 const [settingsError,setSettingsError]=useState('');
 const [settingsRequest,setSettingsRequest]=useState(0);
 const [savedAccount,setSavedAccount]=useState<{userId:string;items:Opportunity[]}|null>(null);
 const [savedError,setSavedError]=useState('');
 const [savedRequest,setSavedRequest]=useState(0);
 const [resourceMapVersion,setResourceMapVersion]=useState(0);
 const [sandbox,setSandbox]=useState<SandboxState|null>(null);
 const judge=false;
 const [landing,setLanding]=useState(()=>!isDemoPage()&&!['page','opportunity','story','member','staff','map'].some(k=>new URLSearchParams(window.location.search).has(k)));
 const [initialTour,setInitialTour]=useState('');
 const [tourEditorStep,setTourEditorStep]=useState<number|undefined>(undefined);
 const tourOrigin=useRef<{page:Page;detail:string|undefined;tab:string;planner:boolean}|null>(null);
 const postAuthNext=useRef<string|null>(null);
 const [tutorialActive,setTutorialActive]=useState(false);
 const [story,setStory]=useState(()=>isDemoPage()?null:new URLSearchParams(window.location.search).get('story'));
 const [judgeStartError,setJudgeStartError]=useState('');
 const [demoHealthChecked,setDemoHealthChecked]=useState(false);
 const judgeStarting=useRef(false);
 const [sandboxTemplate,setSandboxTemplate]=useState<SandboxTemplate|null>(null);
 const [toast,setToast]=useState<Notice|null>(null);
 const lastPointsRef=useRef<{userId:string;total:number}|null>(null);
 const [pointsGain,setPointsGain]=useState<{from:number;to:number;amount:number;key:number}|null>(null);
 const [equipmentToOpen,setEquipmentToOpen]=useState<string|null>(null);
 const [equipmentVersion,setEquipmentVersion]=useState(0);
 const [kitOnlyFor,setKitOnlyFor]=useState<string|null>(null);
 const [pendingRole,setPendingRole]=useState<string|null>(null);
 const [reuseReview,setReuseReview]=useState<Record<string,boolean>>({});
 const [sampleExample,setSampleExample]=useState<Opportunity|null>(null);
 const [walkthrough,setWalkthrough]=useState(()=>new URLSearchParams(window.location.search).get('demo')==='1');
 const [skillsWalkthrough,setSkillsWalkthrough]=useState(()=>new URLSearchParams(window.location.search).get('tour')==='skills');
 const [roleGuideProject,setRoleGuideProject]=useState<string|null>(null);
 const [preparationOrigin,setPreparationOrigin]=useState<{id:string;title:string}|null>(null);
 useEffect(()=>setPreparationOrigin(null),[user?.id]);
 const [staffProject,setStaffProject]=useState(()=>new URLSearchParams(window.location.search).get('staff'));
 const [person,setPerson]=useState(()=>new URLSearchParams(window.location.search).get('member'));
 const [priority,setPriority]=useState<Priority|null>(null);
 const [organizing,setOrganizing]=useState<Priority|null>(null);
 const [suggestion,setSuggestion]=useState<HelpDraft|null>(null);
 const [social,setSocial]=useState<SocialState>(emptySocial);
 const [inboxTab,setInboxTab]=useState<'updates'|'messages'>('updates');
 const [activeThread,setActiveThread]=useState<string|null>(null);
 const acknowledgedAwards=useRef(new Set<string>());
 useEffect(()=>{clearQueue();},[user?.id,clearQueue]);
 const [joinCode,setJoinCode]=useState<string|null>(null);
 const [offline,setOffline]=useState(()=>typeof navigator!=='undefined'?!navigator.onLine:false);
 const [jumpTarget,setJumpTarget]=useState('');
 const [campaignReceipt,setCampaignReceipt]=useState<CampaignReceipt|null>(null);
 const waitlist=useWaitlist(detail,detail?.revision||0);
 useEffect(()=>{
  const goOnline=()=>setOffline(false),goOffline=()=>setOffline(true);
  window.addEventListener('online',goOnline);window.addEventListener('offline',goOffline);
  return()=>{window.removeEventListener('online',goOnline);window.removeEventListener('offline',goOffline);};
 },[]);
 const principal=useRef<string|undefined>(undefined);
 principal.current=user?.id;
 const settings=accountSettings&&accountSettings.userId===user?.id?accountSettings.value:null;
 const savedTheme=settings&&(settings.theme_saved??settings.theme==='dark')?settings.theme:null;
 const appearance=savedTheme??browserTheme;
 const sampleVisitor=Boolean(user?.email.endsWith('@example.invalid'));
 const practiceMode=isDemoPage()||hackathonDemo;
 useEffect(()=>{
  if(!user)return;
  const userId=user.id;
  let active=true;
  setSettingsError('');
  api<SettingsResponse>('/settings').then(value=>{if(active)setAccountSettings({userId,value})})
   .catch(error=>{if(active)setSettingsError(error.message)});
  return()=>{active=false};
 },[user?.id,settingsRequest]);
 useLayoutEffect(()=>{
  document.documentElement.dataset.theme=appearance;
  document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')?.setAttribute('content',appearance==='dark'?'#101913':'#fcfbf7');
  if(savedTheme&&!practiceMode&&!sampleVisitor){
   setBrowserTheme(savedTheme);
   try{localStorage.setItem('localhands.theme',savedTheme)}catch{}
  }
 },[appearance,savedTheme,practiceMode,sampleVisitor]);
 const saved=savedAccount?.userId===user?.id?savedAccount?.items:null;
 const showingSaved=page==='saved';
 const sharedOpportunity=useRef(new URLSearchParams(window.location.search).get('opportunity'));
 const sharedCheckin=useRef(new URLSearchParams(window.location.search).get('checkin')||'');
 const [checkinInput,setCheckinInput]=useState(()=>new URLSearchParams(window.location.search).get('checkin')||'');
 const [checkinResult,setCheckinResult]=useState<{id:string;message:string}|null>(null);
 const [checkedPrep,setCheckedPrep]=useState<Record<string,boolean>>({});
 const [withdrawBox,setWithdrawBox]=useState<string|null>(null);
 const [withdrawReason,setWithdrawReason]=useState('');
 const [maxMinutes,setMaxMinutes]=useState('');
 const [commitment,setCommitment]=useState('');
 const [transitOnly,setTransitOnly]=useState(false);
 const [noCostOnly,setNoCostOnly]=useState(false);
 const [accessOnly,setAccessOnly]=useState(false);
 const [questionRole,setQuestionRole]=useState<string|null>(null);
 const [questionText,setQuestionText]=useState('');
 const [revealedCodes,setRevealedCodes]=useState<Record<string,boolean>>({});
 const guide=useFirstUse(sampleVisitor?undefined:user?.id);
 const noticeKey=useRef(0);
 const navigationEpoch=useRef(0);
 const [organizationReviewVersion,setOrganizationReviewVersion]=useState(0);
 const [searchState,setSearchState]=useState<'loading'|'ready'|'error'>('loading');
 const [searchAttempt,setSearchAttempt]=useState(0);
 const [demoUrl,setDemoUrl]=useState('');
 const availableDemoUrl=hackathonDemo?window.location.pathname:demoUrl;
 const viewTitle = walkthrough ? 'Guided demo' : planner ? 'Task planner' : person ? 'Community profile' : priority?.title || detail?.title || pageTitles[page];
 useEffect(()=>{document.title = landing ? 'LocalHands | Turn Community Needs Into Action' : viewTitle + ' · LocalHands';},[landing,viewTitle]);
 const contentRef=useRef<HTMLElement>(null);
 const screen=planner?'planner':person?`member-${person}`:priority?`priority-${priority.id}`:detail?.id||page;
 const guidedNavigation=Boolean((sandbox&&walkthrough)||tutorialActive);
 const previousScreen=useRef(screen);
 function notify(message:string,tone:NoticeTone='info',roleId?:string){
  setToast({message,tone,key:++noticeKey.current,roleId});
 }
 useEffect(()=>{
  if(!toast)return;
  const timer=window.setTimeout(()=>setToast(null),toast.tone==='milestone'?6500:5000);
  return()=>window.clearTimeout(timer);
 },[toast]);
 useEffect(()=>{
  if(!user||impact==null){lastPointsRef.current=null;setPointsGain(null);return;}
  const total=impact.community_points;
  const prev=lastPointsRef.current;
  if(prev&&prev.userId===user.id&&total>prev.total){
   setPointsGain({from:prev.total,to:total,amount:total-prev.total,key:++noticeKey.current});
  }
  lastPointsRef.current={userId:user.id,total};
 },[user?.id,impact?.community_points]);
 useEffect(()=>{
  if(!pointsGain)return;
  const timer=window.setTimeout(()=>setPointsGain(null),4500);
  return()=>window.clearTimeout(timer);
 },[pointsGain]);
 useLayoutEffect(()=>{
  if(previousScreen.current===screen)return;
  previousScreen.current=screen;
  if(guidedNavigation)return;
  window.scrollTo(0,0);
  if(!modal)contentRef.current?.focus({preventScroll:true});
 },[screen,modal,guidedNavigation]);
 useEffect(()=>{
  if(!menu)return;
  const onKey=(e:KeyboardEvent)=>{if(e.key==='Escape')setMenu(false)};
  window.addEventListener('keydown',onKey);
  return()=>window.removeEventListener('keydown',onKey);
 },[menu]);
 async function refreshSocial(){
  if(!user||sampleVisitor)return;
  const account=user.id,result=await api<SocialState>('/social');
  if(principal.current===account)setSocial(result);
 }
 async function refreshSandbox(){
  if(!user||!hackathonDemo)return;
  const account=user.id;
  try{
   const report=await api<SandboxState>('/sandbox');
   if(principal.current===account){setSandbox(report);if(walkthrough&&!sandbox)setJudgeStartError('')}
  }catch(e){
   if(principal.current!==account)return;
   if(!walkthrough)setSandbox(null);
   else if(!sandbox&&!judgeStarting.current)setJudgeStartError((e as Error).message);
  }
 }
 async function refresh(){
  if(!user)return;
  const account=user.id;
  const [projects,im,inbox]=await Promise.all([api<Project[]>('/projects'),api<Impact>('/impact'),api<Message[]>('/inbox'),refreshSocial().catch(()=>{}),refreshSandbox()]);
  if(principal.current!==account)return;
  setMine(projects);setImpact({...im,awards:im.awards.filter(item=>!acknowledgedAwards.current.has(account+':'+item.id))});setMessages(inbox);
 }
 useEffect(()=>{
  function readLink(){
   if(isDemoPage())return false;
   const fragment=window.location.hash;
   const params=new URLSearchParams(fragment.slice(1)),kind=params.get('auth'),tokenHash=params.get('token_hash');
   if(kind!=='confirm'&&kind!=='recovery')return false;
   const scrubLink=()=>{if(window.location.hash===fragment)window.history.replaceState(window.history.state,'',window.location.pathname+window.location.search)};
   scrubLink();
   // Expo can replay a queued history write during initial route synchronization.
   // Scrub the same link after that write without disturbing later navigation.
   window.setTimeout(scrubLink,0);
   setError('');
   setAuthMode('signin');
   setAuthLink(tokenHash?{kind,tokenHash}:null);
   if(!tokenHash)setError('This account link is incomplete. Request a fresh link to continue.');
   setPlanner(false);setModal('auth');
   return true;
  }
  let hasLink=readLink();
  function onHashChange(){hasLink=readLink()||hasLink}
  window.addEventListener('hashchange',onHashChange);
  api<Place[]>('/localities').then(setLocalities).catch(()=>{});
  api<{hackathon_demo:boolean;demo_url?:string}>('/health').then(health=>{
   setHackathonDemo(health.hackathon_demo);
   if(health.demo_url) setDemoUrl(health.demo_url);
  }).catch(()=>{}).finally(()=>setDemoHealthChecked(true));
  function offerAccountForm(){
   if(isDemoPage()||hasLink)return;
   const params=new URLSearchParams(window.location.search);
   const entry=params.get('account');
   if(entry!=='create'&&entry!=='signin')return;
   postAuthNext.current=params.get('next')==='host'?'host':null;
   setAuthMode(entry==='signin'?'signin':'signup');
   setModal('auth');
  }
  api<User>('/me').then(u=>{
   if(u.email.endsWith('@example.invalid'))offerAccountForm();
   else{
    setUser(u);
    if(!isDemoPage()){
     const next=new URLSearchParams(window.location.search).get('next');
     clearAccountEntry();
     if(next==='host'){setLanding(false);setPage('mine');setModal('create')}
    }
   }
  }).catch(()=>offerAccountForm()).finally(()=>setReady(true));
  return()=>window.removeEventListener('hashchange',onHashChange);
 },[]);
 useEffect(()=>{
  if(!user)return;
  const controller=new AbortController();
  api<Preferences>('/profile',undefined,controller.signal).then(p=>{
   if(controller.signal.aborted||principal.current!==user.id)return;
   setPrefs(p);setLocation(p.discovery_locality||p.city||p.region||p.country);setRadius(p.use_radius);
  }).catch(()=>{});
  return()=>controller.abort();
 },[user?.id]);
 useEffect(()=>{if(!user)return;refresh().catch(e=>setError(e.message));return pollWhileVisible(()=>void refresh().catch(()=>{}),12000)},[user?.id,hackathonDemo]);
 useEffect(()=>{
  if(!ready||walkthrough||!sharedOpportunity.current)return;
  const id=sharedOpportunity.current;
  const token=sharedCheckin.current;
  sharedOpportunity.current=null;
  sharedCheckin.current='';
  void openDetail(id,token?'roles':'overview');
 },[ready,walkthrough]);
 useEffect(()=>{
  if(!user||sampleVisitor)return;
  let active=true;
  setSavedError('');
  api<Opportunity[]>('/saved-opportunities').then(items=>{if(active)setSavedAccount({userId:user.id,items})})
   .catch(error=>{if(active)setSavedError(error.message)});
  return()=>{active=false};
 },[user?.id,showingSaved,savedRequest]);
 useEffect(()=>{if(!detail||modal||planner)return;let active=true;const stop=pollWhileVisible(()=>void api<Opportunity>(`/projects/${detail.id}/community`).then(saved=>{if(active)setDetail(old=>old?.id===saved.id&&old.revision<saved.revision?saved:old)}).catch(()=>{}),8000);return()=>{active=false;stop()}},[detail?.id,modal,planner]);
 const guidedDiscoveryHidden=guidedNavigation&&Boolean(detail||planner);
 useEffect(()=>{
  if(!ready||page!=='discover'||guidedDiscoveryHidden)return;
  const controller=new AbortController();
  setSearchState('loading');
  const params=new URLSearchParams({q,category,kind,locality:radius?'':location});
  if(maxMinutes)params.set('max_minutes',maxMinutes);
  if(commitment)params.set('commitment',commitment);
  if(transitOnly)params.set('transit_accessible','true');
  if(noCostOnly)params.set('no_cost','true');
  if(accessOnly)params.set('step_free','true');
  if(radius&&prefs.lat!==null&&prefs.lng!==null){
   params.set('lat',String(prefs.lat));
   params.set('lng',String(prefs.lng));
   params.set('radius_km',String(prefs.radius_km));
  }
  const timer=setTimeout(()=>{
   api<Opportunity[]>('/discover?'+params,undefined,controller.signal)
    .then(results=>{if(!controller.signal.aborted){setDiscover(results);setSearchState('ready')}})
    .catch(()=>{if(!controller.signal.aborted)setSearchState('error')});
  },180);
  return()=>{controller.abort();clearTimeout(timer)};
 },[ready,searchAttempt,user?.id,q,category,kind,location,radius,maxMinutes,commitment,transitOnly,noCostOnly,accessOnly,prefs.lat,prefs.lng,prefs.radius_km,page,detail?.id,mine.length,guidedDiscoveryHidden]);
 useEffect(()=>{if(!user||page!=='leaders')return;api<Ranking[]>('/leaderboard?'+new URLSearchParams({locality:leadersLocal?location:''})).then(setRankings).catch(e=>setError(e.message))},[page,leadersLocal,location,user?.id,impact]);
 async function work(fn:()=>Promise<void>){setBusy(true);setError('');try{await fn()}catch(e){setError((e as Error).message);notify((e as Error).message,'error');if(e instanceof ApiError&&e.status===409&&detail&&!modal){api<Opportunity>(`/projects/${detail.id}/community`).then(setDetail).catch(()=>{})}}finally{setBusy(false)}}
 function open(m:Modal,mode:'signup'|'signin'='signup'){
  if(m==='tutorial'){if(user){tourOrigin.current={page,detail:detail?.id,tab:detailTab,planner};setInitialTour('');setMenu(false);setModal(null);setTutorialActive(true)}return;}
  if(m==='auth'&&isDemoPage()){window.location.assign('/?account='+(mode==='signin'?'signin':'create'));return;}
  setError('');
  if(m==='auth'){setAuthMode(mode);setAuthLink(null)}
  if(m==='create'){setOrganizing(null);setSandboxTemplate(null)}
  setModal(m);setMenu(false);
 }
 function openLandingAccount(mode:'signup'|'signin',next?:string){
  const url=new URL(window.location.href);
  url.searchParams.set('account',mode==='signup'?'create':'signin');
  if(next==='host')url.searchParams.set('next',next);
  else url.searchParams.delete('next');
  window.history.replaceState(window.history.state,'',url);
  postAuthNext.current=next==='host'?'host':null;
  open('auth',mode);
 }
 function dismissAccount(){
  clearAccountEntry();
  postAuthNext.current=null;
  setModal(null);
 }
 function setMember(id:string|null){
  const url=new URL(window.location.href);
  if(id)url.searchParams.set('member',id);else url.searchParams.delete('member');
  window.history.replaceState(window.history.state,'',url);
  setPerson(id);
 }
 async function openDetail(id:string,tab='overview',target='',signal?:AbortSignal,nextPage?:Page){await work(async()=>{
  const requested=++navigationEpoch.current;
  const saved=await api<Opportunity>(`/projects/${encodeURIComponent(id)}/community`,undefined,signal).catch(error=>{
   if(signal?.aborted)return null;
   throw error;
  });
  if(!saved||signal?.aborted||requested!==navigationEpoch.current)return;
  if(nextPage)go(nextPage);
  setMember(null);setPriority(null);setJoinCode(null);setCampaignReceipt(null);setWithdrawBox(null);setWithdrawReason('');setCheckinResult(null);setQuestionRole(null);setQuestionText('');setJumpTarget(target);setDetail(saved);setDetailTab(saved.kind==='help'&&tab==='roles'?'overview':tab);
  if(target)window.requestAnimationFrame(()=>{
   const behavior:ScrollBehavior=window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';
   const el=document.getElementById(target);
   if(el){el.scrollIntoView({block:'center',behavior});return;}
   window.setTimeout(()=>document.getElementById(target)?.scrollIntoView({block:'center',behavior}),240);
  });
 })}
 function refreshDetail(id:string){
  const account=principal.current;
  void api<Opportunity>(`/projects/${encodeURIComponent(id)}/community`).then(saved=>{
   if(principal.current===account)setDetail(current=>current?.id===saved.id&&current.revision<saved.revision?saved:current);
  }).catch(e=>setError(e.message));
 }
 const campaignReadiness=useCampaignReadiness(detail&&detail.kind!=='help'&&!detail.id.startsWith('sample-')?detail:null,()=>{if(detail)refreshDetail(detail.id)});
 function navigateDetailTarget(tab:string,target?:string){
  if(!detail)return;
  if(tab==='auth'){open('auth');return;}
  if(tab==='preferences'){open(user&&!sampleVisitor?'preferences':'auth');return;}
  if(tab==='inbox'){openUpdates();return;}
  if(tab==='draft'&&target){void refresh().then(()=>openDetail(target,'host'));return;}
  if(tab==='opportunity'&&target){setPreparationOrigin({id:detail.id,title:detail.title});void openDetail(target,'roles');return;}
  if(tab==='planner'){if(user&&mine.some(p=>p.id===detail.id))setPlanner(true);else open('auth');return;}
  setDetailTab(tab);setJumpTarget(target||'');setKitOnlyFor(null);
  if(target)window.requestAnimationFrame(()=>{
   const direct=document.getElementById(target);
   const prefixed=document.getElementById((tab==='roles'?'role-':tab==='supplies'?'supply-':'')+target);
   const element=direct||prefixed;
   element?.scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
   element?.focus({preventScroll:true});
  });
 }
 function toggleSaved(opportunity:Opportunity){
  if(!user||sampleVisitor){open('auth');return;}
  if(!saved||busy)return;
  const alreadySaved=saved.some(item=>item.id===opportunity.id);
  void work(async()=>{
   await api(`/saved-opportunities/${opportunity.id}`,{saved:!alreadySaved});
   if(principal.current!==user.id)return;
   setSavedAccount({userId:user.id,items:alreadySaved?saved.filter(item=>item.id!==opportunity.id):[opportunity,...saved]});
   notify(alreadySaved?'Removed from saved opportunities.':'Saved for later.');
  });
 }
 async function action(a:string,data:unknown={},msg='Saved'){if(!detail)return;await communityAction(detail,a,data);setResourceMapVersion(v=>v+1);setDetail(await api<Opportunity>(`/projects/${detail.id}/community`));campaignReadiness.refresh();await refresh();if(a==='withdraw_role'){setCampaignReceipt({title:'Role offer withdrawn',detail:'Your place was released cleanly while other commitments remain unchanged.',nextStep:'Explore other open roles or supply requests on Overview.',tab:'overview',cta:'Back to Overview'});}else if(a==='pledge'){setCampaignReceipt({title:'Supply pledge recorded',detail:'Your offer is saved as a promise. Credits count only after the host confirms receipt.',nextStep:'Review or update your offer in Supplies.',tab:'supplies',cta:'View supplies'});}else if(a==='cancel_pledge'){setCampaignReceipt({title:'Supply pledge canceled',detail:'Your unfulfilled promise was released.'});}notify(msg)}
 async function requestRole(role:Role){
  if(!canParticipate){open('auth');return}
  if(!detail||busy)return;
  const scheduledMission=Boolean(detail.microtask&&detail.starts_at);
  if(scheduledMission&&!window.confirm('Can you make the scheduled Skill Mission time?'))return;
  setPendingRole(role.id);
  await work(async()=>{
   await communityAction(detail,'request_role',{role_id:role.id,availability_confirmed:scheduledMission,
     reuse_organization_skill_review:reuseReview[detail.id+':'+role.id]===true});
   setRoleGuideProject(detail.id);
   setCampaignReceipt({title:detail.kind==='help'?'Help offer sent':`Role request sent for ${role.title}`,detail:'Your request is waiting for host confirmation. Requesting never finalizes a commitment automatically.',nextStep:'Watch Inbox for confirmation and arrival details.',tab:'inbox',cta:'Open Inbox'});
   notify(detail.kind==='help'?'Offer sent. The requester will confirm your help.':`Request sent for ${role.title}. The host will confirm your place.`,'milestone',role.id);
   void refresh().catch(()=>{});
   await api<Opportunity>(`/projects/${detail.id}/community`).then(saved=>{
    setDetail(current=>current?.id===saved.id&&current.revision<=saved.revision?saved:current);
   }).catch(()=>{});
   campaignReadiness.refresh();
  });
  setPendingRole(null);
 }
 const sampleCity:Place=localities.find(x=>x.city.toLowerCase()===location.toLowerCase())||{city:location||'Your community',region:'',country:'',lat:null,lng:null};
 function closeDetail(){
  navigationEpoch.current++;
  const url=new URL(window.location.href);
  url.searchParams.delete('opportunity');
  window.history.replaceState(window.history.state,'',url);
  setDetail(null);
 }
 const go=(next:Page)=>{
  setLanding(false);
  navigationEpoch.current++;
  const url=new URL(window.location.href);
  url.searchParams.delete('map');
  url.searchParams.delete('member');
  url.searchParams.delete('staff');
  url.searchParams.delete('opportunity');
  url.searchParams.delete('story');
  url.searchParams.set('page',next);
  if(url.href!==window.location.href)window.history.pushState({localhandsPage:next},'',url);
  setPage(next);setStory(null);setPreparationOrigin(null);setStaffProject(null);setDetail(null);setPerson(null);setPriority(null);setMenu(false);setPlanner(false);setError('');
  setModal(current=>current==='sandbox-tools'?null:current);
 };
 useEffect(()=>{
  function restorePage(){
   navigationEpoch.current++;
   const params=new URLSearchParams(window.location.search);
   setLanding(!isDemoPage()&&!['page','opportunity','story','member','staff','map','account'].some(k=>params.has(k)));setStory(isDemoPage()?null:params.get('story'));
   setPage(pageFromUrl(params));setStaffProject(params.get('staff'));setDetail(null);setPerson(params.get('member'));setPriority(null);
   setMenu(false);setPlanner(false);setModal(null);setError('');
   setWalkthrough(params.get('demo')==='1');setSkillsWalkthrough(params.get('tour')==='skills');
   const opportunity=params.get('opportunity');
   if(opportunity)void openDetail(opportunity);
  }
  window.addEventListener('popstate',restorePage);
  return()=>window.removeEventListener('popstate',restorePage);
 },[]);

 function openStaffProject(id:string){go('staff');setStaffProject(id);const url=new URL(window.location.href);url.searchParams.set('staff',id);window.history.replaceState(window.history.state,'',url);}
 const openProfile=(id:string)=>{closeDetail();setPriority(null);setError('');setMenu(false);setMember(id)};
 const openThread=(id:string)=>{go('inbox');setActiveThread(id);setInboxTab('messages')};
 const openUpdates=()=>{go('inbox');setInboxTab('updates');void refresh().catch(()=>{})};
 function openPriority(id:string){void work(async()=>{
  const requested=++navigationEpoch.current;
  const item=await api<Priority>(`/priorities/${id}`);
  if(requested!==navigationEpoch.current)return;
  go('priorities');setPriority(item);
 })}
 function suggest(draft?:HelpDraft){setSuggestion(draft||null);open(user&&!sampleVisitor?'suggest':'auth')}
 function buildAwardRequest(item:Impact['awards'][number],accountId:string){
  const badgeMeta=impact?.badges.find(candidate=>candidate.id===item.id);
  if(!badgeMeta)return null;
  return {
   badge:badgeMeta,
   contribution:item.title,
   mode:'award' as const,
   dedupeKey:accountId+':'+item.id,
   onAcknowledge:async()=>{
    await api(`/impact/awards/${item.id}/seen`,{});
    acknowledgedAwards.current.add(accountId+':'+item.id);
    setImpact(current=>current?{...current,awards:current.awards.filter(candidate=>candidate.id!==item.id)}:current);
   },
   onViewImpact:()=>go('impact'),
  };
 }
 function openBadge(id:string){
  if(!user)return;
  const item=impact?.awards.find(candidate=>candidate.id===id);
  if(!item)return;
  const req=buildAwardRequest(item,user.id);
  if(req)playBadgeUnlock(req);
 }
 const pendingAwards=(impact?.awards||[]).filter(a=>
  user&&!acknowledgedAwards.current.has(user.id+':'+a.id)&&impact?.badges.some(b=>b.id===a.id)
 );
 const pendingAwardKey=pendingAwards.map(a=>a.id).join(',');
 useEffect(()=>{
  if(!ready||!user||sampleVisitor||!pendingAwards.length||modal||busy||planner||walkthrough||tutorialActive||menu||activeItem)return;
  let timer:number|undefined;
  function offerReveal(){
   window.clearTimeout(timer);
   timer=window.setTimeout(()=>{
    if(document.visibilityState!=='visible'||document.activeElement?.closest('input, textarea, select, [contenteditable="true"]'))return;
    const requests=pendingAwards
     .filter(a=>!acknowledgedAwards.current.has(user!.id+':'+a.id))
     .map(a=>buildAwardRequest(a,user!.id))
     .filter((req):req is NonNullable<typeof req>=>req!==null);
    if(requests.length)enqueueBadgeUnlocks(requests);
   },320);
  }
  offerReveal();
  document.addEventListener('visibilitychange',offerReveal);
  document.addEventListener('focusout',offerReveal);
  return()=>{window.clearTimeout(timer);document.removeEventListener('visibilitychange',offerReveal);document.removeEventListener('focusout',offerReveal);};
 },[ready,user?.id,sampleVisitor,pendingAwardKey,modal,busy,planner,walkthrough,tutorialActive,menu,Boolean(activeItem)]);
 function openWalkthrough(active:boolean){
  if(active&&!isDemoPage()&&!hackathonDemo){window.location.assign((demoUrl||'/demo')+'?demo=1&fresh=1');return;}
  const url=new URL(window.location.href);
  if(active)url.searchParams.set('demo','1');else{url.searchParams.delete('demo');url.searchParams.delete('tour')}
  window.history.replaceState(window.history.state,'',url);
  setWalkthrough(active);
  setModal(null);
  if(!active)setSkillsWalkthrough(false);setTutorialActive(false);
  setMenu(false);
 }
 useEffect(()=>{
  if(ready&&hackathonDemo&&!user&&['sandbox','judge','demo'].some(key=>new URLSearchParams(window.location.search).get(key)==='1'))void startJudge();
  if(ready&&isDevPreviewAllowed()&&new URLSearchParams(window.location.search).get('badge_lab')==='1')setModal('badge-lab');
 },[ready,hackathonDemo,user?.id,judge,walkthrough]);
 async function startJudge(){
  if(!hackathonDemo||judgeStarting.current)return;
  judgeStarting.current=true;
  setJudgeStartError('');
  try{
   await api('/sandbox/start',{name:'Demo Neighbor'});
   // Verify the session before continuing. Reloading here can loop forever if cookies are blocked.
   try{const nextUser=await api<User>('/me');setSandbox(await api<SandboxState>('/sandbox'));setUser(nextUser);const url=new URL(window.location.href);url.searchParams.delete('fresh');window.history.replaceState(window.history.state,'',url)}
   catch{throw new Error('The demo could not keep your session. Allow cookies for this site, then choose Retry demo.')}
  }catch(e){
   setJudgeStartError((e as Error).message);
   judgeStarting.current=false;
  }
 }
 useEffect(()=>{
  // Legacy judge links open the sandbox.
 },[ready,hackathonDemo,judge,user?.id]);
 function sandboxAdvance(actionName:string,projectId?:string){
  setModal(null);
  void work(async()=>{
   const result=await api<{ok:boolean;project_id?:string;equipment_id?:string;campaign_id?:string}>('/sandbox/advance',{action:actionName==='accept_delivery_fixture'?'reply_to_invitation':actionName,project_id:projectId});
   if(result.equipment_id){
    go('equipment');setEquipmentToOpen(result.equipment_id);setEquipmentVersion(value=>value+1);
    await refresh();return;
   }
   if(['setup_recovery_rehearsal','setup_partner_coordination'].includes(actionName)&&result.project_id){go('mine');await openDetail(result.project_id,'mission');await refresh();return;}
   if(['setup_recurring_waitlist'].includes(actionName)&&result.project_id){go('mine');await openDetail(result.project_id,'roles');await refresh();return;}
   if(['setup_connected_campaign','connected_offer_notebooks','setup_contribution_campaign','contribution_host_receive','contribution_host_pack'].includes(actionName)&&result.project_id){go('mine');await openDetail(result.project_id,'mission',judge&&actionName==='setup_contribution_campaign'?'lh-what-your-help-unlocks':'');await refresh();return;}
   if(actionName.startsWith('connected_prepare_')&&result.project_id){go('mine');if(result.campaign_id)setPreparationOrigin({id:result.campaign_id,title:'Forty starter kits, one shared effort'});await openDetail(result.project_id,'host');await refresh();return;}
   if(['setup_event_staff','staff_owner_upgrade','staff_owner_revoke'].includes(actionName)){go('mine');await refresh();return;}
   if(['setup_crew','setup_outcome_review'].includes(actionName)&&result.project_id){
    go('mine');await openDetail(result.project_id,actionName==='setup_crew'?'crew':'mission');await refresh();return;
   }
   if(['setup_shift_rescue','setup_delivery','setup_school_kit_drive'].includes(actionName)&&result.project_id){
    if(actionName!=='setup_shift_rescue')setResourceMapVersion(value=>value+1);
    go('mine');await openDetail(result.project_id,'host');await refresh();return;
   }
   if(actionName==='confirm_map_receipt')setResourceMapVersion(value=>value+1);
   if(actionName==='review_map_organization')setOrganizationReviewVersion(value=>value+1);
   if(detail){const saved=await api<Opportunity>(`/projects/${detail.id}/community`);setDetail(current=>current?.id===saved.id?saved:current);campaignReadiness.refresh();}
   await refresh();
   setModal(current=>current==='sandbox-tools'?null:current);
   notify(actionName==='confirm_map_receipt'?'The pantry verified your donation.':actionName==='review_map_organization'?'Organization review complete.':actionName==='host_reply'?'The host confirmed your place and sent an announcement.':actionName==='verify_visit'?'The host verified your attendance.':actionName==='cancel_specialist'||actionName==='recovery_cancel_specialist'?'A skilled volunteer canceled. Existing commitments stayed safe — review recovery below.':actionName==='recovery_invitee_decline'?'The invited volunteer declined and is excluded from automatic reinvites.':actionName==='recovery_invitee_accept'?'The replacement volunteer accepted! Both confirmed commitments are ready.':'Sandbox activity updated.','milestone');
  });
 }
 function sandboxTemplateStart(template:SandboxTemplate,fromPriority:Priority|null=null){
  setPlanner(false);setSandboxTemplate(template);setOrganizing(fromPriority);setModal('create');setMenu(false);setError('');
 }
 function exitSandbox(){
  void work(async()=>{await api('/sandbox/exit',{});window.location.assign('/');});
 }
 function replayJudge(){
  void work(async()=>{
   await api('/sandbox/exit',{});
   window.location.assign(window.location.pathname+'?sandbox=1');
  });
 }
 function focusQuickHelp(){
  const panel=document.getElementById('lh-quick-help');
  panel?.scrollIntoView({block:'start'});
  panel?.querySelector('select')?.focus({preventScroll:true});
 }
 function openTutorialPage(target:TutorialDestination){
  setModal(null);
  if(walkthrough)openWalkthrough(false);
  if(target==='planner'){
   if(user){setPlanner(true);setMenu(false)}
  }else{go(target)}
 }
 useEffect(()=>{
  if(!user||!sandbox)return;
  const url=new URL(window.location.href),learn=url.searchParams.get('learn');
  if(learn){setInitialTour(learn==='library'?'':learn);setTutorialActive(true);url.searchParams.delete('learn');window.history.replaceState(window.history.state,'',url)}
 },[user?.id,sandbox?.visit_id]);
 useEffect(()=>{
  const url=new URL(window.location.href);
  if(walkthrough&&!isDemoPage()&&!hackathonDemo&&demoHealthChecked){window.location.replace((demoUrl||'/demo')+'?demo=1&fresh=1');return;}
  if(ready&&hackathonDemo&&user&&url.searchParams.get('fresh')==='1'&&!judgeStarting.current)void startJudge();
 },[ready,hackathonDemo,demoHealthChecked,demoUrl,user?.id,walkthrough]);
 const canParticipate=Boolean(user&&(!sampleVisitor||detail?.demo));
 const nextProject=mine.filter(p=>p.starts_at&&new Date(p.starts_at)>new Date()&&p.help_status!=='canceled'&&p.help_status!=='completed'&&
   (p.is_organizer||p.role_signups?.some(s=>s.user_id===user?.id&&s.status==='confirmed'))).sort((a,b)=>a.starts_at!.localeCompare(b.starts_at!))[0];
 const nextCommitment=nextProject?{id:nextProject.id,title:nextProject.title,starts_at:nextProject.starts_at||null,timezone:nextProject.timezone||'America/New_York'}:undefined;
 const unread=messages.filter(m=>!m.read_at&&(m.kind!=='reminder'||settings?.event_reminders_in_app!==false)).length+
   social.notices.filter(n=>!n.read_at).length+(settings?.message_alerts_in_app===false?0:social.threads.reduce((count,thread)=>count+thread.unread,0))+
   (impact?.awards?.length||0);
 const scenarioFields:Record<string,{action:string;field:keyof SandboxState;tab:string}>={contribution:{action:'setup_contribution_campaign',field:'contribution_campaign_id',tab:'mission'},connected:{action:'setup_connected_campaign',field:'connected_campaign_id',tab:'mission'},recovery:{action:'setup_recovery_rehearsal',field:'recovery_event_id',tab:'mission'},waitlist:{action:'setup_recurring_waitlist',field:'waitlist_event_id',tab:'roles'},staff:{action:'setup_event_staff',field:'staff_event_id',tab:'overview'},crew:{action:'setup_crew',field:'crew_event_id',tab:'crew'},outcome:{action:'setup_outcome_review',field:'outcome_project_id',tab:'mission'},delivery:{action:'setup_delivery',field:'delivery_id',tab:'host'},kits:{action:'setup_school_kit_drive',field:'kit_drive_id',tab:'host'},equipment:{action:'setup_equipment',field:'equipment_id',tab:'overview'},partner:{action:'setup_partner_coordination',field:'partner_campaign_id',tab:'mission'}};
 async function navigateTour(intent:string,signal?:AbortSignal){
  signal?.throwIfAborted();
  setLanding(false);if(intent!=='create'&&!intent.startsWith('editor:'))setModal(null);
  if(intent==='current')return;
  if(intent==='navigation'||intent.startsWith('nav:')){if(window.matchMedia('(max-width:760px)').matches)setMenu(true);return;}
  if(intent.startsWith('page:')){
   const next=intent.slice(5) as TourPage;
   if(next==='discover'&&sandbox){setQ('');setCategory('');setKind('');setMaxMinutes('');setCommitment('');setTransitOnly(false);setNoCostOnly(false);setAccessOnly(false)}
   if(next==='planner'){setPlanner(true);setMenu(false);setDetail(null)}
   else if(page!==next||detail||person||priority||planner||menu)go(next);
   return;
  }
  if(intent==='create'||intent.startsWith('editor:')){if(modal!=='create')open('create');setTourEditorStep(intent==='editor:help'?1:intent==='editor:review'?2:0);return;}
  if(intent.startsWith('scenario:')){
   if(!hackathonDemo||!sandbox)throw new Error('Use the sandbox to practice this multi-person activity.');
   const name=intent.slice(9),config=scenarioFields[name];if(!config)throw new Error('This practice scenario is unavailable.');
   if(detail&&detail.id===sandbox[config.field]&&detailTab===config.tab&&!planner)return;
   let report=await api<SandboxState>('/sandbox',undefined,signal);let id=report[config.field] as string|null|undefined;
   if(!id){const result=await api<{project_id?:string;equipment_id?:string}>('/sandbox/advance',{action:config.action},signal);report=await api<SandboxState>('/sandbox',undefined,signal);id=String(report[config.field]||result.project_id||result.equipment_id||'')}
   signal?.throwIfAborted();
   setSandbox(report);setPlanner(false);
   if(name==='equipment'){go('equipment');setEquipmentToOpen(String(id));setEquipmentVersion(v=>v+1)}else if(config.field==='staff_event_id'){go('mine')}else if(id){await openDetail(String(id),config.tab,'',signal,'mine')}
   await refresh();return;
  }
  if(intent.startsWith('visit:')||intent.startsWith('mission:')||intent.startsWith('hosted:')||intent==='recovery:host'){
   const tab=intent.split(':')[1]||'overview';
   if(!sandbox){
    if(intent.startsWith('hosted:')){
     const id=detail?.is_organizer&&!detail.demo?detail.id:mine.find(project=>project.is_organizer&&!project.demo)?.id;
     if(id){setPlanner(false);if(detail?.id!==id||detailTab!==tab)await openDetail(id,tab,'',signal);return;}
     throw new Error('Open a project you host, or try a fictional project in the Sandbox.');
    }
    if(intent.startsWith('visit:')){
     if(detail&&!detail.demo){setPlanner(false);setDetailTab(tab);return;}
     const candidate=discover.find(o=>!o.demo)?.id||mine.find(p=>!p.demo)?.id;
     if(candidate){setPlanner(false);await openDetail(candidate,tab,'',signal);return;}
    }
    throw new Error('Open an available public opportunity, or use the sandbox to practice with fictional neighbors.');
   }
   let id=intent.startsWith('mission:')?sandbox.mission_id:intent==='recovery:host'?sandbox.recovery_event_id:sandbox.visit_id;
   if(intent.startsWith('hosted:')){
    id=(detail?.is_organizer&&!detail.demo?detail.id:sandbox.hosted[0]?.id);
    if(!id){
     const demo=await api<{project_id:string}>('/sandbox/advance',{action:'setup_recovery_rehearsal'},signal);
     signal?.throwIfAborted();id=demo.project_id;
    }
   }
   if(!id)throw new Error('Start this practice scenario first, or skip this step.');
   setPlanner(false);if(detail?.id!==id||detailTab!==tab)await openDetail(id,tab,'',signal);return;
  }
 }
 async function resetSandbox(){
  if(!hackathonDemo)return;
  setTutorialActive(false);setModal(null);setBusy(true);setError('');
  try{await api('/sandbox/exit',{});await api('/sandbox/start',{name:'Demo Neighbor'});const nextUser=await api<User>('/me');const report=await api<SandboxState>('/sandbox');setSandbox(report);setUser(nextUser);setPrefs(emptyPreferences);setDetail(null);setImpact(null);setMessages([]);setSocial(emptySocial);go('discover')}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 const tutorialDialog=tutorialActive&&user?<InteractiveTutorial key={(sandbox?'sandbox':'real')+user.id} actor={user.id} practice={Boolean(sandbox)} snapshot={{page,detail:!!detail,tab:detailTab,planner,modal,busy}} navigate={navigateTour} initialTour={initialTour} badgeActive={!!activeItem} onReturn={()=>{const origin=tourOrigin.current;if(!origin)return;go(origin.page);if(origin.planner)setPlanner(true);else if(origin.detail)void openDetail(origin.detail,origin.tab)}} onClose={()=>setTutorialActive(false)}/>:null;
 const initializingWorkspace=!ready||(isDemoPage()&&!demoHealthChecked)||Boolean(user&&!settings&&!settingsError);
 const freshDemo=new URLSearchParams(window.location.search).get('fresh')==='1';
 if(walkthrough&&(initializingWorkspace||(hackathonDemo&&(!sandbox||freshDemo))))return <GuidedDemoEntrance error={judgeStartError} onRetry={()=>{if(user&&!freshDemo){setJudgeStartError('');void refreshSandbox()}else void startJudge()}}/>;
 if(initializingWorkspace)return <LoadingWorkspace/>;
 if(hackathonDemo&&!user&&['sandbox','judge','demo'].some(key=>new URLSearchParams(window.location.search).get(key)==='1'))return <div className="rg-loading" role="status"><Logo/><p>{judgeStartError||'Getting your fictional neighborhood ready…'}</p>{judgeStartError&&<Button onClick={()=>void startJudge()}>Try again</Button>}</div>;
 if(landing&&!practiceMode&&!modal&&!tutorialActive)return <Landing signedIn={Boolean(user)} userName={user?.name} demoUrl={availableDemoUrl} onDashboard={()=>go('discover')} onAuth={openLandingAccount} onBrowse={target=>go(target||'discover')} onHost={()=>{go('mine');open('create')}}/>;
 const activePledgeSupply=detail?.supplies.find(item=>item.id===pledgeSupply?.id);
 const sandboxHeader=sandbox?<button type="button" className="lh-sandbox-badge" aria-haspopup="dialog"
  aria-expanded={modal==='sandbox-tools'} title="Open sandbox controls" onClick={()=>open('sandbox-tools')}>SANDBOX DEMO <ChevronDown size={12}/></button>:null;
 const sandboxDialog=sandbox&&modal==='sandbox-tools'?<Dialog title="Sandbox controls" onClose={()=>setModal(null)} wide>
  {error&&<div className="rg-error" role="alert">{error}</div>}
  <SandboxGuide progress={sandbox} busy={busy}
   onVisit={()=>{setModal(null);setPlanner(false);void openDetail(sandbox.visit_id,'roles')}}
   onMission={()=>{setModal(null);setPlanner(false);void openDetail(sandbox.mission_id,'roles')}}
   onIdeas={()=>go('ideas')} onPeople={()=>go('people')} onMap={()=>go('map')}
   onMine={()=>{setModal(null);setPlanner(false);go('mine')}}
   onResults={()=>{setModal(null);setPlanner(false);go('results')}}
   onInbox={openUpdates} onImpact={()=>go('impact')} onRank={()=>{setLeadersLocal(true);go('leaders')}}
   onOpen={id=>{setModal(null);setPlanner(false);void openDetail(id,'host')}}
   onTemplate={sandboxTemplateStart}
   onAdvance={action=>sandboxAdvance(action,action==='confirm_map_receipt'?sandbox.visit_id:
    ['confirm_mission','verify_seeded_mission'].includes(action)?sandbox.mission_id:
    action==='accept_delivery_fixture'?sandbox.delivery_id||undefined:undefined)}
   onExit={exitSandbox}/>
  {detail?.host&&detail.kind==='event'&&<SandboxHost opportunity={detail} busy={busy} onAdvance={name=>sandboxAdvance(name,detail.id)}/>}
 </Dialog>:null;
 const wallet=<HeaderPoints total={user?impact?.community_points??0:0} gain={user?pointsGain:null} onOpen={()=>user?go('impact'):open('auth')}/>;
 const pendingView=guidedNavigation?<p className="lh-guided-pending" role="status">Preparing this view…</p>:<LoadingWorkspace/>;
 const plannerView=<><div className="lh-screen-enter lh-planner-screen" data-guided-navigation={guidedNavigation||undefined}><Suspense fallback={pendingView}><Planner initialProjectId={detail?.id} onHome={()=>go('discover')} headerAction={<>{sandboxHeader}{sandbox&&<button className="rg-text-button" onClick={exitSandbox}>Exit Sandbox</button>}<button type="button" className="lh-header-help" aria-label="Tours" onClick={()=>open('tutorial')}><BookOpen size={15}/><span>Tours</span></button>{wallet}</>}/></Suspense></div>{sandboxDialog&&<div className="community-app lh-planner-dialog">{sandboxDialog}</div>}<button data-tour-id="planner-return" className="rg-back-from-planner" onClick={()=>{setPlanner(false);refresh()}}><ArrowRight size={15} style={{transform:'rotate(180deg)'}}/>Back to community</button></>;
 return <>{planner?plannerView:<div className="community-app" data-guided-navigation={guidedNavigation||undefined} data-tour-id="app-shell"><a className="lh-skip-main" href="#lh-main" onClick={e=>{e.preventDefault();contentRef.current?.focus()}}>Skip to main content</a><header className="rg-topbar"><button data-tour-id="nav-menu" className="rg-plain rg-menu" aria-label="Open navigation" aria-expanded={menu} onClick={()=>setMenu(!menu)}><Menu size={22}/></button><div data-tour-id="header-identity" className="lh-header-identity"><button className="rg-plain" aria-label="LocalHands home" onClick={()=>practiceMode?exitSandbox():window.location.assign('/')}><Logo/></button>{sandboxHeader}</div><span className="rg-header-divider"/><button data-tour-id="header-location" className="rg-location" onClick={()=>open('location')}><MapPin size={17}/><span><small>YOUR COMMUNITY</small><strong>{location||'Choose a location'}</strong></span><ChevronDown size={13}/></button><div className="rg-header-actions">
  {user&&wallet}
  {user&&<button type="button" className="lh-header-help" aria-label="Tours" onClick={()=>open('tutorial')}><BookOpen size={15}/><span>Tours</span></button>}

  {user?<><button className="rg-icon-button" aria-label={`Inbox, ${unread} unread`} onClick={openUpdates}><Mail size={19}/>{unread>0&&<span>{unread}</span>}</button>
   <button className="rg-profile-button" aria-label={sandbox?'Fictional demo profile':'My profile'} onClick={()=>openProfile(user.id)}><span className="rg-avatar">{initials(user.name)}</span><span>{user.name.split(' ')[0]}</span><ChevronDown size={12}/></button>
   <Button data-tour-id="host-something-good" primary onClick={()=>open('create')} className="rg-header-host"><Plus size={15}/>Host something good</Button></>:
   practiceMode?<a className="rg-button lh-header-return" href="/">Main site</a>:<>
    <Button className="lh-header-sign-in" onClick={()=>open('auth','signin')}>Log In</Button>
    <Button primary className="lh-header-create" aria-label="Create Free Account" onClick={()=>open('auth')}><span className="lh-create-full">Create Free Account</span><span className="lh-create-short">Sign Up</span></Button>
   </>}
 </div></header>
 <div className="rg-shell">{menu&&<button type="button" className="rg-sidebar-backdrop" aria-label="Close navigation" onClick={()=>setMenu(false)}/>}<aside data-tour-id="main-navigation" className={`rg-sidebar ${menu?'open':''}`}><span className="rg-nav-label">WORKSPACE</span>{([
  {id:'discover',title:'Discover',icon:Compass,matches:['discover','saved','equipment'],public:true},
  {id:'map',title:'Resource map',icon:MapPinned,matches:['map'],public:true},
  {id:'priorities',title:'Community',icon:Users,matches:['priorities','ideas','people','results'],public:true},
  {id:'mine',title:'My work',icon:Clock3,matches:['mine','hours','schedule','staff'],public:false},
  {id:'leaders',title:'Leaderboard',icon:Trophy,matches:['leaders'],public:false},
  {id:'inbox',title:'Inbox',icon:Mail,matches:['inbox'],public:false},
  {id:'impact',title:'Impact',icon:HandHeart,matches:['impact'],public:false},
 ] as const).map(n=>{const active=n.matches.includes(page as never)&&!detail&&!person&&!priority;return <button data-tour-id={'nav-'+n.id} className={`rg-nav-item ${active?'active':''}`} key={n.id} aria-current={active?'page':undefined} onClick={()=>user||n.public?go(n.id):open('auth')}><n.icon size={18}/>{n.title}</button>})}<button data-tour-id="nav-planner" className={`rg-nav-item ${planner?'active':''}`} onClick={()=>{if(!user){open('auth');return}setMenu(false);setPlanner(true)}}><PanelsTopLeft size={18}/>Task planner</button><div className="rg-sidebar-bottom">
  {user&&<button data-tour-id="host-something-good" className="rg-sidebar-settings lh-mobile-host" onClick={()=>open('create')}><Plus size={16}/>Host something good</button>}
  {user&&<button className="rg-sidebar-settings lh-header-help" onClick={()=>open('tutorial')}><BookOpen size={16}/>Tutorials & Tours</button>}
  {!user&&!practiceMode&&availableDemoUrl&&<a className="rg-sidebar-settings" href={availableDemoUrl+'?sandbox=1'}><Compass size={16}/>Explore Sandbox</a>}
  {user?<button data-tour-id="nav-settings" className="rg-sidebar-settings" aria-current={page==='settings'?'page':undefined} onClick={()=>go('settings')}><Settings2 size={16}/>Settings</button>:
   !practiceMode&&<button className="rg-sidebar-settings" onClick={()=>open('auth','signin')}><KeyRound size={16}/>Log In</button>}{user&&<button className="rg-sidebar-settings" onClick={()=>sandbox?exitSandbox():work(async()=>{await api('/auth/logout',{});setTutorialActive(false);setAccountSettings(null);setSavedAccount(null);setUser(null);setMine([]);setDiscover([]);setDetail(null);setMessages([]);setImpact(null);setModal(null);setPrefs(emptyPreferences);setPage('discover');setRoleGuideProject(null);setSelectedMessage(null);setSocial(emptySocial);setActiveThread(null);setPriority(null);setMember(null);setPlanner(false);setLanding(true);window.history.replaceState({},'','/')})}><LogOut size={15}/>Sign out</button>}</div></aside>
 <main data-tour-id="page-content" id="lh-main" className="rg-content" ref={contentRef} tabIndex={-1}>
 {sandbox&&<div className="lh-practice-banner"><span><Sprout size={13}/> <strong>{walkthrough?'Fictional demo':'Sandbox'}</strong><span className="practice-long">Actions here do not affect real community data.</span></span><div><button className="rg-text-button" onClick={()=>open('tutorial')}>Help / Tour</button><button className="rg-text-button" onClick={()=>setModal('reset-sandbox')}>Reset</button><button className="rg-text-button" onClick={exitSandbox}>Exit Sandbox</button></div></div>}
 {sandbox&&walkthrough&&user&&<GuidedDemo key={user.id} actor={user.id} state={{sandbox,page,detailId:detail?.id,tab:detailTab,recruitmentTrigger:detail?.host?.recruitment?.trigger}} busy={busy} suspended={Boolean(modal||tutorialActive||activeItem)} navigate={navigateTour} onEnd={()=>openWalkthrough(false)}/>}
 {sandbox&&!walkthrough&&user&&<SandboxWelcome key={user.id} actor={user.id} onTour={()=>open('tutorial')} onScenario={()=>open('sandbox-tools')}/>}
 {story&&<PublicImpactStory key={story} id={story} onBrowse={()=>go('discover')} onOpen={id=>{go('discover');void openDetail(id)}}/>}
 {page==='discover'&&!detail&&!person&&!priority&&!story&&!(judge&&practiceMode)&&<>
  {practiceMode&&!user?<section className="rg-panel lh-demo-landing">
   <h1>Try LocalHands</h1>
   <DemoOptions demoUrl={availableDemoUrl} practice onSandbox={()=>open('sandbox-start')} onStory={()=>openWalkthrough(true)} onTutorial={()=>open('tutorial')}/>
   <a className="rg-text-button" href="/">Return to LocalHands <ArrowRight size={14}/></a>
  </section>:null} </>}
 {user&&!practiceMode&&!prefs.onboarding_completed&&page==='discover'&&!detail&&!modal&&<div className="rg-resume-setup">
  <Sprout size={17}/><span>Add your skills and area to get more relevant opportunities.</span>
  <button onClick={()=>open('onboarding')}>Set up my profile <ArrowRight size={13}/></button>
 </div>}
 {offline&&<div className="rg-error" role="alert"><CircleAlert size={16}/>You appear to be offline. Changes are paused until your connection returns.</div>}
 {error&&!modal&&<div className="rg-error" role="alert">{error}<button aria-label="Dismiss error" onClick={()=>setError('')}><X size={16}/></button></div>}
 {page==='equipment'&&!detail&&!person&&!priority&&<Suspense fallback={pendingView}>
  <EquipmentLibrary locality={location} localities={localities} signedIn={Boolean(user&&!sampleVisitor)}
   initialAsset={equipmentToOpen} version={equipmentVersion} onSignIn={()=>open('auth')}
   onOpportunity={id=>void openDetail(id)} onNotice={message=>notify(message)} onChanged={()=>void refreshSandbox()}/>
 </Suspense>}
 {page==='map'&&<div hidden={Boolean(detail||person||priority)}><Suspense fallback={<section className="resource-map-page" role="status"><h1>See where you can help.</h1><p>Finding nearby requests…</p></section>}>
  <ResourceMap localities={localities} locality={sandbox?'Claremont':location} sandbox={Boolean(sandbox)}
   version={resourceMapVersion} onOpen={openDetail}
   onSandbox={hackathonDemo&&!user?()=>open('sandbox-start'):undefined}/>
 </Suspense></div>}
 <div key={screen} className="lh-screen-enter">
 {person?<MemberProfile key={person+':'+prefs.public_profile+':'+prefs.leaderboard_opt_in+':'+prefs.show_profile_locality} id={person} viewer={sampleVisitor?undefined:user?.id}
   onSettings={()=>open('preferences')} onConnect={openUpdates} onMessage={openThread} onSignIn={()=>open('auth')}
   onChanged={()=>void refreshSocial().catch(()=>{})} onNotice={notify}
   onCatalog={()=>go('badges')} onReplayBadge={badge=>playBadgeUnlock({badge,contribution:'verified community impact',mode:'replay'})}/>
 :priority?<PriorityDetail key={priority.id+':'+(user?.id||'guest')} value={priority} onUpdate={setPriority} onBack={()=>go('priorities')}
   canAct={Boolean(user&&!sampleVisitor)} onSignIn={()=>open('auth')} onOpportunity={openDetail}
   onOrganize={()=>{setSandboxTemplate(null);setOrganizing(priority);setModal('create')}}/>
 :detail?<><button className="rg-back-link"  onClick={closeDetail}><ArrowRight size={13} style={{transform:'rotate(180deg)'}}/>Back to {page==='mine'?'my community':page==='saved'?'saved opportunities':page==='map'?'resource map':'discover'}</button><div data-tour-id="opportunity-content" className="rg-detail-hero"><Art category={detail.category} large/><div className="rg-detail-copy"><div className="rg-tags"><Tag accent>{detail.category}</Tag><Tag>{opportunityKind(detail)}</Tag>{detail.demo&&<Tag>Private sample</Tag>}{detail.visibility==='private'&&!detail.demo&&<Tag>Private</Tag>}{campaignReadiness.data?.brief?.organization?.verified&&<span className="lh-org-verified"><ShieldCheck size={13}/>Verified org · {campaignReadiness.data.brief.organization.name}</span>}</div><h1>{detail.title}</h1><p>{detail.goal}</p><div className="rg-detail-meta"><span><CalendarDays size={15}/>{dateLabel(detail)}{detail.starts_at&&<small>{detail.timezone}</small>}</span><span><MapPin size={15}/>{campaignReadiness.data?.brief?.location_policy.public_label||(detail.microtask?.work_mode==='remote'?'Remote':detail.location.venue||localityLabel(detail.location)||'Area shared by organizer')}</span><span><Users size={15}/>Hosted by {detail.host_name}</span></div>{campaignReadiness.data?.brief?.location_policy.privacy_note&&<div className="lh-location-policy"><LockKeyhole size={13}/><span>{campaignReadiness.data.brief.location_policy.privacy_note}</span></div>}</div></div>
 {campaignReceipt&&<CampaignReceiptBanner receipt={campaignReceipt} onDismiss={()=>setCampaignReceipt(null)} onAction={navigateDetailTarget}/>}
 {preparationOrigin&&detail.id!==preparationOrigin.id&&<div className="lh-hours-entry"><div><strong>A small contribution to a bigger result.</strong><p>Preparation for {preparationOrigin.title}</p></div><Button onClick={()=>{const originId=preparationOrigin.id;setPreparationOrigin(null);void openDetail(originId,'mission').then(()=>setCampaignReceipt({title:'Returned to the shared campaign',detail:'Check Mission Control to see the latest preparation status.',tab:'mission',cta:'Refresh readiness'}))}}>Back to the shared mission <ArrowRight size={15}/></Button></div>}
 <MissionSummary opportunity={detail}/>
 {detail.visibility==='public'&&!detail.demo&&<div className="lh-detail-actions">
  <SaveOpportunityButton tourId="opportunity-save" saved={Boolean(saved?.some(item=>item.id===detail.id))} busy={busy||Boolean(user&&!sampleVisitor&&!saved)} onToggle={()=>toggleSaved(detail)}/>
  <ShareOpportunity key={detail.id} projectId={detail.id} onCopied={()=>notify(sandbox?'Link copied for this session.':'Link copied.')}/>
 </div>}
 {detail.priority_id&&<button className="rg-text-button lh-priority-back" onClick={()=>openPriority(detail.priority_id!)}><Flag size={15}/>View the community priority <ArrowRight size={14}/></button>}
 {detail.kind==='help'?<>
   <HelpSummary opportunity={detail}/>
   {detail.is_organizer&&detail.visibility==='private'&&<section className="rg-panel"><h2>Share with your group</h2>
    <p className="rg-body-copy">Share this code privately. The recipient can sign in, open My work, and choose Join with a code.</p>
    <button className="rg-button" onClick={()=>void work(async()=>{const project=await api<Project>(`/projects/${detail.id}`);setJoinCode(project.join_code);})}>Show join code</button>{joinCode&&<p className="rg-info"><code>{joinCode}</code></p>}</section>}
   {detail.is_organizer&&<HelpManagement opportunity={detail} busy={busy} onAction={(a,d,message)=>void work(()=>action(a,d,message))}/>}
   {detail.is_organizer&&detail.help_status==='completed'&&<section className="rg-panel"><h2>Is this a need your neighbors share?</h2>
    <p className="rg-body-copy">Start a priority if a group could help with a recurring need.</p>
    <Button onClick={()=>suggest({title:detail.visibility==='public'?('More help with '+detail.title).slice(0,100):'',description:'',location:detail.location,source:detail.visibility==='public'?detail.id:undefined})}>Suggest a community priority <ArrowRight size={14}/></Button></section>}
   {!detail.is_organizer&&detail.help_status==='open'&&<div className="lh-actions">
    {!detail.role_signups?.some(s=>['requested','confirmed','attended'].includes(s.status))&&
      <Button primary disabled={busy||!detail.roles[0]||detail.roles_filled>=detail.roles[0].slots} onClick={()=>requestRole(detail.roles[0])}>Offer to help <ArrowRight size={15}/></Button>}
    {detail.role_signups?.filter(s=>['requested','confirmed'].includes(s.status)).map(s=><Button key={s.id}
      onClick={()=>void work(()=>action('withdraw_role',{signup_id:s.id},'Your offer was withdrawn.'))}>Withdraw offer</Button>)}
   </div>}
   {user&&!sampleVisitor&&<div className="lh-actions"><Button onClick={()=>open('report')}><Flag size={15}/>Report listing</Button></div>}
 </>:<>{(()=>{const detailTabs=['overview','mission',...(detail.starts_at&&!detail.microtask?['crew']:[]),'roles','supplies',...(detail.is_organizer?['host']:[])];return <div className="rg-detail-nav" role="tablist" aria-label="Campaign sections">{detailTabs.map((t,idx)=><button data-tour-id={'opportunity-'+t} id={`detail-tab-${t}`} role="tab" aria-selected={detailTab===t} tabIndex={detailTab===t?0:-1} className={detailTab===t?'active':''} key={t} onClick={()=>{setDetailTab(t);setJumpTarget('')}} onKeyDown={e=>{let next=-1;if(e.key==='ArrowRight')next=(idx+1)%detailTabs.length;else if(e.key==='ArrowLeft')next=(idx-1+detailTabs.length)%detailTabs.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=detailTabs.length-1;if(next>=0){e.preventDefault();setDetailTab(detailTabs[next]);setJumpTarget('');(e.currentTarget.parentElement?.children[next] as HTMLElement|undefined)?.focus();}}}>{t==='host'?<><Settings2 size={15}/>Hosting panel</>:t==='mission'?'Mission Control':t==='crew'?'Your crew':t[0].toUpperCase()+t.slice(1)}{t==='roles'&&<span>{detail.roles.reduce((n,r)=>n+r.slots,0)}</span>}{t==='supplies'&&<span>{detail.supplies.length}</span>}</button>)}</div>})()}
 {detail.demo&&<div className="rg-info"><Flag size={16}/>This is your private sample. You can explore roles and supplies; sample activity never earns public points.</div>}
 {sandbox&&detail&&<SandboxPracticeActions progress={sandbox} detailId={detail.id} busy={busy} onAdvance={name=>sandboxAdvance(name,['host_reply','verify_visit'].includes(name)?sandbox.visit_id:undefined)}/>}
 <div key={detailTab} className="lh-tab-enter" role="tabpanel" aria-labelledby={`detail-tab-${detailTab}`}>
 {detailTab==='crew'&&<Suspense fallback={pendingView}>{user&&!sampleVisitor?<CrewPanel opportunity={detail} userId={user.id} onApply={id=>{const role=detail.roles.find(r=>r.id===id);if(role)void requestRole(role)}} onHost={()=>setDetailTab('host')} onChanged={()=>{refreshDetail(detail.id);void refresh().catch(e=>setError(e.message))}}/>:<Empty title="A little company makes it easier" text="Sign in to plan with friends. Everyone chooses their own role." action={<Button primary onClick={()=>open('auth')}>Log In</Button>}/>}</Suspense>}
 {detail.closed&&<div className="rg-info"><LockKeyhole size={17}/>The host closed this effort to new applications and pledges. Review the outcome in Mission Control. Existing commitments can still be resolved.</div>}
 {detailTab==='mission'&&<Suspense fallback={pendingView}><MissionControl opportunity={detail} practice={hackathonDemo} readinessState={campaignReadiness} jumpTarget={jumpTarget} feedbackEnabled={Boolean(user&&!sandbox&&!sampleVisitor)} onAction={(a,d,msg)=>work(()=>action(a,d,msg))} onReceipt={()=>setCampaignReceipt({title:'Contribution plan offered',detail:'All items were saved together as promises. Host receipts verify actual stock.',nextStep:'Review or withdraw individual pledges in Supplies.',tab:'supplies',cta:'Review my item offers'})} onChanged={()=>{refreshDetail(detail.id);void refresh().catch(e=>setError(e.message))}} onOpen={navigateDetailTarget}/></Suspense>}
 {detailTab==='overview'&&detail.inspired_by&&<section className="rg-panel lh-inspired-banner"><div><span className="rg-kicker">RUN THIS AGAIN · DRAFT TEMPLATE</span><h3>Built from: {detail.inspired_by.source_title}</h3><p>Verified original run: {detail.inspired_by.verified_kits>0?`${detail.inspired_by.verified_kits} complete kits`:`${hours(detail.inspired_by.verified_minutes)} verified`}.{detail.inspired_by.limiting_component?` Limiting item last time: ${detail.inspired_by.limiting_component}.`:''}</p>{detail.inspired_by.partner_comment&&<small>Partner note: “{detail.inspired_by.partner_comment}”</small>}</div></section>}
 {detailTab==='overview'&&detail.pantry_campaign&&<PantryCampaignPanel campaign={detail.pantry_campaign} onOpen={(tab,id)=>{
  setKitOnlyFor(null);setDetailTab(tab);window.requestAnimationFrame(()=>document.getElementById((tab==='roles'?'role-':'supply-')+id)?.focus());
 }}/>}
 {detail.kits&&['overview','supplies'].includes(detailTab)&&<KitReadiness kit={detail.kits} onPacking={()=>{
    const role=detail.kits?.packing_role_id;setDetailTab('roles');window.requestAnimationFrame(()=>document.getElementById('role-'+role)?.focus());
  }}/>}
 {detailTab==='overview'&&<CampaignBrief opportunity={detail} readiness={campaignReadiness} isMember={mine.some(p=>p.id===detail.id)} onOpen={navigateDetailTarget} onOpenPlanner={()=>setPlanner(true)}/>}
 {detailTab==='roles'&&roleGuideProject===detail.id&&!guide.seen('volunteer')&&<ContextGuide title="What happens after you request a role?" icon={Mail} onDismiss={()=>guide.dismiss('volunteer')} action={<button className="rg-text-button" onClick={()=>{guide.dismiss('volunteer');go('inbox')}}>Open inbox <ArrowRight size={14}/></button>}>
  <p>Wait for the host to confirm your place. Check your inbox for updates to your role, meeting instructions, and an in-app reminder before a dated event. The host will verify your time after you take part.</p>
 </ContextGuide>}
 {(detailTab==='supplies'||detailTab==='host'||detailTab==='roles'&&detail.delivery_jobs?.some(job=>job.caller==='driver'))&&
  <DeliveryPanel key={detail.id} opportunity={detail} localities={localities} busy={busy} onAction={(a,d,msg)=>void work(()=>action(a,d,msg))}/>}
 {detailTab==='roles'&&<section className="rg-panel"><div className="rg-section-heading"><div><span className="rg-kicker">PUT YOUR SKILLS TO GOOD USE</span><h2>Find your place.</h2><p>Ask to join a role. Your host will confirm the details with you.</p></div>{user&&<Button onClick={()=>open('preferences')}><Settings2 size={14}/>My skills</Button>}</div><div className="rg-role-grid">{detail.roles.map(r=>{const own=detail.role_signups?.find(s=>s.role_id===r.id&&['requested','confirmed','attended'].includes(s.status));const effMode=r.participation_mode&&r.participation_mode!=='unknown'?r.participation_mode:detail.microtask?.work_mode||'unknown';const missingPractical=effMode!=='remote'&&(!r.transit_notes||!r.venue_access||!r.expense_policy||r.expense_policy==='unknown');return <div className="rg-role-card" key={r.id} id={'role-'+r.id} tabIndex={-1}><div className="rg-role-icon"><Users size={21}/><Tag>{Math.max(0,r.slots-(detail.role_counts[r.id]||0))} places open</Tag></div><h3>{r.title}</h3><p>{r.description}</p><DeliveryRole role={r}/><div className="rg-role-time"><Clock3 size={14}/>{hours(r.minutes)} expected contribution</div><div className="rg-tags">{r.skills.length?r.skills.map(s=><Tag key={s}>{s} required</Tag>):<Tag>No experience needed</Tag>}{r.credential&&<Tag>Host reviews: {r.credential}</Tag>}{r.commitment_type==='one_off'&&<Tag>One-off</Tag>}{r.commitment_type==='recurring'&&<Tag>Recurring</Tag>}{effMode!=='unknown'&&<Tag>{effMode[0].toUpperCase()+effMode.slice(1)}</Tag>}{r.expense_policy==='no_cost'&&<Tag accent>No cost</Tag>}{r.expense_policy==='reimbursed'&&<Tag accent>Expenses reimbursed</Tag>}</div>
  <dl className="lh-role-practical">
   <dt>Commitment</dt><dd>{r.commitment_type==='one_off'?'One-off session':r.commitment_type==='recurring'?'Recurring role':'Not specified yet'}</dd>
   <dt>Getting there / transit</dt><dd>{effMode==='remote'?'Remote — no travel required':r.transit_notes||'Not specified yet — ask host below'}</dd>
   <dt>Venue access</dt><dd>{effMode==='remote'?'Online participation':r.venue_access||'Not specified yet'}</dd>
   {r.physical_tasks&&<><dt>Physical tasks</dt><dd>{r.physical_tasks}</dd></>}
   {r.equipment_provided&&<><dt>Equipment provided</dt><dd>{r.equipment_provided}</dd></>}
   <dt>Cost & expenses</dt><dd>{r.expense_policy==='no_cost'?'No cost to volunteers':r.expense_policy==='reimbursed'?'Approved expenses reimbursed':r.expense_policy==='self_funded'?'Volunteer covers own supplies/travel':'Not specified yet'}{r.expense_note?` · ${r.expense_note}`:''}</dd>
   <dt>Attendance confirmed by</dt><dd>{detail.host_name}</dd>
  </dl>
  {r.intake_template_id&&<RoleOrientationPanel opportunity={detail} role={r} signedIn={Boolean(user&&!sampleVisitor)} onSignIn={()=>open('auth')}/>}
  {!own&&!detail.is_organizer&&!detail.demo&&missingPractical&&<div className="lh-ask-host">
   <button type="button" className="rg-text-button" onClick={()=>{if(!canParticipate){open('auth');return}setQuestionRole(cur=>cur===r.id?null:r.id);setQuestionText('')}}>
    <Info size={13}/> {questionRole===r.id?'Hide question form':'Ask host about travel or access'}
   </button>
   {questionRole===r.id&&<form className="lh-ask-host-form" onSubmit={e=>{e.preventDefault();void work(async()=>{await api(`/projects/${detail.id}/question`,{role_id:r.id,question:questionText});setQuestionRole(null);setQuestionText('');notify('Question delivered privately to host inbox.','milestone')})}}>
    <label className="rg-field">Question for {detail.host_name}<textarea required minLength={10} maxLength={600} rows={2} value={questionText} onChange={e=>setQuestionText(e.target.value)} placeholder="Ask about bus stops, elevator access, or whether tools are provided…"/></label>
    <button type="submit" className="rg-button" disabled={busy||questionText.trim().length<10}>Send private question</button>
   </form>}
  </div>}
  {!own&&canParticipate&&!!detail.microtask?.organization_reviewed_skills?.length&&<label className="rg-checkbox">
   <input type="checkbox" checked={reuseReview[detail.id+':'+r.id]||false} onChange={e=>setReuseReview(previous=>({...previous,[detail.id+':'+r.id]:e.target.checked}))}/>
   Let this organization reuse its skill review for future roles
  </label>}{own?<><div className={`rg-signup-status ${toast?.roleId===r.id?'lh-role-complete':''}`}><CheckCircle2 size={16}/>{own.status==='requested'?'Request sent · waiting for host':own.status==='confirmed'?'Your place is confirmed':detail.microtask?'Deliverable verified':'Attendance confirmed'}</div>{own.status==='confirmed'&&own.private_code&&<div className="lh-private-code-box"><button type="button" className="rg-text-button" onClick={()=>setRevealedCodes(c=>({...c,[own.id]:!c[own.id]}))}><KeyRound size={13}/>{revealedCodes[own.id]?'Hide my kiosk code':'Show my kiosk arrival code'}</button>{revealedCodes[own.id]&&<span className="lh-checkin-code">{own.private_code}</span>}</div>}{['confirmed','attended'].includes(own.status)&&!!r.checklist?.length&&<div className="lh-prep-checklist"><strong>Preparation checklist</strong>{r.checklist.map((item,idx)=><label key={idx} className="rg-checkbox"><input type="checkbox" checked={Boolean(checkedPrep[`${detail.id}:${r.id}:${idx}`])} onChange={e=>setCheckedPrep(prev=>({...prev,[`${detail.id}:${r.id}:${idx}`]:e.target.checked}))}/>{item}</label>)}</div>}{own.status==='confirmed'&&!detail.demo&&!detail.microtask&&!detail.closed&&<div className="lh-onsite-checkin"><strong><KeyRound size={14} style={{verticalAlign:'middle',marginRight:5}}/>Onsite check-in</strong><form onSubmit={e=>{e.preventDefault();const val=checkinInput.trim();if(!val)return;void work(async()=>{const res=await api<{ok:boolean;already_checked_in:boolean;status:string}>(`/projects/${detail.id}/checkin`,{code:val,token:val});setCheckinInput('');setCheckinResult({id:detail.id,message:res.already_checked_in?'Already checked in. Your host still verifies actual minutes after the event.':'Arrival recorded! Actual hours stay uncredited until verified by your host.'});await refresh();setDetail(await api<Opportunity>(`/projects/${detail.id}/community`));notify(res.already_checked_in?'Already checked in for this shift.':'Checked in onsite. Waiting for host verification.','milestone')})}}><input aria-label="Onsite check-in code" value={checkinInput} onChange={e=>setCheckinInput(e.target.value)} placeholder="Enter host code (e.g. LH-7K4M)" maxLength={64}/><Button primary disabled={busy||!checkinInput.trim()} type="submit">Check in</Button></form>{checkinResult?.id===detail.id&&<small className="rg-hint">{checkinResult.message}</small>}</div>}{detail.microtask&&<MissionWork key={own.id+':'+(detail.mission_work?.[own.id]?.status||'new')} opportunity={detail} signup={own} busy={busy} onAction={(a,d,msg)=>void work(()=>action(a,d,msg))}/>}{own.status!=='attended'&&(withdrawBox===own.id?<div className="lh-withdraw-confirm"><label className="rg-field">Reason for host (optional)<input value={withdrawReason} maxLength={240} onChange={e=>setWithdrawReason(e.target.value)} placeholder="Schedule changed, transportation issue…"/></label><div className="lh-actions"><Button disabled={busy} onClick={()=>void work(async()=>{const note=withdrawReason.trim();setWithdrawBox(null);setWithdrawReason('');await action('withdraw_role',{signup_id:own.id,...(note?{reason:note}:{})},'Your role signup was withdrawn.')})}>Confirm withdrawal</Button><Button type="button" onClick={()=>{setWithdrawBox(null);setWithdrawReason('')}}>Keep my place</Button></div></div>:<button className="rg-text-button" onClick={()=>{setWithdrawBox(own.id);setWithdrawReason('')}}>Withdraw signup</button>)}</>:r.delivery?<p>Drivers join through an invitation from the receiving organization.</p>:<Button data-tour-id={walkthrough&&detail.id===sandbox?.visit_id&&r.id==='welcome'?'demo-request-role':'opportunity-apply'} primary disabled={busy||detail.closed||!(r.slots-(detail.role_counts[r.id]||0))} onClick={()=>requestRole(r)}>{pendingRole===r.id?<><Loader2 size={14} className="spin"/>Sending request</>:<>{canParticipate?'Request this role':'Sign in to request'} <ArrowRight size={14}/></>}</Button>}{!detail.microtask&&detail.kind!=='help'&&!r.delivery&&<RoleWaitlistControls opportunity={detail} roleId={r.id} waitlistRole={waitlist.data?.roles?.[r.id]} canParticipate={canParticipate} onSignIn={()=>open('auth')} onChanged={()=>{waitlist.refreshWaitlist();refreshDetail(detail.id);void refresh().catch(()=>{})}}/>}</div>})}</div>{!detail.roles.length&&<Empty title="Roles are taking shape" text="The host can add volunteer roles in the hosting panel."/>}</section>}
 {detailTab==='supplies'&&<section className="rg-panel"><div className="rg-section-heading"><div><span className="rg-kicker">YOU MIGHT ALREADY HAVE WHAT’S NEEDED</span><h2>Lend a little. Give a little.</h2><p>Choose an item and quantity to offer. Supply credits are awarded after the host records the items received.</p></div><Package size={26}/></div>{detail.supply_intake_open===false&&<p className="rg-info">The organization needs to reconfirm this request before it can reserve more goods.</p>}
 {Boolean(detail.kits?.bottlenecks.length)&&<button type="button" className="rg-button" aria-pressed={kitOnlyFor===detail.id}
   onClick={()=>setKitOnlyFor(current=>current===detail.id?null:detail.id)}>Most useful items right now</button>}
 <div className="rg-supply-list">{detail.supplies.filter(item=>kitOnlyFor!==detail.id||!detail.kits?.bottlenecks.length||detail.kits.bottlenecks.includes(item.id)).map(s=>{const reserved=detail.supply_counts[s.id]||0,progress=detail.supply_progress?.[s.id],pledged=progress?.pledged??reserved,received=progress?.received??0,own=detail.supply_pledges?.filter(x=>x.supply_id===s.id&&x.status!=='canceled')||[];return <div className="rg-supply-row" key={s.id} id={'supply-'+s.id} tabIndex={-1}><span className={`rg-supply-icon ${s.kind==='lend'?'lend':''}`}><Package size={22}/></span><div className="rg-supply-info"><div><h3>{s.title}</h3><Tag>{s.kind==='lend'?'To borrow':'To donate'}</Tag></div><p>{s.description}</p>{s.acceptance&&<AcceptanceRules policy={s.acceptance}/>}<div className="rg-progress"><i style={{width:`${Math.min(100,received/s.quantity*100)}%`}}/></div>{progress&&(s.acceptance||progress.approved||progress.in_transit||progress.rejected)?<SupplyLedger progress={progress} unit={s.unit}/>:<small>{received} of {s.quantity} {s.unit} received · {pledged} pledged · {Math.max(0,s.quantity-reserved)} available</small>}{own.map(x=><div className="rg-own-pledge" key={x.id}><CheckCircle2 size={13}/>Your {x.quantity} {s.unit}: {x.returned_at?'returned':x.status==='fulfilled'?'received':x.status==='review_pending'?'awaiting review':x.status}{x.rejection_reason&&<small>{x.rejection_reason}</small>}{['pledged','approved','review_pending'].includes(x.status)&&!x.asset_id&&!detail.delivery_jobs?.some(job=>job.pledge_id===x.id&&!['canceled','delivered','returned'].includes(job.status))&&<button onClick={()=>work(()=>action('cancel_pledge',{pledge_id:x.id},'Pledge canceled.'))}>Cancel</button>}</div>)}</div><Button primary disabled={busy||detail.closed||detail.is_organizer||detail.supply_intake_open===false||received>=s.quantity||(!s.acceptance&&reserved>=s.quantity)} onClick={()=>{if(!canParticipate){open('auth');return}setPledgeSupply(s);open('pledge')}}>{received>=s.quantity?'Fulfilled':reserved>=s.quantity?(s.acceptance?'Offer an alternative':'Fully reserved'):!canParticipate?'Sign in to pledge':s.kind==='lend'?'I can lend this':'I can donate'}<Plus size={13}/></Button></div>})}</div>{!detail.supplies.length&&<Empty title="Nothing requested yet" text="The host can add tools to borrow or supplies to donate."/>}</section>}
 {detailTab==='host'&&detail.host&&!guide.seen('hosting-panel')&&<div className="lh-host-checklist"><ContextGuide title="Your first hosting checklist" icon={Users} onDismiss={()=>guide.dismiss('hosting-panel')}>
  <ol><li>Review role requests in People &amp; roles and confirm people who can help.</li><li>Send the group a meeting point and what to bring. You can target roles or specific people.</li><li>After people take part, verify attendance, hours and supplies so they get credit.</li></ol>
 </ContextGuide></div>}
 {detailTab==='host'&&detail.host&&detail.starts_at&&!detail.demo&&<ContextGuide title="Event reminders">
  <p>Within 24 hours of the start, you and confirmed volunteers will see a reminder in your LocalHands inbox. Send an announcement for any instructions they should have before arriving.</p>
 </ContextGuide>}
 {detailTab==='host'&&detail.host&&!detail.demo&&detail.starts_at&&!detail.microtask&&<StaffManager opportunity={detail} onChanged={()=>{refreshDetail(detail.id);void refresh().catch(e=>setError(e.message))}}/>}
 {detailTab==='host'&&detail.host&&!detail.demo&&!detail.microtask&&<Suspense fallback={<p role="status">Opening attendance and reports…</p>}><HostService opportunity={detail} onChanged={()=>{refreshDetail(detail.id);void refresh().catch(e=>setError(e.message))}}/></Suspense>}
 {detailTab==='host'&&detail.host&&!detail.demo&&!detail.microtask&&<OrgQualificationsHost opportunity={detail} busy={busy} onChanged={()=>{refreshDetail(detail.id);void refresh().catch(()=>{})}}/>}
 {detailTab==='host'&&detail.host&&<HostPanel opportunity={detail} reviewVersion={organizationReviewVersion} waitlistCount={Object.values(waitlist.data?.roles||{}).reduce((n,r)=>n+r.waiting_count+r.held_offers,0)} onOrganizationClaimed={()=>void refreshSandbox()} onDuplicate={()=>void work(async()=>{const copied=await api<Project>(`/projects/${detail.id}/duplicate`,{});await refresh();await openDetail(copied.id,'host');notify('Duplicated into a private draft with zero participant data.')})} busy={busy} onEdit={()=>open('edit')} onAction={(a,d,msg)=>work(()=>action(a,d,msg))} onOpenTab={navigateDetailTarget} onPlanner={()=>setPlanner(true)} onMapPublished={()=>{setResourceMapVersion(v=>v+1);void openDetail(detail.id,'host')}}/>}
 </div></>}
 {user&&!sampleVisitor&&<EventConnections key={detail.id} opportunity={detail} social={social}
   onProfile={openProfile} onNotice={notify} canInvite={!detail.demo&&detail.visibility==='public'&&(!detail.ends_at||new Date(detail.ends_at)>new Date())&&(!detail.help_status||detail.help_status==='open')}/>}
 </>:<>
 {(page==='hours'||page==='schedule')&&(!user||sampleVisitor)&&<><HubTabs label="My work sections" tabs={[
  {id:'mine',label:'Hosting & joined',active:false,onClick:()=>user?go('mine'):open('auth')},
  {id:'hours',label:'My hours',active:page==='hours',onClick:()=>user&&!sampleVisitor?go('hours'):open('auth')},
  {id:'schedule',label:'My schedule',active:page==='schedule',onClick:()=>user&&!sampleVisitor?go('schedule'):open('auth')},
 ]}/><Empty title="Your service story starts here" text="Sign in to see your private hours and schedule, or explore an account-free sandbox from Discover." action={<Button primary onClick={()=>open('auth')}>Sign in <ArrowRight size={15}/></Button>}/></>}
 {(page==='hours'||page==='schedule')&&user&&!sampleVisitor&&<><HubTabs label="My work sections" tabs={[
  {id:'mine',label:'Hosting & joined',active:false,onClick:()=>go('mine')},
  {id:'hours',label:'My hours',active:page==='hours',onClick:()=>go('hours')},
  {id:'schedule',label:'My schedule',active:page==='schedule',onClick:()=>go('schedule')},
 ]}/><Suspense fallback={pendingView}>{page==='hours'?<ServicePassport key={user.id} practice={hackathonDemo} onOpen={id=>void openDetail(id)} onChanged={()=>void refresh().catch(e=>setError(e.message))}/>:<MySchedule key={user.id} onOpen={id=>void openDetail(id,'roles')}/>}</Suspense></>}
 {page==='saved'&&user&&!sampleVisitor&&<>
   <PageHeading kicker="YOUR SHORTLIST" title="Saved opportunities" text="Keep a private shortlist of ways you might want to help."/>
   {savedError?<div className="rg-error" role="alert">{savedError}<Button onClick={()=>setSavedRequest(value=>value+1)}>Try again</Button></div>:saved?.length?
    <div className="rg-opportunity-grid">{saved.map(o=><div className="lh-opportunity-tile" key={o.id}><OpportunityCard opportunity={o} onClick={()=>openDetail(o.id)}/>
      <SaveOpportunityButton saved busy={busy} compact onToggle={()=>toggleSaved(o)}/></div>)}</div>:saved?
    <Empty title="Nothing saved yet" text="Use the bookmark on an opportunity to keep it here." action={<Button onClick={()=>go('discover')}>Browse opportunities <ArrowRight size={14}/></Button>}/>:
    <p role="status">Opening saved opportunities…</p>}
 </>}
 {page==='people'&&<><HubTabs label="Community sections" tabs={[
  {id:'priorities',label:'Priorities',active:false,onClick:()=>go('priorities')},
  {id:'ideas',label:'Ideas & poll',active:false,onClick:()=>go('ideas')},
  {id:'people',label:'People',active:true,onClick:()=>user&&!sampleVisitor?go('people'):open('auth')},
  {id:'results',label:'What worked',active:false,onClick:()=>go('results')},
 ]}/>{user&&!sampleVisitor?<People onOpen={openProfile} onProfile={()=>openProfile(user.id)} initialPeople={sandbox?.neighbors}/>:<Empty title="Connect with neighbors" text="Sign in with a full account to view opted-in community profiles." action={<Button primary onClick={()=>open('auth')}>Sign in <ArrowRight size={15}/></Button>}/>}</>}
 {page==='priorities'&&<><HubTabs label="Community sections" tabs={[
  {id:'priorities',label:'Priorities',active:true,onClick:()=>go('priorities')},
  {id:'ideas',label:'Ideas & poll',active:false,onClick:()=>go('ideas')},
  {id:'people',label:'People',active:false,onClick:()=>user&&!sampleVisitor?go('people'):open('auth')},
  {id:'results',label:'What worked',active:false,onClick:()=>go('results')},
 ]}/><PriorityBoard location={location} onOpen={item=>openPriority(item.id)} onCreate={()=>suggest()}/></>}
 {page==='ideas'&&<><HubTabs label="Community sections" tabs={[
  {id:'priorities',label:'Priorities',active:false,onClick:()=>go('priorities')},
  {id:'ideas',label:'Ideas & poll',active:true,onClick:()=>go('ideas')},
  {id:'people',label:'People',active:false,onClick:()=>user&&!sampleVisitor?go('people'):open('auth')},
  {id:'results',label:'What worked',active:false,onClick:()=>go('results')},
 ]}/><Ideas place={prefs} canEdit={Boolean(user&&!sampleVisitor)} onSignIn={()=>open('auth')} onPriority={openPriority}/></>}
 {page==='results'&&<><HubTabs label="Community sections" tabs={[
  {id:'priorities',label:'Priorities',active:false,onClick:()=>go('priorities')},
  {id:'ideas',label:'Ideas & poll',active:false,onClick:()=>go('ideas')},
  {id:'people',label:'People',active:false,onClick:()=>user&&!sampleVisitor?go('people'):open('auth')},
  {id:'results',label:'What worked',active:true,onClick:()=>go('results')},
 ]}/><NeighborhoodResults locality={location} canRerun={Boolean(user&&!sampleVisitor)} canShare={!hackathonDemo} onSignIn={()=>open('auth')} onOpenProject={id=>void openDetail(id,'overview')} onCreatedDraft={id=>{void refresh();void openDetail(id,'host')}}/></>}
 {page==='discover'&&!story&&<><NeighborhoodHome
  onAsk={()=>open(user&&!sampleVisitor?'help':'auth')} onSuggest={()=>suggest()} onPriorities={()=>go('priorities')}
  onHelp={focusQuickHelp}
  demoUrl={!user&&!practiceMode?availableDemoUrl:undefined} onHost={()=>open(user?'create':'auth')} onTutorial={()=>open('tutorial')}
  onOpen={openDetail} onImpact={()=>go('impact')} communityPoints={impact?.community_points} nextBadge={impact?.badges.find(b=>!b.earned)}
  next={nextCommitment}/>
 <QuickHelp key={user?.id||'guest'} account={user&&!sampleVisitor?user.id:undefined} location={location} onOpen={openDetail}
  onMap={()=>go('map')} onPreferences={()=>open(user&&!sampleVisitor?'preferences':'auth')}/>
 {user&&!sampleVisitor&&<ForYou key={user.id} profile={prefs} onPreferences={()=>open('preferences')} onOpen={id=>openDetail(id,'roles')}/>}<div className="rg-discovery-layout" id="lh-opportunities"><section><div data-tour-id="discover-search-filters" className="rg-searchbar"><Search size={19}/><input data-tour-id="discover-search" aria-label="Search opportunities" value={q} onChange={e=>setQ(e.target.value)} placeholder="Try gardening, teaching, or food drives…"/><button aria-label="Location and radius filters" onClick={()=>open('location')}><SlidersHorizontal size={17}/></button></div><div className="rg-category-tabs">{['',...categories].map((c,i)=><button key={c} className={category===c?'active':''} onClick={()=>setCategory(c)}>{i===0?<LayoutGrid size={14}/>:i===1?<Leaf size={14}/>:i===2?<BookOpen size={14}/>:i===3?<Package size={14}/>:<HeartHandshake size={14}/>} {c||'All opportunities'}</button>)}</div>
  <div className="lh-fit-filters" role="region" aria-label="Time and practical fit filters">
   <label className="lh-fit-time"><Clock3 size={13}/><select aria-label="Maximum shift duration" value={maxMinutes} onChange={e=>setMaxMinutes(e.target.value)}><option value="">Any duration</option><option value="45">≤ 45 min</option><option value="60">≤ 60 min</option><option value="120">≤ 2 hrs</option></select></label>
   <button type="button" className="rg-button" aria-pressed={commitment==='one_off'} onClick={()=>setCommitment(c=>c==='one_off'?'':'one_off')}>One-off</button>
   <button type="button" className="rg-button" aria-pressed={transitOnly} onClick={()=>setTransitOnly(v=>!v)}>Transit notes or remote</button>
   <button type="button" className="rg-button" aria-pressed={noCostOnly} onClick={()=>setNoCostOnly(v=>!v)}>No out-of-pocket cost</button>
   <button type="button" className="rg-button" aria-pressed={accessOnly} onClick={()=>setAccessOnly(v=>!v)}>Venue access listed</button>
   {(maxMinutes||commitment||transitOnly||noCostOnly||accessOnly)&&<button type="button" className="rg-text-button" onClick={()=>{setMaxMinutes('');setCommitment('');setTransitOnly(false);setNoCostOnly(false);setAccessOnly(false)}}>Clear fit filters</button>}
  </div>
  <div className="rg-results-heading"><div><h2>{location?'Good things near '+location:'Find your next good thing'}</h2><p aria-live="polite">{searchState==='ready'?<>{discover.length} published {discover.length===1?'opportunity':'opportunities'}{radius&&prefs.lat!==null?` within ${prefs.radius_km} km`:location?' in this area':' · choose a location to narrow your search'}</>:searchState==='loading'?'Finding opportunities…':'Search unavailable'}</p></div><select aria-label="Opportunity type" value={kind} onChange={e=>setKind(e.target.value)}><option value="">All opportunity types</option><option value="microtask">Skill Missions</option><option value="help">Quick help requests</option><option value="event">Dated events</option><option value="goal">Ongoing goals</option></select></div>{searchState==='error'?<Empty title="Couldn’t load opportunities" text="Check your connection and try again. Your filters are saved here." action={<Button onClick={()=>setSearchAttempt(n=>n+1)}>Retry search</Button>}/>:searchState==='loading'?<div className="lh-search-placeholder" aria-hidden="true"/>:discover.length>0?<div className="rg-opportunity-grid">{discover.map(o=>{const fitActive=Boolean(maxMinutes||commitment||transitOnly||noCostOnly||accessOnly);return <div className="lh-opportunity-tile" key={o.id}><OpportunityCard opportunity={o} featured={walkthrough&&o.id===sandbox?.visit_id} onClick={()=>openDetail(o.id,fitActive?'roles':'overview',fitActive&&o.best_fit_role_id?'role-'+o.best_fit_role_id:'')}/>
  {!o.demo&&<SaveOpportunityButton saved={Boolean(saved?.some(item=>item.id===o.id))} busy={busy||Boolean(user&&!sampleVisitor&&!saved)} compact onToggle={()=>toggleSaved(o)}/>}
 </div>})}</div>:<div className="rg-discover-empty"><span><Sprout size={29}/></span><div><h3>{user?'Be the first to get something good growing.':'Your next community connection starts here.'}</h3><p>{user?'No published opportunities match this search yet. Try a wider location, clear practical filters, or host something your neighborhood needs.':'No published opportunities match this search. Try a wider area or explore a private sample below.'}</p><Button onClick={()=>open(user&&!sampleVisitor?'create':'auth')}><Plus size={14}/>{user?'Host a community goal or event':'Join your community'}</Button></div></div>}
 {searchState==='ready'&&discover.length===0&&<><div className="rg-section-heading rg-sample-heading"><div><span className="rg-kicker">A LITTLE INSPIRATION</span><h2>Imagine what we could do together.</h2><p>Fictional examples. Use the sandbox to practice signup and hosting.</p></div><Tag>Sample collection</Tag></div><div className="rg-opportunity-grid">{sampleDetails(sampleCity).filter(x=>!category||x.category===category).map(x=>{const index=sampleDetails(sampleCity).findIndex(s=>s.title===x.title);const o={...x,id:'sample-'+index,revision:0,kind:x.starts_at?'event':'goal',host_name:'Sample community host',is_organizer:true,role_counts:{},supply_counts:{},roles_filled:0} as Opportunity;return <OpportunityCard key={o.id} opportunity={o} onClick={()=>{setSampleExample(o);open('sample-example')}}/>})}</div></>}
 </section><aside className="rg-discover-aside"><section className="rg-impact-peek"><span className="rg-kicker">EVERY LITTLE BIT COUNTS</span><div className="rg-impact-flower"><HandHeart size={29}/></div><h3>Your verified contributions</h3><p>Host-approved participation and time appear here. Open Impact to check your points and badge progress.</p><div className="rg-peek-stats"><span><strong><AnimatedNumber value={impact?.events||0} startFromZero durationMs={700}/></strong>Community efforts</span><span><strong><AnimatedNumber value={impact?.minutes||0} startFromZero durationMs={750} format={n=>hours(n)}/></strong>Hours volunteered</span><span><strong><AnimatedNumber value={impact?.community_points??0} startFromZero durationMs={900}/></strong>Community Points</span></div><Button onClick={()=>user?go('impact'):open('auth')}>See your impact <ArrowRight size={14}/></Button></section><section className="rg-badge-peek"><BadgeArt id="first-step" size={43}/><div><strong>First good step</strong><small>Earn this badge when a host confirms your first event or goal participation.</small><div className="rg-progress"><i style={{width:`${Math.min(100,(impact?.events||0)*100)}%`}}/></div><span>{Math.min(1,impact?.events||0)} / 1 attended</span></div></section><div className="rg-host-note"><Users size={24}/><h3>Want to organize something?</h3><p>Create an event or goal, add volunteer roles and supply requests, and review responses in the Host tab.</p><button onClick={()=>open(user&&!sampleVisitor?'create':'auth')}>Create an event or goal <ArrowUpRight size={14}/></button></div></aside></div></>}
 {page==='staff'&&<Suspense fallback={pendingView}>{user&&!sampleVisitor&&staffProject?<EventStaff key={user.id+':'+staffProject} id={staffProject} onBack={()=>go('mine')} onChanged={()=>void refresh().catch(e=>setError(e.message))}/>:<Empty title="Your event staff workspace" text="Accept an invitation in My community to help host an event." action={<Button onClick={()=>user?go('mine'):open('auth')}>{user?'My community':'Sign in'}</Button>}/>}</Suspense>}
 {page==='mine'&&<><HubTabs label="My work sections" tabs={[
  {id:'mine',label:'Hosting & joined',active:true,onClick:()=>go('mine')},
  {id:'hours',label:'My hours',active:false,onClick:()=>user&&!sampleVisitor?go('hours'):open('auth')},
  {id:'schedule',label:'My schedule',active:false,onClick:()=>user&&!sampleVisitor?go('schedule'):open('auth')},
 ]}/>{user&&!sampleVisitor&&<OrganizerHub version={mine.reduce((n,p)=>n+p.revision+1,0)} onOpen={(pid,tab,target)=>void openDetail(pid,tab,target)} onChanged={()=>void refresh().catch(()=>{})}/>}{user&&<MyApplications version={mine.reduce((n,p)=>n+p.revision+1,0)+messages.length} onOpen={(pid,tab,target)=>void openDetail(pid,tab,target)} onInbox={openUpdates}/>}{user&&!sampleVisitor&&<StaffAssignments key={user.id} onOpen={openStaffProject} onChanged={()=>void refresh().catch(e=>setError(e.message))} version={messages.length}/>}<PageHeading kicker="YOUR COMMITMENTS. YOUR COMMUNITY." title="Good things you’re part of." text="Requests, community goals, and events you’re hosting or helping with." action={<div className="lh-actions"><Button onClick={()=>open('join-help')}>Join with a code</Button><Button primary onClick={()=>open('create')}><Plus size={15}/>Create a goal or event</Button></div>}/>{mine.length?<div className="rg-my-list">{mine.map(p=><button className="rg-my-card" key={p.id} onClick={()=>openDetail(p.id)}><span className="rg-my-icon">{(p as any).category==='Environment'?<Sprout size={26}/>:<HeartHandshake size={26}/>}</span><div><div className="rg-tags"><Tag>{p.help_request?'Help request':p.starts_at?'Community event':'Community goal'}</Tag>{p.demo&&<Tag>Private sample</Tag>}<Tag>{p.is_organizer?'Hosting':'Participating'}</Tag></div><h3>{p.title}</h3><p>{p.goal}</p><small>{(p as any).location?.city||'Add a location'} · {p.members.length} {p.members.length===1?'person':'people'} · {p.tasks.length} coordination tasks</small></div><ArrowUpRight size={20}/></button>)}</div>:<Empty title="Your first good thing is waiting" text="Join an opportunity or create a goal that matters to you." action={<Button onClick={()=>go('discover')}>Discover opportunities <ArrowRight size={15}/></Button>}/>}</>}
 {page==='badges'&&<><PageHeading kicker="Collection" title="Badges" text="Select a badge to see its reveal and what earns it."/>
 <div className="rg-badge-grid">{ALL_BADGE_CATALOG.map(entry=>{
   const record=impact?.badges.find(item=>item.id===entry.id);
   const badge=record??entry;
   const earned=Boolean(record?.earned);
   return <button type="button" key={badge.id} className="rg-badge-card lh-catalog-card" data-earned={earned} onClick={()=>playBadgeUnlock({badge,contribution:'verified community impact',mode:earned?'replay':'locked'})}>
   <span className="lh-catalog-art"><BadgeArt id={badge.id} size={94}/>{!earned&&<LockKeyhole className="lh-badge-lock" size={24} aria-hidden="true"/>}</span>
     <strong>{badge.title}</strong><small>{earned?'Earned':'Locked'} · {getTierConfig(getBadgeVisualProfile(badge.id).tier).rarityLabel}</small><span>{badge.description}</span>
   </button>;
 })}</div></>}
 {page==='impact'&&<><HubTabs label="Impact sections" tabs={[
  {id:'impact',label:'My impact',active:true,onClick:()=>go('impact')},
  {id:'leaders',label:'Leaderboards',active:false,onClick:()=>go('leaders')},
 ]}/><div className="lh-hours-entry"><div><strong>Your contribution, backed by a record.</strong><p>Review verified hours, submit time to your host, or print your Service Passport.</p></div><Button data-tour-id="impact-passport" onClick={()=>go('hours')}><ShieldCheck size={16}/>My hours & Service Passport</Button></div>{!!impact?.awards?.length&&<div className="lh-awards">{impact.awards.map(a=><Button key={a.id} className="lh-award-beckon" onClick={()=>openBadge(a.id)}><BadgeArt id={a.id} size={30}/>Badge earned · Reveal <ArrowRight size={14}/></Button>)}</div>}<PageHeading kicker="LOOK AT WHAT YOUR KINDNESS CAN DO" title="Your verified impact" text="Your contribution story, counted when a host confirms the good you’ve done."/><PointsBalance impact={impact}/><div className="rg-impact-stats">{[{raw:impact?.events||0,label:'Community efforts attended',icon:CalendarDays},{raw:impact?.minutes||0,fmt:(n:number)=>hours(n),label:'Verified volunteer hours',icon:Clock3},{raw:impact?.points||0,label:'Supply credits',icon:Package}].map((x,idx)=><div key={x.label} className="lh-stagger-item" style={{'--lh-stagger':idx} as React.CSSProperties}><x.icon size={23}/><strong><AnimatedNumber value={x.raw} startFromZero durationMs={850} format={x.fmt}/></strong><span>{x.label}</span><small>Host-confirmed contributions</small></div>)}</div><div className="rg-section-heading"><div><h2>Your badges and progress</h2><p>Select Replay reveal on an earned badge to watch its animation. Progress updates after contributions are verified.</p></div><Tag>{impact?.badges.filter(b=>b.earned).length||0} badges earned</Tag></div><div className="rg-badge-grid">{impact?.badges.map((b,idx)=>{const profile=getBadgeVisualProfile(b.id);const tierCfg=getTierConfig(profile.tier);return <div className={`rg-badge-card lh-stagger-item ${b.earned?'earned':b.percent>=50?'lh-badge-near':''}`} key={b.id} style={{'--lh-stagger':idx} as React.CSSProperties}><span className={'lh-impact-art '+(b.earned?'earned':'')}><BadgeArt id={b.id} size={78}/></span><div className="lh-badge-card-tags"><span className={`lh-tier-tag lh-tier-tag--${profile.tier}`}>{tierCfg.rarityLabel}</span><Tag>{b.earned?'Earned':'In progress'}</Tag></div><h3>{b.title}</h3><p>{b.description}</p><div className="rg-progress"><i style={{width:b.percent+'%'}}/></div><small>{Math.min(b.target,b.current)} / {b.target} <span>{b.percent}%</span></small>{b.earned&&<button type="button" className="rg-button lh-badge-replay-btn" onClick={()=>playBadgeUnlock({badge:b,contribution:'verified community impact',mode:'replay'})}><RotateCcw size={13}/> Replay reveal</button>}</div>;})}</div><section className="rg-panel rg-history"><h2>Verified contribution history</h2>{impact?.history.length?impact.history.map((h,idx)=><div key={h.id} className="lh-stagger-item" style={{'--lh-stagger':Math.min(idx,10)} as React.CSSProperties}><CheckCircle2 size={19}/><span><strong>{h.title}</strong><small>{new Date(h.at).toLocaleDateString()}</small></span><Tag>{h.minutes?hours(h.minutes)+' volunteered':h.organized?'Organized a community idea':h.points+' supply credits'}</Tag></div>):<p>Your verified contributions will appear here. Join a role, show up, and have your host confirm your time.</p>}</section><div className="rg-info"><ShieldCheck size={16}/>Sample activity and unfulfilled pledges never earn points. Hosts cannot award themselves credit.</div></>}
 {page==='leaders'&&<><HubTabs label="Impact sections" tabs={[
  {id:'impact',label:'My impact',active:false,onClick:()=>go('impact')},
  {id:'leaders',label:'Leaderboards',active:true,onClick:()=>go('leaders')},
 ]}/><PageHeading kicker="A COMMUNITY OF PEOPLE WHO SHOW UP" title="Community leaderboards" text="Celebrate verified contributions, close to home and around the world."/><div className="rg-leader-intro"><Trophy size={42}/><div><h2>Doing good is a team effort.</h2><p>Ranked by Community Points from verified volunteering.</p></div><div className="rg-segment"><button className={leadersLocal?'active':''} onClick={()=>setLeadersLocal(true)}><MapPin size={14}/>Local</button><button className={!leadersLocal?'active':''} onClick={()=>setLeadersLocal(false)}><Globe2 size={14}/>Global</button></div></div>{leadersLocal&&!location?<div className="rg-info"><MapPin size={16}/>Choose a city, state, or country to see your local leaderboard.<button onClick={()=>open('location')}>Choose location</button></div>:<section className="rg-panel"><div className="rg-section-heading"><h2>{leadersLocal?'Community champions in '+location:'Community champions, everywhere'}</h2><Tag>Verified contributions</Tag></div>{rankings.length?<div className="rg-leader-table"><div className="rg-leader-table-head"><span>COMMUNITY MEMBER</span><span>EFFORTS</span><span>HOURS</span><span>SUPPLIES</span><span>COMMUNITY POINTS</span></div>{rankings.map((r,idx)=><div className={`rg-leader-row lh-stagger-item ${r.user_id===user?.id?'you':''} ${r.rank<=3?'lh-rank-'+r.rank:''}`} key={r.user_id} style={{'--lh-stagger':Math.min(idx,12)} as React.CSSProperties}><div><span className="rg-rank">{r.rank<=3?<Medal size={21}/>:r.rank}</span><span className="rg-avatar">{initials(r.name)}</span><span>{(r.public_profile||r.user_id===user?.id)?<button className="rg-text-button" onClick={()=>openProfile(r.user_id)}>{r.name}{r.user_id===user?.id?' · You':''}</button>:<strong>{r.name}</strong>}<small>{r.locality||'Global community'}</small></span></div><span>{r.events}</span><span>{hours(r.minutes)}</span><span>{r.points}</span><strong className="lh-ranking-points"><PointCoin size={17}/><AnimatedNumber value={r.community_points} startFromZero durationMs={750}/></strong></div>)}</div>:<Empty title="The first chapter is still being written" text="Verified volunteer work will bring this leaderboard to life."/>}</section>}<div className="rg-info"><PointCoin size={22}/><PointsRules/></div></>}
 {page==='settings'&&user&&(
   settings?<SettingsPage key={'settings:'+user.id} settings={settings} appearance={appearance} busy={busy} onProfile={()=>open('preferences')}
      onGuide={()=>open('tutorial')}
      onOpenBadgeLab={isDevPreviewAllowed()?()=>open('badge-lab'):undefined}
      onVerified={()=>{setSettingsRequest(value=>value+1);notify('Email address verified.');}} onSave={draft=>void work(async()=>{
    const value=await api<SettingsResponse>('/settings',draft);
    if(principal.current!==user.id)return;
    setAccountSettings({userId:user.id,value});notify('Settings saved.');await refresh();
   })}/>:settingsError?<div className="rg-error" role="alert">{settingsError}<Button onClick={()=>setSettingsRequest(value=>value+1)}>Try again</Button></div>:<p role="status">Opening settings…</p>
 )}
 {page==='settings'&&user&&<OrganizationSkillReviews key={'skill-reviews:'+user.id}/>}
 {page==='settings'&&user&&!sampleVisitor&&<VolunteerQualifications key={'vqual:'+user.id}/>}
 {page==='inbox'&&<><PageHeading kicker="KEEP THE GOOD WORK CONNECTED" title="A little note from your community." text="Invitations, host updates, attendance confirmations, and upcoming event reminders." action={<Tag>{unread} unread</Tag>}/><div className="lh-inbox-switch"><button className="rg-button" aria-pressed={inboxTab==='updates'} onClick={()=>setInboxTab('updates')}>Updates</button>
  <button className="rg-button" aria-pressed={inboxTab==='messages'} onClick={()=>setInboxTab('messages')}>Messages {social.threads.reduce((n,t)=>n+t.unread,0)||''}</button></div>
 {inboxTab==='messages'?<Conversations social={social} active={activeThread} setActive={setActiveThread} onProfile={openProfile} onChanged={()=>void refreshSocial().catch(()=>{})} onNotice={notify}/>:<>
 {!!impact?.awards?.length&&<section className="rg-panel lh-awards"><h2>Badge earned</h2>{impact.awards.map(a=><Button key={a.id} className="lh-award-beckon" onClick={()=>openBadge(a.id)}><BadgeArt id={a.id} size={31}/>{impact.badges.find(b=>b.id===a.id)?.title} <ArrowRight size={14}/></Button>)}</section>}
 <SocialUpdates social={social} onChanged={()=>void refreshSocial().catch(()=>{})} onProfile={openProfile} onOpportunity={openDetail} onMessage={openThread} onNotice={notify}/>
 {user&&!sampleVisitor&&<StaffAssignments key={user.id} onOpen={openStaffProject} onChanged={()=>void refresh().catch(e=>setError(e.message))} version={messages.length}/>}<CrewInvitations onOpen={id=>void openDetail(id,'crew')}/><RoleInvitations guidance={!guide.seen('invitation')&&<ContextGuide title="Your first invitation" icon={Mail} onDismiss={()=>guide.dismiss('invitation')}><p>Check the role, location and timing, then accept or decline. Once confirmed, look here for host announcements and event reminders.</p></ContextGuide>} onChanged={(message,accepted)=>{notify(message,accepted?'milestone':'info');refresh().catch(error=>setError(error.message))}}/><div className="rg-inbox-layout"><section className="rg-inbox-list">{messages.length?messages.map(m=><button className={`${selectedMessage?.id===m.id?'selected':''} ${!m.read_at?'unread':''}`} key={m.id} onClick={()=>work(async()=>{setSelectedMessage(m);await api(`/inbox/${m.id}/read`,{});setMessages(xs=>xs.map(x=>x.id===m.id?{...x,read_at:new Date().toISOString()}:x))})}><span className="rg-message-dot"/><div><small>{m.project_title}</small><strong>{m.subject}</strong><p>{m.body}</p><time>{new Date(m.created_at).toLocaleDateString()}</time></div><ChevronRight size={15}/></button>):<Empty title="Your inbox is taking a breath" text="Join a community event or goal. Your host’s updates will arrive here."/>}</section><section className="rg-panel rg-message-detail">{selectedMessage?<><Tag>{selectedMessage.subject==='You’re invited to a volunteer crew'?'Crew invitation':selectedMessage.kind==='reminder'?'Event reminder':'Host update'}</Tag><h2>{selectedMessage.subject}</h2><div className="rg-message-from"><span className="rg-avatar">{initials(selectedMessage.sender_name)}</span><span><strong>{selectedMessage.sender_name}</strong><small>{selectedMessage.project_title} · {new Date(selectedMessage.created_at).toLocaleString()}</small></span></div><p>{selectedMessage.body}</p><Button onClick={()=>{
 if(selectedMessage.subject==='You’re invited to help host an event'||selectedMessage.subject==='Your event staff access ended'){go('mine');}
 else if(selectedMessage.equipment_id){go('equipment');setEquipmentToOpen(selectedMessage.equipment_id);}
 else void openDetail(selectedMessage.project_id,selectedMessage.subject==='You’re invited to a volunteer crew'?'crew':selectedMessage.subject==='Your host reviewed the community outcome'?'mission':'overview');
}}>
 {selectedMessage.equipment_id?'Open equipment loan':'View community'} {selectedMessage.project_kind}<ArrowUpRight size={14}/></Button></>:<Empty title="All the details, in one place" text="Select an announcement to read it." icon={<Mail size={30}/>}/>}</section></div></>}</>}
 </>}
 </div>
 <footer className="rg-footer">{user&&<button className="lh-header-help" onClick={()=>open('tutorial')}>Tutorials & Tours</button>}{isDemoPage()&&!user&&<a href="/" className="rg-text-button">Return to LocalHands</a>}<span><Sprout size={14}/>Turn community goals into coordinated action.</span><button className="rg-text-button" onClick={()=>{contentRef.current?.focus();window.scrollTo({top:0})}}>Back to top ↑</button></footer></main></div>
 {sandboxDialog}
 {modal&&modal!=='sandbox-tools'&&modal!=='tutorial'&&<Dialog touring={tutorialActive} key={modal} title={modal==='welcome'?'Welcome to LocalHands':modal==='reset-sandbox'?'Reset your sandbox?':modal==='demos'?'Explore LocalHands demos':modal==='sample-example'?'Example opportunity':modal==='badge-lab'?'Badge Animation Studio':modal==='onboarding'?'Welcome to your community.':modal==='auth'?'Sign in or create an account':modal==='location'?'Choose an area to search':modal==='create'?'Create a community event or goal':modal==='edit'?'Edit event or goal details':modal==='preferences'?'Edit profile and discovery preferences':modal==='help'?'Ask for a hand':modal==='suggest'?'Suggest a community need':modal==='report'?'Report listing':modal==='join-help'?'Join with a code':modal==='sandbox-start'?'Open a LocalHands sandbox':'Offer supplies'} onClose={modal==='auth'?dismissAccount:()=>setModal(null)} wide={modal==='create'||modal==='edit'||modal==='badge-lab'} hosting={modal==='create'}>{error&&<div className="rg-error" role="alert">{error}</div>}
 {modal==='welcome'&&<section><p>What would you like to do first? You can change direction or take a tour whenever you like.</p><div className="lh-actions"><Button primary onClick={()=>{setModal(null);go('discover')}}>Find volunteer opportunities</Button><Button onClick={()=>open('create')}>Host a community project</Button><Button onClick={()=>{setModal(null);setInitialTour('core');setTutorialActive(true)}}>Take a 10-minute guided tour</Button><Button onClick={()=>{setModal(null);go('discover')}}>Explore on my own</Button></div></section>}
 {modal==='reset-sandbox'&&sandbox&&<section><p>This replaces only your fictional practice neighborhood. Other visitors and real accounts are unaffected.</p><div className="lh-actions"><Button primary disabled={busy} onClick={()=>void resetSandbox()}>Reset my sandbox</Button><Button onClick={()=>setModal(null)}>Keep exploring</Button></div></section>}
 {modal==='demos'&&<DemoOptions demoUrl={availableDemoUrl} practice={practiceMode}
  onSandbox={()=>open(sandbox?'sandbox-tools':'sandbox-start')} onStory={()=>openWalkthrough(true)} onTutorial={()=>open('tutorial')}/>}
 {modal==='sample-example'&&sampleExample&&<section className="lh-sample-example">
  <h3>{sampleExample.title}</h3><p>{sampleExample.goal}</p>
  <p>Example only. Try the signup and hosting tools with fictional records in the sandbox.</p>
  <ul>{sampleExample.roles.map(role=><li key={role.id}>{role.title} · {role.minutes} minutes</li>)}</ul>
  <Button primary onClick={()=>open('demos')}>Explore demo options <ArrowRight size={14}/></Button>
 </section>}
 {modal==='badge-lab'&&isDevPreviewAllowed()&&<Suspense fallback={pendingView}><BadgePreviewLab onClose={()=>setModal(null)}/></Suspense>}
 {modal==='auth'&&!isDemoPage()&&<AccountForm key={authLink?.tokenHash||authMode} initialMode={authMode} authLink={authLink} demoUrl={availableDemoUrl}
  onSignedIn={async (u,kind)=>{
   if(user?.id!==u.id){
    if(detail?.visibility==='public'){void api<Opportunity>(`/projects/${detail.id}/community`).then(setDetail).catch(()=>setDetail(null))}
    else setDetail(null);
    setMine([]);setMessages([]);setImpact(null);setRankings([]);setSelectedMessage(null);setSocial(emptySocial);setActiveThread(null);
   }
   setUser(u);setAuthLink(null);setLanding(false);
   const next=postAuthNext.current;postAuthNext.current=null;
   clearAccountEntry();
   if(next==='host'){go('mine');setModal('create');notify('Welcome, '+u.name.split(' ')[0]+'. Let’s set up your community project.');}
   else if(kind==='signup'){setModal('welcome');notify('Welcome, '+u.name.split(' ')[0]+'. Your account is ready.');}
   else{setModal(null);notify('Welcome back, '+u.name.split(' ')[0]+'.');}
  }}
  onPasswordReset={async()=>{if(user)try{await api<User>('/me')}catch(e){if(e instanceof ApiError&&e.status===401){setUser(null);setPrefs(emptyPreferences);setMine([]);setMessages([]);setImpact(null);setRankings([]);setSocial(emptySocial);setActiveThread(null);go('discover')}}}}
  onDemos={()=>{dismissAccount();open('demos')}}/>}
 {modal==='onboarding'&&user&&<OnboardingWizard user={user} initial={prefs} localities={localities} onSaved={(p,close)=>{setPrefs(p);setLocation(p.discovery_locality||p.city||p.region||p.country);setRadius(p.use_radius);if(close){setModal(null);notify(p.onboarding_completed?'You’re in. Let’s find your first good thing.':'Your progress is saved. You can finish setup any time.')}}}/>}
 {modal==='location'&&!user&&<form onSubmit={e=>{
  e.preventDefault();
  const area=String(new FormData(e.currentTarget).get('area')||'').trim();
  setLocation(area);setRadius(false);setModal(null);
 }}>
  <p className="rg-body-copy">Search by city, state, or country to see public opportunities in that area.</p>
  <label className="rg-field">City, state, or country<input name="area" list="rg-guest-localities" defaultValue={location} maxLength={200} placeholder="e.g. Claremont, California"/></label>
  <datalist id="rg-guest-localities">{localities.map(place=><option key={place.city} value={place.city}>{place.region}, {place.country}</option>)}</datalist>
  <div className="rg-dialog-actions"><Button onClick={()=>{setLocation('');setRadius(false);setModal(null)}}>Show all areas</Button><Button primary type="submit">Apply location <ArrowRight size={14}/></Button></div>
 </form>}
 {(modal==='preferences'||(modal==='location'&&user))&&<ProfileEditor prefs={prefs} localities={localities} full={modal==='preferences'} location={location} radius={radius} busy={busy} onLogout={()=>work(async()=>{await api('/auth/logout',{});window.location.reload()})} onSave={(data,filter,rad)=>work(async()=>{if(user){const saved=await api<Preferences>('/profile',data);setPrefs(saved)}else setPrefs(data);setLocation(filter);setRadius(rad);setModal(null);notify('Your community preferences are saved.');if(user)await refresh()})}/>}
 {(modal==='create'||modal==='edit')&&<GoalEditor tutorialStep={tutorialActive?tourEditorStep:undefined} key={modal+(detail?.id||'')} opportunity={modal==='edit'?detail:undefined} priority={modal==='create'?organizing:null} sandboxTemplate={modal==='create'?sandboxTemplate:null} localities={localities} prefs={prefs} busy={busy} guidance={modal==='create'&&!guide.seen('host-form')?<HostFormGuide onDismiss={()=>guide.dismiss('host-form')}/>:null} onSave={data=>work(async()=>{let id:string;if(modal==='edit'&&detail){await communityAction(detail,'edit',data);id=detail.id}else{id=(await api<Project>('/community',organizing?{...data,priority_id:organizing.id,priority_revision:organizing.revision}:data)).id}const saved=await api<Opportunity>(`/projects/${id}/community`);setPriority(null);setOrganizing(null);setMember(null);setDetail(saved);setDetailTab(modal==='create'?'host':'overview');setPage('mine');setModal(null);if(modal==='create'){guide.dismiss('host-form');const type=opportunityKind(saved).toLowerCase();notify(saved.visibility==='public'?`Your ${type} is live.`:`Your ${type} is ready to manage.`,'milestone')}else{notify('Community details saved.')}await refresh().catch(e=>setError(e.message));})}/>}
 {modal==='sandbox-start'&&<SandboxStart onClose={()=>setModal(null)} onStart={()=>{setModal(null);void api<User>('/me').then(setUser).catch(()=>setError('Please allow cookies for this site and try again.'))}}/>}
 {modal==='help'&&<HelpForm prefs={prefs} busy={busy} onSave={data=>void work(async()=>{
   const p=await api<Project>('/community',data);const saved=await api<Opportunity>(`/projects/${p.id}/community`);
   go('mine');setDetail(saved);setDetailTab('overview');setModal(null);notify('Your help request was posted.','milestone');await refresh();
 })}/>}
 {modal==='suggest'&&<PriorityForm prefs={prefs} draft={suggestion} busy={busy} onSave={data=>void work(async()=>{
   const item=await api<Priority>('/priorities',data);go('priorities');setPriority(item);setModal(null);notify('Your community priority is live.','milestone');
 })}/>}
 {modal==='report'&&detail&&<ReportForm kind="listing" target={detail.id} onDone={()=>{setModal(null);notify('Report submitted.')}}/>}
 {modal==='join-help'&&<form onSubmit={e=>{e.preventDefault();const code=String(new FormData(e.currentTarget).get('code')||'').trim();
  void work(async()=>{const project=await api<Project>('/join',{code});const saved=await api<Opportunity>(`/projects/${project.id}/community`);
   setModal(null);setDetail(saved);setDetailTab('overview');notify('You can now view the opportunity.');await refresh();});}}>
  <label className="rg-field">Join code<input name="code" required maxLength={64}/></label><Button type="submit" primary disabled={busy}>Join <ArrowRight size={15}/></Button></form>}
 {modal==='pledge'&&activePledgeSupply&&detail&&<form onSubmit={e=>{e.preventDefault();const form=new FormData(e.currentTarget),quantity=Number(form.get('quantity'));work(async()=>{await action('pledge',{supply_id:activePledgeSupply.id,quantity,item_offer:pledgeOffer(form,activePledgeSupply.acceptance)},form.get('variant')&&form.get('variant')!=='requested'?'Your alternative is awaiting review.':'Your pledge is saved. Thank you for helping!');setModal(null)})}}><div className="rg-pledge-heading"><Package size={26}/><div><h3>{activePledgeSupply.title}</h3><p>{activePledgeSupply.description}</p></div></div><label className="rg-field">How many {activePledgeSupply.unit} can you {activePledgeSupply.kind==='lend'?'lend':'donate'}?<input name="quantity" type="number" min={1} max={activePledgeSupply.acceptance?activePledgeSupply.quantity:activePledgeSupply.quantity-(detail.supply_counts[activePledgeSupply.id]||0)} defaultValue={1} required/></label><ItemOfferFields key={activePledgeSupply.id+String(activePledgeSupply.acceptance?.version)} supply={activePledgeSupply}/><div className="rg-info"><ShieldCheck size={16}/>Confirming shares your name with the host and adds you to participant updates. Supply credits follow host-confirmed receipt. For borrowed items, agree on pickup and return with the host.</div><div className="rg-dialog-actions"><Button primary type="submit" disabled={busy}>Confirm my pledge <Check size={15}/></Button></div></form>}
 </Dialog>}
 {busy&&!pendingRole&&<div className="rg-working" role="status"><Loader2 size={15} className="spin"/>Saving your changes…</div>}
 {pointsGain&&<button type="button" key={pointsGain.key} className="lh-points-celebration" onClick={()=>{setPointsGain(null);go('impact')}} aria-live="polite">
  <PointCoin size={30} spinning/>
  <span><strong>+{pointsGain.amount.toLocaleString()} Community Points</strong><small><AnimatedNumber from={pointsGain.from} value={pointsGain.to} durationMs={1050}/> total · View impact</small></span>
 </button>}
 <div role="status" aria-atomic="true">{toast&&<div key={toast.key} className={`rg-toast lh-notice-${toast.tone}`}>
  <span className="lh-notice-icon" aria-hidden="true">{toast.tone==='milestone'?<Check size={19}/>:toast.tone==='error'?<CircleAlert size={16}/>:<Info size={16}/>}</span>
  <span>{toast.message}</span>
 </div>}</div>
 </div>}{tutorialDialog}</>;
}

function HubTabs({label,tabs}:{label:string;tabs:{id:string;label:string;active:boolean;onClick:()=>void}[]}){return <div className="lh-hub-tabs" role="navigation" aria-label={label}>{tabs.map(t=><button data-tour-id={t.id==='schedule'?'my-work-schedule':t.id==='hours'?'my-work-hours':'subnav-'+t.id} key={t.id} type="button" className="rg-button" aria-pressed={t.active} onClick={t.onClick}>{t.label}</button>)}</div>}
function PageHeading({kicker,title,text,action}:{kicker:string;title:string;text:string;action?:React.ReactNode}){return <div className="rg-page-heading"><div><span className="rg-kicker">{kicker}</span><h1>{title}</h1><p>{text}</p></div>{action}</div>}
function Empty({title,text,action,icon}:{title:string;text:string;action?:React.ReactNode;icon?:React.ReactNode}){return <div className="rg-empty"><span>{icon||<Sprout size={29}/>}</span><h3>{title}</h3><p>{text}</p>{action}</div>}
function OpportunityCard({opportunity:o,onClick,featured=false}:{opportunity:Opportunity;onClick:()=>void;featured?:boolean}){const places=o.roles.reduce((n,r)=>n+r.slots,0)-o.roles_filled;
 const verified=o.supplies.find(s=>(o.supply_progress?.[s.id]?.received||0)>0);
 return <button data-tour-id={featured?'demo-pantry':'opportunity-card'} className="rg-opportunity-card" onClick={onClick}><div className="rg-card-image"><Art category={o.category}/><span className="rg-card-category">{o.category}</span>{o.demo&&<span className="rg-sample-ribbon">SAMPLE</span>}</div><div className="rg-card-body"><div className="rg-card-date"><CalendarDays size={13}/>{dateLabel(o)}</div><h3>{o.title}</h3><p>{o.goal}</p>{o.pantry_campaign&&<span className="rg-tag">Pantry campaign</span>}{!!o.fit_reasons?.length&&<div className="lh-fit-chips">{o.fit_reasons.map(r=><span key={r} className="lh-fit-chip">{r}</span>)}</div>}{!o.fit_reasons?.length&&!!o.unknown_details?.length&&<div className="lh-fit-unknown"><Info size={12}/>The host has not provided travel or accessibility details. Ask before requesting this role.</div>}<div className="rg-card-locality"><MapPin size={12}/>{o.microtask?.work_mode==='remote'?'Remote':localityLabel(o.location)||(o.demo?'Your community':'Location shared by host')}{o.distance_km!==undefined&&` · ${o.distance_km} km away`}</div>{verified&&<div className="rg-card-locality"><CheckCircle2 size={13}/>{o.supply_progress?.[verified.id].received} {verified.unit} received · {verified.title}</div>}<div className="rg-card-bottom"><span><Users size={13}/>{o.kind==='help'?o.roles[0]?.minutes+' minutes · '+places+(places===1?' helper needed':' helpers needed'):places+' volunteer places'}</span><span>{o.supplies.length>0?<><Package size={13}/>{o.supplies.length} requests</>:<>{opportunityKind(o)}</>}</span><ArrowUpRight size={15}/></div></div></button>}
function Dialog({title,children,onClose,wide=false,hosting=false,touring=false}:{title:string;children:React.ReactNode;onClose:()=>void;wide?:boolean;hosting?:boolean;touring?:boolean}){const ref=useRef<HTMLDivElement>(null);useEffect(()=>{const previous=document.activeElement as HTMLElement;const overflow=document.body.style.overflow;document.body.style.overflow='hidden';const key=(e:KeyboardEvent)=>{if(e.key==='Escape')onClose();if(e.key==='Tab'&&!touring){const nodes=Array.from(ref.current?.querySelectorAll<HTMLElement>('a[href],button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select:not(:disabled),summary,[tabindex="0"]')||[]).filter(node=>node.getClientRects().length>0);if(!nodes?.length)return;const first=nodes[0],last=nodes[nodes.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}};document.addEventListener('keydown',key);ref.current?.querySelector<HTMLElement>('input,button')?.focus();return()=>{document.removeEventListener('keydown',key);document.body.style.overflow=overflow;previous?.focus({preventScroll:true})}},[]);return <div className="rg-dialog-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><div className={`rg-dialog ${wide?'wide':''} ${hosting?'lh-host-dialog':''}`} role="dialog" aria-modal={!touring} aria-label={title} ref={ref}><header>{hosting&&<span className="lh-host-dialog-icon"><Plus size={23}/></span>}<span><h2>{title}</h2></span><button className="rg-icon-button" aria-label="Close dialog" onClick={onClose}><X size={20}/></button></header><div className="rg-dialog-body">{children}</div></div></div>}
function ProfileEditor({prefs,localities,full,location,radius,busy,onSave,onLogout}:{prefs:Preferences;localities:Place[];full:boolean;location:string;radius:boolean;busy:boolean;onSave:(p:Preferences,location:string,radius:boolean)=>void;onLogout:()=>void}){const [value,setValue]=useState({...prefs}),[filter,setFilter]=useState(location),[rad,setRad]=useState(radius),[gpsError,setGpsError]=useState('');function selectCity(city:string){const match=localities.find(l=>l.city===city);setFilter(city);if(match)setValue(v=>({...v,...match}));else setValue(v=>({...v,lat:null,lng:null}))}return <form onSubmit={e=>{e.preventDefault();onSave({...value,discovery_locality:filter,use_radius:rad&&value.lat!==null&&value.lng!==null},filter,rad&&value.lat!==null&&value.lng!==null)}}><p className="rg-body-copy">Choose a city, state, or country to discover good nearby. Your home address is optional and is never shown to hosts or on leaderboards.</p><label className="rg-field">Explore a city, state, or country<input list="rg-localities" value={filter} onChange={e=>selectCity(e.target.value)} placeholder="e.g. Claremont, California"/></label><datalist id="rg-localities">{localities.map(l=><option key={l.city} value={l.city}>{l.region}, {l.country}</option>)}</datalist><div className="rg-form-grid"><label className="rg-field">Profile city<input value={value.city} onChange={e=>setValue(v=>({...v,city:e.target.value,lat:null,lng:null}))}/></label><label className="rg-field">State / region<input value={value.region} onChange={e=>setValue(v=>({...v,region:e.target.value}))}/></label><label className="rg-field">Country<input value={value.country} onChange={e=>setValue(v=>({...v,country:e.target.value}))}/></label><label className="rg-field">Search radius<select value={value.radius_km} onChange={e=>setValue(v=>({...v,radius_km:Number(e.target.value)}))}>{[5,10,25,50,100,250].map(n=><option value={n} key={n}>{n} km</option>)}</select></label></div><label className="rg-checkbox"><input type="checkbox" checked={rad} onChange={e=>setRad(e.target.checked)}/>Use radius filtering around my search center</label><div className="rg-info"><MapPin size={16}/>{value.lat!==null?`Search center: ${value.lat.toFixed(3)}, ${value.lng?.toFixed(3)}. City selections use an approximate city center.`:'Choose a supported city, use your device location, or set coordinates below for exact radius filtering. Free-text search still works without coordinates.'}</div><button type="button" className="rg-text-button" onClick={()=>{setGpsError('');if(!navigator.geolocation){setGpsError('Device location is not supported here.');return}navigator.geolocation.getCurrentPosition(p=>{setValue(v=>({...v,lat:p.coords.latitude,lng:p.coords.longitude}));setRad(true)},()=>setGpsError('Location permission was unavailable. You can use a city or coordinates instead.'))}}><Navigation size={14}/>Use my device location</button>{gpsError&&<p className="rg-hint">{gpsError}</p>}<details className="rg-advanced"><summary>Optional address & precise search center</summary><label className="rg-field">Home address (private, optional)<input autoComplete="street-address" value={value.address} onChange={e=>setValue(v=>({...v,address:e.target.value}))} maxLength={240} placeholder="You can leave this blank"/></label><div className="rg-form-grid"><label className="rg-field">Latitude<input type="number" min={-90} max={90} step="any" value={value.lat??''} onChange={e=>setValue(v=>({...v,lat:e.target.value===''?null:Number(e.target.value)}))}/></label><label className="rg-field">Longitude<input type="number" min={-180} max={180} step="any" value={value.lng??''} onChange={e=>setValue(v=>({...v,lng:e.target.value===''?null:Number(e.target.value)}))}/></label></div><p className="rg-hint">Typing a street address does not set a radius search center. Select a supported city or use your device location to enable radius search.</p></details>{full&&<><h3 className="rg-form-section-title">What can you help with?</h3><div className="rg-skill-choices">{skills.map(s=><button key={s} type="button" aria-pressed={value.skills.includes(s)} className={value.skills.includes(s)?'selected':''} onClick={()=>setValue(v=>({...v,skills:v.skills.includes(s)?v.skills.filter(x=>x!==s):[...v.skills,s]}))}>{value.skills.includes(s)?<Check size={14}/>:<Plus size={14}/>} {s}</button>)}</div><MatchingPreferences value={value} onChange={patch=>setValue(current=>({...current,...patch}))} disabled={busy}/><label className="rg-checkbox"><input type="checkbox" checked={value.leaderboard_opt_in} onChange={e=>setValue(v=>({...v,leaderboard_opt_in:e.target.checked}))}/>Show my name and general area on leaderboards</label>
  <label className="rg-checkbox"><input type="checkbox" checked={value.public_profile} onChange={e=>setValue(v=>({...v,public_profile:e.target.checked}))}/>Share my badges and opted-in ranks on a public profile</label>
  <label className="rg-checkbox"><input type="checkbox" checked={value.show_profile_locality} disabled={!value.public_profile} onChange={e=>setValue(v=>({...v,show_profile_locality:e.target.checked}))}/>Show my city and local rank on my public profile</label>
  <label className="rg-checkbox"><input type="checkbox" checked={value.event_discoverable} onChange={e=>setValue(v=>({...v,event_discoverable:e.target.checked}))}/>Let confirmed volunteers from my events find my profile</label></>}<div className="rg-dialog-actions"><Button primary type="submit" disabled={busy}>Save preferences <Check size={15}/></Button></div></form>}

function GoalEditor({opportunity:o,priority,sandboxTemplate,localities,prefs,busy,guidance,onSave,tutorialStep}:{opportunity?:Opportunity|null;priority?:Priority|null;sandboxTemplate?:SandboxTemplate|null;localities:Place[];prefs:Preferences;busy:boolean;guidance?:React.ReactNode;tutorialStep?:number;onSave:(d:any)=>Promise<void>}){
 const [step,setStep]=useState(0);
 useEffect(()=>{if(tutorialStep!==undefined)setStep(tutorialStep)},[tutorialStep]);
 const [stepError,setStepError]=useState('');
 const submitting=useRef(false);
 const creationRequest=useRef<{payload:string;key:string}|null>(null);
 const formRef=useRef<HTMLFormElement>(null);
 const express=!o&&!priority&&!sandboxTemplate;
 const [isMission,setIsMission]=useState(Boolean(o?.microtask));
 const [missionMode,setMissionMode]=useState<Microtask['work_mode']>(o?.microtask?.work_mode||'remote');
 const [preferred,setPreferred]=useState(o?.microtask?.preferred_skills||[]);
 const [standardRoles,setStandardRoles]=useState<Role[]>(o?.microtask?[]:o?.roles.filter(role=>!role.delivery)||[]);
 const [missionRoles,setMissionRoles]=useState<Role[]>(o?.microtask?o.roles:[{id:uuid(),title:'',description:'',slots:1,minutes:60,skills:[]}]);
 const roles=isMission?missionRoles:standardRoles, setRoles=isMission?setMissionRoles:setStandardRoles;
 const [supplies,setSupplies]=useState<Supply[]>(o?.supplies||[]),[scheduled,setScheduled]=useState(!!o?.starts_at),[category,setCategory]=useState(o?.category||'Neighborhood'),[loc,setLoc]=useState<Place>(o?.location||priority?.location||{city:prefs.city,region:prefs.region,country:prefs.country,lat:null,lng:null}),[template,setTemplate]=useState(''),[title,setTitle]=useState(o?.title||priority?.title||''),[goal,setGoal]=useState(o?.goal||priority?.description||'');
 const localDate=(value:string|null|undefined)=>{if(!value)return '';const d=new Date(value);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)};
 const timezone=Intl.DateTimeFormat().resolvedOptions().timeZone;
 const [draftStart,setDraftStart]=useState(o?.starts_at||null),[draftEnd,setDraftEnd]=useState(o?.ends_at||null);
 const [orgTemplates,setOrgTemplates]=useState<OrgIntakeTemplate[]>([]);
 useEffect(()=>{api<{eligible:boolean;templates:OrgIntakeTemplate[]}>('/organizations/me/intake-templates').then(r=>setOrgTemplates(r.templates||[])).catch(()=>{})},[]);
 function applySandboxTemplate(id:SandboxTemplate){
  const option=scenarios.find(s=>s.id===id);
  if(!option)return;
  setTemplate(id);
  setTitle(priority?.title||option.title);setGoal(option.purpose);setCategory(option.category);setScheduled(true);
  setLoc(current=>({...current,venue:option.venue}));
  const start=new Date(Date.now()+3*86400000);start.setHours(10,0,0,0);
  setDraftStart(start.toISOString());setDraftEnd(new Date(start.getTime()+2*3600000).toISOString());
  setRoles([{id:uuid(),title:option.role,description:option.description,minutes:90,slots:1,skills:[option.skill]},
   {id:uuid(),title:'Welcome team',description:'Set up the check-in table and welcome neighbors as they arrive.',minutes:60,slots:1,skills:[]}]);
  setSupplies([]);
 }
 useEffect(()=>{if(sandboxTemplate)applySandboxTemplate(sandboxTemplate);},[sandboxTemplate]);
 function useTemplate(index:number){const sample=sampleDetails(loc)[index];setTitle(sample.title);setGoal(sample.goal);setCategory(sample.category);setRoles(sample.roles as Role[]);setSupplies(sample.supplies as Supply[]);setTemplate(String(index))}
 const guided=express&&!isMission;
 const headings=['What needs doing?','What help is needed?','Review and publish'];
 function move(next:number){
  setStepError('');setStep(next);
  window.requestAnimationFrame(()=>document.getElementById('lh-express-heading')?.focus());
 }
 function checkStep(){
  const form=formRef.current;
  if(!form)return false;
  const scope=guided?form.querySelector('[data-host-step="'+step+'"]'):form;
  const invalid=Array.from(scope?.querySelectorAll<HTMLInputElement|HTMLTextAreaElement|HTMLSelectElement>('input,textarea,select')||[]).find(field=>!field.checkValidity());
  if(invalid){invalid.closest('details')?.setAttribute('open','');invalid.reportValidity();return false}
  if((!guided||step===0)&&scheduled){
   const data=new FormData(form),start=new Date(String(data.get('start'))),end=new Date(String(data.get('end')));
   if(!(end>start)||(!o&&end<=new Date())){setStepError('Choose an end after the start and a date that has not passed.');return false;}
  }
  if(guided&&step===1&&!roles.length&&!supplies.length){setStepError('Add at least one volunteer role or supply request.');return false;}
  return true;
 }
 return <form ref={formRef} noValidate onSubmit={async e=>{
  e.preventDefault();
  if(busy||submitting.current||!checkStep())return;
  if(guided&&step<2){move(step+1);return;}
  const f=new FormData(e.currentTarget);
  submitting.current=true;
  try{
   const data={title,goal,category,starts_at:scheduled?new Date(String(f.get('start'))).toISOString():null,ends_at:scheduled?new Date(String(f.get('end'))).toISOString():null,timezone:o?.timezone||timezone,location:{...loc,venue:f.get('venue')||''},visibility:priority||(guided?(e.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='publish':f.get('public')==='on')?'public':'private',
    roles:roles.map(r=>({...r,checklist:(r.checklist||[]).map(s=>s.trim()).filter(s=>s.length>=2).slice(0,5)})),supplies:isMission?[]:supplies,microtask:isMission?missionData(f,missionMode,preferred):null};
   const payload=JSON.stringify(data);
   if(!o&&creationRequest.current?.payload!==payload)creationRequest.current={payload,key:uuid()};
   await onSave(o?data:{...data,request_key:creationRequest.current?.key});
  }
  finally{submitting.current=false;}
 }}>{guided?<><p className="rg-hint">Step {step+1} of 3</p><h3 id="lh-express-heading" tabIndex={-1}>{headings[step]}</h3></>:guidance}
 {stepError&&<p className="rg-error" role="alert">{stepError}</p>}
 <div data-tour-id="host-basics" data-host-step="0" hidden={guided&&step!==0}>{!o&&!priority&&!sandboxTemplate&&<label className="rg-field">What are you organizing?
  <select value={isMission?'mission':'community'} onChange={e=>setIsMission(e.target.value==='mission')}>
   <option value="community">Community goal or event</option><option value="mission">Skill Mission</option>
  </select></label>}<p id="lh-form-basics" tabIndex={-1} className="rg-body-copy">{isMission?'Ask for a small, concrete contribution someone can finish and submit for review.':'An ongoing effort is a community goal. Add an exact date and time, and it becomes a community event. Describe the people and resources you actually need.'}</p>{!isMission&&(!o||!o.roles.length)&&<label className="rg-field">Start with a thoughtful template (optional)<select value={template} onChange={e=>{const value=e.target.value;if(!value)return;if(scenarios.some(item=>item.id===value))applySandboxTemplate(value as SandboxTemplate);else useTemplate(Number(value));}}><option value="">Build my own</option>{sandboxTemplate&&scenarios.filter(item=>item.id===sandboxTemplate).map(item=><option key={item.id} value={item.id}>{item.title}</option>)}<option value="0">Community garden · planting, tools & materials</option><option value="1">Free coding workshop · mentors & laptops</option><option value="2">Neighborhood food drive · packing & groceries</option></select></label>}<label className="rg-field">{isMission?'Name of your Skill Mission':'Name of your community '+(scheduled?'event':'goal')}<input required minLength={3} maxLength={100} value={title} onChange={e=>setTitle(e.target.value)} placeholder="What are we making happen?"/></label><label className="rg-field">Describe who will benefit and what volunteers will do<textarea required minLength={20} maxLength={2000} rows={4} value={goal} onChange={e=>setGoal(e.target.value)} placeholder="Describe the difference you want to make and what volunteers will do."/></label><div className="rg-form-grid"><label className="rg-field">Category<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.map(c=><option key={c}>{c}</option>)}</select></label><label className="rg-checkbox rg-scheduled-check"><input type="checkbox" checked={scheduled} onChange={e=>setScheduled(e.target.checked)}/>This has an exact date & time</label></div>{scheduled&&<><div className="rg-form-grid"><label className="rg-field">Starts<input key={draftStart||'start'} name="start" type="datetime-local" defaultValue={localDate(draftStart)} required/></label><label className="rg-field">Ends<input key={draftEnd||'end'} name="end" type="datetime-local" defaultValue={localDate(draftEnd)} required/></label></div><p className="rg-hint">Enter times in your device timezone: {timezone}. Display timezone: {o?.timezone||timezone}.</p></>}{isMission&&<MissionFields initial={o?.microtask} mode={missionMode} onMode={setMissionMode} preferred={preferred} onPreferred={setPreferred} skills={skills} required={roles[0]?.skills||[]}/>}
 {(!isMission||missionMode!=='remote')&&<><h3 className="rg-form-section-title">Location <small>(optional)</small></h3><p className="rg-hint">A city helps people find your event. Leave the venue blank to share the meeting point privately from the hosting panel.</p><label className="rg-field">Public venue or address (optional)<input key={loc.venue||'venue'} name="venue" defaultValue={loc.venue} maxLength={160} placeholder="e.g. Community center garden entrance"/></label><div className="rg-form-grid"><label className="rg-field">City<input list="rg-venue-cities" value={loc.city} onChange={e=>{const city=e.target.value,found=localities.find(x=>x.city===city);setLoc(found?{...found,venue:loc.venue}:{...loc,city,lat:null,lng:null})}}/></label><label className="rg-field">State / region<input value={loc.region} onChange={e=>setLoc(v=>({...v,region:e.target.value}))}/></label><label className="rg-field">Country<input value={loc.country} onChange={e=>setLoc(v=>({...v,country:e.target.value}))}/></label></div><datalist id="rg-venue-cities">{localities.map(l=><option value={l.city} key={l.city}/>)}</datalist><details className="rg-advanced"><summary>Venue coordinates for radius discovery</summary><div className="rg-form-grid"><label className="rg-field">Latitude<input type="number" step="any" min={-90} max={90} value={loc.lat??''} onChange={e=>setLoc(v=>({...v,lat:e.target.value===''?null:Number(e.target.value)}))}/></label><label className="rg-field">Longitude<input type="number" step="any" min={-180} max={180} value={loc.lng??''} onChange={e=>setLoc(v=>({...v,lng:e.target.value===''?null:Number(e.target.value)}))}/></label></div><p className="rg-hint">Selecting a suggested city fills its approximate coordinates. Enter the public venue’s latitude and longitude for more accurate distance estimates. Without coordinates, people can find this listing by area name but not by radius.</p></details></>}
 </div>
 <div data-tour-id="host-help" data-host-step="1" hidden={guided&&step!==1}>
 <div id="lh-form-roles" tabIndex={-1} className="rg-editor-section-heading"><h3>{isMission?'Volunteer requirements':'People who make it possible'}</h3>{!isMission&&<Button onClick={()=>setRoles(rs=>[...rs,{id:uuid(),title:'',description:'',slots:1,minutes:120,skills:[]}])} disabled={roles.length>=20}><Plus size={13}/>Add role</Button>}</div>{roles.map((r,i)=><div className="rg-editor-block" key={r.id}><div className="rg-editor-block-heading"><Tag>ROLE {i+1}</Tag>{!isMission&&<button type="button" aria-label={`Remove role ${i+1}`} onClick={()=>setRoles(rs=>rs.filter(x=>x.id!==r.id))}><X size={15}/></button>}</div><label className="rg-field">Role title<input value={r.title} required minLength={3} maxLength={100} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,title:e.target.value}:x))}/></label><label className="rg-field">What volunteers will do<textarea value={r.description} required minLength={5} maxLength={1000} rows={2} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,description:e.target.value}:x))}/></label><div className="rg-form-grid"><label className="rg-field">Places needed<input type="number" min={1} max={isMission?19:100} required value={r.slots} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,slots:Number(e.target.value)}:x))}/></label><label className="rg-field">{isMission?'Maximum estimated minutes':'Expected minutes'}<input type="number" min={15} max={isMission?240:1440} step={15} required value={r.minutes} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,minutes:Number(e.target.value)}:x))}/></label></div> <label className="rg-field">Qualification or credential you will check before confirming this role (optional)<input value={r.credential||''} maxLength={120} placeholder="e.g. Current first aid certificate"
 onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,credential:e.target.value}:x))}/></label>
 <label className="rg-field">Preparation checklist <small>(shown after confirmation · one item per line, max 5)</small><textarea rows={2} value={(r.checklist||[]).join('\n')} placeholder="Bring closed-toe shoes&#10;Arrive 10 minutes early" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,checklist:e.target.value.split('\n').slice(0,5)}:x))}/></label>
 <details className="rg-advanced"><summary>Practical details (commitment, mode, transit, access, supplies, expenses)</summary>
  <div className="rg-form-grid">
   <label className="rg-field">Commitment<select value={r.commitment_type||'unknown'} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,commitment_type:e.target.value as Role['commitment_type']}:x))}><option value="unknown">Not specified</option><option value="one_off">One-off</option><option value="recurring">Recurring</option></select></label>
   <label className="rg-field">Participation mode<select value={r.participation_mode||'unknown'} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,participation_mode:e.target.value as Role['participation_mode']}:x))}><option value="unknown">Not specified</option><option value="onsite">On-site</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option></select></label>
   <label className="rg-field">Expense policy<select value={r.expense_policy||'unknown'} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,expense_policy:e.target.value as Role['expense_policy']}:x))}><option value="unknown">Not specified</option><option value="no_cost">No cost</option><option value="reimbursed">Expenses reimbursed</option><option value="self_funded">Volunteer covers own travel/supplies</option></select></label>
   <label className="rg-field">Expense note<input value={r.expense_note||''} maxLength={200} placeholder="e.g. Bus pass tokens at desk" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,expense_note:e.target.value}:x))}/></label>
  </div>
  <label className="rg-field">Public transit notes<input value={r.transit_notes||''} maxLength={240} placeholder="e.g. Route 12 stops 1 block away at Harvard Ave" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,transit_notes:e.target.value}:x))}/></label>
  <label className="rg-field">Venue & accessibility notes<input value={r.venue_access||''} maxLength={240} placeholder="e.g. Step-free ground entrance, elevator inside" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,venue_access:e.target.value}:x))}/></label>
  <div className="rg-form-grid">
   <label className="rg-field">Physical tasks<input value={r.physical_tasks||''} maxLength={240} placeholder="e.g. Light seated sorting" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,physical_tasks:e.target.value}:x))}/></label>
   <label className="rg-field">Equipment provided<input value={r.equipment_provided||''} maxLength={240} placeholder="e.g. Apron, gloves, books provided" onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,equipment_provided:e.target.value}:x))}/></label>
  </div>
  {orgTemplates.length>0&&<label className="rg-field">Organization orientation template (optional)<select value={r.intake_template_id||''} onChange={e=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,intake_template_id:e.target.value}:x))}><option value="">None</option>{orgTemplates.map(t=><option key={t.id} value={t.id}>{t.title} ({t.role_scope} · v{t.version})</option>)}</select></label>}
 </details>
 <span className="rg-field-label">Required skills · leave blank to welcome everyone</span><div className="rg-skill-choices">{skills.filter(skill=>!isMission||!preferred.includes(skill)).map(sk=><button type="button" key={sk} className={r.skills.includes(sk)?'selected':''} onClick={()=>setRoles(rs=>rs.map(x=>x.id===r.id?{...x,skills:x.skills.includes(sk)?x.skills.filter(s=>s!==sk):[...x.skills,sk]}:x))}>{r.skills.includes(sk)&&<Check size={12}/>} {sk}</button>)}</div></div>)}
 {!isMission&&<><div id="lh-form-supplies" tabIndex={-1} className="rg-editor-section-heading"><h3>Items people can donate or lend</h3><Button onClick={()=>setSupplies(ss=>[...ss,{id:uuid(),title:'',description:'',kind:'donate',quantity:1,unit:'items'}])} disabled={supplies.length>=30}><Plus size={13}/>Add request</Button></div>{supplies.map((s,i)=><div className="rg-editor-block" key={s.id}><div className="rg-editor-block-heading"><Tag>SUPPLY {i+1}</Tag><button type="button" aria-label={`Remove supply ${i+1}`} onClick={()=>setSupplies(ss=>ss.filter(x=>x.id!==s.id))}><X size={15}/></button></div><div className="rg-form-grid"><label className="rg-field">What’s needed?<input required minLength={2} maxLength={100} value={s.title} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,title:e.target.value}:x))}/></label><label className="rg-field">Request type<select value={s.kind} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,kind:e.target.value as 'lend'|'donate'}:x))}><option value="donate">To donate</option><option value="lend">To borrow & return</option></select></label><label className="rg-field">Quantity<input type="number" min={1} max={1000} required value={s.quantity} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,quantity:Number(e.target.value)}:x))}/></label><label className="rg-field">Unit<input value={s.unit} required maxLength={30} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,unit:e.target.value}:x))}/></label></div><label className="rg-field">Item category<select value={s.item_category||'Other'} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,item_category:e.target.value}:x))}>{itemCategories.map(category=><option key={category}>{category}</option>)}</select></label><label className="rg-field">Acceptance conditions or substitutes<input value={s.description} maxLength={500} onChange={e=>setSupplies(ss=>ss.map(x=>x.id===s.id?{...x,description:e.target.value}:x))}/></label></div>)}</>}</div>
 <div data-tour-id="host-review" data-host-step="2" hidden={guided&&step!==2}>
 {guided?<><h4>{title}</h4><p>{goal}</p><p>{category} · {scheduled?'Scheduled community event':'Flexible community goal'}</p>
 <p>{roles.length} volunteer {roles.length===1?'role':'roles'} · {supplies.length} supply {supplies.length===1?'request':'requests'}. The host reviews volunteer applications.</p>
 <p className="rg-hint">Public listings display the host name and any public venue you entered. Add special coordination and map publication from the Host workspace.</p></>:<><label id="lh-form-review" tabIndex={-1} className="rg-checkbox"><input key={String(isMission)} name="public" type="checkbox" defaultChecked={o?.visibility==='public'||(!o&&!isMission)} disabled={o?.demo||Boolean(priority)}/>{isMission?'Publish this Skill Mission (requires organization approval)':'List this publicly so people can discover it'}{o?.demo?' (samples remain private)':''}</label><div className="rg-info"><ShieldCheck size={16}/> {isMission?'Public missions show the deliverable, deadlines, and requirements. Review notes stay between the host and volunteer.':'Public listings show your name and venue details. Private home addresses from profiles are never shared. Occupied roles and pledged supplies are protected from changes.'}</div><div className="rg-dialog-actions"><Button primary type="submit" disabled={busy}>{isMission?'Save Skill Mission':'Save community '+(scheduled?'event':'goal')} <ArrowRight size={15}/></Button></div></>}
 </div>
 {guided&&<div className="rg-dialog-actions lh-express-actions">
  {step>0&&<Button disabled={busy} onClick={()=>move(step-1)}>Back</Button>}
  {step<2?<Button data-tour-id="host-continue" primary type="submit" disabled={busy}>Continue <ArrowRight size={15}/></Button>:<>
   <button type="submit" value="draft" className="rg-button" disabled={busy}>Save private draft</button>
   <button type="submit" value="publish" className="rg-button rg-primary" disabled={busy}>Publish {scheduled?'event':'goal'} <ArrowRight size={15}/></button>
  </>}
 </div>}
 </form>
}

function HostPanel({opportunity:o,busy,waitlistCount=0,onEdit,onDuplicate,onAction,onOpenTab,onPlanner,onMapPublished,reviewVersion,onOrganizationClaimed}:{opportunity:Opportunity;busy:boolean;waitlistCount?:number;reviewVersion:number;onOrganizationClaimed:()=>void;onEdit:()=>void;onDuplicate?:()=>void;onAction:(a:string,d:unknown,msg:string)=>void;onOpenTab:(tab:string,target?:string)=>void;onPlanner:()=>void;onMapPublished:()=>void}){const [audience,setAudience]=useState(o.location.venue?'all':'confirmed'),[targets,setTargets]=useState<string[]>([]),[annSubject,setAnnSubject]=useState(''),[annBody,setAnnBody]=useState(''),[verified,setVerified]=useState<Record<string,number>>({}),[received,setReceived]=useState<Record<string,number>>({}),[checked,setChecked]=useState<Record<string,boolean>>({});const [credentialExpiry,setCredentialExpiry]=useState<Record<string,string>>({});
 const [skillReview,setSkillReview]=useState<Record<string,{checked:boolean;until:string}>>({});const host=o.host!,members=host.members.filter(m=>m.id!==host.owner_id&&!m.id.startsWith('sample-')),annCount=useRef(host.announcements.length);useEffect(()=>{if(host.announcements.length>annCount.current){setAnnSubject('');setAnnBody('')}annCount.current=host.announcements.length},[host.announcements.length]);const confirmedIds=new Set(host.role_signups.filter(s=>['confirmed','attended'].includes(s.status)).map(s=>s.user_id).filter(id=>id!==host.owner_id&&!id.startsWith('sample-'))),verifiedIds=new Set(host.role_signups.filter(s=>s.status==='attended').map(s=>s.user_id).filter(id=>id!==host.owner_id&&!id.startsWith('sample-'))),roleTargetIds=new Set(host.role_signups.filter(s=>targets.includes(s.role_id)&&['requested','confirmed','attended'].includes(s.status)).map(s=>s.user_id).filter(id=>id!==host.owner_id&&!id.startsWith('sample-'))),estimatedCount=audience==='all'?members.length:audience==='confirmed'?confirmedIds.size:audience==='roles'?roleTargetIds.size:audience==='people'?targets.length:audience==='waitlist'?waitlistCount:verifiedIds.size;return <div data-tour-id="host-panel" className="rg-host-layout"><div><section className="rg-panel"><div className="rg-section-heading"><div><span className="rg-kicker">YOUR HOSTING PANEL</span><h2>Manage volunteers and supplies</h2><p>Confirm people, track supplies, and keep everyone informed.</p></div><div className="lh-actions"><Button onClick={onEdit}><Settings2 size={14}/>Edit details</Button>{!o.microtask&&o.kind!=='help'&&onDuplicate&&<Button disabled={busy} onClick={onDuplicate}><Copy size={14}/>Duplicate as draft</Button>}</div></div><div className="rg-host-stats"><span><strong>{host.role_signups.filter(s=>s.status==='requested').length}</strong>Volunteer requests awaiting your approval</span><span><strong>{host.role_signups.filter(s=>['confirmed','attended'].includes(s.status)).length}</strong>Confirmed places</span><span><strong>{host.supply_pledges.filter(s=>s.status==='pledged').length}</strong>Supply pledges</span></div><Button onClick={onPlanner}><PanelsTopLeft size={15}/>Open task plan and volunteer matching</Button>{o.visibility==='public'&&<button className="rg-text-button" onClick={()=>{if(window.confirm('Make this opportunity private? Existing participants will keep access.'))onAction('unpublish',{},'The opportunity is now private.')}}><LockKeyhole size={13}/>Make private</button>}</section>{!o.demo&&<Suspense fallback={<p role="status">Opening map publication…</p>}><ResourceMapHost key={o.id} opportunity={o} onPublished={onMapPublished} reviewVersion={reviewVersion} onClaimed={onOrganizationClaimed}/></Suspense>}{host.shift_rescue&&<ShiftRescuePanel key={o.id} opportunity={o} view={host.shift_rescue} busy={busy} onAction={onAction}/>}
 <PartnerHostPanel opportunity={o} onChanged={onMapPublished}/>
 <SeriesHostPanel opportunity={o} onOpenProject={id=>onOpenTab('opportunity',id)} onChanged={onMapPublished}/>
 {!o.demo&&!o.microtask&&o.kind!=='help'&&<div id="lh-host-recovery" tabIndex={-1}><Suspense fallback={<p role="status">Opening recovery explanation…</p>}><RecoveryView opportunity={o} busy={busy} version={o.revision} onOpen={onOpenTab} onAction={onAction}/></Suspense></div>}
 <div id="lh-host-recruitment" tabIndex={-1}><HostRecruitment opportunity={o} busy={busy} onAction={onAction}/></div>
 <PantryCampaignHost opportunity={o} busy={busy} onAction={onAction}/>
 <KitHost key={o.id+':'+(host.kits?.version||0)} opportunity={o} busy={busy} onAction={onAction}/>
 {o.microtask&&<Suspense fallback={<p role="status">Opening mission matching…</p>}><MissionBatch key={o.id} id={o.id} onChanged={onMapPublished}/></Suspense>}<section id="lh-host-people" tabIndex={-1} className="rg-panel"><h2>People & roles</h2>{host.role_signups.length?host.role_signups.map(s=>{const r=o.roles.find(r=>r.id===s.role_id),missing=host.missing_skill_reviews?.[s.id]||[];return <div className="rg-host-person" key={s.id}><div><span className="rg-avatar">{initials(s.name)}</span><span><strong>{s.name}</strong><small>{r?.title} · {s.status}{s.status==='withdrawn'&&s.withdrawal_reason?` · Reason: ${s.withdrawal_reason}`:''}</small></span></div>{s.status==='requested'&&<div>{r?.credential&&<label className="rg-checkbox"><input type="checkbox" checked={!!checked[s.id]} onChange={e=>setChecked(v=>({...v,[s.id]:e.target.checked}))}/>I reviewed: {r.credential}</label>}
 {o.microtask&&r?.credential&&<label className="rg-field">Credential valid through<input type="datetime-local" value={credentialExpiry[s.id]||''} onChange={e=>setCredentialExpiry(values=>({...values,[s.id]:e.target.value}))}/></label>}
 {missing.length>0&&<div className="lh-mission-work">
  <label className="rg-checkbox"><input type="checkbox" checked={skillReview[s.id]?.checked||false}
   onChange={e=>setSkillReview(value=>({...value,[s.id]:{checked:e.target.checked,until:value[s.id]?.until||''}}))}/>
   I reviewed {missing.join(', ')} with this volunteer
  </label>
  <label className="rg-field">Skill review valid through<input type="datetime-local" value={skillReview[s.id]?.until||''}
   onChange={e=>setSkillReview(value=>({...value,[s.id]:{checked:value[s.id]?.checked||false,until:e.target.value}}))}/></label>
 </div>}
 <Button primary disabled={busy||Boolean(missing.length&&(!skillReview[s.id]?.checked||!skillReview[s.id]?.until))||Boolean(r?.credential&&(!checked[s.id]||(o.microtask&&!credentialExpiry[s.id])))} onClick={()=>onAction('confirm_role',{signup_id:s.id,credential_checked:checked[s.id]===true,
  reviewed_skills_confirmed:skillReview[s.id]?.checked===true,
  reviewed_skills_valid_through:skillReview[s.id]?.until?new Date(skillReview[s.id].until).toISOString():undefined,
  credential_valid_through:credentialExpiry[s.id]?new Date(credentialExpiry[s.id]).toISOString():undefined},'Volunteer place confirmed.')}>Confirm place <Check size={13}/></Button></div>}{o.microtask&&<MissionWork key={s.id+':'+(o.mission_work?.[s.id]?.status||'new')} opportunity={o} signup={s} busy={busy} host onAction={onAction}/>}{s.status==='confirmed'&&!o.microtask&&!r?.delivery&&<p className="rg-hint">Record attendance and actual minutes in the service roster above.</p>}</div>}):<p className="rg-empty-copy">When someone requests a role, review their request here and confirm or decline it.</p>}</section><section id="lh-host-supplies" tabIndex={-1} className="rg-panel"><h2>Supply offers and received items</h2>
 {host.can_manage_supply_rules&&o.supplies.filter(supply=>supply.kind==='donate').map(supply=><SupplyPolicyEditor key={supply.id} supply={supply} busy={busy} onAction={onAction}/>)}
 {host.supply_pledges.length?host.supply_pledges.map(p=><div className="rg-host-supply" key={p.id}><Package size={19}/><div><strong>{p.quantity} {o.supplies.find(s=>s.id===p.supply_id)?.unit} · {o.supplies.find(s=>s.id===p.supply_id)?.title}</strong><small>{p.name} · {p.status}</small></div><PledgeReview pledge={p} busy={busy} open={o.supply_intake_open!==false} onAction={onAction}/>
 {['pledged','approved'].includes(p.status)&&!p.asset_id&&!o.delivery_jobs?.some(job=>job.pledge_id===p.id&&!['canceled','delivered','returned'].includes(job.status))&&<div className="rg-verify-row">
 <label>Received quantity<input aria-label={`Quantity received from ${p.name}`} type="number" min={1} max={p.quantity} value={received[p.id]??p.quantity} onChange={e=>setReceived(v=>({...v,[p.id]:Number(e.target.value)}))}/></label>
 <Button disabled={busy||!Number.isInteger(received[p.id]??p.quantity)||(received[p.id]??p.quantity)<1||(received[p.id]??p.quantity)>p.quantity} onClick={()=>onAction('fulfill',{pledge_id:p.id,quantity:received[p.id]??p.quantity},'Supply receipt recorded.')}>Confirm received <Check size={13}/></Button>
 <button type="button" className="rg-text-button" disabled={busy} onClick={()=>onAction('decline_pledge',{pledge_id:p.id},'Pledge released.')}>Release pledge</button>{p.status==='pledged'&&o.supply_intake_open!==false&&<Button disabled={busy}
  onClick={()=>onAction('approve_pledge',{pledge_id:p.id},'Pledge approved. Its reserved quantity is unchanged.')}>Approve pledge</Button>}<RejectAtReceipt pledge={p} busy={busy} onAction={onAction}/></div>}
 {p.status==='fulfilled'&&!p.asset_id&&o.supplies.find(s=>s.id===p.supply_id)?.kind==='lend'&&(p.returned_at?<Tag>Returned</Tag>:
 <Button disabled={busy} onClick={()=>onAction('return_loan',{pledge_id:p.id},'Equipment return recorded.')}>Confirm return</Button>)}</div>):<p className="rg-empty-copy">Supply offers appear here after someone confirms a pledge. Add requests in Edit details to ask for donations or loans.</p>}</section></div><aside><section className="rg-panel rg-announcement-panel"><span className="rg-kicker">KEEP YOUR COMMUNITY IN THE LOOP</span><h2>Send an announcement</h2><form onSubmit={e=>{e.preventDefault();onAction('announce',{subject:annSubject,body:annBody,audience,role_ids:audience==='roles'?targets:[],user_ids:audience==='people'?targets:[]},'Announcement delivered to the selected inboxes.')}}><label className="rg-field">Send to<select value={audience} onChange={e=>{setAudience(e.target.value);setTargets([])}}><option value="all">Everyone participating</option><option value="confirmed">Confirmed volunteers only</option><option value="roles">Selected volunteer roles</option><option value="people">Selected people</option><option value="waitlist">Waitlist queue</option><option value="verified">Verified volunteers (thank-you)</option><option value="no_shows">Marked no-show (follow-up)</option></select></label>{audience!=='no_shows'&&<p className="rg-hint">Estimated recipients: {estimatedCount} {estimatedCount===1?'person':'people'}</p>}{(audience==='roles'||audience==='people')&&<div className="rg-audience-options">{(audience==='roles'?o.roles.map(r=>({id:r.id,name:r.title})):members).map(x=><label key={x.id}><input type="checkbox" checked={targets.includes(x.id)} onChange={e=>setTargets(ts=>e.target.checked?[...ts,x.id]:ts.filter(t=>t!==x.id))}/>{x.name}</label>)}</div>}<div className="lh-actions"><Button type="button" onClick={()=>{setAudience('verified');setTargets([]);setAnnSubject('Thank you for helping with '+o.title);setAnnBody(`Thank you so much for showing up and pitching in on ${o.title}. Your verified contribution helped move our community goal forward—we'd love to coordinate with you again soon!`)}}>Fill thank-you template</Button></div><label className="rg-field">Subject<input name="subject" minLength={3} maxLength={160} required data-tour-id="host-announcement" value={annSubject} onChange={e=>setAnnSubject(e.target.value)} placeholder="A quick note before we meet"/></label><label className="rg-field">Your message<textarea name="body" minLength={5} maxLength={4000} required rows={6} value={annBody} onChange={e=>setAnnBody(e.target.value)} placeholder="Meeting point, what to bring, or a thank-you…"/></label><Button primary className="full" type="submit" disabled={busy||(audience==='waitlist'?!waitlistCount:(audience==='verified'||audience==='no_shows')?false:!members.length)}><Send size={15}/>Send announcement</Button></form><p className="rg-hint">For private meeting instructions, select Confirmed volunteers only. Selected volunteer roles includes people whose requests are still pending. Check the recipient count before sending.</p><div className="rg-announcement-count"><Mail size={16}/>{host.announcements.length} announcements sent</div></section></aside></div>}


