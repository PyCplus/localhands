import React, {useId} from 'react';

export default function BrandMark({size = 36}: {size?: number}) {
  const uid = useId().replace(/:/g, '');
  const bgId = `lh-bg-${uid}`;
  const leafLId = `lh-ll-${uid}`;
  const leafRId = `lh-lr-${uid}`;
  const handRId = `lh-hr-${uid}`;

  return (
    <svg
      className="lh-brand-mark"
      viewBox="0 0 64 64"
      width={size}
      height={size}
      fill="none"
      aria-hidden="true">
      <defs>
        <linearGradient id={bgId} x1="8" y1="4" x2="56" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#357956" />
          <stop offset="100%" stopColor="#1d4934" />
        </linearGradient>
        <linearGradient id={leafLId} x1="18" y1="14" x2="32" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#b7e99f" />
          <stop offset="100%" stopColor="#69b879" />
        </linearGradient>
        <linearGradient id={leafRId} x1="46" y1="12" x2="32" y2="27" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#e5f4b7" />
          <stop offset="100%" stopColor="#87cd85" />
        </linearGradient>
        <linearGradient id={handRId} x1="28" y1="36" x2="51" y2="49" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#f2d996" />
          <stop offset="100%" stopColor="#d4ad5b" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${bgId})`} />
      <rect x="3" y="3" width="58" height="58" rx="15" stroke="#8ed1a7" strokeOpacity="0.28" strokeWidth="1.2" />
      <path d="M32 39V22" stroke="#eff9de" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M32 29C25.5 29 19 24 19 15.5C26.5 15.5 32 20.5 32 29Z" fill={`url(#${leafLId})`} />
      <path d="M32 25C32 16.5 38 11.5 45.5 12C45 20 39 25 32 25Z" fill={`url(#${leafRId})`} />
      <circle cx="32" cy="13.5" r="2.1" fill="#f7e6ad" />
      <path
        d="M13 38C12.5 32.5 16.5 29.5 20.5 32.5C24.5 35.5 27 40 32.5 41.5C36 42.5 39.5 44.5 38.5 48C34 50.5 26 50.5 20 46.8C15.8 44.2 13.4 41.2 13 38Z"
        fill="#f8f4e8"
      />
      <path
        d="M51 38C51.5 32.5 47.5 29.5 43.5 32.5C39.5 35.5 37 40 31.5 41.5C28 42.5 25 44.8 26 48.2C30.5 50.6 38.5 50.5 44 46.8C48.2 44.2 50.6 41.2 51 38Z"
        fill={`url(#${handRId})`}
        fillOpacity="0.96"
      />
    </svg>
  );
}
