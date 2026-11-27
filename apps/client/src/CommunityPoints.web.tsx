import {createPortal} from 'react-dom';
import React, {useEffect,useRef,useState,useId} from 'react';
import type {Impact} from './community-api';
import {AnimatedNumber, useCountUp} from './motion';

export function PointCoin({
  size = 23,
  spinning = false,
  className = '',
}: {
  size?: number;
  spinning?: boolean;
  className?: string;
}) {
  const uid = useId().replace(/:/g, '');
  const rimId = `lh-coin-rim-${uid}`;
  const faceId = `lh-coin-face-${uid}`;
  const coinClass = ['lh-point-coin', spinning ? 'lh-coin-spin' : '', className].filter(Boolean).join(' ');

  return (
    <svg className={coinClass} width={size} height={size} viewBox="0 0 44 44" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id={rimId} x1="6" y1="6" x2="38" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#fbe187" />
          <stop offset="100%" stopColor="#ce9832" />
        </linearGradient>
        <linearGradient id={faceId} x1="10" y1="10" x2="34" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#fff4be" />
          <stop offset="100%" stopColor="#f3cf68" />
        </linearGradient>
      </defs>
      <circle cx="22" cy="22" r="18.5" fill={`url(#${rimId})`} stroke="#7c591a" strokeWidth="1.6" />
      <circle cx="22" cy="22" r="13.5" fill={`url(#${faceId})`} stroke="#9e7425" strokeWidth="1.2" />
      <path d="M22 30.5V19.5" stroke="#1e533b" strokeWidth="2.1" strokeLinecap="round" />
      <path
        d="M22 24.5C17 24.5 14 21 14 16C19 16 22 19.2 22 24.5Z"
        fill="#69aa79"
        stroke="#1e533b"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path
        d="M22 21.5C22 16.5 25 13.5 30 13.5C30 18.5 27 21.5 22 21.5Z"
        fill="#4f9365"
        stroke="#1e533b"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
    </svg>
  );
}

type PointsGain = {from:number; to:number; key:number};

const coinOrigins=[[.12,.30],[.71,.68],[.31,.80],[.84,.44],[.46,.55],[.16,.67],[.62,.27],[.82,.85]];

export function HeaderPoints({total,gain,onOpen,practice=false}: {
  total:number; gain?:PointsGain|null; onOpen?:()=>void; practice?:boolean;
}) {
  const target=useRef<HTMLSpanElement>(null);
  const flight=useRef<HTMLDivElement>(null);
  const [award,setAward]=useState<PointsGain|null>(null);
  const [count,setCount]=useState(total);
  const gainKey=gain?.key, from=gain?.from, to=gain?.to;
  useEffect(()=>{
    if(gainKey!==undefined && from!==undefined && to!==undefined && to>from){
      setCount(from);setAward({key:gainKey,from,to});
    }
  },[gainKey,from,to]);
  useEffect(()=>{
    if(!award || award.to!==total)return;
    const tokens=Array.from(flight.current?.children??[]) as HTMLElement[];
    let frame=0,elapsed=0,last=performance.now();
    const tick=(now:number)=>{
      const visible=!document.hidden&&!document.querySelector('dialog[open]');
      if(visible)elapsed+=Math.min(64,now-last);
      last=now;
      if(matchMedia('(prefers-reduced-motion: reduce)').matches){setAward(null);return;}
      const rect=target.current?.getBoundingClientRect();
      if(!rect)return;
      const endX=rect.left+rect.width/2,endY=rect.top+rect.height/2;
      let collected=0;
      tokens.forEach((token,i)=>{
        const x=innerWidth*coinOrigins[i][0], y=innerHeight*coinOrigins[i][1];
        const age=elapsed-430-i*83;
        const t=Math.max(0,Math.min(1,(age-180)/820));
        const ease=t*t*(3-2*t);
        const bend=Math.sin(Math.PI*t);
        token.style.opacity=visible&&age>=0&&t<1?String(Math.min(1,age/130)): '0';
        token.style.transform='translate('+ (x+(endX-x)*ease+36*bend*(i%2?1:-1))+'px,'+(y+(endY-y)*ease-54*bend)+'px) translate(-50%,-50%) rotate('+((1-ease)*(i%2?22:-22))+'deg) scale('+(1-.4*ease)+')';
        collected+=Math.max(0,Math.min(1,(age-860)/140));
      });
      setCount(Math.round(award.from+(award.to-award.from)*collected/tokens.length));
      if(collected>=tokens.length){setAward(null);return;}
      frame=requestAnimationFrame(tick);
    };
    frame=requestAnimationFrame(tick);
    return ()=>cancelAnimationFrame(frame);
  },[award,total]);
  const active=award?.to===total;
  const label=(practice?'Practice Community Points':'Community Points')+': '+total.toLocaleString();
  const contents=<>
    <span ref={target} className="lh-wallet-icon"><PointCoin size={26}/></span>
    {active&&createPortal(<div ref={flight} className="lh-token-field" aria-hidden="true">{coinOrigins.map((_,i)=><i key={i}><PointCoin size={i%2?26:31}/></i>)}</div>,document.body)}
    <span><small>{practice?'Practice points':'Community Points'}</small><strong>{(active?count:total).toLocaleString()}</strong></span>
  </>;
  return onOpen?<button className="lh-header-wallet" aria-label={label} title={label} onClick={onOpen}>{contents}</button>
    :<span className="lh-header-wallet" aria-label={label}>{contents}</span>;
}

export function PointsRules() {
  return (
    <p className="lh-points-rules">
      Each verified volunteer minute adds one activity unit. Each verified event or goal adds 150 more. The cube-root score is rounded down to whole points, so the same shift earns fewer points as your total grows. After your first contribution, every verified shift adds one guaranteed point on top of that gain. Supplies earn separate credit and badges.
    </p>
  );
}

export function PointsBalance({impact}: {impact: Impact | null}) {
  const total = impact?.community_points ?? 0;
  const totalAnim = useCountUp(total, {startFromZero: true, durationMs: 950});
  const active = totalAnim.animating || totalAnim.delta > 0;
  const breakdown = [
    {label: 'Attendance activity units', value: impact?.activity_breakdown?.attendance ?? 0},
    {label: 'Volunteer minutes', value: impact?.activity_breakdown?.volunteer_time ?? 0},
    {label: 'Separate supply credits', value: impact?.points ?? 0},
  ];
  return (
    <section
      className={active ? 'lh-points-card lh-points-counting' : 'lh-points-card'}
      aria-label="Community Points balance">
      <div className="lh-points-balance">
        <PointCoin size={54} spinning={active} />
        <div>
          <h2>Community Points</h2>
          <div className="lh-points-total-row">
            <strong>{totalAnim.value.toLocaleString()}</strong>
            {totalAnim.delta > 0 && (
              <span key={totalAnim.pulseKey} className="lh-points-delta" aria-live="polite">
                +{totalAnim.delta.toLocaleString()} pts
              </span>
            )}
          </div>
        </div>
      </div>
      <dl className="lh-points-breakdown">
        {breakdown.map(row => (
          <div key={row.label}>
            <dt>{row.label}</dt>
            <dd>
              <AnimatedNumber value={row.value} startFromZero durationMs={800} />
            </dd>
          </div>
        ))}
      </dl>
      <PointsRules />
    </section>
  );
}
