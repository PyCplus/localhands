import React,{useEffect,useRef,useState} from 'react';
import {Bookmark,Link2} from 'lucide-react';
import './saved-opportunities.css';

export function SaveOpportunityButton({saved,busy,onToggle,compact=false,tourId}:{tourId?:string;saved:boolean;busy:boolean;onToggle:()=>void;compact?:boolean}) {
  const prevSavedRef=useRef(saved);
  const [pop,setPop]=useState(false);
  useEffect(()=>{
    let timer:number|undefined;
    if(!prevSavedRef.current&&saved){
      setPop(true);
      timer=window.setTimeout(()=>setPop(false),450);
    }
    prevSavedRef.current=saved;
    return()=>{if(timer!==undefined)window.clearTimeout(timer);};
  },[saved]);
  const label=saved?'Remove from saved opportunities':'Save opportunity';
  return <button data-tour-id={tourId} className={`rg-button lh-save-opportunity${compact?' compact':''}${saved?' lh-saved':''}`} type="button" aria-label={label}
    title={label} disabled={busy} onClick={onToggle}>
    <Bookmark className={pop?'lh-bookmark-pop':undefined} size={17} fill={saved?'currentColor':'none'}/>{!compact&&(saved?'Saved':'Save')}
  </button>;
}

export function ShareOpportunity({projectId,onCopied}:{projectId:string;onCopied:()=>void}) {
  const [manual,setManual]=useState(false);
  const url=new URL(window.location.pathname,window.location.origin);
  url.searchParams.set('opportunity',projectId);
  return <div className="lh-share-opportunity">
    <button type="button" className="rg-button" onClick={async()=>{
      try{await navigator.clipboard.writeText(url.href);setManual(false);onCopied();}
      catch{setManual(true);}
    }}><Link2 size={17}/>Copy opportunity link</button>
    {manual&&<label className="rg-field">Shareable link<input autoFocus readOnly value={url.href} onFocus={event=>event.currentTarget.select()}/></label>}
  </div>;
}
