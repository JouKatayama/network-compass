"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useSyncExternalStore, type ReactNode } from "react";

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
import { fetchTciFeatures } from "../../lib/api/tci";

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

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg aria-hidden="true" fill="none" viewBox="0 0 24 24">
      {children}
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

export function AppRail() {
  const pathname = usePathname();
  const { locale, toggle } = useLocale();
  const t = useT();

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
  const loginError = useLoginError();
  const [dismissedError, setDismissedError] = useState(false);

  const initials = me ? getInitials(me.displayName) : "";

  const leave = async () => {
    // A full reload, so nothing cached for the person who just left stays on the screen.
    if (await signOut()) window.location.reload();
  };

  return (
    <aside aria-label="メインナビゲーション" className="app-rail">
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

      <nav>
        <Link
          aria-current={pathname === "/" ? "page" : undefined}
          className="rail-link"
          href="/"
        >
          <Icon>
            <path
              d="M3 12h18M3 6h18M3 18h18"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.4"
            />
            <circle cx="7" cy="6" fill="currentColor" r="1.5" stroke="none" />
            <circle cx="7" cy="12" fill="currentColor" r="1.5" stroke="none" />
            <circle cx="7" cy="18" fill="currentColor" r="1.5" stroke="none" />
          </Icon>
          <span>{t(nav.home)}</span>
        </Link>

        <Link
          aria-current={pathname === "/network" ? "page" : undefined}
          className="rail-link"
          href="/network"
        >
          <Icon>
            <circle cx="12" cy="8" r="3" />
            <circle cx="6" cy="17" r="2.4" />
            <circle cx="18" cy="17" r="2.4" />
            <path d="m10.2 10.4-2.6 4.2m6.2-4.2 2.6 4.2M8.4 17h7.2" />
          </Icon>
          <span>{t(nav.myNetwork)}</span>
        </Link>

        {tciFeatures?.tci ? (
          <Link
            aria-current={pathname === "/tci" ? "page" : undefined}
            className="rail-link"
            href="/tci"
          >
            <Icon>
              <path d="M5 4h10l4 4v12H5Z" strokeLinejoin="round" />
              <path d="M15 4v4h4M8 12h8M8 16h6" strokeLinecap="round" />
            </Icon>
            <span>{t(nav.teamContext)}</span>
          </Link>
        ) : null}

        {dfiFeatures?.dfi ? (
          <Link
            aria-current={pathname === "/dfi" ? "page" : undefined}
            className="rail-link"
            href="/dfi"
          >
            <Icon>
              <circle cx="6" cy="6" r="2.4" />
              <circle cx="18" cy="12" r="2.4" />
              <circle cx="6" cy="18" r="2.4" />
              <path
                d="M8.2 7.2 15.8 10.8M8.2 16.8l7.6-3.6"
                strokeLinecap="round"
              />
            </Icon>
            <span>{t(nav.decisionFlow)}</span>
          </Link>
        ) : null}

        <Link
          aria-current={pathname?.startsWith("/tste") ? "page" : undefined}
          className="rail-link"
          href="/tste/scenarios"
        >
          <Icon>
            <rect height="6" rx="1.5" width="8" x="3" y="4" />
            <rect height="6" rx="1.5" width="8" x="13" y="4" />
            <rect height="6" rx="1.5" width="8" x="8" y="14" />
            <path d="M7 10v2h10v-2M12 12v2" strokeLinecap="round" />
          </Icon>
          <span>{t(nav.teamDesign)}</span>
        </Link>

        <Link
          aria-current={pathname === "/connect" ? "page" : undefined}
          className="rail-link"
          href="/connect"
        >
          <Icon>
            <path
              d="M12 20v-6m0 0V8m0 6h6m-6 0H6"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="1.4"
            />
            <circle
              cx="12"
              cy="5"
              fill="none"
              r="2.5"
              stroke="currentColor"
              strokeWidth="1.4"
            />
          </Icon>
          <span>{t(nav.connect)}</span>
        </Link>

        <Link
          aria-current={pathname === "/people" ? "page" : undefined}
          className="rail-link"
          href="/people"
        >
          <Icon>
            <circle cx="9" cy="8" r="3" />
            <circle cx="17" cy="8" r="2.5" />
            <path
              d="M3 20c0-3.3 2.7-6 6-6h0c3.3 0 6 2.7 6 6"
              strokeLinecap="round"
            />
            <path d="M17 14c1.7 0 3 1.3 3 3v3" strokeLinecap="round" />
          </Icon>
          <span>{t(nav.findPeople)}</span>
        </Link>

        <Link
          aria-current={pathname === "/scout" ? "page" : undefined}
          className="rail-link"
          href="/scout"
        >
          <Icon>
            <circle
              cx="11"
              cy="11"
              fill="none"
              r="7"
              stroke="currentColor"
              strokeWidth="1.4"
            />
            <path
              d="m16.5 16.5 3.5 3.5"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="1.4"
            />
            <path
              d="M11 8v6M8 11h6"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="1.4"
            />
          </Icon>
          <span>{t(nav.scout)}</span>
        </Link>

        <Link
          aria-current={pathname === "/network/health" ? "page" : undefined}
          className="rail-link"
          href="/network/health"
        >
          <Icon>
            <path
              d="M12 2a10 10 0 1 0 0 20A10 10 0 0 0 12 2Z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.4"
            />
            <path
              d="M8 12h2l2-4 2 8 2-4h2"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.4"
            />
          </Icon>
          <span>{t(nav.networkHealth)}</span>
        </Link>

        <Link
          aria-current={pathname === "/settings" ? "page" : undefined}
          className="rail-link"
          href="/settings"
        >
          <Icon>
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
          </Icon>
          <span>{t(nav.settings)}</span>
        </Link>
      </nav>

      {/* Language toggle */}
      <button
        aria-label={locale === "ja" ? "Switch to English" : "日本語に切り替え"}
        className="locale-toggle"
        onClick={toggle}
        type="button"
      >
        <span className={locale === "ja" ? "locale-active" : "locale-inactive"}>
          JP
        </span>
        <span className="locale-sep">/</span>
        <span className={locale === "en" ? "locale-active" : "locale-inactive"}>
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
    </aside>
  );
}
