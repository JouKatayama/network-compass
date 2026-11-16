"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchNetworkHealth } from "../../lib/api/network-health";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { health as healthT } from "../../lib/i18n/translations";
import { AppRail } from "../shared/app-rail";

function pct(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function NetworkHealthView() {
  const { locale } = useLocale();
  const t = useT();

  function strengthLabel(value: number): string {
    if (value >= 0.7) return t(healthT.strengthGood);
    if (value >= 0.4) return t(healthT.strengthOk);
    return t(healthT.strengthLow);
  }

  function reciprocityLabel(value: number): string {
    if (value >= 0.7) return t(healthT.reciprocityGood);
    if (value >= 0.4) return t(healthT.reciprocityOk);
    return t(healthT.reciprocityLow);
  }

  function channelLabel(value: number): string {
    if (value >= 0.6) return t(healthT.channelHigh);
    if (value >= 0.3) return t(healthT.channelMid);
    return t(healthT.channelLow);
  }

  const { data, isLoading, isError } = useQuery({
    queryFn: ({ signal }) => fetchNetworkHealth(signal),
    queryKey: ["network-health"],
    staleTime: 2 * 60 * 1000,
  });

  const loadingState = (
    <div className="app-shell">
      <AppRail />
      <main className="health-page">
        <div aria-busy="true" aria-label={t(healthT.loading)} className="home-state">
          <div className="loading-orbit">
            <span />
            <span />
            <span />
            <span />
          </div>
          <p>{t(healthT.loading)}</p>
        </div>
      </main>
    </div>
  );

  if (isLoading) return loadingState;

  if (isError || !data) {
    return (
      <div className="app-shell">
        <AppRail />
        <main className="health-page">
          <p className="home-error">{t(healthT.error)}</p>
        </main>
      </div>
    );
  }

  const activeRatioPct = pct(data.activeRatio);
  const strengthPct = pct(Math.min(data.avgRelationshipStrength, 1));
  const reciprocityPct = pct(Math.min(data.avgReciprocity, 1));
  const channelPct = pct(Math.min(data.avgChannelDiversity, 1));

  return (
    <div className="app-shell">
      <AppRail />
      <main className="health-page">
        <header className="health-header">
          <p className="health-kicker">{t(healthT.kicker)}</p>
          <h1>{t(healthT.heading)}</h1>
          <p className="health-disclaimer">{t(healthT.disclaimer)}</p>
        </header>

        <div className="health-grid">
          <div className="health-card">
            <span className="health-card-label">{t(healthT.totalLabel)}</span>
            <span className="health-card-value">{data.totalConnections}</span>
            <span className="health-card-sub">{t(healthT.totalSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.activeLabel)}</span>
            <span className="health-card-value health-card-value--accent">{data.activeCount}</span>
            <span className="health-card-sub">{t(healthT.activeSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.closeLabel)}</span>
            <span className="health-card-value health-card-value--accent">{data.closeCount}</span>
            <span className="health-card-sub">{t(healthT.closeSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.dormantLabel)}</span>
            <span
              className={`health-card-value${data.dormantCount > 0 ? " health-card-value--warn" : ""}`}
            >
              {data.dormantCount}
            </span>
            <span className="health-card-sub">{t(healthT.dormantSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.weakLabel)}</span>
            <span className="health-card-value">{data.weakTieCount}</span>
            <span className="health-card-sub">{t(healthT.weakSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.reconnectLabel)}</span>
            <span
              className={`health-card-value${data.reconnectDueCount > 0 ? " health-card-value--danger" : ""}`}
            >
              {data.reconnectDueCount}
            </span>
            <span className="health-card-sub">{t(healthT.reconnectSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.renewalLabel)}</span>
            <span className="health-card-value health-card-value--accent">{data.renewalCount}</span>
            <span className="health-card-sub">{t(healthT.renewalSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.activeRatioLabel)}</span>
            <div className="health-ratio-row">
              <span className="health-card-value">{activeRatioPct}</span>
              <div
                className="health-ratio-bar-wrap"
                role="progressbar"
                aria-valuenow={Math.round(data.activeRatio * 100)}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div className="health-ratio-bar" style={{ width: activeRatioPct }} />
              </div>
            </div>
            <span className="health-card-sub">{t(healthT.activeRatioSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.strengthCardLabel)}</span>
            <span className="health-card-value">{strengthLabel(data.avgRelationshipStrength)}</span>
            <div
              className="health-strength-bar-wrap"
              role="progressbar"
              aria-valuenow={Math.round(data.avgRelationshipStrength * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="health-strength-bar" style={{ width: strengthPct }} />
            </div>
            <span className="health-card-sub">{t(healthT.strengthCardSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.reciprocityCardLabel)}</span>
            <span className="health-card-value">{reciprocityLabel(data.avgReciprocity)}</span>
            <div
              className="health-strength-bar-wrap"
              role="progressbar"
              aria-valuenow={Math.round(data.avgReciprocity * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="health-strength-bar" style={{ width: reciprocityPct }} />
            </div>
            <span className="health-card-sub">{t(healthT.reciprocityCardSub)}</span>
          </div>

          <div className="health-card">
            <span className="health-card-label">{t(healthT.channelCardLabel)}</span>
            <span className="health-card-value">{channelLabel(data.avgChannelDiversity)}</span>
            <div
              className="health-strength-bar-wrap"
              role="progressbar"
              aria-valuenow={Math.round(data.avgChannelDiversity * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="health-strength-bar" style={{ width: channelPct }} />
            </div>
            <span className="health-card-sub">{t(healthT.channelCardSub)}</span>
          </div>
        </div>
      </main>
    </div>
  );
}
