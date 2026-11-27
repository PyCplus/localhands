import React, {useId} from 'react';

export default function CoordinationArt() {
  const uid = useId().replace(/:/g, '');
  const panelGrad = `coord-bg-${uid}`;
  const arrowId = `coord-arr-${uid}`;

  return (
    <svg
      className="coordination-art"
      viewBox="0 0 320 180"
      fill="none"
      aria-hidden="true">
      <defs>
        <linearGradient id={panelGrad} x1="16" y1="14" x2="304" y2="166" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#eef4e4" />
          <stop offset="100%" stopColor="#dfead1" />
        </linearGradient>
        <marker
          id={arrowId}
          viewBox="0 0 8 8"
          refX="6.5"
          refY="4"
          markerWidth="5"
          markerHeight="5"
          orient="auto">
          <path d="M1.5 1.5L6.5 4L1.5 6.5" stroke="#4f7c5c" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" fill="none" />
        </marker>
      </defs>

      {/* Soft graph backdrop */}
      <rect x="12" y="14" width="296" height="152" rx="14" fill={`url(#${panelGrad})`} stroke="#cad8b8" strokeWidth="1.2" />

      {/* DAG Bezier edges connecting step 1 -> step 2a/2b -> step 3 */}
      <path
        d="M98 88C118 88 118 52 136 52"
        stroke="#4f7c5c"
        strokeWidth="2"
        markerEnd={`url(#${arrowId})`}
      />
      <path
        d="M98 92C118 92 118 128 136 128"
        stroke="#7b997c"
        strokeWidth="1.8"
        strokeDasharray="4 3"
        markerEnd={`url(#${arrowId})`}
      />
      <path
        d="M214 52C232 52 232 84 246 84"
        stroke="#4f7c5c"
        strokeWidth="2"
        markerEnd={`url(#${arrowId})`}
      />
      <path
        d="M214 128C232 128 232 96 246 96"
        stroke="#7b997c"
        strokeWidth="1.8"
        markerEnd={`url(#${arrowId})`}
      />

      {/* Node 1: Plan Step 01 (Completed) */}
      <rect x="24" y="64" width="74" height="52" rx="9" fill="#ffffff" stroke="#7aa37d" strokeWidth="1.5" />
      <rect x="32" y="72" width="26" height="7" rx="3.5" fill="#d3e7cf" />
      <circle cx="85" cy="75.5" r="5.5" fill="#327350" />
      <path d="M82.5 75.5L84.3 77.3L87.8 73.8" stroke="#ffffff" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="32" y="86" width="52" height="6" rx="3" fill="#46694e" />
      <rect x="32" y="97" width="38" height="5" rx="2.5" fill="#9fb59a" />

      {/* Node 2A: Confirmed Volunteer */}
      <rect x="138" y="28" width="76" height="48" rx="9" fill="#ffffff" stroke="#4f7c5c" strokeWidth="1.5" />
      <circle cx="151" cy="43" r="6" fill="#2e5d45" />
      <rect x="162" y="39" width="42" height="6" rx="3" fill="#3a5d47" />
      <rect x="145" y="57" width="48" height="5" rx="2.5" fill="#9fb59a" />
      <rect x="197" y="55" width="10" height="10" rx="5" fill="#e5c879" />

      {/* Node 2B: Recovery / Open Place */}
      <rect x="138" y="104" width="76" height="48" rx="9" fill="#fcf8eb" stroke="#c9a55c" strokeWidth="1.5" />
      <circle cx="151" cy="119" r="6" fill="#d9ab57" />
      <rect x="162" y="115" width="40" height="6" rx="3" fill="#6d562d" />
      <rect x="145" y="133" width="56" height="5" rx="2.5" fill="#c9b489" />

      {/* Node 3: Verified Outcome */}
      <rect x="248" y="64" width="48" height="52" rx="9" fill="#2e5d45" />
      <circle cx="272" cy="83" r="9" fill="#f3d47d" />
      <path d="M268 83L271 86L276.5 80.5" stroke="#244a35" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="256" y="99" width="32" height="5" rx="2.5" fill="#cbe2c7" />
    </svg>
  );
}
