import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {map as createMap,tileLayer,control,type Map as TileMap, type LatLngBoundsExpression} from 'leaflet';
import {LocateFixed} from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import {kindLabels,mapSite,needLabels,type Bounds,type Coordinates,type MapFeature} from './resource-map-api';

type Pin={key:string;center:Coordinates;offset:number;features:MapFeature[]};
type Props={features:MapFeature[];target:Bounds;selected:string|null;onSelect:(id:string)=>void;
 onBounds:(bounds:Bounds)=>void;onFailure:()=>void;onCluster:(features:MapFeature[])=>void};

const asBounds=([west,south,east,north]:Bounds):LatLngBoundsExpression=>[[south,west],[north,east]];

function groupPins(features:MapFeature[],instance:TileMap):Pin[]{
 const cells=new Map<string,MapFeature[]>();
 for(const feature of features){
  const {x,y}=instance.latLngToContainerPoint([feature.geometry.coordinates[1],feature.geometry.coordinates[0]]);
  const key=`${Math.round(x/64)}/${Math.round(y/64)}`;
  const existing=cells.get(key);
  if(existing)existing.push(feature);else cells.set(key,[feature]);
 }
 return [...cells.values()].flatMap(group=>{
  const giving=group.filter(f=>f.properties.kind==='giving');
  const volunteering=group.filter(f=>f.properties.kind==='volunteer');
  const center=group[0].geometry.coordinates;
  function pin(items:MapFeature[],offset:number):Pin{
   return {key:items.map(f=>f.id).sort().join('|'),center,offset,features:items};
  }
  return giving.length&&volunteering.length?[pin(giving,-24),pin(volunteering,24)]:[pin(group,0)];
 });
}

export default function ResourceMapCanvas({features,target,selected,onSelect,onBounds,onFailure,onCluster}:Props){
 const element=useRef<HTMLDivElement>(null);
 const map=useRef<TileMap|null>(null);
 const anchors=useRef(new Map<string,HTMLDivElement>());
 const callbacks=useRef({onBounds,onFailure});
 const cameraBounds=useRef(target);
 const retryTimer=useRef<number|null>(null);
 const [pins,setPins]=useState<Pin[]>([]);
 const [tileError,setTileError]=useState(false);
 const [loading,setLoading]=useState(true);
 const [slow,setSlow]=useState(false);
 const [hover,setHover]=useState<string|null>(null);
 callbacks.current={onBounds,onFailure};
 useEffect(()=>{
  if(!element.current)return;
  let instance:TileMap;
  try{
   instance=createMap(element.current,{minZoom:3,maxZoom:19,zoomControl:false,scrollWheelZoom:true,
    attributionControl:true,zoomAnimation:false,fadeAnimation:false,markerZoomAnimation:false});
   instance.fitBounds(asBounds(target),{padding:[55,55],maxZoom:15,animate:false});
  }catch{callbacks.current.onFailure();return;}
  map.current=instance;
  control.zoom({position:'bottomright'}).addTo(instance);
  const tiles=tileLayer('https://a.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png',{
   maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · Tiles <a href="https://www.openstreetmap.fr/">OSM France</a> · Style <a href="https://www.hotosm.org/">HOT</a>',
   keepBuffer:1,updateWhenIdle:true,
  });
  let loaded=false;
  const slowTimer=window.setTimeout(()=>setSlow(true),10000);
  tiles.on('tileload',()=>{loaded=true;setLoading(false);setTileError(false);clearTimeout(slowTimer)});
  tiles.on('tileerror',()=>{setTileError(true);if(!loaded)setSlow(true)});
  tiles.addTo(instance);
  const moved=()=>{
   const bounds=instance.getBounds();
   callbacks.current.onBounds([Math.max(-180,bounds.getWest()),Math.max(-85,bounds.getSouth()),
    Math.min(180,bounds.getEast()),Math.min(85,bounds.getNorth())]);
  };
  instance.on('moveend',moved);moved();
  instance.on('movestart',()=>setHover(null));
  const observer=new ResizeObserver(()=>instance.invalidateSize({animate:false,pan:false}));
  observer.observe(element.current);
  return()=>{clearTimeout(slowTimer);if(retryTimer.current)clearTimeout(retryTimer.current);observer.disconnect();instance.remove();map.current=null;};
 },[]);
 useEffect(()=>{
  if(cameraBounds.current===target)return;
  cameraBounds.current=target;
  map.current?.fitBounds(asBounds(target),{padding:[55,55],maxZoom:15,animate:false});
 },[target]);
 useEffect(()=>{
  const instance=map.current;if(!instance)return;
  const regroup=()=>setPins(groupPins(features,instance));
  instance.on('moveend',regroup);instance.on('resize',regroup);instance.on('viewreset',regroup);regroup();
  return()=>{instance.off('moveend',regroup);instance.off('resize',regroup);instance.off('viewreset',regroup);};
 },[features]);
 useLayoutEffect(()=>{
  const instance=map.current;if(!instance)return;
  let frame=0;
  const position=()=>{
   const viewport=instance.getContainer();
   for(const pin of pins){
    const anchor=anchors.current.get(pin.key);
    if(!anchor)continue;
    const {x,y}=instance.latLngToContainerPoint([pin.center[1],pin.center[0]]);
    const px=x+pin.offset;
    const onScreen=px>=22&&y>=22&&px<=viewport.clientWidth-22&&y<=viewport.clientHeight-22;
    anchor.style.visibility=onScreen?'visible':'hidden';
    anchor.style.transform=`translate3d(${px}px,${y}px,0) translate(-50%,-50%)`;
   }
  };
  const schedule=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(position);};
  instance.on('move',schedule);instance.on('resize',schedule);position();
  return()=>{cancelAnimationFrame(frame);instance.off('move',schedule);instance.off('resize',schedule);};
 },[pins]);
 useEffect(()=>{
  const instance=map.current, feature=features.find(f=>f.id===selected);
  if(!instance||!feature)return;
  const width=instance.getContainer().clientWidth;
  const center=feature.geometry.coordinates;
  const point=instance.latLngToContainerPoint([center[1],center[0]]);
  const rightEdge=width>480?width-355:width-36;
  if(point.x<44||point.x>rightEdge||point.y<62||point.y>instance.getContainer().clientHeight-52){
   instance.panTo([center[1],center[0]],{animate:false});
  }
 },[selected]);
 return <div className="resource-canvas-frame">
  <div className="resource-canvas" aria-busy={loading} ref={element} role="region" aria-label="Interactive opportunity map"/>
  {loading&&<div className="lh-map-loading" role="status"><strong>{slow?'The map is taking a little longer.':'Finding your neighborhood…'}</strong><p>{slow?'You can keep exploring requests in the list.':'Requests are available in the list while the map opens.'}</p>{slow&&<div className="lh-actions"><button className="rg-button" onClick={()=>{setTileError(false);setSlow(false);map.current?.eachLayer(layer=>{if('redraw' in layer)(layer as {redraw:()=>void}).redraw()});if(retryTimer.current)clearTimeout(retryTimer.current);retryTimer.current=window.setTimeout(()=>setSlow(true),10000)}}>Retry map</button><button className="rg-button" onClick={()=>callbacks.current.onFailure()}>Browse the list</button></div>}</div>}
  <button type="button" className="resource-recenter" aria-label="Reset map view" title="Reset map view"
   onClick={()=>map.current?.fitBounds(asBounds(target),{padding:[55,55],maxZoom:15,animate:false})}><LocateFixed size={19}/></button>
  {tileError&&<p className="resource-tile-note" role="status">Some streets could not load. You can still open the pins or browse the requests in the list.</p>}
  <div className="resource-map-pins" aria-label="Map markers">
   {pins.map(pin=>{
    const feature=pin.features[0], p=feature.properties;
    const giving=pin.features.filter(f=>f.properties.kind==='giving').length;
    const volunteering=pin.features.length-giving;
    const group=pin.features.length>1;
    const label=group?`${pin.features.length} ${giving?'giving':'volunteer'} opportunities here`:
     `${needLabels[p.need]} · ${kindLabels[p.kind]} · ${mapSite(p)} · ${p.title}`;
    const active=pin.features.some(f=>f.id===selected);
    return <div className="resource-pin-anchor" key={pin.key} ref={node=>{
     if(node)anchors.current.set(pin.key,node);else anchors.current.delete(pin.key);
    }}>
     <button type="button" className={`resource-pin ${group?'resource-pin-cluster':''}`} aria-label={label}
      aria-pressed={active} aria-describedby={hover===feature.id?`map-preview-${feature.id}`:undefined}
      onMouseEnter={()=>setHover(feature.id)} onMouseLeave={()=>setHover(null)}
      onFocus={()=>setHover(feature.id)} onBlur={()=>setHover(null)}
      onClick={()=>{setHover(null);if(group)onCluster(pin.features);else onSelect(feature.id);}}>
      <i className={`resource-symbol ${p.kind} ${group?'':p.need}`} aria-hidden="true"/>{group&&<span>{pin.features.length}</span>}
     </button>
     {hover===feature.id&&<div className="resource-preview" role="tooltip" id={`map-preview-${feature.id}`}>
      <strong>{group?'Several ways to help here':p.organization}</strong>
      <span>{group?label:`${needLabels[p.need]} · ${p.kind==='giving'?p.items.slice(0,2).map(i=>`${i.title}: ${i.available} ${i.unit} available`).join(' · '):`${p.title}: ${p.role.unfilled} unfilled`}`}</span>
      {!group&&<small>Confirmed {new Date(p.confirmed_at).toLocaleDateString()}</small>}
     </div>}
    </div>;
   })}
  </div>
 </div>;
}
