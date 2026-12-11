"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { use, useMemo } from "react";

import { fetchPersonDetail } from "../../../lib/api/people";
import { useProjectSkillNames } from "../../../lib/browser-storage";
import { AppRail } from "../../../features/shared/app-rail";

const STATE_LABEL: Record<string, string> = {
  CLOSE: "深いつながり",
  ACTIVE: "アクティブ",
  WEAK: "薄いつながり",
  DORMANT: "休眠中",
  RECONNECTED: "再接続",
  NEW: "新しいつながり",
};

function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("ja-JP", {
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(new Date(iso));
}

function formatRelative(iso: string | null | undefined): string {
  if (!iso) return "—";
  const months = Math.floor(
    (Date.now() - new Date(iso).getTime()) / (1000 * 60 * 60 * 24 * 30),
  );
  if (months < 1) return "最近";
  if (months < 12) return `約${months}ヶ月前`;
  const years = Math.floor(months / 12);
  const rem = months % 12;
  return rem > 0 ? `約${years}年${rem}ヶ月前` : `約${years}年前`;
}

function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(-2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

export default function PersonPage({
  params,
}: {
  params: Promise<{ personId: string }>;
}) {
  const { personId } = use(params);

  const {
    data: detail,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["person", personId],
    queryFn: ({ signal }) => fetchPersonDetail(personId, signal),
  });

  const projectSkillNames = useProjectSkillNames();

  const matchedProjectSkills = useMemo(() => {
    if (!detail || projectSkillNames.length === 0) return [];
    return (detail.commonContext.skills ?? [])
      .map((s) => s.name)
      .filter((name) => projectSkillNames.includes(name));
  }, [detail, projectSkillNames]);

  const introIntermediary = useMemo(() => {
    if (!detail || detail.relationship.connectionType !== "TWO_HOP")
      return null;
    const path = detail.connectionPaths[0];
    if (!path || path.length < 3) return null;
    const match = detail.commonContext.mutualConnections?.find(
      (m) => m.personId === path[1],
    );
    return match?.displayName ?? "共通のつながり";
  }, [detail]);

  return (
    <div className="app-shell">
      <AppRail />
      <main className="person-page">
        <nav className="person-page-back">
          <Link className="person-page-back-link" href="/network">
            ← ネットワークに戻る
          </Link>
        </nav>

        {isLoading && (
          <div className="person-page-state">
            <div className="loading-orbit">
              <span />
              <span />
              <span />
              <span />
            </div>
            <p>読み込み中…</p>
          </div>
        )}

        {isError && (
          <div className="person-page-state" role="alert">
            <p>プロフィールの読み込みに失敗しました。</p>
            <Link href="/network">ネットワークに戻る</Link>
          </div>
        )}

        {detail && (
          <>
            {/* ── Hero ── */}
            <section className="person-page-hero">
              <div
                className="person-page-avatar"
                aria-hidden="true"
                style={
                  detail.person.avatarUrl
                    ? { backgroundImage: `url(${detail.person.avatarUrl})` }
                    : undefined
                }
              >
                {!detail.person.avatarUrl && (
                  <span>{initials(detail.person.displayName)}</span>
                )}
              </div>
              <div className="person-page-identity">
                <h1 className="person-page-name">
                  {detail.person.displayName}
                </h1>
                {detail.person.role && (
                  <p className="person-page-role">{detail.person.role}</p>
                )}
                {detail.person.organization && (
                  <p className="person-page-org">
                    {detail.person.organization.name}
                  </p>
                )}
                {detail.person.location && (
                  <p className="person-page-location">
                    {detail.person.location}
                  </p>
                )}
                <div className="person-page-badges">
                  {detail.relationship.label && (
                    <span
                      className={`relationship-badge relationship-${detail.relationship.state?.toLowerCase() ?? "potential"}`}
                    >
                      {detail.relationship.label}
                    </span>
                  )}
                  {detail.relationship.state && (
                    <span className="relationship-badge relationship-state-tag">
                      {STATE_LABEL[detail.relationship.state] ??
                        detail.relationship.state}
                    </span>
                  )}
                </div>
                {matchedProjectSkills.length > 0 && (
                  <div
                    className="person-project-skill-row"
                    aria-label="案件に関連するスキル"
                  >
                    <span className="person-project-skill-label">
                      案件関連スキル
                    </span>
                    {matchedProjectSkills.map((s) => (
                      <span key={s} className="person-project-skill-chip">
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </section>

            {/* ── Relationship summary ── */}
            <section className="person-page-section">
              <h2 className="person-page-section-title">つながりの概要</h2>
              <dl className="person-page-dl">
                <div className="person-page-dl-row">
                  <dt>最後の接点</dt>
                  <dd>{formatRelative(detail.relationship.lastContactAt)}</dd>
                </div>
                <div className="person-page-dl-row">
                  <dt>つながり開始</dt>
                  <dd>{formatDate(detail.relationship.knownSince)}</dd>
                </div>
                {detail.relationship.knownDurationDays != null && (
                  <div className="person-page-dl-row">
                    <dt>既知の期間</dt>
                    <dd>
                      {Math.floor(detail.relationship.knownDurationDays / 30)}
                      ヶ月以上
                    </dd>
                  </div>
                )}
                {detail.relationship.historyNote && (
                  <div className="person-page-dl-row person-page-dl-full">
                    <dt>メモ</dt>
                    <dd>{detail.relationship.historyNote}</dd>
                  </div>
                )}
              </dl>
            </section>

            {/* ── Intro path ── */}
            {introIntermediary != null && (
              <section className="person-page-section intro-path-section">
                <h2 className="person-page-section-title">紹介パス</h2>
                <div className="intro-path-card">
                  <p className="intro-path-via">
                    {introIntermediary}さんを通じてつながれます
                  </p>
                  <button
                    className="intro-path-btn"
                    disabled
                    type="button"
                    title="近日対応予定"
                  >
                    {introIntermediary}さんに紹介を依頼する
                  </button>
                </div>
              </section>
            )}

            {/* ── Common context ── */}
            {((detail.commonContext.projects?.length ?? 0) > 0 ||
              (detail.commonContext.communities?.length ?? 0) > 0 ||
              (detail.commonContext.activities?.length ?? 0) > 0 ||
              (detail.commonContext.mutualConnections?.length ?? 0) > 0) && (
              <section className="person-page-section">
                <h2 className="person-page-section-title">共通のつながり</h2>
                {(detail.commonContext.projects?.length ?? 0) > 0 && (
                  <div className="person-page-context-group">
                    <p className="person-page-context-label">プロジェクト</p>
                    <ul className="person-page-chip-list">
                      {detail.commonContext.projects!.map((p) => (
                        <li key={p.id} className="person-page-chip">
                          {p.name}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {(detail.commonContext.communities?.length ?? 0) > 0 && (
                  <div className="person-page-context-group">
                    <p className="person-page-context-label">コミュニティ</p>
                    <ul className="person-page-chip-list">
                      {detail.commonContext.communities!.map((c) => (
                        <li key={c.id} className="person-page-chip">
                          {c.name}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {(detail.commonContext.activities?.length ?? 0) > 0 && (
                  <div className="person-page-context-group">
                    <p className="person-page-context-label">活動</p>
                    <ul className="person-page-chip-list">
                      {detail.commonContext.activities!.map((a) => (
                        <li key={a.id} className="person-page-chip">
                          {a.name}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {(detail.commonContext.mutualConnections?.length ?? 0) > 0 && (
                  <div className="person-page-context-group">
                    <p className="person-page-context-label">共通のつながり</p>
                    <ul className="person-page-chip-list">
                      {detail.commonContext.mutualConnections!.map((m) => (
                        <li key={m.personId} className="person-page-chip">
                          {m.displayName}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            )}

            {/* ── Timeline ── */}
            {detail.timeline.length > 0 && (
              <section className="person-page-section">
                <h2 className="person-page-section-title">最近の接点</h2>
                <ul className="person-page-timeline">
                  {detail.timeline.slice(0, 8).map((item, i) => (
                    <li key={i} className="person-page-timeline-item">
                      <span className="person-page-timeline-dot" />
                      <div className="person-page-timeline-body">
                        <p className="person-page-timeline-title">
                          {item.title}
                        </p>
                        {item.context && (
                          <p className="person-page-timeline-context">
                            {item.context.name}
                          </p>
                        )}
                        <p className="person-page-timeline-date">
                          {formatDate(item.occurredAt)}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}
