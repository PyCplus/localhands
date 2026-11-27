import React, { useId, useLayoutEffect, useRef, useState } from 'react';

const badges = {
  'first-step': ['#e9ffb7', '#9acd6d', '#2b5832', '#1d4c37'],
  regular: ['#fff2bd', '#edbc65', '#7e4e27', '#a66339'],
  'time-giver': ['#d4f8f7', '#78c8c7', '#1f535d', '#226165'],
  'helping-hands': ['#ffe3ad', '#eb9b77', '#7e392f', '#a84f44'],
  changemaker: ['#ede3ff', '#b7a0e3', '#4f3f76', '#654d94'],
  'community-pillar': ['#fff4ae', '#deb74f', '#725019', '#946218'],
  'first-help': ['#e1ffd5', '#84c99c', '#265840', '#317352'],
  'idea-to-action': ['#fff0a5', '#e9bf51', '#62501e', '#317352'],
  'neighbor-you-can-count-on': ['#ffe2eb', '#df9bad', '#70324b', '#83374f'],
  'community-builder': ['#e0f1ff', '#8bbbd3', '#2b4f69', '#2e5568'],
} as const;
type BadgeId = keyof typeof badges;

// The casting follows the motif: an arch for buildings, a shield for service,
// and a faceted coin for milestones. All share one enamel and metal treatment.
const castings = {
  arch: 'M48 6C68 6 84 22 84 42V58L64 74L48 80L32 74L12 58V42C12 22 28 6 48 6Z',
  shield: 'M48 5Q66 14 82 14L84 39Q84 63 48 80Q12 63 12 39L14 14Q30 14 48 5Z',
  coin: 'M38 6H58L76 16L85 33V51L75 68L58 78H38L21 68L11 51V33L20 16Z',
};
const castingByBadge: Record<BadgeId, keyof typeof castings> = {
  'first-step': 'coin',
  regular: 'arch',
  'time-giver': 'coin',
  'helping-hands': 'shield',
  changemaker: 'shield',
  'community-pillar': 'arch',
  'first-help': 'shield',
  'idea-to-action': 'coin',
  'neighbor-you-can-count-on': 'arch',
  'community-builder': 'arch',
};

function Emblem({ id }: { id: BadgeId }) {
  switch (id) {
    case 'first-step':
      return (
        <>
          <path d="M35 54C38 48 43 46 49 44" stroke="#6ea553" strokeWidth="2.5" strokeLinecap="round" fill="none" />
          <path d="M40 54V31M36 54H45" stroke="#1e4b38" strokeWidth="3" strokeLinecap="round" fill="none" />
          <path d="M41 31H56L61 36.5L56 42H41Z" fill="#ffd25e" stroke="#6f501f" strokeWidth="1.5" strokeLinejoin="round" />
          <path d="M46 36.5H54M51 34L54 36.5L51 39" fill="none" stroke="#6f501f" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
        </>
      );
    case 'regular':
      return (
        <>
          <path d="M34 41L48 30L62 41V54H34Z" fill="#fff6d4" stroke="#6a432d" strokeWidth="1.6" strokeLinejoin="round" />
          <path d="M31 42L48 28L65 42" fill="none" stroke="#a65236" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M44 54V44H52V54" fill="#638f6b" stroke="#365c45" strokeWidth="1.4" />
          <rect x="37" y="44" width="4" height="5" fill="#ebb552" />
          <rect x="55" y="44" width="4" height="5" fill="#ebb552" />
        </>
      );
    case 'time-giver':
      return (
        <>
          <path d="M44 25H52M48 25V29" fill="none" stroke="#1f535d" strokeWidth="2.6" strokeLinecap="round" />
          <circle cx="48" cy="43" r="14" fill="#2d797e" stroke="#1f535d" strokeWidth="1.6" />
          <circle cx="48" cy="43" r="10.5" fill="#ecfffc" stroke="#1f535d" strokeWidth="1.3" />
          <path d="M48 36V43L53.5 46" fill="none" stroke="#1f535d" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="48" cy="43" r="1.8" fill="#efa75d" />
        </>
      );
    case 'helping-hands':
      return (
        <>
          <path
            d="M36 39L34 31L40 29L43 39M42 39L47 28L53 30L50 39M51 39L56 32L61 35L58 39"
            fill="#f4d474"
            stroke="#754633"
            strokeWidth="1.4"
            strokeLinejoin="round"
          />
          <path d="M33 39H63L60 54H36Z" fill="#c7724c" stroke="#74392f" strokeWidth="1.6" strokeLinejoin="round" />
          <path d="M35 45H61" stroke="#f7b98b" strokeWidth="1.5" />
          <rect x="44" y="43" width="8" height="6" rx="1" fill="#fff0cc" stroke="#74392f" strokeWidth="1.3" />
        </>
      );
    case 'changemaker':
      return (
        <>
          <path d="M34 52C42 48 54 48 62 52V56H34Z" fill="#8165ab" stroke="#4f3f76" strokeWidth="1.5" strokeLinejoin="round" />
          <path d="M48 51V36" fill="none" stroke="#2c5645" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M48 43C38 43 34 37 34 30C43 30 48 35 48 43Z" fill="#a9d187" stroke="#2c5645" strokeWidth="1.4" />
          <path d="M48 38C49 30 54 26 62 26C61 34 56 38 48 38Z" fill="#63a880" stroke="#2c5645" strokeWidth="1.4" />
        </>
      );
    case 'community-pillar':
      return (
        <>
          <rect x="35" y="52" width="26" height="3.5" rx="1" fill="#9f6e2d" stroke="#5f4314" strokeWidth="1.3" />
          <path d="M34 36L48 26L62 36V39H34Z" fill="#e5ad55" stroke="#5f4314" strokeWidth="1.5" strokeLinejoin="round" />
          <rect x="37" y="39" width="4.5" height="13" fill="#fff4c4" stroke="#7b581d" strokeWidth="1.2" />
          <rect x="45.8" y="39" width="4.5" height="13" fill="#fff4c4" stroke="#7b581d" strokeWidth="1.2" />
          <rect x="54.5" y="39" width="4.5" height="13" fill="#fff4c4" stroke="#7b581d" strokeWidth="1.2" />
        </>
      );
    case 'first-help':
      return (
        <>
          <path
            d="M34 45C36 42 40 42 43 44L48 47L53 44C56 42 60 42 62 45C59 50 53 53 48 53C43 53 37 50 34 45Z"
            fill="#84c399"
            stroke="#2a5741"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
          <path
            d="M48 42C42 38 40 34 43 31C45 29 47 30 48 32C49 30 51 29 53 31C56 34 54 38 48 42Z"
            fill="#ed9976"
            stroke="#82463a"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
        </>
      );
    case 'idea-to-action':
      return (
        <>
          <path d="M43 48H53L51.5 55H44.5Z" fill="#639d76" stroke="#3f5734" strokeWidth="1.4" strokeLinejoin="round" />
          <path
            d="M43 48C43 44 38 42 38 36A10 10 0 1 1 58 36C58 42 53 44 53 48Z"
            fill="#ffe57f"
            stroke="#785920"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
          <path d="M48 46V37M44.5 34.5L48 37L51.5 34.5" fill="none" stroke="#785920" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </>
      );
    case 'neighbor-you-can-count-on':
      return (
        <>
          <path d="M34 43L42.5 35L48 40L53.5 35L62 43V54H34Z" fill="#fff2e2" stroke="#72334c" strokeWidth="1.5" strokeLinejoin="round" />
          <path d="M32 43.5L42.5 33.5L48 38.5L53.5 33.5L64 43.5" fill="none" stroke="#72334c" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          <path
            d="M48 51C44 48.2 42.5 45.8 44.5 44C46 42.6 47.4 43.4 48 44.8C48.6 43.4 50 42.6 51.5 44C53.5 45.8 52 48.2 48 51Z"
            fill="#b85d78"
            stroke="#72334c"
            strokeWidth="1.3"
          />
        </>
      );
    case 'community-builder':
      return (
        <>
          <rect x="35" y="48" width="26" height="6.5" rx="1.5" fill="#d5eff7" stroke="#2d5466" strokeWidth="1.4" />
          <rect x="38.5" y="41.5" width="19" height="6.5" rx="1.5" fill="#d5eff7" stroke="#2d5466" strokeWidth="1.4" />
          <rect x="42" y="35" width="12" height="6.5" rx="1.5" fill="#d5eff7" stroke="#2d5466" strokeWidth="1.4" />
          <path
            d="M48 25L49.5 28.2L53 28.7L50.5 31.1L51.1 34.5L48 32.9L44.9 34.5L45.5 31.1L43 28.7L46.5 28.2Z"
            fill="#ffd970"
            stroke="#7b5e27"
            strokeWidth="1.3"
            strokeLinejoin="round"
          />
        </>
      );
  }
}

export function BadgeArt({ id, size = 76, relief = false }: { id: string; size?: number; relief?: boolean }) {
  const uid = useId().replace(/:/g, '');
  const key = Object.hasOwn(badges, id) ? (id as BadgeId) : 'first-step';
  const [light, deep, ink, ribbon] = badges[key];
  const rim = castings[castingByBadge[key]];
  const paint = (part: string) => 'url(#' + uid + part + ')';
  return (
    <svg width={size} height={size} viewBox="0 0 96 96" aria-hidden="true" className="lh-badge-art">
      <defs>
        <linearGradient id={uid + 'gold'} x1=".15" y1="0" x2=".8" y2="1">
          <stop stopColor="#fff9d3" />
          <stop offset=".18" stopColor="#d3a95d" />
          <stop offset=".37" stopColor="#fff1ba" />
          <stop offset=".55" stopColor="#c59446" />
          <stop offset=".7" stopColor="#835629" />
          <stop offset=".88" stopColor="#fce4a0" />
          <stop offset="1" stopColor="#a67435" />
        </linearGradient>
        <radialGradient id={uid + 'enamel'} cx=".34" cy=".21" r=".83">
          <stop stopColor={light} />
          <stop offset=".63" stopColor={deep} />
          <stop offset="1" stopColor={ribbon} />
        </radialGradient>
        <linearGradient id={uid + 'silk'}>
          <stop stopColor={ink} />
          <stop offset=".42" stopColor={ribbon} />
          <stop offset=".57" stopColor={deep} />
          <stop offset="1" stopColor={ink} />
        </linearGradient>
      </defs>
      <g strokeLinejoin="round">
        <path d="M29 59L19 90L31 86L39 94L49 64M67 59L77 90L65 86L57 94L47 64" fill={paint('silk')} stroke={ink} strokeWidth="1.4" />
        <path d="M32 68L25 86M64 68L71 86" fill="none" stroke="#fae2a5" strokeWidth="1.2" />
        <path d={rim} transform="translate(0 2)" fill={ink} stroke={ink} strokeWidth="2" />
        <path d={rim} fill={paint('gold')} stroke="#6b502e" strokeWidth=".85" />
        <g transform="translate(48 42) scale(.885) translate(-48 -42)">
          <path d={rim} fill={ink} stroke="#fff2b9" strokeWidth="1" />
        </g>
        <circle cx="48" cy="42" r="24.3" fill={paint('enamel')} stroke={paint('gold')} strokeWidth="2" />
        <path d="M27.5 40A21 21 0 0 1 45 21.4" stroke="white" opacity=".64" strokeWidth=".85" fill="none" strokeLinecap="round" />
        <g transform="translate(48 42) scale(1.12) translate(-48 -42)">
          {!relief && <Emblem id={key} />}
        </g>
        <g fill={paint('gold')}>
          <path d="M48 9L49.7 12.8L53.4 14.4L49.7 16L48 19.4L46.3 16L42.6 14.4L46.3 12.8Z" />
          <path d="M44 69L48 66.2L52 69L48 72.8Z" />
          {[false, true].map((mirror) => (
            <g key={String(mirror)} transform={mirror ? 'translate(96 0) scale(-1 1)' : undefined}>
              <path d="M20 40Q27 47 24 52Q19 48 20 40ZM22 51Q30 54 30 59Q24 58 22 51ZM28 59Q36 60 38 65Q31 65 28 59Z" />
              <path d="M23 49Q25 59 39 66" fill="none" stroke="#e7c581" strokeWidth=".65" />
            </g>
          ))}
        </g>
      </g>
    </svg>
  );
}

// Build the solid rim from the same outline used to stamp the face. Only the
// full-screen award needs this geometry; collection thumbnails stay flat.
export function MintedBadge({id}: {id:string}) {
  const key = Object.hasOwn(badges,id) ? id as BadgeId : 'first-step';
  const outline = castings[castingByBadge[key]];
  const path = useRef<SVGPathElement>(null);
  const [walls,setWalls] = useState<React.CSSProperties[]>([]);
  useLayoutEffect(()=>{
    const curve=path.current!;
    const length=curve.getTotalLength();
    const facets=72;
    setWalls(Array.from({length:facets},(_,i)=>{
      const start=curve.getPointAtLength(length*i/facets);
      const end=curve.getPointAtLength(length*(i+1)/facets);
      const dx=end.x-start.x, dy=end.y-start.y;
      const angle=Math.atan2(dy,dx);
      return {
        left:start.x/96*100+'%',top:start.y/96*100+'%',
        width:'calc('+Math.hypot(dx,dy)/96*100+'% + .5px)',
        transform:'rotateZ('+angle+'rad) rotateX(-90deg)',
        backgroundColor:'hsl(39 48% '+(45+20*Math.cos(angle+.6))+'%)',
      };
    }));
  },[outline]);
  return <div className="lh-mint">
    <svg className="lh-mint-back" viewBox="0 0 96 96"><path ref={path} d={outline} fill="#aa824a" stroke="#edca82"/></svg>
    {walls.map((style,i)=><i className="lh-mint-edge" style={style} key={i}/>)}
    <BadgeArt id={id} size={400} relief/>
    <svg className="lh-mint-relief" viewBox="0 0 96 96"><g transform="translate(48 42) scale(1.12) translate(-48 -42)"><Emblem id={key}/></g></svg>
    <span className="lh-mint-glaze"/>
  </div>;
}
