"use client";

import { useQuery } from "@tanstack/react-query";

import { ROLE_LABEL, fetchTsteAudit, tsteErrorText } from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { ACTION_LABEL, formatDateTime } from "./labels";
import { StatusBadge } from "./status-badge";
import { TsteNav } from "./tste-nav";

export function AuditView() {
  const audit = useQuery({
    queryFn: ({ signal }) => fetchTsteAudit(100, signal),
    queryKey: ["tste-audit"],
    staleTime: 0,
  });
  const events = audit.data ?? [];
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · 10 GOVERNANCE / AUDIT</p>
            <h1>監査ログ</h1>
            <TsteNav current="audit" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
          </div>
        </header>

        <section className="tste-card">
          <p className="tste-muted tste-note">
            シナリオの生成・閲覧・書き出し・判断・確認の記録です。許可されなかった操作も残ります。
            人が書いた自由記述（判断の理由など）はここには保存されません。
          </p>
          {audit.isError ? (
            <p className="tste-error" role="alert">
              {tsteErrorText(audit.error, "読み込みに失敗しました。")}
            </p>
          ) : null}
          {audit.isLoading ? (
            <p className="tste-muted" role="status">
              読み込み中…
            </p>
          ) : null}
          {audit.data ? (
            <div className="tste-table-wrap">
              <table className="tste-table tste-table--stack">
                <caption className="sr-only">監査イベント（新しい順）</caption>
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
                  {events.map((e) => (
                    <tr
                      className={
                        e.outcome === "denied" ? "tste-denied" : undefined
                      }
                      key={e.eventId}
                    >
                      <td data-label="日時">{formatDateTime(e.occurredAt)}</td>
                      <td data-label="ロール">{ROLE_LABEL[e.actorRole]}</td>
                      <td data-label="操作者">{e.actorId ?? "—"}</td>
                      <td data-label="操作">
                        {ACTION_LABEL[e.action] ?? e.action}
                        {e.detail ? (
                          <span className="tste-muted">{e.detail}</span>
                        ) : null}
                      </td>
                      <td data-label="結果">
                        {e.outcome === "denied" ? (
                          <StatusBadge
                            presentation={{
                              glyph: "✕",
                              label: "拒否",
                              tone: "violation",
                            }}
                          />
                        ) : (
                          <StatusBadge
                            presentation={{
                              glyph: "✓",
                              label: "許可",
                              tone: "ok",
                            }}
                          />
                        )}
                      </td>
                      <td data-label="対象">{e.runId ?? e.targetId ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </section>
      </main>
    </div>
  );
}
