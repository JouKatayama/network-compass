"use client";

// UI-23 Decision Bottleneck Analytics: the flow of judgments by kind, never by person. Read-only,
// for a PL or a sponsor. Small cells are hidden by the API; a hint about where to look comes
// only from numbers that are shown.

import { useQuery } from "@tanstack/react-query";

import {
  dfiErrorText,
  fetchAnalytics,
  fetchDfiFeatures,
  type Attention,
} from "../../lib/api/dfi";
import { AppRail } from "../shared/app-rail";
import { IdentitySwitch, useDfiRole } from "./identity-switch";
import { decisionTypeLabel } from "./labels";

export const ATTENTION_LABEL: Record<Attention, string> = {
  escalated: "次の担当へのエスカレーションがあった",
  overdue: "期限を過ぎた依頼がある",
  returned: "追加の情報を求められた（依頼時の情報が足りない）",
};

export function AnalyticsPanel() {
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
      {report.data ? (
        <p className="tste-muted" data-testid="dfi-analytics-period">
          {report.data.periodStart && report.data.periodEnd
            ? `対象期間（提出日）: ${report.data.periodStart} 〜 ${report.data.periodEnd}`
            : "対象期間: 集計できる依頼がまだありません"}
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
                <th scope="col">差戻し（追加情報の依頼）</th>
                <th scope="col">記録までの時間の中央値（時間）</th>
                <th scope="col">見直す場所</th>
              </tr>
            </thead>
            <tbody>
              {report.data.cells.map((c) =>
                c.suppressed ? (
                  <tr key={c.decisionType}>
                    <td>{decisionTypeLabel(c.decisionType)}</td>
                    <td colSpan={9}>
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
                    <td>{shown(c.returned)}</td>
                    <td>
                      {c.medianHoursToRecord === null
                        ? "—"
                        : c.medianHoursToRecord}
                    </td>
                    <td>
                      {c.attention?.length
                        ? c.attention.map((a) => ATTENTION_LABEL[a]).join("／")
                        : "—"}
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

export function AnalyticsView() {
  const role = useDfiRole();
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchDfiFeatures(signal),
    queryKey: ["dfi-features"],
    staleTime: Infinity,
  });
  const allowed = role === "pl" || role === "sponsor";
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">DECISION FLOW · 判断の流れの集計</p>
            <h1>判断の流れの集計</h1>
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
        {enabled.data && !enabled.data.analytics ? (
          <p className="tste-card" role="note">
            この環境では、判断の流れの集計はまだ有効になっていません。
          </p>
        ) : null}
        {enabled.data?.analytics && !allowed ? (
          <p className="tste-card" role="note">
            この集計を見られるのは、PL とスポンサーのロールです。
          </p>
        ) : null}
        {enabled.data?.analytics && allowed ? (
          <>
            <p className="tste-muted tste-note">
              どの種類の判断で、待ち・期限超過・差戻しが起きているかを見て、手順や規則を見直すための集計です。人・審査者ごとの成績や順位は作りません。
            </p>
            <AnalyticsPanel />
          </>
        ) : null}
        <p className="tste-muted tste-note">
          <a href="/dfi">判断の依頼と記録へ戻る</a>
        </p>
      </main>
    </div>
  );
}
