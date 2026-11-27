import React,{lazy,Suspense,useEffect,useRef,useState} from 'react';
import {ArrowRight,ArrowUpRight,LocateFixed,MapPinned,Search,X} from 'lucide-react';
import {api,skills} from './api';
import {dateLabel,itemCategories,localityLabel,type Opportunity,type Place} from './community-api';
import {AcceptanceRules,SupplyLedger} from './SupplyRules.web';
import {boundsAround,kindLabels,mapSite,needLabels,type Bounds,type Coordinates,
 type MapFeature,type MapItem,type MapKind,type MapOpportunity,type MapResponse,type Need} from './resource-map-api';
import './resource-map.css';

const mapCanvasModule=()=>import('./ResourceMapCanvas.web');
const MapCanvas=lazy(mapCanvasModule);
const fallbackCenter:Coordinates=[-117.7198,34.0967];
const kinds:MapKind[]=['giving','volunteer'];
const emptyFeatures:MapFeature[]=[];
const allNeeds=Object.keys(needLabels) as Need[];
const placeKey=(p:Place)=>localityLabel(p);
const stamp=(s:string)=>new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}).format(new Date(s));
const radiusOptions=[5,10,25,50,100];
type Scope={bounds:Bounds;center:Coordinates|null};

function Mark({p}:{p:MapOpportunity}){
 return <span className={`resource-need ${p.need}`}><i className={`resource-symbol ${p.kind} ${p.need}`} aria-hidden="true"/>{needLabels[p.need]}</span>;
}
function ChoiceFilter({label,options,values,onChange,disabled=false}:{label:string;options:string[];values:string[];onChange:(values:string[])=>void;disabled?:boolean}){
 return <div className="resource-filter">
  <label>{label}<select disabled={disabled} value="" onChange={e=>{if(e.target.value)onChange([...values,e.target.value]);}}>
   <option value="">Any</option>{options.filter(o=>!values.includes(o)).map(o=><option key={o}>{o}</option>)}
  </select></label>
  {values.length>0&&<div className="resource-filter-chips">{values.map(v=><button type="button" key={v}
   onClick={()=>onChange(values.filter(x=>x!==v))} aria-label={`Remove ${v} filter`}>{v} <X size={13}/></button>)}</div>}
 </div>;
}

export default function ResourceMap({localities,locality,sandbox,onOpen,onSandbox,version}:{
 localities:Place[];locality:string;sandbox:boolean;onOpen:(id:string,tab:'roles'|'supplies'|'overview')=>void;
 onSandbox?:()=>void;version:number;
}){
 useEffect(()=>{void mapCanvasModule().catch(()=>{})},[]);
 const places=localities.filter(p=>p.lat!==null&&p.lng!==null);
 const starting=places.find(p=>p.city.toLowerCase()===locality.toLowerCase())||places.find(p=>p.city==='Claremont');
 const initial:Coordinates=starting?[starting.lng!,starting.lat!]:fallbackCenter;
 const [place,setPlace]=useState(starting?placeKey(starting):'');
 const [radius,setRadius]=useState(25);
 const [scope,setScope]=useState<Scope>(()=>({bounds:boundsAround(initial,25),center:initial}));
 const [target,setTarget]=useState(scope.bounds);
 const [viewBounds,setViewBounds]=useState(scope.bounds);
 const [layers,setLayers]=useState<MapKind[]>(kinds);
 const [skill,setSkill]=useState<string[]>([]);
 const [item,setItem]=useState<string[]>([]);
 const [need,setNeed]=useState<Need[]>([]);
 const [when,setWhen]=useState('');
 const [sort,setSort]=useState('recommended');
 const [text,setText]=useState('');
 const [query,setQuery]=useState('');
 const [view,setView]=useState<'map'|'list'>('map');
 const [last,setLast]=useState<MapResponse|null>(null);
 const [selected,setSelected]=useState<string|null>(null);
 const [cluster,setCluster]=useState<string[]>([]);
 const [mapFailed,setMapFailed]=useState(false);
 const [error,setError]=useState('');
 const [locationStatus,setLocationStatus]=useState('');
 const [pending,setPending]=useState(true);
 const [sync,setSync]=useState(0);
 const [checkingLocation,setCheckingLocation]=useState(false);
 const [expandedItems,setExpandedItems]=useState<{key:string;items:MapItem[];failed?:boolean}|null>(null);
 const headingRoot=useRef<HTMLElement>(null);
 const heading=useRef<HTMLHeadingElement>(null);
 const selectedFeature=last?.features.find(f=>f.id===selected);
 const picked=selectedFeature?.properties;
 const giving=picked?.kind==='giving'?picked:null;
 const selectionKey=giving?`${giving.project_id}:${giving.revision}:${giving.item_categories?.join(',')||''}`:'';
 const fullItems=expandedItems?.key===selectionKey?expandedItems:null;
 const shown=last?.features||emptyFeatures;
 const matchingCluster=shown.filter(feature=>cluster.includes(feature.id));
 useEffect(()=>{if(sandbox)setTarget(boundsAround(fallbackCenter,3));},[sandbox]);
 useEffect(()=>{
  const controller=new AbortController();
  const params=new URLSearchParams({bbox:scope.bounds.map(n=>n.toFixed(5)).join(','),sort});
  for(const k of layers)params.append('kind',k);
  if(layers.includes('volunteer'))for(const k of skill)params.append('skill',k);
  if(layers.includes('giving'))for(const k of item)params.append('item',k);
  for(const k of need)params.append('need',k);
  if(query)params.set('q',query);
  if(scope.center){
   params.set('lat',String(scope.center[1]));params.set('lng',String(scope.center[0]));
   params.set('radius_km',String(radius));
  }
  if(when){params.set('since',new Date().toISOString());params.set('until',new Date(Date.now()+7*86400000).toISOString());}
  setPending(true);setError('');
  api<MapResponse>('/resource-map?'+params,undefined,controller.signal).then(result=>{
   if(controller.signal.aborted)return;
   setLast(result);
   setSelected(id=>result.features.some(f=>f.id===id)?id:null);
  }).catch(e=>{if(!controller.signal.aborted){setLast(null);setError(e.message);}})
    .finally(()=>{if(!controller.signal.aborted)setPending(false);});
  return()=>controller.abort();
 },[scope,radius,layers,skill,item,need,when,sort,query,version,sandbox,sync]);
 useEffect(()=>{
  const refresh=()=>{
   if(document.visibilityState==='visible'&&headingRoot.current?.offsetParent)setSync(n=>n+1);
  };
  const timer=window.setInterval(refresh,30000);
  document.addEventListener('visibilitychange',refresh);
  return()=>{window.clearInterval(timer);document.removeEventListener('visibilitychange',refresh);};
 },[]);
 useEffect(()=>{
  if(selected)heading.current?.focus({preventScroll:true});
 },[selected]);
 useEffect(()=>{
  if(!giving||giving.item_count<=giving.items.length)return;
  const controller=new AbortController();
  const categories=giving.item_categories||[];
  api<Opportunity>(`/projects/${giving.project_id}/community`,undefined,controller.signal).then(opportunity=>{
   if(controller.signal.aborted)return;
   const items=opportunity.supplies.flatMap(supply=>{
    const progress=opportunity.supply_progress?.[supply.id];
    return progress?.unfulfilled&&(!categories.length||categories.includes(supply.item_category||'Other'))?[{...supply,...progress,quantity:supply.quantity}]:[];
   }).sort((a,b)=>b.unfulfilled/b.quantity-a.unfulfilled/a.quantity||b.unfulfilled-a.unfulfilled);
   setExpandedItems({key:selectionKey,items});
  }).catch(()=>{if(!controller.signal.aborted)setExpandedItems({key:selectionKey,items:giving.items,failed:true});});
  return()=>controller.abort();
 },[selectionKey]);
 useEffect(()=>{
  if(!selected)return;
  if(window.matchMedia('(max-width: 720px)').matches)heading.current?.scrollIntoView({block:'nearest'});
 },[selected]);
 function chooseCenter(center:Coordinates,range=radius){
  const bounds=boundsAround(center,range);setScope({bounds,center});setTarget(bounds);setCluster([]);setSelected(null);
 }
 function useLocation(){
  if(!navigator.geolocation){setLocationStatus('Location is unavailable. Choose a city.');return;}
  setCheckingLocation(true);setLocationStatus('');
  navigator.geolocation.getCurrentPosition(({coords})=>{
   setCheckingLocation(false);
   chooseCenter([Number(coords.longitude.toFixed(2)),Number(Math.max(-84.9,Math.min(84.9,coords.latitude)).toFixed(2))]);
   setPlace('');setLocationStatus('Using your approximate area for this search.');
  },()=>{
   setCheckingLocation(false);setLocationStatus('Location could not be used. Choose a city instead.');
  },{enableHighAccuracy:false,timeout:6000,maximumAge:60000});
 }
 function searchArea(){
  const [west,south,east,north]=viewBounds;
  if(east-west>80||north-south>45||east<=west||north<=south){
   setLocationStatus('Zoom into one region before searching the map.');return;
  }
  setLocationStatus('');if(sort==='nearest')setSort('recommended');setScope({bounds:viewBounds,center:null});setCluster([]);setSelected(null);
 }
 function reset(){
  setLayers(kinds);setSkill([]);setItem([]);setNeed([]);setWhen('');setSort('recommended');setQuery('');setText('');
  setRadius(25);setPlace(starting?placeKey(starting):'');setLocationStatus('');chooseCenter(initial,25);
 }
 function pick(id:string){
  setSelected(id);setCluster([]);
  document.getElementById(`resource-row-${id}`)?.scrollIntoView({block:'nearest'});
 }
 return <section ref={headingRoot} className="resource-map-page" aria-labelledby="resource-map-title">
  <header className="resource-map-header">
   <div><p className="resource-kicker"><MapPinned size={16}/> RESOURCE MAP</p><h1 id="resource-map-title">See where you can help.</h1>
    <p>Choose a marker to check requested supplies or volunteer roles. Open the listing to offer items or request a place.</p></div>
   <div data-tour-id="resource-map-filters" className="resource-layer-switch" aria-label="Opportunity types">
    {kinds.map(kind=><button type="button" key={kind} aria-pressed={layers.includes(kind)}
     disabled={layers.length===1&&layers.includes(kind)}
     onClick={()=>{setCluster([]);setLayers(ls=>ls.includes(kind)?ls.filter(x=>x!==kind):[...ls,kind]);}}>
     <i className={`resource-symbol ${kind}`} aria-hidden="true"/>{kindLabels[kind]}
    </button>)}
   </div>
  </header>
  {!sandbox&&onSandbox&&<div className="resource-demo-note"><span>Explore real listings where organizations have published current needs.</span><button className="rg-text-button" onClick={onSandbox}>Try the practice map <ArrowRight size={15}/></button></div>}
  <div className="resource-search-bar">
   <form role="search" onSubmit={e=>{e.preventDefault();setQuery(text.trim());setCluster([]);}}>
    <label><span className="resource-sr">Find a resource or skill</span><Search size={18}/><input value={text} onChange={e=>setText(e.target.value)} maxLength={120} placeholder="Find milk, tutoring, or a pantry"/></label>
    <button className="rg-button rg-primary" type="submit">Search</button>
   </form>
   <label className="resource-select"><span className="resource-sr">City or region</span><select value={place} onChange={e=>{
    const next=places.find(p=>placeKey(p)===e.target.value);
    if(next){setPlace(e.target.value);setLocationStatus('');chooseCenter([next.lng!,next.lat!]);}
   }}><option value="" disabled>Choose a city</option>{places.map(p=><option key={placeKey(p)}>{placeKey(p)}</option>)}</select></label>
   <button className="rg-button" onClick={useLocation} disabled={checkingLocation}><LocateFixed size={17}/>{checkingLocation?'Locating…':'Use approximate location'}</button>
  </div>
  {locationStatus&&<p className="resource-status" role="status">{locationStatus}</p>}
  <div className={`resource-map-layout view-${view}`}>
   <div className="resource-side">
    <details className="resource-filters">
     <summary>Filters <span>{skill.length+item.length+need.length+(when?1:0)||''}</span></summary>
     <ChoiceFilter label="Volunteer skills" options={skills} values={skill} onChange={setSkill} disabled={!layers.includes('volunteer')}/>
     <ChoiceFilter label="Requested items" options={itemCategories} values={item} onChange={setItem} disabled={!layers.includes('giving')}/>
     <ChoiceFilter label="Level of need" options={allNeeds.map(n=>needLabels[n])} values={need.map(n=>needLabels[n])}
      onChange={values=>setNeed(allNeeds.filter(n=>values.includes(needLabels[n])))}/>
     <label className="resource-filter">When<select value={when} onChange={e=>setWhen(e.target.value)}><option value="">Any time</option><option value="week">Next 7 days</option></select></label>
     <label className="resource-filter">Nearby radius<select disabled={!scope.center} value={radius} onChange={e=>{
      const range=Number(e.target.value);setRadius(range);if(scope.center)chooseCenter(scope.center,range);
     }}>{radiusOptions.map(km=><option key={km} value={km}>{km} km</option>)}</select></label>
     <button className="rg-text-button" onClick={reset}>Reset filters</button>
    </details>
    <div className="resource-view-switch">
     <button aria-pressed={view==='map'} onClick={()=>{setMapFailed(false);setView('map')}}>Map</button>
     <button data-tour-id={view==='map'?'resource-map-list':undefined} aria-pressed={view==='list'} onClick={()=>setView('list')}>List</button>
    </div>
    <div className="resource-count" aria-live="polite">
     <span>{pending?'Finding requests…':`${last?.truncated?'Showing ':''}${shown.length} ${shown.length===1?'opportunity':'opportunities'}`}</span>
     <label><span className="resource-sr">Sort opportunities</span><select value={sort} onChange={e=>setSort(e.target.value)}>
      <option value="recommended">Recommended</option>{scope.center&&<option value="nearest">Nearest</option>}
      <option value="need">Highest need</option><option value="deadline">Deadline</option><option value="fresh">Recently confirmed</option>
     </select></label>
    </div>
    <p className="resource-scope">{scope.center?`Within ${radius} km of the search point`:'Inside the last searched map area'}
     {last?<> · Updated {new Date(last.as_of).toLocaleTimeString([], {hour:'numeric',minute:'2-digit'})}</>:null}
    </p>
    {error&&<p className="resource-status" role="alert">{error} <button className="rg-text-button" onClick={()=>setScope(s=>({...s}))}>Retry</button></p>}
    {mapFailed&&<p className="resource-status" role="status">You can browse every request in the list. <button type="button" className="rg-text-button" onClick={()=>{setMapFailed(false);setView('map')}}>Try the map again</button></p>}
    <div className="resource-results" aria-label="Opportunity results">
     {!pending&&!error&&!shown.length?<div data-tour-id="resource-map-empty" className="resource-empty"><MapPinned size={24}/>
      {last?.available===false?<><strong>Map publishing is unavailable here.</strong><p>Use Discover to see existing community listings.</p></>:
       <><strong>No current requests match.</strong><p>Try another area, a wider radius, or fewer filters.</p><button onClick={reset}>Reset search</button></>}
     </div>:null}
     {shown.map(feature=>{const p=feature.properties;return <button type="button" key={feature.id} id={`resource-row-${feature.id}`}
      data-tour-id="resource-map-request" className="resource-result" aria-pressed={selected===feature.id} onClick={()=>pick(feature.id)}>
      <span className="resource-result-top"><Mark p={p}/><span>{kindLabels[p.kind]}</span></span>
      <strong>{p.kind==='giving'?p.items.map(x=>x.title).slice(0,2).join(' · '):p.title}</strong>
      <span>{mapSite(p)}</span>
      <small>{p.kind==='giving'?`${p.items[0].available} ${p.items[0].unit} available to pledge`:`${p.role.unfilled} unfilled · ${dateLabel(p)}`}</small>
     </button>;})}
    </div>
   </div>
   <div className={`resource-map-area ${mapFailed?'failed':''}`}>
    {!mapFailed&&<div className="resource-map-window">
     <Suspense fallback={<div className="resource-map-loading" role="status">Opening the map…</div>}>
      <MapCanvas features={shown} target={target} selected={selected} onSelect={pick} onBounds={setViewBounds}
       onFailure={()=>{setMapFailed(true);setView('list');}} onCluster={features=>{setCluster(features.map(f=>f.id));setSelected(null);}}/>
     </Suspense>
     <button className="resource-search-area" type="button" onClick={searchArea}><Search size={16}/>Search this area</button>
     <div className="resource-legend" aria-label="Map legend"><div><span>▲ Giving</span><span>● Volunteering</span></div>
      <div>{allNeeds.map(n=><span key={n}><i className={`resource-symbol volunteer ${n}`}/>{needLabels[n]}</span>)}</div>
     </div>
     {matchingCluster.length>0&&<section className="resource-cluster" aria-label="Opportunities at this site">
      <header><strong>{matchingCluster.length} ways to help here</strong><button className="resource-close" onClick={()=>setCluster([])} aria-label="Close grouped requests"><X size={18}/></button></header>
      {matchingCluster.map(f=><button key={f.id} onClick={()=>pick(f.id)}><Mark p={f.properties}/><span>{f.properties.title}</span><ArrowRight size={14}/></button>)}
     </section>}
    </div>}
    {picked&&<section data-tour-id="resource-map-request-detail" className="resource-detail" aria-labelledby="resource-detail-heading">
     <header><Mark p={picked}/><button className="resource-close" onClick={()=>setSelected(null)} aria-label="Close map details"><X size={20}/></button></header>
     <h2 id="resource-detail-heading" tabIndex={-1} ref={heading}>{picked.kind==='giving'?picked.project_title:picked.title}</h2>
     <p><strong>{mapSite(picked)}</strong></p><p className="resource-provenance">Organization reviewed by LocalHands. Request published by its organizer.</p>
     {picked.public_venue?<div className="resource-public-place"><MapPinned size={17}/><div><strong>{picked.public_venue}</strong>
      <a href={`https://www.openstreetmap.org/search?query=${encodeURIComponent([picked.public_venue,picked.city,picked.region,picked.country].filter(Boolean).join(', '))}`}
       target="_blank" rel="noreferrer">Find public venue on map <ArrowUpRight size={13}/></a></div></div>:
      <p className="resource-provenance">Approximate map location. Check the host’s instructions for the meeting point.</p>}
     <p className="resource-provenance">Confirmed {stamp(picked.confirmed_at)} · Open until {stamp(picked.expires_at)}</p>
     {picked.need==='unknown'&&<p className="resource-status">Confirm with the organizer before traveling. This request needs a fresh update.</p>}
     {picked.campaign&&<button className="resource-text-link" type="button" onClick={()=>onOpen(picked.project_id,'overview')}>
      {picked.campaign.title} <ArrowRight size={14}/></button>}
     {picked.kind==='giving'?<div className="resource-item-stack">{picked.accepting_pledges===false&&<p>This request needs an organizer update before you can offer more goods.</p>}
     {picked.kit_progress&&<p><strong>{picked.kit_progress.title}</strong> · {picked.kit_progress.assembled} of {picked.kit_progress.target} verified complete</p>}
     {(fullItems?.items||picked.items).map(i=><article key={i.id}>
      <strong>{i.title}</strong><p>{i.description}</p>
      {picked.kit_progress?.bottlenecks.includes(i.id)&&<small>Most useful for assembling more kits</small>}
      {i.acceptance&&<AcceptanceRules policy={i.acceptance}/>}
      <SupplyLedger progress={i} unit={i.unit}/>
      <small>{i.unit} · {i.kind==='lend'?'Loan requested':'Donation requested'}</small>
     </article>)}{picked.item_count>picked.items.length&&!fullItems&&<p role="status">Loading the rest of the requested items…</p>}
     {fullItems?.failed&&<p>Open the listing to see all {picked.item_count} requested items.</p>}</div>:
      <div className="resource-item-stack"><article><strong>{dateLabel(picked)} · {picked.role.minutes} min</strong><p>{picked.role.description}</p>
       {picked.microtask&&<p><strong>Skill Mission deliverable</strong> {picked.microtask.deliverable}</p>}
       <p>{picked.role.skills.length?picked.role.skills.join(' · '):'Beginner friendly'}</p>
       {picked.role.credential&&<p><strong>Host will review:</strong> {picked.role.credential}</p>}
       {picked.role.delivery&&<p><strong>Donation Transport</strong> · Pickup in {picked.role.delivery.pickup_area.city} · {picked.role.delivery.kilograms} kg · {picked.role.delivery.liters} L</p>}
       <div className="resource-quantity"><span><b>{picked.role.accepted}/{picked.role.slots}</b> confirmed</span>
        <span><b>{picked.role.pending}</b> pending</span><span><b>{picked.role.attended}</b> {picked.microtask?'verified':'attended'}</span></div></article></div>}
     {picked.kind==='giving'&&picked.verified_items.length>0&&<p className="resource-provenance"><strong>Host-confirmed impact</strong> {picked.verified_items.map(i=>`${i.received} ${i.unit} · ${i.title}`).join(' / ')}</p>}
     {picked.score!==null&&<details className="resource-provenance"><summary>How need is measured</summary>
      <p>Need score {picked.score}/100. {picked.kind==='giving'?'Outstanding quantities and the share missing for each supply determine the shortage. Pledges count once the host records receipt.':`${picked.role.unfilled} unfilled places × ${picked.role.minutes} minutes = ${picked.role.unfilled*picked.role.minutes} volunteer minutes still needed.`} Nearer deadlines and higher host priority raise the score.</p>
     </details>}
     <p className="resource-logistics">{picked.logistics}</p>
     <button className="rg-button rg-primary" onClick={()=>onOpen(picked.project_id,picked.kind==='giving'?'supplies':'roles')}>
      {picked.kind==='giving'?'View supplies and pledge':'View roles and request a spot'}<ArrowRight size={16}/></button>
    </section>}
   </div>
  </div>
 </section>;
}
