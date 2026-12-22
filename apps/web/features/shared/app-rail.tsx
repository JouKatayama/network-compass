"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  useEffect,
  useId,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

import { useLocale, useT } from "../../lib/i18n/locale-context";
import { nav, session } from "../../lib/i18n/translations";
import { fetchDfiFeatures } from "../../lib/api/dfi";
import { fetchMe } from "../../lib/api/me";
import {
  fetchSessionStatus,
  loginErrorFrom,
  signOut,
  type LoginErrorCode,
} from "../../lib/api/session";
import { fetchGrowthFeatures } from "../../lib/api/growth";
import { fetchJournalFeatures } from "../../lib/api/journal";
import { fetchTciFeatures } from "../../lib/api/tci";
import { NavIcon } from "./nav-icons";
import {
  currentItem,
  isInArea,
  navGroups,
  type NavGroupId,
  type NavItem,
  type NavItemId,
} from "./nav-model";

function watchAddress(onChange: () => void): () => void {
  window.addEventListener("popstate", onChange);
  return () => window.removeEventListener("popstate", onChange);
}

// The sign-in route sends a failed attempt back to "/" with a short reason on the address.
function useLoginError(): LoginErrorCode | null {
  return useSyncExternalStore(
    watchAddress,
    () => loginErrorFrom(window.location.search),
    () => null,
  );
}

function CompassMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32">
      <circle cx="16" cy="16" fill="none" r="11.5" />
      <path d="m19.5 12.5-2.1 4.9-4.9 2.1 2.1-4.9 4.9-2.1Z" />
    </svg>
  );
}

function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

const ITEM_LABEL: Record<NavItemId, keyof typeof nav> = {
  aiReview: "aiReview",
  workDesign: "workDesign",
  ruleEvolution: "ruleEvolution",
  leadership: "leadership",
  collaboration: "collaboration",
  communication: "communication",
  connect: "connect",
  decisionFlow: "decisionFlow",
  dfiAnalytics: "dfiAnalytics",
  dfiContinuity: "dfiContinuity",
  dfiPolicies: "dfiPolicies",
  governance: "governance",
  administration: "administration",
  discovery: "discovery",
  home: "home",
  growthStudio: "growthStudio",
  learningJournal: "learningJournal",
  myNetwork: "myNetwork",
  networkHealth: "networkHealth",
  privacy: "privacy",
  recommendations: "recommendations",
  scout: "scout",
  settings: "settings",
  tciAssets: "tciAssets",
  teamContext: "teamContext",
  teamDesign: "teamDesign",
};

const GROUP_LABEL: Record<NavGroupId, keyof typeof nav> = {
  discover: "groupDiscover",
  enablement: "groupEnablement",
  preferences: "groupPreferences",
  workspace: "groupWorkspace",
};

export function AppRail() {
  const pathname = usePathname();
  const { locale, toggle } = useLocale();
  const t = useT();
  const menuId = useId();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);

  const { data: me } = useQuery({
    queryFn: ({ signal }) => fetchMe(signal),
    queryKey: ["me"],
    staleTime: 5 * 60 * 1000,
  });

  const { data: sessionStatus } = useQuery({
    queryFn: ({ signal }) => fetchSessionStatus(signal),
    queryKey: ["session-status"],
    retry: false,
    staleTime: 60 * 1000,
  });
  // A feature this deployment has not turned on has no link here and no route behind it.
  const { data: tciFeatures } = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["features", "tci"],
    staleTime: 5 * 60 * 1000,
  });
  const { data: dfiFeatures } = useQuery({
    queryFn: ({ signal }) => fetchDfiFeatures(signal),
    queryKey: ["features", "dfi"],
    staleTime: 5 * 60 * 1000,
  });
  const { data: journalFeatures } = useQuery({
    queryFn: ({ signal }) => fetchJournalFeatures(signal),
    queryKey: ["features", "journal"],
    staleTime: 5 * 60 * 1000,
  });
  const { data: growthFeatures } = useQuery({
    queryFn: ({ signal }) => fetchGrowthFeatures(signal),
    queryKey: ["features", "growth"],
    staleTime: 5 * 60 * 1000,
  });
  const loginError = useLoginError();
  const [dismissedError, setDismissedError] = useState(false);

  const groups = navGroups({
    dfi: dfiFeatures?.dfi === true,
    dfiAnalytics: dfiFeatures?.analytics === true,
    growth: growthFeatures?.growth === true,
    journal: journalFeatures?.journal === true,
    tci: tciFeatures?.tci === true,
  });
  const current = currentItem(groups, pathname);

  // On a narrow screen the links sit in a drawer: Escape closes it and gives focus back.
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
        menuButton.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const initials = me ? getInitials(me.displayName) : "";

  const leave = async () => {
    // A full reload, so nothing cached for the person who just left stays on the screen.
    if (await signOut()) window.location.reload();
  };

  const link = (item: NavItem, child: boolean) => (
    <Link
      aria-current={current === item.id ? "page" : undefined}
      className={child ? "rail-link rail-link--child" : "rail-link"}
      href={item.href}
      key={item.id}
      onClick={() => setMenuOpen(false)}
      title={t(nav[ITEM_LABEL[item.id]])}
    >
      <NavIcon id={item.id} />
      <span className="rail-label">{t(nav[ITEM_LABEL[item.id]])}</span>
    </Link>
  );

  return (
    <aside
      aria-label="メインナビゲーション"
      className="app-rail"
      data-menu-open={menuOpen ? "true" : "false"}
    >
      <div className="brand-mark" title="Network Compass">
        <div className="brand-mark-icon">
          <CompassMark />
        </div>
        <div className="brand-mark-text-wrap">
          <span className="brand-mark-text">
            Network
            <br />
            Compass
          </span>
          <span className="brand-mark-sub">Accenture Japan</span>
        </div>
      </div>

      {/* Outside the menu body: the reason must stay visible while the menu is closed. */}
      {loginError && !dismissedError && (
        <p className="session-error" role="alert">
          <span>{t(session[loginError])}</span>
          <button
            aria-label={t(session.dismiss)}
            className="session-error-close"
            onClick={() => setDismissedError(true)}
            type="button"
          >
            ×
          </button>
        </p>
      )}

      <button
        aria-controls={menuId}
        aria-expanded={menuOpen}
        aria-label={t(menuOpen ? nav.menuClose : nav.menuOpen)}
        className="rail-menu-button"
        onClick={() => setMenuOpen((open) => !open)}
        ref={menuButton}
        type="button"
      >
        <svg aria-hidden="true" fill="none" viewBox="0 0 24 24">
          <path
            d={menuOpen ? "m6 6 12 12M18 6 6 18" : "M4 7h16M4 12h16M4 17h16"}
            stroke="currentColor"
            strokeLinecap="round"
            strokeWidth="1.6"
          />
        </svg>
      </button>

      <div className="rail-body" id={menuId}>
        <nav>
          {groups.map((group) => (
            <div
              aria-labelledby={`${menuId}-${group.id}`}
              className="rail-group"
              key={group.id}
              role="group"
            >
              <p className="rail-group-label" id={`${menuId}-${group.id}`}>
                {t(nav[GROUP_LABEL[group.id]])}
              </p>
              {group.items.map((item) => (
                <div
                  className="rail-area"
                  data-open={isInArea(item, current) ? "true" : undefined}
                  key={item.id}
                >
                  {link(item, false)}
                  {item.children?.map((child) => link(child, true))}
                </div>
              ))}
            </div>
          ))}
        </nav>

        {/* Language toggle */}
        <button
          aria-label={
            locale === "ja" ? "Switch to English" : "日本語に切り替え"
          }
          className="locale-toggle"
          onClick={toggle}
          type="button"
        >
          <span
            className={locale === "ja" ? "locale-active" : "locale-inactive"}
          >
            JP
          </span>
          <span className="locale-sep">/</span>
          <span
            className={locale === "en" ? "locale-active" : "locale-inactive"}
          >
            EN
          </span>
        </button>

        {sessionStatus?.login &&
          (sessionStatus.signedIn ? (
            <button className="session-action" onClick={leave} type="button">
              {t(session.logout)}
            </button>
          ) : (
            <a
              className="session-action"
              href={`/api/session/login?returnTo=${encodeURIComponent(pathname ?? "/")}`}
            >
              {t(session.login)}
            </a>
          ))}

        <div
          aria-label={me ? `${me.displayName}のプロフィール` : "プロフィール"}
          className="user-identity"
        >
          <div
            className="user-identity-avatar"
            style={
              me?.avatarUrl
                ? {
                    backgroundImage: `url(${me.avatarUrl})`,
                    backgroundPosition: "center",
                    backgroundSize: "cover",
                  }
                : undefined
            }
          >
            {!me?.avatarUrl && <span>{initials || "ME"}</span>}
          </div>
          <div className="user-identity-text">
            <p className="user-identity-name">{me?.displayName ?? "—"}</p>
            <p className="user-identity-dept">
              {me?.organization?.name ?? me?.role ?? ""}
            </p>
          </div>
          <svg
            aria-hidden="true"
            className="user-identity-chevron"
            fill="none"
            viewBox="0 0 24 24"
          >
            <path
              d="m6 9 6 6 6-6"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.5"
            />
          </svg>
        </div>
      </div>
    </aside>
  );
}
