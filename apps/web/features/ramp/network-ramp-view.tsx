"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { fetchNetworkRamp } from "../../lib/api/network-ramp";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { ramp as rampT } from "../../lib/i18n/translations";
import { AppRail } from "../shared/app-rail";

const REASON_LABELS_JA: Record<string, string> = {
  ORG_PROXIMITY: "同じ組織",
  COMMON_COMMUNITY: "共通コミュニティ",
};

const REASON_LABELS_EN: Record<string, string> = {
  ORG_PROXIMITY: "Same org",
  COMMON_COMMUNITY: "Shared community",
};

export function NetworkRampView() {
  const router = useRouter();
  const { locale } = useLocale();
  const t = useT();
  const reasonLabels = locale === "ja" ? REASON_LABELS_JA : REASON_LABELS_EN;

  const { data, isLoading, isError, refetch } = useQuery({
    queryFn: ({ signal }) => fetchNetworkRamp(signal),
    queryKey: ["network-ramp"],
  });

  useEffect(() => {
    if (data && !data.eligible) {
      router.replace("/");
    }
  }, [data, router]);

  if (isLoading) {
    return (
      <div className="app-shell">
        <AppRail />
        <main className="ramp-page">
          <div
            aria-busy="true"
            aria-label={t(rampT.loading)}
            className="home-state"
          >
            <div className="loading-orbit">
              <span />
              <span />
              <span />
              <span />
            </div>
            <p>{t(rampT.loading)}</p>
          </div>
        </main>
      </div>
    );
  }

  if (isError) {
    // A failure is said as a failure, with the rail to go elsewhere (FR-NET-07.5).
    return (
      <div className="app-shell">
        <AppRail />
        <main className="ramp-page">
          <div className="home-state" role="alert">
            <p>{t(rampT.loadFailed)}</p>
            <button onClick={() => void refetch()} type="button">
              {t(rampT.retry)}
            </button>
          </div>
        </main>
      </div>
    );
  }

  if (!data?.eligible) {
    return null;
  }

  return (
    <div className="app-shell">
      <AppRail />
      <main className="ramp-page">
        <header className="home-header">
          <p className="page-kicker">{t(rampT.kicker)}</p>
          <h1>{t(rampT.title)}</h1>
          {data.phaseLabel && (
            <span className="ramp-phase-badge" role="status">
              {data.phaseLabel}
            </span>
          )}
        </header>

        {data.insight && (
          <div
            className="insight-card"
            role="note"
            aria-label={
              locale === "ja" ? "ネットワークインサイト" : "Network insights"
            }
          >
            <p className="insight-text">{data.insight}</p>
          </div>
        )}

        {data.recommendations.length > 0 && (
          <section aria-labelledby="ramp-recs-heading" className="rec-section">
            <h2 className="rec-section-heading" id="ramp-recs-heading">
              {t(rampT.section)}
            </h2>
            <ul
              className="rec-list"
              aria-label={
                locale === "ja"
                  ? "RAMPレコメンデーション"
                  : "RAMP recommendations"
              }
            >
              {data.recommendations.map((rec) => {
                const initials = rec.person.displayName
                  .split(/\s+/)
                  .map((w) => w[0] ?? "")
                  .slice(0, 2)
                  .join("")
                  .toUpperCase();
                return (
                  <li key={rec.person.personId}>
                    <article className="ramp-card">
                      <div aria-hidden="true" className="ramp-card-avatar">
                        <span>{initials}</span>
                      </div>
                      <div className="ramp-card-body">
                        <p className="ramp-card-name">
                          {rec.person.displayName}
                        </p>
                        {rec.person.role && (
                          <p className="ramp-card-role">{rec.person.role}</p>
                        )}
                        <div className="ramp-card-codes">
                          {rec.reasonCodes.map((code) => (
                            <span className="ramp-reason-code" key={code}>
                              {reasonLabels[code] ?? code}
                            </span>
                          ))}
                        </div>
                      </div>
                    </article>
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        {data.recommendations.length === 0 && (
          <p className="rec-empty">
            {t(rampT.empty)}
            <br />
            {t(rampT.emptyTip)}
          </p>
        )}
      </main>
    </div>
  );
}
