"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useProjectSkillNames } from "../../lib/browser-storage";
import { fetchActionOutcomes } from "../../lib/api/action-outcomes";
import { fetchHomeFeed } from "../../lib/api/home-feed";
import { fetchMe, fetchNetworkGaps } from "../../lib/api/me";
import { fetchNetworkRamp } from "../../lib/api/network-ramp";
import {
  fetchRecommendations,
  fetchInvestmentRecommendations,
  postRecommendationFeedback,
} from "../../lib/api/recommendations";
import type { RecommendationSchema } from "../../lib/api/generated";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { home, recommendedActions } from "../../lib/i18n/translations";
import { InsightsSection } from "./insights-section";
import { WorkHub } from "./work-hub";
import { AppRail } from "../shared/app-rail";

const REASON_LABELS_JA: Record<string, string> = {
  ORG_PROXIMITY: "同じ組織",
  COMMON_COMMUNITY: "共通コミュニティ",
  COMMON_SKILL: "共通スキル",
};

const REASON_LABELS_EN: Record<string, string> = {
  ORG_PROXIMITY: "Same org",
  COMMON_COMMUNITY: "Shared community",
  COMMON_SKILL: "Shared skill",
};

const UPDATE_TYPE_LABELS_JA: Record<string, string> = {
  INTERACTION_RECORDED: "話しました",
  RELATIONSHIP_RECONNECTED: "再接続",
  RELATIONSHIP_DORMANT: "久しぶり",
};

const UPDATE_TYPE_LABELS_EN: Record<string, string> = {
  INTERACTION_RECORDED: "Talked",
  RELATIONSHIP_RECONNECTED: "Reconnected",
  RELATIONSHIP_DORMANT: "Dormant",
};

function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function formatTimeAgo(isoDate: string, locale: "ja" | "en"): string {
  const diff = Date.now() - new Date(isoDate).getTime();
  const hours = Math.floor(diff / 3_600_000);
  if (hours < 1) return locale === "ja" ? "今" : "just now";
  if (hours < 24) return locale === "ja" ? `${hours}時間前` : `${hours}h ago`;
  const days = Math.floor(diff / 86_400_000);
  if (days < 30) return locale === "ja" ? `${days}日前` : `${days}d ago`;
  return locale === "ja"
    ? `${Math.floor(days / 30)}ヶ月前`
    : `${Math.floor(days / 30)}mo ago`;
}

function formatLastContact(
  isoDate: string | null | undefined,
  locale: "ja" | "en",
): string {
  if (!isoDate) return "";
  const days = Math.floor(
    (Date.now() - new Date(isoDate).getTime()) / 86_400_000,
  );
  if (days < 7) return locale === "ja" ? `${days}日前` : `${days}d ago`;
  if (days < 30)
    return locale === "ja"
      ? `${Math.floor(days / 7)}週間前`
      : `${Math.floor(days / 7)}wk ago`;
  if (days < 365)
    return locale === "ja"
      ? `${Math.floor(days / 30)}ヶ月前`
      : `${Math.floor(days / 30)}mo ago`;
  return locale === "ja"
    ? `${Math.floor(days / 365)}年以上前`
    : `${Math.floor(days / 365)}yr+ ago`;
}

function timingBadge(
  lastContactAt: string | null | undefined,
  locale: "ja" | "en",
): string | null {
  if (!lastContactAt)
    return locale === "ja" ? "接点の記録なし" : "No contact recorded";
  const days = Math.floor(
    (Date.now() - new Date(lastContactAt).getTime()) / 86_400_000,
  );
  if (days < 30) return null;
  if (days < 365)
    return locale === "ja"
      ? `約${Math.floor(days / 30)}ヶ月ぶり`
      : `~${Math.floor(days / 30)} months`;
  return locale === "ja"
    ? `約${Math.floor(days / 365)}年ぶり`
    : `~${Math.floor(days / 365)} years`;
}

function ReconnectCard({
  rec,
  onFeedbackResult,
  onSelect,
  projectSkillNames,
}: {
  rec: RecommendationSchema;
  /** Says whether the answer was saved; the card itself goes away once it is (FR-NET-01.9). */
  onFeedbackResult: (text: string) => void;
  onSelect: (id: string) => void;
  projectSkillNames: string[];
}) {
  const queryClient = useQueryClient();
  const { locale } = useLocale();
  const t = useT();
  const initials = getInitials(rec.person.displayName);
  const timeLabel = formatLastContact(rec.lastContactAt, locale);
  const timing = timingBadge(rec.lastContactAt, locale);
  const isDeepRelationship = (rec.historicalDepth ?? 0) >= 0.7;
  const personSkillNames: string[] =
    (rec.person as { skillNames?: string[] }).skillNames ?? [];
  const matchedSkills =
    projectSkillNames.length > 0
      ? personSkillNames.filter((s) => projectSkillNames.includes(s))
      : [];

  const name = rec.person.displayName;
  const { mutate: sendFeedback, isPending } = useMutation({
    mutationFn: postRecommendationFeedback,
    onError: () => onFeedbackResult(t(home.feedbackFailed)),
    onSuccess: (_, sent) => {
      const title =
        sent.feedbackType === "CONTACTED"
          ? t(home.contactedTitle)
          : sent.feedbackType === "SNOOZED"
            ? t(home.laterTitle)
            : t(home.dismissTitle);
      onFeedbackResult(`${name}: ${title}`);
      void queryClient.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });

  const handleFeedback = (
    feedbackType: "DISMISSED" | "SNOOZED" | "CONTACTED",
  ) => {
    sendFeedback({
      subjectPersonId: rec.person.personId,
      category: rec.category,
      reasonCode: rec.reasonCode,
      feedbackType,
      clientRequestId: crypto.randomUUID(),
    });
  };

  return (
    <div className="rec-reconnect-item">
      <button
        className="rec-reconnect-main"
        onClick={() => onSelect(rec.person.personId)}
        type="button"
      >
        <div
          aria-hidden="true"
          className="rec-reconnect-avatar"
          style={
            rec.person.avatarUrl
              ? { backgroundImage: `url(${rec.person.avatarUrl})` }
              : undefined
          }
        >
          {!rec.person.avatarUrl && <span>{initials}</span>}
        </div>
        <div className="rec-reconnect-body">
          <p className="rec-reconnect-name">{rec.person.displayName}</p>
          <p className="rec-reconnect-meta">
            {[rec.person.role, rec.person.organizationName]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {rec.reasonText && (
            <p className="rec-reconnect-note">
              <span className="rec-evidence-label">{t(home.evidence)}</span>
              {rec.reasonText}
            </p>
          )}
          {isDeepRelationship && (
            <span className="rec-depth-badge">{t(home.deepRelation)}</span>
          )}
          {timing && <span className="rec-timing-badge">{timing}</span>}
          {matchedSkills.length > 0 && (
            <div
              className="rec-skill-match-row"
              aria-label={
                locale === "ja"
                  ? "案件に関連するスキル"
                  : "Project-related skills"
              }
            >
              {matchedSkills.map((s) => (
                <span key={s} className="rec-skill-match-chip">
                  {s}
                </span>
              ))}
            </div>
          )}
          {matchedSkills.length === 0 && personSkillNames.length > 0 && (
            <div
              className="rec-skill-declared-row"
              aria-label={locale === "ja" ? "申告スキル" : "Declared skills"}
            >
              {personSkillNames.slice(0, 3).map((s) => (
                <span key={s} className="rec-skill-declared-chip">
                  {s}
                </span>
              ))}
            </div>
          )}
        </div>
        {timeLabel && <span className="rec-reconnect-time">{timeLabel}</span>}
      </button>
      <div
        className="rec-action-ladder"
        aria-label={locale === "ja" ? "行動の選択肢" : "Action options"}
      >
        <button
          className="rec-action-light-btn"
          onClick={() => onSelect(rec.person.personId)}
          type="button"
        >
          {t(home.viewGraph)}
        </button>
        <span className="rec-action-hint">{t(home.hint)}</span>
      </div>
      <div
        className="rec-feedback-row"
        aria-label={locale === "ja" ? "フィードバック" : "Feedback"}
      >
        <button
          className="rec-feedback-btn"
          disabled={isPending}
          onClick={() => handleFeedback("CONTACTED")}
          title={t(home.contactedTitle)}
          type="button"
        >
          {t(home.contactedBtn)}
        </button>
        <button
          className="rec-feedback-btn"
          disabled={isPending}
          onClick={() => handleFeedback("SNOOZED")}
          title={t(home.laterTitle)}
          type="button"
        >
          {t(home.laterBtn)}
        </button>
        <button
          className="rec-feedback-btn rec-feedback-btn--dismiss"
          disabled={isPending}
          aria-label={`${t(home.dismissTitle)}: ${name}`}
          onClick={() => handleFeedback("DISMISSED")}
          title={t(home.dismissTitle)}
          type="button"
        >
          ×
        </button>
      </div>
    </div>
  );
}

function HomeLoading() {
  const { locale } = useLocale();
  const t = useT();
  return (
    <div
      aria-busy="true"
      aria-label={locale === "ja" ? "ホームを読み込み中" : "Loading home…"}
      className="home-state"
    >
      <div className="loading-orbit">
        <span />
        <span />
        <span />
        <span />
      </div>
      <p>{t(home.loading)}</p>
    </div>
  );
}

/** Only the suggestions failed: the other parts of Home load on their own (FR-NET-01.7). */
function RecommendationsError({ retry }: { retry: () => void }) {
  const t = useT();
  return (
    <div className="rec-empty" role="alert">
      <p>{t(home.recommendationsError)}</p>
      <button onClick={retry} type="button">
        {t(home.retry)}
      </button>
    </div>
  );
}

export function HomeScreen() {
  const router = useRouter();
  const { locale } = useLocale();
  const t = useT();
  const projectSkillNames = useProjectSkillNames();
  const [feedbackNote, setFeedbackNote] = useState("");

  const reasonLabels = locale === "ja" ? REASON_LABELS_JA : REASON_LABELS_EN;
  const updateLabels =
    locale === "ja" ? UPDATE_TYPE_LABELS_JA : UPDATE_TYPE_LABELS_EN;
  const actions = recommendedActions(locale);

  const { data: meData } = useQuery({
    queryFn: ({ signal }) => fetchMe(signal),
    queryKey: ["me"],
    staleTime: 5 * 60 * 1000,
  });

  const { data, isLoading, isError, refetch } = useQuery({
    queryFn: ({ signal }) => fetchRecommendations(signal),
    queryKey: ["recommendations"],
  });

  const { data: feedData } = useQuery({
    queryFn: ({ signal }) => fetchHomeFeed(signal),
    queryKey: ["home-feed"],
  });

  const { data: rampData } = useQuery({
    queryFn: ({ signal }) => fetchNetworkRamp(signal),
    queryKey: ["network-ramp"],
  });

  const { data: gapsData } = useQuery({
    queryFn: ({ signal }) => fetchNetworkGaps(signal),
    queryKey: ["network-gaps"],
  });

  const { data: investmentData } = useQuery({
    queryFn: ({ signal }) => fetchInvestmentRecommendations(signal),
    queryKey: ["recommendations-investment"],
    staleTime: 5 * 60 * 1000,
  });

  const { data: actionOutcomesData } = useQuery({
    queryFn: ({ signal }) => fetchActionOutcomes(signal),
    queryKey: ["action-outcomes"],
    staleTime: 10 * 60 * 1000,
  });

  const displayName = meData?.displayName ?? "";
  const lastName = displayName.split(/\s+/)[0] ?? "";

  const handleSelectPerson = (personId: string) => {
    router.push(`/network?focus=${personId}`);
  };

  const reconnectItems =
    data?.items.filter((i) => i.category === "RECONNECT") ?? [];
  const discoverItems =
    data?.items.filter((i) => i.category === "DISCOVER") ?? [];
  const investmentItems = investmentData?.items ?? [];
  const networkUpdates = feedData?.networkUpdates ?? [];
  const insight = feedData?.insight;
  const rampEligible = rampData?.eligible ?? false;
  const rampRecommendations = rampData?.recommendations ?? [];
  const networkGaps = gapsData?.gaps ?? [];

  const greetingText =
    locale === "ja"
      ? `${t(home.greeting)}${lastName ? `、${lastName}さん` : ""}`
      : `${t(home.greeting)}${displayName ? `, ${displayName}` : ""}`;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="home-page">
        <header className="home-header">
          <div className="home-header-left">
            <p className="page-kicker">{t(home.kicker)}</p>
            <h1>{greetingText}</h1>
            <p>{t(home.subtitle)}</p>
          </div>
          <div className="home-privacy-badge">
            <svg
              aria-hidden="true"
              fill="none"
              height="14"
              viewBox="0 0 24 24"
              width="14"
            >
              <path
                d="M6 10V8a6 6 0 0 1 12 0v2m-13 0h14v11H5V10Z"
                stroke="currentColor"
                strokeWidth="1.5"
              />
              <path d="M12 14v3" stroke="currentColor" strokeWidth="1.5" />
            </svg>
            {t(home.privateLabel)}
          </div>
        </header>

        <WorkHub />

        {isLoading ? (
          <HomeLoading />
        ) : (
          <>
            <p className="rec-feedback-note" role="status">
              {feedbackNote}
            </p>
            <div className="home-grid-top">
              {isError ? (
                <RecommendationsError retry={() => void refetch()} />
              ) : null}
              {rampEligible && rampRecommendations.length > 0 && (
                <section aria-labelledby="ramp-heading" className="rec-section">
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="ramp-heading">
                      {t(home.rampSection)}
                    </h2>
                    <Link className="rec-see-more" href="/ramp">
                      {t(home.seeDetails)}
                    </Link>
                  </div>
                  <ul
                    aria-label={
                      locale === "ja"
                        ? "RAMPレコメンデーション"
                        : "RAMP recommendations"
                    }
                    className="ramp-home-list"
                  >
                    {rampRecommendations.slice(0, 3).map((rec) => {
                      const initials = getInitials(rec.person.displayName);
                      return (
                        <li key={rec.person.personId}>
                          <article className="ramp-home-card">
                            <div
                              aria-hidden="true"
                              className="ramp-home-photo"
                              style={
                                rec.person.avatarUrl
                                  ? {
                                      backgroundImage: `url(${rec.person.avatarUrl})`,
                                    }
                                  : undefined
                              }
                            >
                              {!rec.person.avatarUrl && (
                                <span className="ramp-home-photo-initials">
                                  {initials}
                                </span>
                              )}
                            </div>
                            <div className="ramp-home-info">
                              <p className="ramp-home-name">
                                {rec.person.displayName}
                              </p>
                              {rec.person.role && (
                                <p className="ramp-home-role">
                                  {rec.person.role}
                                </p>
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

              {reconnectItems.length > 0 && (
                <section
                  aria-labelledby="reconnect-heading"
                  className="rec-section"
                >
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="reconnect-heading">
                      {t(home.reconnectSection)}
                    </h2>
                  </div>
                  <ul
                    aria-label={
                      locale === "ja"
                        ? "再接続のおすすめ"
                        : "Reconnect suggestions"
                    }
                    className="rec-list-reconnect"
                  >
                    {reconnectItems.slice(0, 3).map((rec) => (
                      <li key={rec.person.personId}>
                        <ReconnectCard
                          onFeedbackResult={setFeedbackNote}
                          onSelect={handleSelectPerson}
                          projectSkillNames={projectSkillNames}
                          rec={rec}
                        />
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              {discoverItems.length > 0 && (
                <section
                  aria-labelledby="discover-heading"
                  className="rec-section"
                >
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="discover-heading">
                      {t(home.discoverSection)}
                    </h2>
                  </div>
                  <ul
                    aria-label={
                      locale === "ja"
                        ? "新しいつながりのおすすめ"
                        : "Discover suggestions"
                    }
                    className="ramp-home-list"
                  >
                    {discoverItems.slice(0, 3).map((rec) => {
                      const initials = getInitials(rec.person.displayName);
                      return (
                        <li key={rec.person.personId}>
                          <article className="ramp-home-card">
                            <div
                              aria-hidden="true"
                              className="ramp-home-photo"
                              style={
                                rec.person.avatarUrl
                                  ? {
                                      backgroundImage: `url(${rec.person.avatarUrl})`,
                                    }
                                  : undefined
                              }
                            >
                              {!rec.person.avatarUrl && (
                                <span className="ramp-home-photo-initials">
                                  {initials}
                                </span>
                              )}
                            </div>
                            <div className="ramp-home-info">
                              <p className="ramp-home-name">
                                {rec.person.displayName}
                              </p>
                              {rec.person.role && (
                                <p className="ramp-home-role">
                                  {[
                                    rec.person.role,
                                    rec.person.organizationName,
                                  ]
                                    .filter(Boolean)
                                    .join(" · ")}
                                </p>
                              )}
                              {rec.reasonText && (
                                <p className="rec-reconnect-note">
                                  <span className="rec-evidence-label">
                                    {t(home.commonPoints)}
                                  </span>
                                  {rec.reasonText}
                                </p>
                              )}
                              <p className="rec-uncertainty-note">
                                {t(home.noContactYet)}
                              </p>
                              <button
                                className="discover-card-link"
                                onClick={() =>
                                  handleSelectPerson(rec.person.personId)
                                }
                                type="button"
                              >
                                {t(home.viewGraphArrow)}
                              </button>
                            </div>
                          </article>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              )}

              {investmentItems.length > 0 && (
                <section
                  aria-labelledby="investment-heading"
                  className="rec-section"
                >
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="investment-heading">
                      {t(home.investSection)}
                    </h2>
                  </div>
                  <ul
                    aria-label={
                      locale === "ja"
                        ? "育てるべき関係のおすすめ"
                        : "Relationships to nurture"
                    }
                    className="ramp-home-list"
                  >
                    {investmentItems.slice(0, 3).map((rec) => {
                      const initials = getInitials(rec.person.displayName);
                      const skillNames =
                        (rec.person as { skillNames?: string[] }).skillNames ??
                        [];
                      return (
                        <li key={rec.person.personId}>
                          <article className="ramp-home-card investment-card">
                            <div
                              aria-hidden="true"
                              className="ramp-home-photo"
                              style={
                                rec.person.avatarUrl
                                  ? {
                                      backgroundImage: `url(${rec.person.avatarUrl})`,
                                    }
                                  : undefined
                              }
                            >
                              {!rec.person.avatarUrl && (
                                <span className="ramp-home-photo-initials">
                                  {initials}
                                </span>
                              )}
                            </div>
                            <div className="ramp-home-info">
                              <p className="ramp-home-name">
                                {rec.person.displayName}
                              </p>
                              {rec.person.role && (
                                <p className="ramp-home-role">
                                  {rec.person.role}
                                </p>
                              )}
                              {skillNames.length > 0 && (
                                <div
                                  className="investment-skill-chips"
                                  aria-label={
                                    locale === "ja"
                                      ? "共通スキル（根拠）"
                                      : "Shared skills (reason)"
                                  }
                                >
                                  {skillNames.slice(0, 3).map((s) => (
                                    <span
                                      className="investment-skill-chip"
                                      key={s}
                                    >
                                      {s}
                                    </span>
                                  ))}
                                </div>
                              )}
                              <p className="rec-uncertainty-note">
                                {t(home.relationShallow)}
                              </p>
                              <p className="investment-reason">
                                {rec.reasonText}
                              </p>
                              <button
                                className="discover-card-link"
                                onClick={() =>
                                  handleSelectPerson(rec.person.personId)
                                }
                                type="button"
                              >
                                {t(home.viewGraphArrow)}
                              </button>
                            </div>
                          </article>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              )}

              {!isError &&
                !rampEligible &&
                reconnectItems.length === 0 &&
                discoverItems.length === 0 && (
                  <p className="rec-empty">
                    {t(home.noSuggestions)}
                    <br />
                    {t(home.recordTip)}
                  </p>
                )}
            </div>

            <InsightsSection />

            <div className="home-grid-bottom">
              {networkGaps.length > 0 && (
                <section aria-labelledby="gaps-heading" className="rec-section">
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="gaps-heading">
                      {t(home.gapsSection)}
                    </h2>
                  </div>
                  <div className="network-gap-card">
                    <ul className="network-gap-list">
                      {networkGaps.map((gap, i) => (
                        <li
                          key={i}
                          className={`network-gap-item${gap.severity === "HIGH" ? " network-gap-severity-high" : ""}`}
                        >
                          {gap.severity === "HIGH" && (
                            <span
                              aria-hidden="true"
                              className="network-gap-warn"
                            >
                              ⚠
                            </span>
                          )}
                          {gap.label}
                        </li>
                      ))}
                    </ul>
                  </div>
                </section>
              )}

              {networkUpdates.length > 0 && (
                <section
                  aria-labelledby="updates-heading"
                  className="rec-section"
                >
                  <div className="rec-section-header">
                    <h2 className="rec-section-heading" id="updates-heading">
                      {t(home.updatesSection)}
                    </h2>
                  </div>
                  <ul
                    aria-label={
                      locale === "ja" ? "ネットワーク更新" : "Network updates"
                    }
                    className="network-update-list"
                  >
                    {networkUpdates.slice(0, 5).map((update) => {
                      const initials = getInitials(update.person.displayName);
                      const badge = updateLabels[update.type];
                      return (
                        <li
                          className="network-update-item"
                          key={`${update.occurredAt}-${update.person.personId}`}
                        >
                          <div
                            aria-hidden="true"
                            className="network-update-avatar"
                            style={
                              update.person.avatarUrl
                                ? {
                                    backgroundImage: `url(${update.person.avatarUrl})`,
                                  }
                                : undefined
                            }
                          >
                            {!update.person.avatarUrl && (
                              <span>{initials}</span>
                            )}
                          </div>
                          <div className="network-update-body">
                            <span className="network-update-name">
                              {locale === "ja"
                                ? `${update.person.displayName}さんと `
                                : `${update.person.displayName} `}
                              {badge && (
                                <span className="network-update-type-badge">
                                  {badge}
                                </span>
                              )}
                            </span>
                            <span className="network-update-label">
                              {update.label}
                            </span>
                          </div>
                          <span className="network-update-time">
                            {formatTimeAgo(update.occurredAt, locale)}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                  <div className="rec-section-footer">
                    <Link className="rec-see-more" href="/network">
                      {t(home.seeAll)}
                    </Link>
                  </div>
                </section>
              )}

              {insight && (
                <div
                  aria-label={t(home.insightLabel)}
                  className="rec-section insight-card"
                  role="note"
                >
                  <p className="insight-heading">{t(home.insightHeading)}</p>
                  <p className="insight-big-text">
                    {t(home.insightActivePrefix)}
                    <em>{insight.activeCount}</em>
                    {t(home.insightActiveSuffix)}
                  </p>
                  <p className="insight-sub">{t(home.insightTip)}</p>
                  <div className="insight-stats">
                    <div className="insight-stat">
                      <span className="insight-stat-label">
                        {t(home.activeLabel)}
                      </span>
                      <span className="insight-stat-value">
                        {insight.activeCount}
                        {locale === "ja" ? "人" : ""}
                      </span>
                    </div>
                    <div className="insight-stat">
                      <span className="insight-stat-label">
                        {t(home.dormantLabel)}
                      </span>
                      <span className="insight-stat-value insight-stat-dormant">
                        {insight.dormantCount}
                        {locale === "ja" ? "人" : ""}
                      </span>
                    </div>
                  </div>
                  <Link className="insight-cta" href="/ramp">
                    {t(home.checkRamp)}
                  </Link>
                </div>
              )}

              {actionOutcomesData && actionOutcomesData.contactedCount > 0 && (
                <div
                  aria-label={t(home.ledgerLabel)}
                  className="value-ledger-card"
                  role="note"
                >
                  <p className="value-ledger-heading">
                    {t(home.ledgerHeading)}
                  </p>
                  <p className="value-ledger-stat">
                    {locale === "ja" ? (
                      <>
                        過去{actionOutcomesData.windowDays}日間に連絡した
                        <em>{actionOutcomesData.contactedCount}</em>人のうち、
                        <em>{actionOutcomesData.deepenedCount}</em>
                        人との関係が深まりました。
                      </>
                    ) : (
                      <>
                        In the past {actionOutcomesData.windowDays} days, of{" "}
                        <em>{actionOutcomesData.contactedCount}</em> people
                        contacted, <em>{actionOutcomesData.deepenedCount}</em>{" "}
                        relationships deepened.
                      </>
                    )}
                  </p>
                  <p className="value-ledger-note">{t(home.aiNote)}</p>
                </div>
              )}

              <section aria-labelledby="action-heading" className="rec-section">
                <div className="rec-section-header">
                  <h2 className="rec-section-heading" id="action-heading">
                    {t(home.actionsSection)}
                  </h2>
                </div>
                <ul className="action-list">
                  {actions.map((action) => (
                    <li className="action-item" key={action.title}>
                      <div aria-hidden="true" className="action-icon">
                        {action.emoji}
                      </div>
                      <div className="action-body">
                        <p className="action-title">{action.title}</p>
                        <p className="action-desc">{action.desc}</p>
                      </div>
                      <span aria-hidden="true" className="action-arrow">
                        ›
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          </>
        )}

        <Link className="home-cta-link" href="/network">
          {t(home.openNetwork)} <span aria-hidden="true">→</span>
        </Link>
      </main>
    </div>
  );
}
