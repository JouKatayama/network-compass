import type { ReactNode } from "react";

import type { NavItemId } from "./nav-model";

const stroke = {
  fill: "none",
  stroke: "currentColor",
  strokeLinecap: "round",
  strokeLinejoin: "round",
  strokeWidth: 1.4,
} as const;

const ICONS: Record<NavItemId, ReactNode> = {
  connect: (
    <>
      <path d="M12 20v-6m0 0V8m0 6h6m-6 0H6" {...stroke} />
      <circle cx="12" cy="5" r="2.5" {...stroke} />
    </>
  ),
  decisionFlow: (
    <>
      <circle cx="6" cy="6" r="2.4" />
      <circle cx="18" cy="12" r="2.4" />
      <circle cx="6" cy="18" r="2.4" />
      <path d="M8.2 7.2 15.8 10.8M8.2 16.8l7.6-3.6" strokeLinecap="round" />
    </>
  ),
  discovery: (
    <>
      <circle cx="9" cy="8" r="3" />
      <circle cx="17" cy="8" r="2.5" />
      <path d="M3 20c0-3.3 2.7-6 6-6h0c3.3 0 6 2.7 6 6" strokeLinecap="round" />
      <path d="M17 14c1.7 0 3 1.3 3 3v3" strokeLinecap="round" />
    </>
  ),
  home: (
    <>
      <path d="M3 12h18M3 6h18M3 18h18" {...stroke} />
      <circle cx="7" cy="6" fill="currentColor" r="1.5" stroke="none" />
      <circle cx="7" cy="12" fill="currentColor" r="1.5" stroke="none" />
      <circle cx="7" cy="18" fill="currentColor" r="1.5" stroke="none" />
    </>
  ),
  myNetwork: (
    <>
      <circle cx="12" cy="8" r="3" />
      <circle cx="6" cy="17" r="2.4" />
      <circle cx="18" cy="17" r="2.4" />
      <path d="m10.2 10.4-2.6 4.2m6.2-4.2 2.6 4.2M8.4 17h7.2" />
    </>
  ),
  networkHealth: (
    <>
      <path d="M12 2a10 10 0 1 0 0 20A10 10 0 0 0 12 2Z" {...stroke} />
      <path d="M8 12h2l2-4 2 8 2-4h2" {...stroke} />
    </>
  ),
  privacy: (
    <>
      <rect height="9" rx="1.5" width="14" x="5" y="11" {...stroke} />
      <path d="M8 11V8a4 4 0 0 1 8 0v3M12 14.5v2.5" {...stroke} />
    </>
  ),
  recommendations: (
    <>
      <path
        d="m12 3 2.4 5 5.6.8-4 3.9.9 5.5-4.9-2.6-4.9 2.6.9-5.5-4-3.9 5.6-.8Z"
        {...stroke}
      />
    </>
  ),
  dfiAnalytics: (
    <>
      <path d="M5 19V9M10 19V5M15 19v-7M20 19v-4" strokeLinecap="round" />
    </>
  ),
  dfiContinuity: (
    <>
      <path d="M4 7h6M4 12h6M4 17h6" {...stroke} />
      <path d="m14 7 3 3-3 3M14 15h6" {...stroke} />
    </>
  ),
  dfiPolicies: (
    <>
      <path
        d="M12 3 5 6v5c0 4.2 2.8 7.6 7 9 4.2-1.4 7-4.8 7-9V6l-7-3Z"
        {...stroke}
      />
      <path d="m9 12 2 2 4-4" {...stroke} />
    </>
  ),
  scout: (
    <>
      <circle cx="11" cy="11" r="7" {...stroke} />
      <path d="m16.5 16.5 3.5 3.5" {...stroke} />
      <path d="M11 8v6M8 11h6" {...stroke} />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
    </>
  ),
  governance: (
    <>
      <path
        d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6Z"
        strokeLinejoin="round"
      />
      <path d="m9 12 2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
    </>
  ),
  growthStudio: (
    <>
      <path d="M12 20V10" strokeLinecap="round" />
      <path d="M12 14c0-3 2-5 6-5 0 3-2 5-6 5Z" strokeLinejoin="round" />
      <path d="M12 11c0-3-2-5-6-5 0 3 2 5 6 5Z" strokeLinejoin="round" />
    </>
  ),
  learningJournal: (
    <>
      <path
        d="M6 4h11a1 1 0 0 1 1 1v15H7a1 1 0 0 1-1-1Z"
        strokeLinejoin="round"
      />
      <path d="M9 8h6M9 12h6M9 16h3" strokeLinecap="round" />
    </>
  ),
  administration: (
    <>
      <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
      <circle cx="9" cy="7" r="1.8" />
      <circle cx="15" cy="12" r="1.8" />
      <circle cx="8" cy="17" r="1.8" />
    </>
  ),
  collaboration: (
    <>
      <circle cx="8" cy="9" r="2.5" />
      <circle cx="16" cy="9" r="2.5" />
      <path
        d="M3.5 19c0-2.8 2-4.5 4.5-4.5s4.5 1.7 4.5 4.5M11.5 19c0-2.8 2-4.5 4.5-4.5s4.5 1.7 4.5 4.5"
        strokeLinecap="round"
      />
    </>
  ),
  leadership: (
    <>
      <circle cx="12" cy="7" r="3" />
      <path d="M6 20c0-3.5 2.7-6 6-6s6 2.5 6 6" strokeLinecap="round" />
      <path d="M12 14v3" strokeLinecap="round" />
    </>
  ),
  ruleEvolution: (
    <>
      <path d="M6 4h9l3 3v13H6Z" strokeLinejoin="round" />
      <path
        d="M9 11h6M9 15h3M14 15l1.5 1.5L18 14"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </>
  ),
  workDesign: (
    <>
      <rect height="16" rx="1.5" width="16" x="4" y="4" />
      <path d="M12 4v16M4 12h16" strokeLinecap="round" />
    </>
  ),
  aiReview: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path
        d="m20 20-4.5-4.5M8.5 11l2 2 3.5-3.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </>
  ),
  communication: (
    <>
      <path d="M4 5h16v10H9l-5 4Z" strokeLinejoin="round" />
      <path d="M8 9h8M8 12h5" strokeLinecap="round" />
    </>
  ),
  tciAssets: (
    <>
      <rect height="7" rx="1.5" width="7" x="4" y="4" />
      <rect height="7" rx="1.5" width="7" x="13" y="4" />
      <rect height="7" rx="1.5" width="7" x="4" y="13" />
      <path d="M13 16.5h7" strokeLinecap="round" />
    </>
  ),
  teamContext: (
    <>
      <path d="M5 4h10l4 4v12H5Z" strokeLinejoin="round" />
      <path d="M15 4v4h4M8 12h8M8 16h6" strokeLinecap="round" />
    </>
  ),
  teamDesign: (
    <>
      <rect height="6" rx="1.5" width="8" x="3" y="4" />
      <rect height="6" rx="1.5" width="8" x="13" y="4" />
      <rect height="6" rx="1.5" width="8" x="8" y="14" />
      <path d="M7 10v2h10v-2M12 12v2" strokeLinecap="round" />
    </>
  ),
};

export function NavIcon({ id }: { id: NavItemId }) {
  return (
    <svg aria-hidden="true" fill="none" viewBox="0 0 24 24">
      {ICONS[id]}
    </svg>
  );
}
