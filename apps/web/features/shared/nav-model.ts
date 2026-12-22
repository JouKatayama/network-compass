// The left navigation as data. One place says which areas exist, where they lead and when they show.
// An area that has no route yet is not listed: a link that leads nowhere is worse than no link.

export type NavGroupId =
  "workspace" | "discover" | "enablement" | "preferences";

export type NavItemId =
  | "home"
  | "teamContext"
  | "communication"
  | "aiReview"
  | "workDesign"
  | "ruleEvolution"
  | "leadership"
  | "collaboration"
  | "tciAssets"
  | "decisionFlow"
  | "dfiPolicies"
  | "dfiAnalytics"
  | "dfiContinuity"
  | "myNetwork"
  | "networkHealth"
  | "discovery"
  | "connect"
  | "scout"
  | "recommendations"
  | "teamDesign"
  | "learningJournal"
  | "growthStudio"
  | "settings"
  | "governance"
  | "administration"
  | "privacy";

export interface NavItem {
  id: NavItemId;
  href: string;
  /** Pages under this prefix belong to the item (the item itself is "/" only for the home page). */
  prefix: string;
  children?: NavItem[];
}

export interface NavGroup {
  id: NavGroupId;
  items: NavItem[];
}

export interface NavFeatures {
  tci: boolean;
  dfi: boolean;
  dfiAnalytics?: boolean;
  journal?: boolean;
  growth?: boolean;
}

const HOME: NavItem = { href: "/", id: "home", prefix: "/" };

const TEAM_CONTEXT: NavItem = {
  children: [{ href: "/tci/assets", id: "tciAssets", prefix: "/tci/assets" }],
  href: "/tci",
  id: "teamContext",
  prefix: "/tci",
};
function decisionFlow(analytics: boolean): NavItem {
  return {
    children: [
      { href: "/dfi/policies", id: "dfiPolicies", prefix: "/dfi/policies" },
      {
        href: "/dfi/continuity",
        id: "dfiContinuity",
        prefix: "/dfi/continuity",
      },
      ...(analytics
        ? [
            {
              href: "/dfi/analytics",
              id: "dfiAnalytics" as const,
              prefix: "/dfi/analytics",
            },
          ]
        : []),
    ],
    href: "/dfi",
    id: "decisionFlow",
    prefix: "/dfi",
  };
}

const MY_NETWORK: NavItem = {
  children: [
    { href: "/network/health", id: "networkHealth", prefix: "/network/health" },
  ],
  href: "/network",
  id: "myNetwork",
  prefix: "/network",
};

const DISCOVERY: NavItem = {
  children: [
    {
      href: "/recommendations",
      id: "recommendations",
      prefix: "/recommendations",
    },
    { href: "/connect", id: "connect", prefix: "/connect" },
    { href: "/scout", id: "scout", prefix: "/scout" },
  ],
  href: "/people",
  id: "discovery",
  prefix: "/people",
};

const TEAM_DESIGN: NavItem = {
  // UI-32: always available. A synthetic sample, saved nowhere.
  children: [
    {
      href: "/team-design/work",
      id: "workDesign",
      prefix: "/team-design/work",
    },
  ],
  href: "/tste/scenarios",
  id: "teamDesign",
  prefix: "/tste",
};

const GROWTH_STUDIO: NavItem = {
  href: "/growth",
  id: "growthStudio",
  prefix: "/growth",
};

const LEARNING_JOURNAL: NavItem = {
  href: "/growth/journal",
  id: "learningJournal",
  prefix: "/growth/journal",
};

/** UI-18: always available. It reads fixed synthetic samples, saves nothing and asks no server. */
const AI_REVIEW: NavItem = {
  href: "/growth/review",
  id: "aiReview",
  prefix: "/growth/review",
};

/** UI-28: always available. Synthetic rules; the draft changes nothing and is saved nowhere. */
const RULE_EVOLUTION: NavItem = {
  href: "/team-improvement/rules",
  id: "ruleEvolution",
  prefix: "/team-improvement/rules",
};

/** UI-19: always available. The lead's own preparation; nothing about a member is read or kept. */
const LEADERSHIP: NavItem = {
  href: "/collaboration/leadership",
  id: "leadership",
  prefix: "/collaboration/leadership",
};

/** UI-24: always available. It saves nothing and asks no server. */
const COMMUNICATION: NavItem = {
  href: "/collaboration/communication",
  id: "communication",
  prefix: "/collaboration/communication",
};

/** UI-08: the ways of working together, with the drafting tools under it. Always available. */
const COLLABORATION: NavItem = {
  children: [COMMUNICATION, LEADERSHIP, RULE_EVOLUTION],
  href: "/collaboration",
  id: "collaboration",
  prefix: "/collaboration",
};

/** UI-36: the settings of this deployment, read only, beside the audit (UI-35). */
const GOVERNANCE: NavItem = {
  children: [{ href: "/admin", id: "administration", prefix: "/admin" }],
  href: "/governance",
  id: "governance",
  prefix: "/governance",
};

const SETTINGS: NavItem = {
  children: [
    { href: "/settings/privacy", id: "privacy", prefix: "/settings/privacy" },
  ],
  href: "/settings",
  id: "settings",
  prefix: "/settings",
};

/** Team Context, Decision Flow, Growth Studio and the Learning Journal appear only where this deployment has turned them on. */
export function navGroups(features: NavFeatures): NavGroup[] {
  return [
    {
      id: "workspace",
      items: [
        HOME,
        ...(features.tci ? [TEAM_CONTEXT] : []),
        ...(features.dfi ? [decisionFlow(features.dfiAnalytics === true)] : []),
        COLLABORATION,
      ],
    },
    { id: "discover", items: [MY_NETWORK, DISCOVERY] },
    {
      id: "enablement",
      items: [
        TEAM_DESIGN,
        ...(features.growth ? [GROWTH_STUDIO] : []),
        ...(features.journal ? [LEARNING_JOURNAL] : []),
        AI_REVIEW,
      ],
    },
    { id: "preferences", items: [GOVERNANCE, SETTINGS] },
  ];
}

function allItems(groups: NavGroup[]): NavItem[] {
  return groups.flatMap((g) =>
    g.items.flatMap((i) => [i, ...(i.children ?? [])]),
  );
}

function belongs(item: NavItem, pathname: string): boolean {
  if (item.prefix === "/") return pathname === "/";
  return pathname === item.prefix || pathname.startsWith(`${item.prefix}/`);
}

/**
 * The one item that is the page in view: the longest prefix that matches. A child page marks the
 * child, not its parent, so only one link carries aria-current.
 */
export function currentItem(
  groups: NavGroup[],
  pathname: string | null,
): NavItemId | null {
  if (!pathname) return null;
  let best: NavItem | null = null;
  for (const item of allItems(groups)) {
    if (
      belongs(item, pathname) &&
      (!best || item.prefix.length > best.prefix.length)
    ) {
      best = item;
    }
  }
  return best?.id ?? null;
}

/** An area is open when it or one of its children is the page in view. */
export function isInArea(item: NavItem, current: NavItemId | null): boolean {
  if (current === null) return false;
  return (
    item.id === current || (item.children ?? []).some((c) => c.id === current)
  );
}
