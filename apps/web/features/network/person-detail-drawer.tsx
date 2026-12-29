"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type {
  NamedContextSchema,
  PersonDetailSchema,
  PersonIdentitySchema,
} from "../../lib/api/generated";
import { fetchPersonDetail } from "../../lib/api/people";
import { AnalogInteractionForm } from "./analog-interaction-form";

type PersonDetailDrawerProps = {
  expanded: boolean;
  expansionError: boolean;
  expanding: boolean;
  onClose(): void;
  onDetail(detail: PersonDetailSchema | null): void;
  onExpand(): void;
  onInteractionCaptured(): Promise<void>;
  personId: string;
  personNameById: ReadonlyMap<string, string>;
};

type DrawerTab = "overview" | "history" | "common" | "expand";

function formatDate(value: string | null | undefined): string | null {
  if (!value) return null;
  return new Intl.DateTimeFormat("ja-JP", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

function formatRelative(value: string | null | undefined): string | null {
  if (!value) return null;
  const months = Math.floor(
    (Date.now() - new Date(value).getTime()) / (1000 * 60 * 60 * 24 * 30),
  );
  if (months < 1) return "最近";
  if (months < 12) return `約${months}ヶ月前`;
  const years = Math.floor(months / 12);
  const rem = months % 12;
  return rem > 0 ? `約${years}年${rem}ヶ月前` : `約${years}年前`;
}

function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  return words
    .slice(-2)
    .map((word) => word[0])
    .join("")
    .toUpperCase();
}

function IdentityAvatar({ person }: { person: PersonIdentitySchema }) {
  return (
    <div
      aria-label={
        person.avatarUrl
          ? `${person.displayName}のプロフィール画像`
          : "プロフィール画像なし"
      }
      className="drawer-photo"
      style={
        person.avatarUrl
          ? { backgroundImage: `url(${person.avatarUrl})` }
          : undefined
      }
    >
      {!person.avatarUrl && <span>{initials(person.displayName)}</span>}
    </div>
  );
}

function ContextChips({
  items,
  title,
}: {
  items?: NamedContextSchema[];
  title: string;
}) {
  if (!items?.length) return null;
  return (
    <section className="detail-section">
      <h3>{title}</h3>
      <ul className="context-chips">
        {items.map((item) => (
          <li key={item.id}>{item.name}</li>
        ))}
      </ul>
    </section>
  );
}

type ContextCategory = {
  key: string;
  items: NamedContextSchema[] | undefined;
  label: (count: number, firstName: string) => string;
  icon: React.ReactNode;
};

const PROJECT_ICON = (
  <svg
    aria-hidden="true"
    fill="none"
    height="12"
    viewBox="0 0 24 24"
    width="12"
  >
    <rect
      height="14"
      rx="2"
      ry="2"
      stroke="currentColor"
      strokeWidth="1.8"
      width="20"
      x="2"
      y="7"
    />
    <path
      d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
  </svg>
);

const COMMUNITY_ICON = (
  <svg
    aria-hidden="true"
    fill="none"
    height="12"
    viewBox="0 0 24 24"
    width="12"
  >
    <path
      d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
    <circle cx="9" cy="7" r="4" stroke="currentColor" strokeWidth="1.8" />
    <path
      d="M23 21v-2a4 4 0 0 0-3-3.87"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
    <path
      d="M16 3.13a4 4 0 0 1 0 7.75"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
  </svg>
);

const ACTIVITY_ICON = (
  <svg
    aria-hidden="true"
    fill="none"
    height="12"
    viewBox="0 0 24 24"
    width="12"
  >
    <polygon
      points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
    />
  </svg>
);

const MENTORING_ICON = (
  <svg
    aria-hidden="true"
    fill="none"
    height="12"
    viewBox="0 0 24 24"
    width="12"
  >
    <path
      d="M12 2a4 4 0 1 0 0 8 4 4 0 0 0 0-8z"
      stroke="currentColor"
      strokeWidth="1.8"
    />
    <path
      d="M20 21a8 8 0 1 0-16 0"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
    <path
      d="M18 14v4m-2-2h4"
      stroke="currentColor"
      strokeLinecap="round"
      strokeWidth="1.8"
    />
  </svg>
);

const CONTEXT_CATEGORIES: ContextCategory[] = [
  {
    icon: PROJECT_ICON,
    items: undefined,
    key: "project",
    label: (count, first) => (count === 1 ? first : `プロジェクト ${count}件`),
  },
  {
    icon: COMMUNITY_ICON,
    items: undefined,
    key: "community",
    label: (count, first) => (count === 1 ? first : `コミュニティ ${count}件`),
  },
  {
    icon: ACTIVITY_ICON,
    items: undefined,
    key: "activity",
    label: (count, first) => (count === 1 ? first : `活動 ${count}件`),
  },
];

function ConnectionContextStrip({
  activities,
  communities,
  isMentoring,
  projects,
}: {
  activities?: NamedContextSchema[];
  communities?: NamedContextSchema[];
  isMentoring?: boolean;
  projects?: NamedContextSchema[];
}) {
  const chips = CONTEXT_CATEGORIES.map((cat) => {
    const items =
      cat.key === "project"
        ? projects
        : cat.key === "community"
          ? communities
          : activities;
    if (!items?.length) return null;
    return {
      icon: cat.icon,
      key: cat.key,
      text: cat.label(items.length, items[0].name),
    };
  }).filter(Boolean);

  if (!chips.length && !isMentoring) return null;

  return (
    <div className="connection-context-strip">
      {isMentoring && (
        <span className="conn-ctx-chip conn-ctx-chip--mentoring">
          {MENTORING_ICON}
          メンタリング
        </span>
      )}
      {chips.map((chip) => (
        <span
          className={`conn-ctx-chip conn-ctx-chip--${chip!.key}`}
          key={chip!.key}
        >
          {chip!.icon}
          {chip!.text}
        </span>
      ))}
    </div>
  );
}

export function PersonDetailDrawer({
  expanded,
  expansionError,
  expanding,
  onClose,
  onDetail,
  onExpand,
  onInteractionCaptured,
  personId,
  personNameById,
}: PersonDetailDrawerProps) {
  const drawerRef = useRef<HTMLElement>(null);
  const captureButtonRef = useRef<HTMLButtonElement>(null);
  const [capturing, setCapturing] = useState(false);
  const [showAllMutual, setShowAllMutual] = useState(false);
  const [captureStatus, setCaptureStatus] = useState("");
  const [activeTab, setActiveTab] = useState<DrawerTab>("overview");
  // The progress, the failure notice and the retry live in the expand tab, so the always-visible
  // button takes the reader there; otherwise a failure would only reach screen readers.
  const expandFromActionBar = () => {
    setActiveTab("expand");
    onExpand();
  };
  const detailQuery = useQuery({
    queryFn: ({ signal }) => fetchPersonDetail(personId, signal),
    queryKey: ["person-detail", personId],
  });

  useEffect(() => {
    drawerRef.current?.focus();
  }, [personId]);

  useEffect(() => {
    onDetail(detailQuery.data ?? null);
    return () => onDetail(null);
  }, [detailQuery.data, onDetail]);

  const cancelCapture = useCallback(() => {
    setCapturing(false);
    setCaptureStatus("");
    window.setTimeout(() => captureButtonRef.current?.focus(), 0);
  }, []);

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (capturing) cancelCapture();
      else onClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [cancelCapture, capturing, onClose]);

  const finishCapture = useCallback(async () => {
    await onInteractionCaptured();
    setCapturing(false);
    setCaptureStatus(
      `${detailQuery.data?.person.displayName ?? "選択した人"}との接点を保存しました。`,
    );
    window.setTimeout(() => drawerRef.current?.focus(), 0);
  }, [detailQuery.data?.person.displayName, onInteractionCaptured]);

  const pathLabels = useMemo(
    () =>
      (detailQuery.data?.connectionPaths[0] ?? []).map(
        (pathPersonId) =>
          personNameById.get(pathPersonId) ??
          (pathPersonId === detailQuery.data?.person.personId
            ? detailQuery.data.person.displayName
            : "つながりのある人"),
      ),
    [detailQuery.data, personNameById],
  );

  const introIntermediary = useMemo(() => {
    const d = detailQuery.data;
    if (!d || d.relationship.connectionType !== "TWO_HOP") return null;
    const path = d.connectionPaths[0];
    if (!path || path.length < 3) return null;
    return personNameById.get(path[1]) ?? "共通のつながり";
  }, [detailQuery.data, personNameById]);

  const detail = detailQuery.data;

  return (
    <aside
      aria-label={detail ? undefined : "人物詳細"}
      aria-labelledby={detail ? "person-detail-title" : undefined}
      className="person-drawer"
      ref={drawerRef}
      role="dialog"
      tabIndex={-1}
    >
      <button
        aria-label="詳細を閉じる"
        className="drawer-close"
        onClick={onClose}
        type="button"
      >
        ×
      </button>

      {detailQuery.isPending ? (
        <div aria-busy="true" className="detail-loading">
          <span />
          <p>この人とのつながりを読み込んでいます</p>
        </div>
      ) : null}

      {detailQuery.isError ? (
        <div className="detail-error" role="alert">
          <h2 id="person-detail-title">詳細を表示できませんでした</h2>
          <p>接続を確認して、もう一度お試しください。</p>
          <button onClick={() => void detailQuery.refetch()} type="button">
            再読み込み
          </button>
        </div>
      ) : null}

      {detail && capturing ? (
        <AnalogInteractionForm
          onCancel={cancelCapture}
          onCaptured={finishCapture}
          person={detail.person}
        />
      ) : null}

      {detail && !capturing ? (
        <div className="detail-content">
          {/* ── Header ── */}
          <header className="drawer-header">
            <IdentityAvatar person={detail.person} />
            <div className="drawer-header-info">
              <h2 id="person-detail-title">{detail.person.displayName}</h2>
              {detail.person.role && (
                <p className="drawer-role">{detail.person.role}</p>
              )}
              {detail.person.organization && (
                <p className="drawer-org">{detail.person.organization.name}</p>
              )}
              <div className="drawer-badges">
                {detail.relationship.label && (
                  <span
                    className={`relationship-badge relationship-${detail.relationship.state?.toLowerCase() ?? "potential"}`}
                  >
                    {detail.relationship.label}
                  </span>
                )}
              </div>
              <Link
                className="drawer-see-full-link"
                href={`/people/${personId}`}
              >
                フルページで見る →
              </Link>
            </div>
          </header>

          {/* ── Connection context strip ── */}
          <ConnectionContextStrip
            activities={detail.commonContext.activities}
            communities={detail.commonContext.communities}
            isMentoring={detail.relationship.isMentoring}
            projects={detail.commonContext.projects}
          />

          {/* ── Action buttons ── */}
          <div className="drawer-actions">
            <button
              className="drawer-action-btn"
              disabled
              title="この操作は、まだありません"
              type="button"
            >
              <svg
                aria-hidden="true"
                fill="none"
                height="16"
                viewBox="0 0 24 24"
                width="16"
              >
                <path
                  d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
              </svg>
              メッセージ
            </button>
            <button
              className="drawer-action-btn"
              disabled
              title="この操作は、まだありません"
              type="button"
            >
              <svg
                aria-hidden="true"
                fill="none"
                height="16"
                viewBox="0 0 24 24"
                width="16"
              >
                <path
                  d="M18 8h1a4 4 0 0 1 0 8h-1M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8zM6 1v3M10 1v3M14 1v3"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
              </svg>
              コーヒーに誘う
            </button>
            <button
              className="drawer-action-btn"
              disabled
              title="この操作は、まだありません"
              type="button"
            >
              <svg
                aria-hidden="true"
                fill="none"
                height="16"
                viewBox="0 0 24 24"
                width="16"
              >
                <path
                  d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
                <circle
                  cx="9"
                  cy="7"
                  r="4"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
              </svg>
              紹介を依頼
            </button>
          </div>
          <p className="drawer-actions-note">
            メッセージ・コーヒー・紹介の依頼は、まだこの画面からは送れません。接点の記録は「接点を記録」からできます。
          </p>

          {/* ── Tabs ── */}
          <nav aria-label="詳細タブ" className="drawer-tabs">
            {(
              [
                ["overview", "概要"],
                ["history", "つながりの履歴"],
                ["common", "共通点"],
                ["expand", "つながりを広げる"],
              ] as [DrawerTab, string][]
            ).map(([key, label]) => (
              <button
                aria-selected={activeTab === key}
                className="drawer-tab"
                key={key}
                onClick={() => setActiveTab(key)}
                role="tab"
                type="button"
              >
                {label}
              </button>
            ))}
          </nav>

          {/* ── Tab: 概要 ── */}
          {activeTab === "overview" && (
            <div className="drawer-tab-content">
              {/* 最終コンタクト + つながりの経路 */}
              <div className="drawer-two-col">
                <section className="detail-section">
                  <h3>最終コンタクト</h3>
                  {detail.relationship.lastContactAt ? (
                    <>
                      <p className="drawer-contact-date">
                        {formatDate(detail.relationship.lastContactAt)}
                      </p>
                      <p className="drawer-contact-rel">
                        （{formatRelative(detail.relationship.lastContactAt)}）
                      </p>
                    </>
                  ) : (
                    <p className="drawer-no-data">記録なし</p>
                  )}
                </section>

                {pathLabels.length > 1 && (
                  <section className="detail-section">
                    <h3>つながりの経路</h3>
                    <ol className="connection-path-row">
                      {pathLabels.map((label, i) => (
                        <li key={`${label}-${i}`}>
                          <span className="path-node-dot" />
                          <span className="path-node-label">{label}</span>
                          {i < pathLabels.length - 1 && (
                            <span aria-hidden="true" className="path-arrow">
                              →
                            </span>
                          )}
                        </li>
                      ))}
                    </ol>
                  </section>
                )}
              </div>

              {introIntermediary != null && (
                <section className="detail-section intro-path-section">
                  <h3>紹介パス</h3>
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

              {/* 関係性ステータス */}
              <section className="detail-section">
                <h3>関係性ステータス</h3>
                <p className="drawer-status-line">
                  {/* The words the server gives, never the internal value (FR-NET-03.5). */}
                  {`いまの状態: ${detail.relationship.label ?? "—"}`}
                </p>
              </section>

              {/* 関係性のメモ */}
              {detail.relationship.historyNote && (
                <section className="detail-section">
                  <h3>関係性のメモ</h3>
                  <p className="drawer-memo">
                    {detail.relationship.historyNote}
                  </p>
                </section>
              )}

              {/* タイムライン + 共通のつながり */}
              <div className="drawer-two-col drawer-two-col-asymm">
                <section className="detail-section timeline-section">
                  <h3>つながりのタイムライン</h3>
                  {detail.timeline.length > 0 ? (
                    <ol className="timeline-list">
                      {detail.timeline.map((item, index) => (
                        <li
                          key={`${item.itemType}-${item.occurredAt}-${index}`}
                        >
                          <span />
                          <div>
                            <time>{formatDate(item.occurredAt)}</time>
                            <b>{item.title}</b>
                            {item.context ? (
                              <small>{item.context.name}</small>
                            ) : null}
                          </div>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="limited-history">
                      {detail.relationship.connectionType === "TWO_HOP"
                        ? "まだ直接話した記録はありません。"
                        : "確認できる履歴はまだ多くありません。"}
                    </p>
                  )}
                  <Link
                    className="drawer-see-all-link"
                    href={`/people/${personId}`}
                  >
                    すべての履歴を見る
                  </Link>
                </section>

                {detail.commonContext.mutualConnections?.length ? (
                  <section className="detail-section mutual-section">
                    <h3>
                      共通のつながり（
                      {detail.commonContext.mutualConnections.length}人）
                    </h3>
                    <ul className="mutual-avatars">
                      {detail.commonContext.mutualConnections
                        .slice(0, showAllMutual ? undefined : 3)
                        .map((person) => (
                          <li key={person.personId} title={person.displayName}>
                            <div
                              className="mutual-avatar"
                              style={
                                person.avatarUrl
                                  ? {
                                      backgroundImage: `url(${person.avatarUrl})`,
                                    }
                                  : undefined
                              }
                            >
                              {!person.avatarUrl && (
                                <span>{initials(person.displayName)}</span>
                              )}
                            </div>
                          </li>
                        ))}
                    </ul>
                    {detail.commonContext.mutualConnections.length > 3 && (
                      <button
                        aria-expanded={showAllMutual}
                        className="drawer-see-all-link"
                        onClick={() => setShowAllMutual((v) => !v)}
                        type="button"
                      >
                        {showAllMutual
                          ? "3 人だけにする"
                          : `すべてを見る（${detail.commonContext.mutualConnections.length}人）`}
                      </button>
                    )}
                  </section>
                ) : null}
              </div>

              {/* 共通コンテキスト 3カラム */}
              <div className="drawer-three-col">
                <ContextChips
                  items={detail.commonContext.projects}
                  title="共通のプロジェクト"
                />
                <ContextChips
                  items={detail.commonContext.communities}
                  title="共通のコミュニティ"
                />
                <ContextChips
                  items={detail.commonContext.activities}
                  title="共通のアクティビティ"
                />
              </div>

              <ContextChips
                items={detail.commonContext.skills}
                title="共通のスキル"
              />
            </div>
          )}

          {/* ── Tab: つながりの履歴 ── */}
          {activeTab === "history" && (
            <div className="drawer-tab-content">
              <section className="detail-section timeline-section">
                <h3>関係の記憶</h3>
                {detail.timeline.length > 0 ? (
                  <ol className="timeline-list">
                    {detail.timeline.map((item, index) => (
                      <li key={`${item.itemType}-${item.occurredAt}-${index}`}>
                        <span />
                        <div>
                          <time>{formatDate(item.occurredAt)}</time>
                          <b>{item.title}</b>
                          {item.context ? (
                            <small>{item.context.name}</small>
                          ) : null}
                        </div>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="limited-history">
                    記録された履歴はありません。
                  </p>
                )}
              </section>
            </div>
          )}

          {/* ── Tab: 共通点 ── */}
          {activeTab === "common" && (
            <div className="drawer-tab-content">
              {detail.commonContext.mutualConnections?.length ? (
                <section className="detail-section">
                  <h3>
                    共通のつながり（
                    {detail.commonContext.mutualConnections.length}人）
                  </h3>
                  <ul className="mutual-list">
                    {detail.commonContext.mutualConnections.map((person) => (
                      <li key={person.personId}>
                        {person.displayName}
                        <small>{person.role}</small>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              <ContextChips
                items={detail.commonContext.projects}
                title="共通のプロジェクト"
              />
              <ContextChips
                items={detail.commonContext.communities}
                title="共通のコミュニティ"
              />
              <ContextChips
                items={detail.commonContext.activities}
                title="共通のアクティビティ"
              />
              <ContextChips
                items={detail.commonContext.skills}
                title="共通のスキル"
              />
            </div>
          )}

          {/* ── Tab: つながりを広げる ── */}
          {activeTab === "expand" && (
            <div className="drawer-tab-content">
              <p className="drawer-memo">
                この人のつながりをグラフに追加して、新しいつながりの可能性を探れます。
              </p>
              {expansionError && (
                <p className="expansion-error" role="alert">
                  つながりを広げられませんでした。もう一度お試しください。
                </p>
              )}
              <button
                className="expand-connections-button"
                disabled={expanded || expanding}
                onClick={onExpand}
                type="button"
              >
                {expanding
                  ? "つながりを広げています…"
                  : expanded
                    ? "この人から展開済み"
                    : "この人からつながりを広げる"}
                <span aria-hidden="true">＋</span>
              </button>
            </div>
          )}

          {/* ── Bottom actions ── */}
          <div className="drawer-bottom-actions">
            <button
              className="capture-interaction-button"
              onClick={() => {
                setCaptureStatus("");
                setCapturing(true);
              }}
              ref={captureButtonRef}
              type="button"
            >
              <svg
                aria-hidden="true"
                fill="none"
                height="16"
                viewBox="0 0 24 24"
                width="16"
              >
                <path
                  d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
                <path
                  d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.5"
                />
              </svg>
              接点を記録
            </button>
            <button
              className="expand-connections-button"
              disabled={expanded || expanding}
              onClick={expandFromActionBar}
              type="button"
            >
              <svg
                aria-hidden="true"
                fill="none"
                height="16"
                viewBox="0 0 24 24"
                width="16"
              >
                <circle
                  cx="9"
                  cy="7"
                  r="4"
                  stroke="currentColor"
                  strokeWidth="1.5"
                />
                <path
                  d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.5"
                />
                <path
                  d="M19 8v6M16 11h6"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.5"
                />
              </svg>
              {expanding
                ? "広げています…"
                : expanded
                  ? "展開済み"
                  : "この人からつながりを広げる"}
            </button>
          </div>
        </div>
      ) : null}

      <p aria-live="polite" className="sr-only" role="status">
        {captureStatus}
      </p>
    </aside>
  );
}
