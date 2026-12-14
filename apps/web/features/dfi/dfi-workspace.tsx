"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  DFI_ROLE_LABEL,
  dfiErrorText,
  fetchDfiAudit,
  fetchAnalytics,
  fetchDfiFeatures,
  fetchRequests,
  fetchTasks,
} from "../../lib/api/dfi";
import { AppRail } from "../shared/app-rail";
import { StatusBadge } from "../tste/status-badge";
import { IdentitySwitch, useDfiRole } from "./identity-switch";
import {
  AUDIT_ACTION_LABEL,
  CONTINUATION_PRESENTATION,
  OVERDUE_PRESENTATION,
  OWNER_LABEL,
  STATUS_PRESENTATION,
  WORK_KIND_LABEL,
  decisionTypeLabel,
  formatDateTime,
} from "./labels";
import { NewRequestForm } from "./new-request-form";
import { RequestDetail } from "./request-detail";

function AuditPanel() {
  const audit = useQuery({
    queryFn: ({ signal }) => fetchDfiAudit(signal),
    queryKey: ["dfi-audit"],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="dfi-audit" className="tste-card">
      <h2 id="dfi-audit">アクセスの記録（監査）</h2>
      <p className="tste-muted tste-note">
        管理者が見られるのは、この記録だけです。依頼の中身は見られません。許可されなかった操作も残り、書かれた本文は保存されません。
      </p>
      {audit.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(audit.error, "読み込みに失敗しました。")}
        </p>
      ) : null}
      {audit.data ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">アクセスの記録（新しい順）</caption>
            <thead>
              <tr>
                <th scope="col">日時</th>
                <th scope="col">ロール</th>
                <th scope="col">操作者</th>
                <th scope="col">操作</th>
                <th scope="col">結果</th>
                <th scope="col">対象</th>
              </tr>
            </thead>
            <tbody>
              {audit.data.map((e) => (
                <tr key={e.eventId}>
                  <td>{formatDateTime(e.occurredAt)}</td>
                  <td>{DFI_ROLE_LABEL[e.actorRole]}</td>
                  <td>{e.actorId}</td>
                  <td>{AUDIT_ACTION_LABEL[e.action] ?? e.action}</td>
                  <td>{e.outcome === "allowed" ? "✓ 許可" : "✕ 拒否"}</td>
                  <td>{e.targetId ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

function TaskPanel({ onSelect }: { onSelect: (id: string) => void }) {
  const tasks = useQuery({
    queryFn: ({ signal }) => fetchTasks(signal),
    queryKey: ["dfi-tasks"],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="dfi-tasks" className="tste-card">
      <h2 id="dfi-tasks">判断を待つ間に進められる作業</h2>
      <p className="tste-muted tste-note">
        読み取りだけの表示です。作業の種類を PL
        が指定していないものは、推測せずに止めます。
        進めてよいかの確認ではなく、判断の結果として扱うこともありません。
      </p>
      {tasks.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(tasks.error, "読み込みに失敗しました。")}
        </p>
      ) : null}
      {tasks.data ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">作業ごとの進め方</caption>
            <thead>
              <tr>
                <th scope="col">作業</th>
                <th scope="col">種類</th>
                <th scope="col">いまの扱い</th>
                <th scope="col">待っている判断</th>
              </tr>
            </thead>
            <tbody>
              {tasks.data.map((t) => (
                <tr key={t.task.taskId}>
                  <td>
                    {t.task.title}
                    <span className="tste-muted">{t.task.taskId}</span>
                  </td>
                  <td>
                    {t.task.workKind
                      ? WORK_KIND_LABEL[t.task.workKind]
                      : "未指定（PL の指定待ち）"}
                  </td>
                  <td>
                    <StatusBadge
                      presentation={CONTINUATION_PRESENTATION[t.continuation]}
                    />
                  </td>
                  <td>
                    {t.pendingRequestId ? (
                      <button
                        className="tste-link-button"
                        onClick={() => onSelect(t.pendingRequestId as string)}
                        type="button"
                      >
                        依頼を開く
                      </button>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

function AnalyticsPanel() {
  const report = useQuery({
    queryFn: ({ signal }) => fetchAnalytics(signal),
    queryKey: ["dfi-analytics"],
    staleTime: 0,
  });
  const shown = (n: number | null) => (n === null ? "非表示" : String(n));
  return (
    <section aria-labelledby="dfi-analytics" className="tste-card">
      <h2 id="dfi-analytics">判断の種類ごとの集計</h2>
      <p className="tste-muted tste-note">
        判断の種類ごとの集計だけです。人・役割・審査者ごとの数字は作りません。少数のセルは、人が特定されないよう非表示にします。全体の合計は、非表示のセルを逆算できてしまうため出しません。
      </p>
      {report.data?.notice ? (
        <p className="tste-warning" role="note">
          {report.data.notice}
        </p>
      ) : null}
      {report.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(report.error, "読み込みに失敗しました。")}
        </p>
      ) : null}
      {report.data?.cells.length === 0 ? (
        <p className="tste-muted">集計できる依頼がまだありません。</p>
      ) : null}
      {report.data?.cells.length ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">判断の種類ごとの集計</caption>
            <thead>
              <tr>
                <th scope="col">判断の種類</th>
                <th scope="col">提出</th>
                <th scope="col">審査中</th>
                <th scope="col">記録済み</th>
                <th scope="col">取下げ</th>
                <th scope="col">期限超過</th>
                <th scope="col">エスカレーション</th>
                <th scope="col">記録までの時間の中央値（時間）</th>
              </tr>
            </thead>
            <tbody>
              {report.data.cells.map((c) =>
                c.suppressed ? (
                  <tr key={c.decisionType}>
                    <td>{decisionTypeLabel(c.decisionType)}</td>
                    <td colSpan={7}>
                      件数が少ないため、人が特定されないよう非表示にしています。
                    </td>
                  </tr>
                ) : (
                  <tr key={c.decisionType}>
                    <td>{decisionTypeLabel(c.decisionType)}</td>
                    <td>{shown(c.submitted)}</td>
                    <td>{shown(c.open)}</td>
                    <td>{shown(c.recorded)}</td>
                    <td>{shown(c.withdrawn)}</td>
                    <td>{shown(c.overdue)}</td>
                    <td>{shown(c.escalated)}</td>
                    <td>
                      {c.medianHoursToRecord === null
                        ? "—"
                        : c.medianHoursToRecord}
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

function RequestList({
  selected,
  onSelect,
}: {
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  const list = useQuery({
    queryFn: ({ signal }) => fetchRequests(signal),
    queryKey: ["dfi-requests"],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="dfi-list" className="tste-card">
      <h2 id="dfi-list">依頼の一覧（受信箱）</h2>
      <p className="tste-muted tste-note">
        自分の依頼と、自分の立場で審査できる依頼だけが出ます。期限の近い順です。
      </p>
      {list.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(list.error, "読み込みに失敗しました。")}
        </p>
      ) : null}
      {list.isLoading ? (
        <p className="tste-muted" role="status">
          読み込み中…
        </p>
      ) : null}
      {list.data?.length === 0 ? (
        <p className="tste-muted">いま見られる依頼はありません。</p>
      ) : null}
      {list.data?.length ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">判断の依頼（期限の近い順）</caption>
            <thead>
              <tr>
                <th scope="col">判断してほしいこと</th>
                <th scope="col">状態</th>
                <th scope="col">段階</th>
                <th scope="col">担当</th>
                <th scope="col">期限</th>
                <th scope="col">あなたの立場</th>
              </tr>
            </thead>
            <tbody>
              {list.data.map((v) => {
                const r = v.request;
                const owner = r.classification?.ownerRole;
                return (
                  <tr key={r.requestId}>
                    <td>
                      <button
                        aria-pressed={selected === r.requestId}
                        className="tste-link-button"
                        onClick={() => onSelect(r.requestId)}
                        type="button"
                      >
                        {r.question.length > 40
                          ? `${r.question.slice(0, 40)}…`
                          : r.question}
                      </button>
                      <span className="tste-muted">
                        {decisionTypeLabel(r.decisionType)}
                      </span>
                    </td>
                    <td>
                      <StatusBadge
                        presentation={STATUS_PRESENTATION[r.status]}
                      />
                    </td>
                    <td data-testid="dfi-inbox-level">
                      {r.classification?.state === "needs_policy_review"
                        ? "要確認"
                        : r.classification?.proposedLevel
                          ? r.classification.proposedLevel.toUpperCase()
                          : "—"}
                    </td>
                    <td>{owner ? (OWNER_LABEL[owner] ?? owner) : "—"}</td>
                    <td>
                      {formatDateTime(r.dueAt)}{" "}
                      {v.overdue ? (
                        <StatusBadge presentation={OVERDUE_PRESENTATION} />
                      ) : null}
                    </td>
                    <td>
                      {v.isMine
                        ? "自分の依頼"
                        : v.canReview
                          ? "審査できる"
                          : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

export function DfiWorkspace() {
  const role = useDfiRole();
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchDfiFeatures(signal),
    queryKey: ["dfi-features"],
    staleTime: Infinity,
  });
  const [selected, setSelected] = useState<string | null>(null);

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">DECISION FLOW · 判断の流れ</p>
            <h1>判断の依頼と記録</h1>
            <IdentitySwitch />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>

        {enabled.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}

        {enabled.data && !enabled.data.dfi ? (
          <p className="tste-card" role="note">
            この環境では、判断フローはまだ有効になっていません。
          </p>
        ) : null}

        {enabled.data?.dfi ? (
          <>
            <p className="tste-muted tste-note">
              誰が何を判断するのかを、記録として残します。ここでの「合意」や「見送り」は判断の記録であり、正式な承認ではありません。通知やほかのシステムへの書込みはありません。
            </p>
            {role === "admin" ? (
              <AuditPanel />
            ) : (
              <>
                <NewRequestForm
                  onCreated={(v) => setSelected(v.request.requestId)}
                />
                <div className="dfi-bench">
                  <div className="dfi-bench-inbox">
                    <RequestList onSelect={setSelected} selected={selected} />
                    <TaskPanel onSelect={setSelected} />
                  </div>
                  <div className="dfi-bench-brief">
                    {selected ? (
                      <RequestDetail id={selected} key={selected} />
                    ) : (
                      <p className="tste-card tste-muted" role="note">
                        左の受信箱から依頼を選ぶと、ここに Decision
                        Brief（何を判断するか、選択肢と根拠、リスクと期限、段階と権限）が出ます。
                      </p>
                    )}
                  </div>
                </div>
                {enabled.data.analytics &&
                (role === "pl" || role === "sponsor") ? (
                  <AnalyticsPanel />
                ) : null}
              </>
            )}
          </>
        ) : null}
      </main>
    </div>
  );
}
