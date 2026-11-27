import React, { useId } from 'react';

export type LandingScene = 'need' | 'offer' | 'coordinate' | 'result' | 'volunteer' | 'organize' | 'neighbor';

export default function LandingIllustration({ scene }: { scene: LandingScene }) {
  const id = useId();
  const artwork = {
    need: <>
      <path className="scene-guide" d="M12 59h136M36 23l24 71m60-76L95 94M24 77l114-36M34 37l100 42" />
      <circle className="scene-node" cx="35" cy="59" r="4" />
      <circle className="scene-node" cx="124" cy="59" r="4" />
      <ellipse className="scene-accent" cx="80" cy="77" rx="17" ry="6" />
      <path className="scene-paper" d="M80 24a19 19 0 0 0-19 19c0 14 19 31 19 31s19-17 19-31a19 19 0 0 0-19-19Z" />
      <circle className="scene-accent" cx="80" cy="43" r="7" />
    </>,
    offer: <>
      <path className="scene-guide" d="M32 35c0 28 20 33 48 43 28-10 48-15 48-43" />
      <circle className="scene-paper" cx="33" cy="35" r="15" />
      <path d="M33 27v8l5 3" />
      <circle className="scene-paper" cx="127" cy="35" r="15" />
      <path d="M120 35h14m-7-7v14" />
      <path className="scene-paper" d="m80 39 22 11v24L80 85 58 74V50Z" />
      <path d="m58 50 22 11 22-11M80 61v24M70 44l22 11v9" />
      <path className="scene-gold" d="m91 72 5-2v4l-5 2Z" />
    </>,
    coordinate: <>
      <path className="scene-guide" d="M32 37c25 0 28 21 48 21s23-21 48-21m-48-9v59" />
      <circle className="scene-paper" cx="30" cy="37" r="13" />
      <path d="M24 41c0-5 12-5 12 0m-4-8a2 2 0 1 0-4 0 2 2 0 0 0 4 0Z" />
      <circle className="scene-paper" cx="130" cy="37" r="13" />
      <path d="m130 31 6 3v7l-6 3-6-3v-7Zm-6 3 6 3 6-3" />
      <circle className="scene-node" cx="80" cy="22" r="7" />
      <circle className="scene-node" cx="80" cy="87" r="5" />
      <rect className="scene-accent" x="60" y="41" width="40" height="34" rx="9" />
      <path d="M71 53h18m-18 6h18m-18 6h10" />
    </>,
    result: <>
      <path className="scene-guide" d="M38 55H22m20-19-12-8m12 46-12 8m92-27h16m-20-19 12-8m-12 46 12 8" />
      <circle className="scene-paper" cx="80" cy="55" r="29" />
      <circle className="scene-gold" cx="80" cy="55" r="20" />
      <path d="m71 55 6 6 12-13" />
      <circle className="scene-node" cx="34" cy="55" r="3" />
      <circle className="scene-node" cx="126" cy="55" r="3" />
    </>,
    volunteer: <>
      <path className="scene-guide" d="M39 49q41-46 82 0M39 58q41 45 82 0" />
      <circle className="scene-paper" cx="44" cy="51" r="22" />
      <circle className="scene-paper" cx="116" cy="51" r="22" />
      <path d="M33 61c0-10 22-10 22 0m50 0c0-10 22-10 22 0" />
      <circle className="scene-accent" cx="44" cy="45" r="5" />
      <circle className="scene-accent" cx="116" cy="45" r="5" />
      <path className="scene-gold" d="M80 70c-4-4-13-9-13-16a7 7 0 0 1 13-3 7 7 0 0 1 13 3c0 7-9 12-13 16Z" />
    </>,
    organize: <>
      <path className="scene-guide" d="M21 57h33m52 0h33M32 57v21m96-21v21" />
      <circle className="scene-node" cx="32" cy="79" r="5" />
      <circle className="scene-node" cx="128" cy="79" r="5" />
      <rect className="scene-paper" x="54" y="26" width="52" height="60" rx="7" />
      <rect className="scene-accent" x="67" y="20" width="26" height="11" rx="4" />
      <path d="m64 48 3 3 5-6m6 4h17m-31 15 3 3 5-6m6 4h17" />
    </>,
    neighbor: <>
      <path className="scene-guide" d="M36 59q44 57 88 0M36 58q44-48 88 0" />
      <path className="scene-paper" d="M23 60V45l13-11 13 11v15Zm88 0V45l13-11 13 11v15Z" />
      <path className="scene-accent" d="M62 68V47l18-16 18 16v21Z" />
      <path d="M33 60v-9h6v9m37 8V55h8v13m37-8v-9h6v9" />
      <circle className="scene-gold" cx="80" cy="82" r="5" />
    </>,
  };

  return (
    <svg className="landing-art" width="160" height="104" viewBox="0 0 160 104" aria-hidden="true">
      <defs>
        <pattern id={id} width="8" height="8" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="0.8" className="scene-dot" />
        </pattern>
      </defs>
      <rect className="scene-field" x="4" y="8" width="152" height="88" rx="44" />
      <rect x="4" y="8" width="152" height="88" rx="44" fill={`url(#${id})`} />
      <g className="scene-drawing">{artwork[scene]}</g>
    </svg>
  );
}
